"""Tests for evidence-based Device Doctor diagnosis mapping."""
import importlib.util
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/device_recovery.py"
SPEC = importlib.util.spec_from_file_location("paksa_device_recovery", SOURCE)
RECOVERY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RECOVERY)


class DeviceRecoveryTests(unittest.TestCase):
    def test_reports_high_confidence_printer_service_fault_with_evidence(self):
        result = RECOVERY.diagnose_device_status({"printers": {
            "service": "inactive", "scheduler_ready": False,
            "disabled_queues": [], "acceptance_scan_available": False}})
        diagnosis = next(item for item in result["diagnoses"] if item["id"] == "printer_service_unavailable")
        self.assertEqual(diagnosis["confidence"], "high")
        self.assertEqual(diagnosis["evidence"], ["printer_service", "printer_scheduler"])
        self.assertIn("printer_service", [item["id"] for item in result["checks"]])

    def test_distinguishes_disabled_and_rejecting_printer_queues(self):
        result = RECOVERY.diagnose_device_status({"printers": {
            "service": "active", "scheduler_ready": True,
            "disabled_queues": ["Office"], "rejecting_queues": ["Label"],
            "acceptance_scan_available": True}})
        ids = {item["id"] for item in result["diagnoses"]}
        self.assertIn("printer_queue_disabled", ids)
        self.assertIn("printer_rejecting_jobs", ids)

    def test_reports_bluetooth_radio_and_power_as_separate_findings(self):
        result = RECOVERY.diagnose_device_status({"bluetooth": {
            "service": "active", "controller_detected": True, "powered": "no",
            "rfkill_available": True, "soft_blocked": True}})
        ids = {item["id"] for item in result["diagnoses"]}
        self.assertIn("bluetooth_radio_blocked", ids)
        self.assertIn("bluetooth_adapter_powered_off", ids)

    def test_usb_scanner_without_sane_device_is_medium_confidence(self):
        result = RECOVERY.diagnose_device_status({"scanners": {
            "usb_devices": ["USB scanner"], "devices": []}})
        diagnosis = next(item for item in result["diagnoses"] if item["id"] == "scanner_backend_unavailable")
        self.assertEqual(diagnosis["confidence"], "medium")
        self.assertEqual(diagnosis["evidence"], ["scanner_backend"])

    def test_unavailable_data_is_never_reported_as_a_confirmed_fault(self):
        result = RECOVERY.diagnose_device_status({})
        self.assertEqual(result["diagnoses"], [])
        self.assertTrue(all(item["status"] == "unavailable" for item in result["checks"]))

    def test_untrusted_queue_names_are_not_echoed(self):
        result = RECOVERY.diagnose_device_status({"printers": {
            "disabled_queues": ["Office; rm -rf /", "Good_Queue"]}})
        check = next(item for item in result["checks"] if item["id"] == "printer_queue_state")
        self.assertNotIn("rm -rf", check["evidence"])
        self.assertIn("Good_Queue", check["evidence"])

    def test_malformed_top_level_data_fails_closed(self):
        self.assertEqual(RECOVERY.diagnose_device_status(None)["diagnoses"], [])
        self.assertEqual(RECOVERY.diagnose_device_status({"printers": []})["diagnoses"], [])


if __name__ == "__main__":
    unittest.main()
