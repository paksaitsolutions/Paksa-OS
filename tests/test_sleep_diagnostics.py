"""Tests for read-only sleep and suspend diagnostics."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/sleep_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_sleep_diagnostics", SOURCE)
SLEEP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SLEEP)


class SleepDiagnosticsTests(unittest.TestCase):
    def test_collects_kernel_sleep_states_and_memory_modes(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "state").write_text("freeze mem disk\n")
            Path(root, "mem_sleep").write_text("s2idle [deep]\n")
            with patch.object(SLEEP.shutil, "which", return_value=None):
                result = SLEEP.collect_sleep(root)
        self.assertEqual(result["supported_states"], ["freeze", "mem", "disk"])
        self.assertEqual(result["memory_modes"], ["s2idle", "deep"])
        self.assertIsNone(result["inhibitor_count"])

    def test_reports_active_sleep_inhibitors_without_exposing_app_details(self):
        result = {"supported_states": ["mem"], "memory_modes": ["deep"], "inhibitor_count": 2}
        diagnosis = SLEEP.diagnose_sleep(result)
        self.assertEqual(diagnosis["cause"], "sleep_inhibited")
        self.assertIn("2 active", diagnosis["detail"])

    def test_distinguishes_missing_sleep_support(self):
        diagnosis = SLEEP.diagnose_sleep({"supported_states": [], "memory_modes": [], "inhibitor_count": None})
        self.assertEqual(diagnosis["cause"], "sleep_states_unavailable")

    def test_reports_supported_sleep_without_false_fault(self):
        diagnosis = SLEEP.diagnose_sleep({"supported_states": ["mem"], "memory_modes": ["deep"], "inhibitor_count": 0})
        self.assertEqual(diagnosis["cause"], "sleep_available")


if __name__ == "__main__":
    unittest.main()
