"""Backend safety and GUI workflow tests for Paksa integrated settings."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import settings_backend as B
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtWidgets import QApplication, QMessageBox
except ImportError:
    QApplication = GUI = None
else:
    import control_dialogs as GUI


def schedule(mode="", stamp=0):
    return json.dumps({"type": "(st)", "data": [mode, stamp]})


class SettingsBackendTests(unittest.TestCase):
    def test_wifi_explicit_states(self):
        self.assertIs(B.wifi_status("enabled\n"), True)
        self.assertIs(B.wifi_status("disabled"), False)
        for bad in (None, "", "unknown", "enabled\ndisabled", "on"):
            self.assertIsNone(B.wifi_status(bad))
        self.assertEqual(B.wifi_command(True), B.WIFI_STATUS + ("on",))
        self.assertEqual(B.wifi_command(False), B.WIFI_STATUS + ("off",))
        for bad in ("off", 0, 1, None):
            with self.assertRaises(ValueError):
                B.wifi_command(bad)

    def test_audio_status_and_boundaries(self):
        self.assertEqual(B.audio_status("Volume: 0.45\n"), (45, False))
        self.assertEqual(B.audio_status("Volume: 1.25 [MUTED]\n"), (125, True))
        self.assertEqual(B.audio_status("Volume: 0.00 [MUTED]"), (0, True))
        for bad in (None, "Volume: NaN", "Volume: -0.3", "Volume: 1.0\nerror", "Error: no sink"):
            self.assertIsNone(B.audio_status(bad))
        for value in (0, 50, 100):
            self.assertEqual(B.volume_command(value), ("/usr/bin/wpctl", "set-volume", B.SINK, f"{value}%"))
        for bad in (-1, 101, True, 80.5, "50", "0; reboot"):
            with self.assertRaises(ValueError):
                B.volume_command(bad)
        self.assertEqual(B.mute_command(True)[-1], "1")
        self.assertEqual(B.mute_command(False)[-1], "0")
        for bad in ("toggle", 1, None):
            with self.assertRaises(ValueError):
                B.mute_command(bad)

    def test_schedule_parser_and_unavailable_states(self):
        self.assertEqual(B.restart_status(schedule()), ("", 0))
        self.assertEqual(B.restart_status(schedule("reboot", 1)), ("reboot", 1))
        self.assertEqual(B.restart_status(schedule("poweroff", 1)), ("poweroff", 1))
        self.assertEqual(B.restart_status('{"type":"(st)","data":[["reboot",1]]}'), ("reboot", 1))
        for bad in (None, "", "not JSON", "[]", '{"type":"s","data":"reboot"}',
                    schedule("", 1), schedule("reboot", 0), schedule("reboot", -1),
                    schedule("reboot", True), schedule("reboot", "1"), schedule("reboot", 2**64)):
            self.assertIsNone(B.restart_status(bad), bad)
        self.assertIn("No system restart", B.schedule_text(("", 0)))
        self.assertIn("unavailable", B.schedule_text(None))
        self.assertIn("Power off", B.schedule_text(("poweroff", 1234567890)))

    def test_no_immediate_reboot_or_overwrite_or_live_mutation(self):
        for delay in B.DELAYS:
            self.assertEqual(B.schedule_command(delay, ("", 0)), ("/usr/sbin/shutdown", "-r", f"+{delay}"))
        for bad in (0, 1, -15, 720, "15", True, "15; poweroff"):
            with self.assertRaises(ValueError):
                B.schedule_command(bad, ("", 0))
        for state in (None, ("reboot", 1), ("poweroff", 1), ("halt", 1)):
            with self.assertRaises(ValueError):
                B.schedule_command(15, state)
        with self.assertRaises(ValueError):
            B.schedule_command(15, ("", 0), live=True)

    def test_cancel_requires_exact_confirmed_reboot(self):
        reboot = ("reboot", 100)
        self.assertEqual(B.cancel_command(reboot, reboot), ("/usr/sbin/shutdown", "-c"))
        for state in (None, ("", 0), ("reboot", 101), ("poweroff", 100)):
            with self.assertRaises(ValueError):
                B.cancel_command(reboot, state)
        for state in (None, [], "reboot", ("poweroff", 100), ("reboot", 0), ("reboot", True)):
            with self.assertRaises(ValueError):
                B.cancel_command(state, state)
        with self.assertRaises(ValueError):
            B.cancel_command(reboot, reboot, live=True)

    def test_device_details_without_serials_or_network_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "proc").mkdir()
            (root / "proc/meminfo").write_text("MemTotal:       8388608 kB\n")
            model = root / "sys/devices/virtual/dmi/id"
            model.mkdir(parents=True)
            (model / "product_name").write_text("Test machine\n")
            (model / "product_serial").write_text("SECRET")
            details = dict(B.device_details(root))
            self.assertEqual(details["Computer model"], "Test machine")
            self.assertEqual(details["Memory"], "8.0 GiB")
            self.assertNotIn("SECRET", str(details))
            self.assertIn("GiB", details["System storage"])
        with tempfile.TemporaryDirectory() as directory:
            details = dict(B.device_details(Path(directory)))
            self.assertEqual(details["Computer model"], "Not reported")
            self.assertEqual(details["Memory"], "Not reported")

    def test_center_integration_and_live_filter(self):
        import desktop_experience
        for live in (True, False):
            titles = {row[1]: row[3] for _, _, rows in desktop_experience.section_rows("", live) for row in rows}
            self.assertEqual(titles["Quick controls"], "quick-controls")
            self.assertEqual(titles["About this computer"], "device-overview")
            self.assertEqual("Schedule a restart" in titles, not live)
        center = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        self.assertIn('if command == "restart-schedule":\n            if LIVE:', center)
        self.assertIn("QuickControls(self).exec()", center)
        self.assertIn("DeviceOverview(self).exec()", center)


@unittest.skipUnless(GUI is not None, "PyQt6 is required for offscreen widget tests")
class IntegratedWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        # Every status result and mutation is mocked. No machine is shut down or changed.
        timer = patch.object(GUI.QTimer, "singleShot")
        timer.start()
        self.addCleanup(timer.stop)

    def run_commands(self, widget, responses):
        calls = []
        remaining = iter(responses)
        def run(arguments, done, timeout_ms=5000):
            calls.append(tuple(arguments))
            done(next(remaining))
        p = patch.object(widget, "run_native", side_effect=run)
        p.start()
        self.addCleanup(p.stop)
        return calls

    def test_quick_controls_readback_and_rejection(self):
        dialog = GUI.QuickControls()
        calls = self.run_commands(dialog, ["enabled", "Volume: 0.50",
                                           "", "disabled", "Volume: 0.50",
                                           None, "disabled", "Volume: 0.50"])
        dialog.refresh_status()
        self.assertTrue(dialog.wifi_button.isEnabled())
        self.assertEqual(dialog.volume.value(), 50)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dialog.change_wifi()
        self.assertEqual(len(calls), 2)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dialog.change_wifi()
        self.assertEqual(calls[2], B.wifi_command(False))
        self.assertEqual(dialog.status.text(), "Change confirmed.")
        dialog.volume.setValue(75)
        dialog.change_volume()
        self.assertEqual(calls[5], B.volume_command(75))
        self.assertIn("not confirmed", dialog.status.text())

    def test_unavailable_native_services_disable_controls(self):
        dialog = GUI.QuickControls()
        self.run_commands(dialog, [None, None])
        dialog.refresh_status()
        self.assertFalse(dialog.wifi_button.isEnabled())
        self.assertFalse(dialog.apply_volume.isEnabled())
        self.assertTrue(dialog.refresh_button.isEnabled())

    def test_restart_consent_and_status_race(self):
        dialog = GUI.RestartSchedule()
        calls = self.run_commands(dialog, [schedule(), schedule("poweroff", 123456789)])
        dialog.refresh_status()
        self.assertTrue(dialog.schedule_button.isEnabled())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dialog.request_schedule()
        self.assertEqual(calls, [B.RESTART_STATUS])
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dialog.request_schedule()
        self.assertEqual(calls, [B.RESTART_STATUS, B.RESTART_STATUS])
        self.assertFalse(dialog.schedule_button.isEnabled())
        self.assertFalse(dialog.cancel_button.isEnabled())
        self.assertIn("changed", dialog.status.text())

    def test_schedule_cancel_and_live(self):
        dialog = GUI.RestartSchedule()
        stamp = int((time.time() + 900) * 1_000_000)
        calls = self.run_commands(dialog, [schedule(), schedule(), "", schedule("reboot", stamp),
                                           schedule("reboot", stamp), "", schedule()])
        dialog.refresh_status()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dialog.request_schedule()
            self.assertEqual(calls[2], B.schedule_command(15, ("", 0)))
            self.assertIn("Restart scheduled", dialog.status.text())
            self.assertTrue(dialog.cancel_button.isEnabled())
            dialog.request_cancel()
        self.assertEqual(calls[5], B.cancel_command(("reboot", stamp), ("reboot", stamp)))
        self.assertEqual(dialog.status.text(), "Restart cancelled.")
        live = GUI.RestartSchedule(live=True)
        calls = self.run_commands(live, [])
        live.refresh_status()
        live.request_schedule()
        live.request_cancel()
        self.assertEqual(calls, [])
        self.assertFalse(live.schedule_button.isEnabled())

    def test_native_runner_completion_and_timeout(self):
        from PyQt6.QtCore import QEventLoop, QTimer
        dialog = GUI.NativeDialog("Test runner", None)
        def run(arguments, expected, timeout=5000):
            loop = QEventLoop()
            results = []
            watchdog = QTimer()
            watchdog.setSingleShot(True)
            watchdog.timeout.connect(loop.quit)
            def done(output):
                results.append(output)
                loop.quit()
            dialog.run_native(arguments, done, timeout)
            if not results:
                watchdog.start(8000)
                loop.exec()
            self.assertEqual(results, [expected])
            self.assertIsNone(dialog._process)
        run([sys.executable, "-c", "print('ready')"], "ready\n")
        run(["/nonexistent/paksa-test-executable"], None)
        run([sys.executable, "-c", "import time; time.sleep(3)"], None, 100)

    def test_device_dialog(self):
        dialog = GUI.DeviceOverview()
        self.assertEqual(dialog.windowTitle(), "About this computer")


if __name__ == "__main__":
    unittest.main()
