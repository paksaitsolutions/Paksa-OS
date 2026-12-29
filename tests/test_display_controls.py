"""Display controls: native command validation and safe offscreen GUI workflows."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import display_backend as B
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QProcess
except ImportError:
    QApplication = GUI = None
else:
    import display_dialogs as GUI


class DisplayBackendTests(unittest.TestCase):
    def test_scheme_readback_and_allowlist(self):
        self.assertEqual(B.scheme_status(B.SCHEMES["light"] + "\n"), "light")
        self.assertEqual(B.scheme_status(B.SCHEMES["dark"]), "dark")
        self.assertEqual(B.scheme_status("ExternalScheme"), "other")
        for bad in (None, "", "a\nb", "x" * 130):
            self.assertIsNone(B.scheme_status(bad))
        for choice in B.SCHEMES:
            self.assertEqual(B.scheme_command(choice), ("/usr/bin/plasma-apply-colorscheme", B.SCHEMES[choice]))
        for bad in ("--apply", "path/other", "light; reboot", None, []):
            with self.assertRaises(ValueError):
                B.scheme_command(bad)

    def test_backlight_list_and_led_exclusion(self):
        devices = B.backlights("intel_backlight,backlight,200,50%,400\nkeyboard,leds,1,50%,2\namdgpu_bl1,backlight,30,30%,100\n")
        self.assertEqual(devices, (B.Backlight("intel_backlight", 200, 50, 400), B.Backlight("amdgpu_bl1", 30, 30, 100)))
        self.assertEqual(B.backlights("keyboard,leds,1,50%,2"), ())
        self.assertEqual(B.backlights(""), ())
        for invalid in (None, "header", "x,backlight,9,50%,8", "x,backlight,0,0%,0",
                        "x,backlight,0,101%,8", "-x,backlight,1,50%,2", "x*,backlight,1,50%,2",
                        "x,backlight,1,50%,2\nx,backlight,1,50%,2"):
            self.assertIsNone(B.backlights(invalid), invalid)

    def test_brightness_rounding_and_nonzero_minimum(self):
        device = B.Backlight("intel_backlight", 30, 30, 100)
        self.assertEqual(B.brightness_target(device, 55), 55)
        self.assertEqual(B.brightness_target(B.Backlight("tiny", 1, 50, 2), 10), 1)
        self.assertEqual(B.brightness_target(B.Backlight("tiny", 1, 33, 3), 50), 2)
        self.assertEqual(B.brightness_command(device, 100, (device,)),
            ("/usr/bin/brightnessctl", "--class=backlight", "--device=intel_backlight", "--min-value=1", "set", "100"))
        for bad in (0, 9, 101, True, "20", 30.5):
            with self.assertRaises(ValueError):
                B.brightness_command(device, bad, (device,))
        for bad in ("*","--all","../../unsafe","foo[1]"):
            forged = B.Backlight(bad, 1, 50, 2)
            with self.assertRaises(ValueError):
                B.brightness_command(forged, 50, (forged,))
        with self.assertRaises(ValueError):
            B.brightness_command(device, 50, ())

    def test_accessibility_commands_and_integration(self):
        self.assertEqual(B.assistance_command("reader"), ("/usr/bin/orca",))
        self.assertEqual(B.assistance_command("reader-preferences"), ("/usr/bin/orca", "--setup"))
        for bad in ("--replace", "sh", None, [], "reader; reboot"):
            with self.assertRaises(ValueError):
                B.assistance_command(bad)
        import desktop_experience
        actions = [row[3] for _, _, rows in desktop_experience.section_rows("desktop") for row in rows]
        self.assertIn("display-controls", actions)
        self.assertIn('if command == "display-controls":', (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text())


@unittest.skipUnless(GUI is not None, "PyQt6 is required for offscreen widget tests")
class DisplayWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        timer = patch.object(GUI.QTimer, "singleShot")
        timer.start()
        self.addCleanup(timer.stop)

    def simulate(self, dialog, responses):
        calls = []
        responses = iter(responses)
        def native(args, done, timeout_ms=5000):
            calls.append(tuple(args))
            done(next(responses))
        p = patch.object(dialog, "run_native", side_effect=native)
        p.start()
        self.addCleanup(p.stop)
        return calls

    def test_native_colors_confirmed_or_failed(self):
        dialog = GUI.DisplayControls()
        calls = self.simulate(dialog, [B.SCHEMES["light"], "", "", B.SCHEMES["dark"], "",
                                      None, B.SCHEMES["dark"], ""])
        dialog.refresh_status()
        self.assertTrue(dialog.apply_scheme.isEnabled())
        dialog.scheme_choice.setCurrentIndex(dialog.scheme_choice.findData("dark"))
        dialog.change_scheme()
        self.assertEqual(calls[2], B.scheme_command("dark"))
        self.assertEqual(dialog.status.text(), "Change confirmed.")
        dialog.scheme_choice.setCurrentIndex(dialog.scheme_choice.findData("light"))
        dialog.change_scheme()
        self.assertIn("not confirmed", dialog.status.text())

    def test_brightness_readback_and_disconnect(self):
        initial = "panel,backlight,20,20%,100"
        dialog = GUI.DisplayControls()
        calls = self.simulate(dialog, [B.SCHEMES["light"], initial, initial, "",
                                      B.SCHEMES["light"], "panel,backlight,60,60%,100", ""])
        dialog.refresh_status()
        self.assertEqual(dialog.brightness.value(), 20)
        dialog.brightness.setValue(60)
        dialog.change_brightness()
        self.assertEqual(calls[3], B.brightness_command(B.Backlight("panel", 20, 20, 100), 60,
                                                        (B.Backlight("panel", 20, 20, 100),)))
        self.assertEqual(dialog.status.text(), "Change confirmed.")
        dialog.change_brightness()
        self.assertFalse(dialog.apply_brightness.isEnabled())
        self.assertEqual(calls[-1], B.BACKLIGHT_STATUS)
        self.assertIn("disconnected", dialog.status.text())

    def test_unknown_status_disables_mutations(self):
        dialog = GUI.DisplayControls()
        calls = self.simulate(dialog, [None, None])
        dialog.refresh_status()
        self.assertFalse(dialog.apply_scheme.isEnabled())
        self.assertFalse(dialog.apply_brightness.isEnabled())
        dialog.change_scheme()
        dialog.change_brightness()
        self.assertEqual(calls, [B.SCHEME_STATUS, B.BACKLIGHT_STATUS])

    def test_assistive_tool_launch_status(self):
        dialog = GUI.DisplayControls()
        with patch.object(QProcess, "startDetached", return_value=(True, 123)) as start:
            dialog.open_assistance("reader")
            start.assert_called_once_with("/usr/bin/orca", [])
            self.assertIn("Requested", dialog.status.text())
        with patch.object(QProcess, "startDetached", return_value=(False, 0)):
            dialog.open_assistance("scaling")
            self.assertIn("could not", dialog.status.text())


if __name__ == "__main__":
    unittest.main()
