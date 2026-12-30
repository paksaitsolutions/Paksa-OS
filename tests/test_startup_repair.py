"""Regression coverage for secure startup recovery (never uses real systemctl/pkexec)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / "overlay/usr/lib/paksa-ai"))
import startup_repair as r
import catalogue
import check_up
import repair


class StartupRepairTests(unittest.TestCase):
    def test_live_does_not_inspect_or_repair(self):
        with patch.object(r, "collect_startup") as collect, patch.object(r.subprocess, "run") as run:
            result = r.collect_repair(live=True)
            self.assertEqual(result["eligible"], [])
            self.assertIn("No installed system", r.repair_summary(result))
            self.assertIn("cannot", r.retry_service("cups.service", live=True))
            collect.assert_not_called()
            run.assert_not_called()

    def test_eligibility_only_enabled_failed_allowlisted_services(self):
        data = {"system_failed_units": ["cups.service", "bluetooth.service", "firewall.service", "home.mount"]}
        with patch.object(r, "collect_startup", return_value=data), patch.object(r, "_run", side_effect=[
            {"returncode": 0, "stdout": "enabled\n"}, {"returncode": 0, "stdout": "enabled-runtime\n"}]) as run:
            self.assertEqual(r.collect_repair()["eligible"], ["cups.service"])
            self.assertEqual([call.args[0] for call in run.call_args_list],
                             [["/usr/bin/systemctl", "is-enabled", "--", "cups.service"],
                              ["/usr/bin/systemctl", "is-enabled", "--", "bluetooth.service"]])

    def test_unavailable_is_not_healthy(self):
        for result in ({}, {"system_failed_units": None}, {"system_failed_units": []}):
            with patch.object(r, "collect_startup", return_value=result), patch.object(r, "_run") as run:
                self.assertEqual(r.collect_repair()["eligible"], [])
                run.assert_not_called()
            self.assertEqual(check_up.check_startup(result)[0][0], "look")
        self.assertIn("unavailable", r.repair_summary({}))
        self.assertIn("Unavailable", r.repair_summary({"diagnostics": {}}))

    def test_invalid_and_legacy_actions_do_not_execute(self):
        with patch.object(r.subprocess, "run") as run:
            for name in ("", "paksa-guard.service", "cups.service;reboot", "--all", "network-manager.service", "a.mount", None):
                self.assertIn("cannot", r.retry_service(name))
            self.assertIsNone(repair.label("services"))
            self.assertIn("can't be repaired", repair.run("services"))
            run.assert_not_called()

    def test_fixed_authorization_route_and_outcomes(self):
        for code, expected in ((0, "confirmed"), (126, "cancelled"), (127, "denied"), (3, "no longer"), (1, "could not")):
            with patch.object(r.subprocess, "run", return_value=Mock(returncode=code)) as run:
                self.assertIn(expected, r.retry_service("cups.service"))
                self.assertEqual(run.call_args.args[0], ["/usr/bin/pkexec", "/usr/libexec/@OS_ID@-helper", "startup-start-service", "cups.service"])
        with patch.object(r.subprocess, "run", side_effect=subprocess.TimeoutExpired("pkexec", 900)):
            self.assertIn("unknown", r.retry_service("cups.service"))
        with patch.object(r.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIn("unavailable", r.retry_service("cups.service"))

    def test_search_and_checkup_route(self):
        self.assertEqual(catalogue.find("Secure Startup Repair")[0][4], ["@OS_ID@-center", "--startup-repair"])
        self.assertEqual(check_up.check_startup({"system_failed_units": ["cups.service"]})[0][3],
                         "open:Secure Startup Repair")


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        d = Path(self.temp.name)
        self.cmdline, self.log = d / "cmdline", d / "log"
        self.cmdline.write_text("root=test quiet")
        self.helper = d / "helper"
        source = (ROOT / "overlay/usr/libexec/@OS_ID@-helper").read_text()
        self.helper.write_text(source.replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin", f"PATH={d}:/usr/bin:/bin")
                               .replace("/proc/cmdline", str(self.cmdline)))
        fake = d / "systemctl"
        fake.write_text('''#!/bin/sh
echo "$*" >> "$TEST_LOG"
case "$1" in
  is-enabled) echo "$TEST_ENABLED"; exit "$TEST_ENABLED_CODE" ;;
  is-failed) exit "$TEST_FAILED_CODE" ;;
  start) exit "$TEST_START_CODE" ;;
  is-active) exit "$TEST_ACTIVE_CODE" ;;
  *) exit 99 ;;
esac
''')
        fake.chmod(0o755)
        self.env = dict(os.environ, TEST_LOG=str(self.log), TEST_ENABLED="enabled", TEST_ENABLED_CODE="0",
                        TEST_FAILED_CODE="0", TEST_START_CODE="0", TEST_ACTIVE_CODE="0")

    def execute(self, *args, **overrides):
        self.log.unlink(missing_ok=True)
        done = subprocess.run(["/bin/sh", str(self.helper), *args], env=dict(self.env, **overrides),
                              capture_output=True, text=True, timeout=5)
        return done.returncode, self.log.read_text().splitlines() if self.log.exists() else []

    def test_exact_allowlist_and_legacy_rejection(self):
        for args in (("restart-failed",), ("startup-start-service",), ("startup-start-service", "cups.service", "extra"),
                     ("startup-start-service", "paksa-guard.service"), ("startup-start-service", "--all"),
                     ("startup-start-service", "cups.service;reboot")):
            self.assertEqual(self.execute(*args), (2, []))

    def test_only_start_selected_service_and_read_back(self):
        for unit in r.SERVICES:
            self.assertEqual(self.execute("startup-start-service", unit), (0, [
                f"is-enabled -- {unit}", f"is-failed --quiet -- {unit}", f"start -- {unit}", f"is-active --quiet -- {unit}"]))

    def test_live_and_unreadable_cmdline_rejected(self):
        self.cmdline.write_text("quiet boot=casper splash")
        self.assertEqual(self.execute("startup-start-service", "cups.service"), (3, []))
        self.cmdline.unlink()
        self.assertEqual(self.execute("startup-start-service", "cups.service"), (3, []))

    def test_disabled_masked_runtime_and_already_healthy_rejected(self):
        for state in ("disabled", "masked", "static", "enabled-runtime", "alias"):
            self.assertEqual(self.execute("startup-start-service", "cups.service", TEST_ENABLED=state),
                             (3, ["is-enabled -- cups.service"]))
        self.assertEqual(self.execute("startup-start-service", "cups.service", TEST_FAILED_CODE="1"),
                         (3, ["is-enabled -- cups.service", "is-failed --quiet -- cups.service"]))

    def test_start_failure_or_inactive_readback_not_reported_success(self):
        for key in ("TEST_START_CODE", "TEST_ACTIVE_CODE"):
            code, log = self.execute("startup-start-service", "cups.service", **{key: "1"})
            self.assertEqual(code, 1)
            self.assertIn("start -- cups.service", log)
            self.assertFalse(any("restart" in line or "reset-failed" in line for line in log))


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from startup_repair_dialog import StartupRepair
    import startup_repair_dialog as dialog
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class QtStartupRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def settle(self, window):
        import time
        until = time.monotonic() + 5
        while window.worker is not None and time.monotonic() < until:
            self.app.processEvents()
            time.sleep(.01)
        self.assertIsNone(window.worker)

    def test_selection_confirmation_cancel_and_refresh(self):
        report = {"live": False, "eligible": ["cups.service"], "diagnostics": {"system_failed_units": ["cups.service"]}}
        with patch.object(dialog, "collect_repair", return_value=report), patch.object(dialog, "retry_service", return_value="confirmed") as retry:
            window = StartupRepair(None)
            self.settle(window)
            self.assertFalse(window.retry.isEnabled())
            window.services.setCurrentIndex(1)
            self.assertTrue(window.retry.isEnabled())
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel):
                window.confirm()
            retry.assert_not_called()
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                window.confirm()
            self.settle(window)
            retry.assert_called_once_with("cups.service", False)
            self.assertEqual(window.notice.text(), "confirmed")
            self.assertFalse(window.retry.isEnabled())
            window.close()

    def test_live_dialog_cannot_retry(self):
        with patch.object(dialog, "collect_repair", return_value={"live": True, "eligible": []}), patch.object(dialog, "retry_service") as retry:
            window = StartupRepair(None, live=True)
            self.settle(window)
            self.assertFalse(window.retry.isEnabled())
            window.confirm()
            retry.assert_not_called()
            window.close()


if __name__ == "__main__":
    unittest.main()
