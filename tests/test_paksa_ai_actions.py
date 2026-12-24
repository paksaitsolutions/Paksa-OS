"""Paksa AI maintenance app launch stays within its explicit allowlist."""
import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/paksa-ai/paksa_ai.py"
TEXT = SOURCE.read_text(encoding="utf-8")


class MaintenanceAssistantTests(unittest.TestCase):
    def test_maintenance_alias_is_allowlisted_and_requires_approval(self):
        start = TEXT.index("LOCAL_APPS = {")
        end = TEXT.index("\n\n\ndef _run_local_command", start)
        namespace = {"OS_ID": "paksa"}
        exec(TEXT[start:end], namespace)
        start = TEXT.index("def build_local_action_request")
        end = TEXT.index("\n\ndef approve_local_action_request", start)
        namespace["re"] = re
        exec(TEXT[start:end], namespace)
        request = namespace["build_local_action_request"]("open maintenance")
        self.assertEqual(request["action_id"], "app.launch")
        self.assertEqual(request["title"], "Open maintenance")
        self.assertIn("paksa-jobs", namespace["LOCAL_APPS"]["maintenance"])

    def test_cleanup_request_does_not_create_direct_delete_action(self):
        start = TEXT.index("LOCAL_APPS = {")
        end = TEXT.index("\n\n\ndef _run_local_command", start)
        namespace = {"OS_ID": "paksa"}
        exec(TEXT[start:end], namespace)
        start = TEXT.index("def build_local_action_request")
        end = TEXT.index("\n\ndef approve_local_action_request", start)
        namespace["re"] = re
        exec(TEXT[start:end], namespace)
        self.assertIsNone(namespace["build_local_action_request"]("delete temporary files"))


if __name__ == "__main__":
    unittest.main()
