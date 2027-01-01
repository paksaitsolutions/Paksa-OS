"""Regression tests for explicit printing/scanning navigation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import printing_guide as guide
import device_doctor as doctor


class PrintingGuideTests(unittest.TestCase):
    def test_fixed_routes_and_missing_tools(self):
        expected = {"add": ("systemsettings", "kcm_printer_manager"),
                    "queue": ("systemsettings", "kcm_printer_manager"),
                    "scan": ("skanlite",), "pdf": (guide.OS_ID + "-pdf",),
                    "repair": (guide.OS_ID + "-jobs", "--page", "Device Doctor"),
                    "network": "connectivity-guide"}
        self.assertEqual({row[0]: row[3] for row in guide.TASKS}, expected)
        for key, action in expected.items():
            self.assertEqual(guide.available_action(key, lambda _: True), action)
            self.assertEqual(guide.available_action(key, lambda _: False),
                             action if isinstance(action, str) else None)
        self.assertIsNone(guide.available_action("arbitrary command", lambda _: True))

    def test_service_status_uses_fixed_read_only_query(self):
        with patch.object(doctor, "_run", return_value={"returncode": 0, "stdout": "active\n"}) as run:
            self.assertEqual(doctor.print_service_state(), "active")
            run.assert_called_once_with(["systemctl", "is-active", "cups.service"], timeout=4)

    def test_readiness_reports_only_local_service_and_launchers(self):
        with patch.object(guide, "print_service_state", return_value="active") as service, \
                patch.object(guide.shutil, "which", side_effect=lambda name: "/bin/" + name if name == "systemsettings" else None) as which, \
                patch.object(doctor, "diagnose_devices") as discovery:
            result = guide.readiness_report()
            service.assert_called_once_with()
            self.assertEqual([call.args[0] for call in which.call_args_list],
                             ["systemsettings", "skanlite", guide.OS_ID + "-pdf", guide.OS_ID + "-jobs"])
            discovery.assert_not_called()
            self.assertIn("Local print service: Active", result)
            self.assertIn("Scanning app launcher: Not found", result)
            self.assertIn("readiness: Not tested", result)

    def test_unknown_service_and_no_raw_output(self):
        with patch.object(guide, "print_service_state", return_value="private-host@example"), \
                patch.object(guide.shutil, "which", return_value=None):
            result = guide.readiness_report()
            self.assertIn("Local print service: Unknown", result)
            self.assertNotIn("private-host", result)


if __name__ == "__main__":
    unittest.main()
