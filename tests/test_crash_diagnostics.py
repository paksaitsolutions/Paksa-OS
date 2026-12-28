"""Tests for previous-boot kernel failure diagnostics."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch, Mock

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/crash_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_crash_diagnostics", SOURCE)
CRASH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CRASH)


class CrashDiagnosticsTests(unittest.TestCase):
    def test_classifies_kernel_signatures_without_returning_raw_log(self):
        process = Mock(returncode=0, stdout="Out of memory: Killed process 1234 (example)\n", stderr="")
        with patch.object(CRASH.shutil, "which", return_value="/usr/bin/journalctl"), patch.object(CRASH.subprocess, "run", return_value=process):
            result = CRASH.collect_previous_boot()
        diagnosis = CRASH.diagnose_previous_boot(result)
        self.assertEqual(diagnosis["categories"][0]["code"], "out_of_memory")
        self.assertNotIn("stdout", result)
        self.assertNotIn("example", str(result))

    def test_classifies_thermal_watchdog_graphics_and_storage(self):
        lines = "critical temperature reached\nwatchdog: BUG: soft lockup\namdgpu: ring timeout\nEXT4-fs error (device sda1)\n"
        process = Mock(returncode=0, stdout=lines, stderr="")
        with patch.object(CRASH.shutil, "which", return_value="/usr/bin/journalctl"), patch.object(CRASH.subprocess, "run", return_value=process):
            result = CRASH.collect_previous_boot()
        codes = {item["code"] for item in result["categories"]}
        self.assertEqual(codes, {"thermal_shutdown", "watchdog", "gpu_fault", "filesystem_fault"})

    def test_distinguishes_unavailable_previous_boot_journal(self):
        with patch.object(CRASH.shutil, "which", return_value=None):
            result = CRASH.collect_previous_boot()
        self.assertEqual(CRASH.diagnose_previous_boot(result)["cause"], "history_unavailable")

    def test_no_signature_is_not_reported_as_clean_shutdown(self):
        diagnosis = CRASH.diagnose_previous_boot({"available": True, "categories": [], "records_examined": 4})
        self.assertEqual(diagnosis["cause"], "no_known_signature")
        self.assertIn("does not prove", diagnosis["detail"])


if __name__ == "__main__":
    unittest.main()
