"""Tests for Paksa Device Doctor printer and Bluetooth diagnostics."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/device_doctor.py"
SPEC = importlib.util.spec_from_file_location("paksa_device_doctor", SOURCE)
DOCTOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCTOR)

class DeviceDoctorTests(unittest.TestCase):
    def test_inactive_cups_proposes_only_start_action(self):
        with patch.object(DOCTOR, "_service", return_value="inactive"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 1, "stdout": "", "stderr": "scheduler unavailable"},
                {"returncode": 1, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "direct usb://printer", "stderr": ""}]
            result = DOCTOR._printers()
        self.assertEqual(result["repair"], "device-doctor-cups-start")
        self.assertEqual(result["pending_jobs"], [])

    def test_bluetooth_status_parsing_and_start_suggestion(self):
        with patch.object(DOCTOR, "_service", return_value="inactive"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\nPowered: yes\n", "stderr": ""},
                {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\n", "stderr": ""},
                {"returncode": 0, "stdout": "hci0: Bluetooth\n Soft blocked: no\n", "stderr": ""},
                {"returncode": 0, "stdout": "Device AA:BB:CC:DD:EE:FF Headphones\n", "stderr": ""}]
            result = DOCTOR._bluetooth()
        self.assertTrue(result["controller_detected"])
        self.assertEqual(result["powered"], "yes")
        self.assertEqual(result["repair"], "device-doctor-bluetooth-start")
        self.assertEqual(len(result["paired_devices"]), 1)

    def test_report_never_suggests_deleting_pending_jobs(self):
        report = DOCTOR.format_device_diagnostics({"printers": {"service": "active", "scheduler_ready": True,
            "scheduler_detail": "scheduler is running", "queues": ["printer is idle"], "pending_jobs": ["printer-42 user 1024 bytes"],
            "devices": []}, "bluetooth": {"service": "active", "controller_detected": True, "powered": "yes",
            "soft_blocked": False, "adapter_detail": "Powered: yes", "paired_devices": []}})
        self.assertIn("will not delete jobs automatically", report)
        self.assertIn("Pending print jobs: 1", report)

    def test_missing_controller_is_not_misreported_as_service_failure(self):
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Powered: no\n", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""}]
            result = DOCTOR._bluetooth()
        self.assertFalse(result["controller_detected"])
        self.assertIsNone(result["repair"])

    def test_unknown_service_state_never_offers_privileged_repair(self):
        with patch.object(DOCTOR, "_service", return_value="unknown"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [{"returncode": 1, "stdout": "", "stderr": ""}] * 4
            result = DOCTOR._printers()
        self.assertIsNone(result["repair"])
        with patch.object(DOCTOR, "_service", return_value="unknown"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [{"returncode": 1, "stdout": "", "stderr": ""}] * 4
            result = DOCTOR._bluetooth()
        self.assertIsNone(result["repair"])
    def test_subprocess_calls_are_bounded_and_fixed_argument_lists(self):
        with patch.object(DOCTOR.subprocess, "run", side_effect=FileNotFoundError()) as run:
            result = DOCTOR._run(["lpstat", "-r"], timeout=2)
        self.assertIsNone(result["returncode"])
        self.assertEqual(run.call_args.args[0], ["lpstat", "-r"])
        self.assertEqual(run.call_args.kwargs["timeout"], 2)

if __name__ == "__main__": unittest.main()
