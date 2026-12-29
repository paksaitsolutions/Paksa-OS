"""Driver review reuses hardware diagnostics and never mutates native state."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/usr/lib/@OS_ID@"))
import driver_review as D

EXAMPLE = """== /sys/devices/pci0000:00/0000:00:01.0 ==
modalias : pci:v000010DE
vendor   : NVIDIA Corporation
model    : Graphics controller
driver   : nvidia-driver-580 - distro non-free recommended
driver   : xserver-xorg-video-nouveau - distro free builtin
"""


class DriverReviewTests(unittest.TestCase):
    def test_driver_candidates_use_tool_recommendation_only(self):
        result = D.parse_driver_choices(EXAMPLE)
        self.assertEqual(result[0]["model"], "Graphics controller")
        self.assertEqual(result[0]["drivers"], [{"package": "nvidia-driver-580", "recommended": True, "builtin": False},
                                               {"package": "xserver-xorg-video-nouveau", "recommended": False, "builtin": True}])
        self.assertEqual(D.parse_driver_choices(""), [])
        for bad in (None, "error: device access denied", "== /sys/a ==\ndriver: --install recommended"):
            self.assertIsNone(D.parse_driver_choices(bad))

    def test_firmware_drops_identifiers_and_does_not_guess_updates(self):
        raw = json.dumps({"Devices": [{"Name": "UEFI", "Version": "1.2", "Flags": ["updatable"],
                                       "Serial": "SECRET", "DeviceId": "PRIVATE", "Guid": ["GUID"]},
                                      {"Name": "Other Device", "Flags": []}]})
        result = D.parse_firmware_devices(raw)
        self.assertEqual(result[0], {"name":"UEFI", "version":"1.2", "updatable":True})
        self.assertNotIn("SECRET", str(result))
        self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(D.parse_firmware_devices('{"Devices":[]}'), [])
        for bad in (None, "error", "{}", "[]", '{"Devices":null}'):
            self.assertIsNone(D.parse_firmware_devices(bad))

    def test_native_read_only_arguments_and_missing_status(self):
        with patch.object(D.subprocess, "run", return_value=Mock(returncode=1, stdout="nvidia-driver-580\tinstalled\n")) as run:
            result = D.installed_status(["nvidia-driver-580", "--install", "bad; reboot", "missing"])
        self.assertEqual(result, {"nvidia-driver-580": True})
        args = run.call_args.args[0]
        self.assertEqual(args[-2:], ("missing", "nvidia-driver-580"))
        self.assertNotIn("--install", args)
        self.assertEqual(D.DRIVER_QUERY, ("/usr/bin/ubuntu-drivers", "devices"))
        self.assertEqual(D.FIRMWARE_QUERY, ("/usr/bin/fwupdmgr", "get-devices", "--json"))

    def test_collection_reuses_existing_inventory_and_fail_closed(self):
        pci = {"available": True, "devices": [{"driver": "i915"}, {"driver": None}]}
        usb = {"available": False, "devices": []}
        with patch.object(D, "pci_device_inventory", return_value=pci), patch.object(D, "usb_inventory", return_value=usb) as u, patch.object(D, "_run", side_effect=lambda args: EXAMPLE if args == D.DRIVER_QUERY else None), patch.object(D, "installed_status", return_value={}) as installed:
            result = D.collect_driver_review()
        u.assert_called_once_with(resolve_alias=False)
        installed.assert_called_once_with(["nvidia-driver-580"])
        self.assertEqual(D.binding_summary(result), {"PCI devices": (2, 1), "USB interfaces": None})
        lines = D.format_driver_review(result)
        self.assertIn("installation not confirmed", lines)
        self.assertIn("Firmware inventory unavailable", lines)
        self.assertIn("update availability was not checked", lines)
        self.assertEqual(D.judge_driver_review(result)[0][0], "look")
        self.assertIn("open:Hardware drivers", D.judge_driver_review(result)[0])

    def test_empty_recommendations_are_not_global_health_claim(self):
        result = {"choices": [], "firmware": [], "pci": {"available": True, "devices": []},
                  "usb": {"available": True, "devices": []}, "installed": {}}
        self.assertIn("not a guarantee", D.judge_driver_review(result)[0][2])
        self.assertIn("does not mean", D.format_driver_review(result))
        result["choices"] = None
        self.assertEqual(D.judge_driver_review(result)[0][0], "look")

    def test_existing_ui_integration_and_report_privacy(self):
        import desktop_experience
        actions = [row[3] for _, _, rows in desktop_experience.section_rows("network") for row in rows]
        self.assertIn(("@OS_ID@-jobs", "--page", "Intelligent Device Manager"), actions)
        checks = (ROOT / "overlay/usr/lib/@OS_ID@/checks_window.py").read_text()
        self.assertIn('tabs.addTab(made, icon("computer"), "Intelligent Device Manager")', checks)


if __name__ == "__main__":
    unittest.main()
