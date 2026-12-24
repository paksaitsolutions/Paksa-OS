#!/usr/bin/env python3
"""Tests for offline verification of signed Guard checkpoints."""
import hashlib
import json
import os
import tempfile
import types
import unittest
from pathlib import Path

SOURCE = Path(__file__).parents[3] / "overlay" / "usr" / "libexec" / "@OS_ID@-guard-anchor-check"
MODULE = types.ModuleType("guard_anchor_check")
exec(compile(SOURCE.read_text(encoding="utf-8"), str(SOURCE), "exec"), MODULE.__dict__)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        MODULE.LOG = str(Path(self.folder.name) / "events.jsonl")
        self.rows = []
        previous = b""
        for number in range(1, 4):
            event = {"id": number, "time": 100 + number, "level": "notice",
                     "title": "test event", "text": "safe test", "uid": None,
                     "frozen": [], "previous": hashlib.sha256(previous).hexdigest()}
            raw = json.dumps(event, separators=(",", ":")).encode() + b"\n"
            self.rows.append(raw)
            previous = raw
        Path(MODULE.LOG).write_bytes(b"".join(self.rows))
        os.chmod(MODULE.LOG, 0o600)

    def tearDown(self):
        self.folder.cleanup()

    def fields(self, event_id=2, digest=None):
        return {"event_id": event_id, "event_digest": digest or hashlib.sha256(self.rows[event_id - 1]).hexdigest()}

    def test_valid_checkpoint_with_unanchored_tail(self):
        self.assertEqual(MODULE.verify_local(self.fields(), expected_owner=os.getuid()), 3)

    def test_valid_checkpoint_at_current_tail(self):
        self.assertEqual(MODULE.verify_local(self.fields(3), expected_owner=os.getuid()), 3)

    def test_receipt_digest_mismatch_detected(self):
        with self.assertRaisesRegex(MODULE.VerificationError, "conflicts with the signed"):
            MODULE.verify_local(self.fields(2, "f" * 64), expected_owner=os.getuid())

    def test_local_chain_tampering_detected(self):
        changed = json.loads(self.rows[0])
        changed["text"] = "modified"
        altered = json.dumps(changed, separators=(",", ":")).encode() + b"\n"
        Path(MODULE.LOG).write_bytes(altered + b"".join(self.rows[1:]))
        with self.assertRaisesRegex(MODULE.VerificationError, "chain mismatch"):
            MODULE.verify_local(self.fields(2), expected_owner=os.getuid())

    def test_truncated_log_detected(self):
        Path(MODULE.LOG).write_bytes(self.rows[0])
        with self.assertRaisesRegex(MODULE.VerificationError, "shorter than the signed"):
            MODULE.verify_local(self.fields(2), expected_owner=os.getuid())

    def test_malformed_event_schema_detected(self):
        event = json.loads(self.rows[0])
        event["frozen"] = {"bad": "shape"}
        first = json.dumps(event, separators=(",", ":")).encode() + b"\n"
        Path(MODULE.LOG).write_bytes(first)
        with self.assertRaisesRegex(MODULE.VerificationError, "chain mismatch"):
            MODULE.verify_local(self.fields(1), expected_owner=os.getuid())


if __name__ == "__main__":
    unittest.main()
