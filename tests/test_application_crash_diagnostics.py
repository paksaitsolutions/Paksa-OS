"""Tests for privacy-conscious application crash diagnostics."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import json

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/application_crash_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_application_crash_diagnostics", SOURCE)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class ApplicationCrashTests(unittest.TestCase):
    def test_aggregates_only_sanitized_application_names(self):
        payload = [{"COREDUMP_COMM": "firefox", "COREDUMP_EXE": "/usr/bin/firefox"},
                   {"COREDUMP_COMM": "firefox", "COREDUMP_EXE": "/usr/bin/firefox"},
                   {"COREDUMP_COMM": "bad name;secret", "COREDUMP_EXE": "/tmp/ignored"}]
        process = Mock(returncode=0, stdout=json.dumps(payload), stderr="")
        with patch.object(MOD.shutil, "which", return_value="/usr/bin/coredumpctl"), patch.object(MOD.subprocess, "run", return_value=process):
            result = MOD.collect_application_crashes()
        self.assertEqual(result["applications"], [{"application": "firefox", "crashes": 2}])
        self.assertNotIn("COREDUMP_EXE", str(result))

    def test_missing_tool_is_unavailable_not_no_crashes(self):
        with patch.object(MOD.shutil, "which", return_value=None):
            result = MOD.collect_application_crashes()
        self.assertEqual(MOD.diagnose_application_crashes(result)["cause"], "history_unavailable")

    def test_empty_history_is_distinct_from_unavailable(self):
        diagnosis = MOD.diagnose_application_crashes({"available": True, "applications": [], "records_examined": 0})
        self.assertEqual(diagnosis["cause"], "no_recorded_crashes")

    def test_malformed_json_is_unavailable(self):
        process = Mock(returncode=0, stdout="not json", stderr="")
        with patch.object(MOD.shutil, "which", return_value="/usr/bin/coredumpctl"), patch.object(MOD.subprocess, "run", return_value=process):
            result = MOD.collect_application_crashes()
        self.assertFalse(result["available"])


if __name__ == "__main__":
    unittest.main()
