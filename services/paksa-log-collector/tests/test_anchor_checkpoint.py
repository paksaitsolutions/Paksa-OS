#!/usr/bin/env python3
"""Tests for offline verification of signed Guard checkpoints."""
import base64
import hashlib
import json
import os
import tempfile
import time
import types
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SOURCE = Path(__file__).parents[3] / "overlay" / "usr" / "libexec" / "@OS_ID@-guard-anchor-check"
MODULE = types.ModuleType("guard_anchor_check")
exec(compile(SOURCE.read_text(encoding="utf-8"), str(SOURCE), "exec"), MODULE.__dict__)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        MODULE.LOG = str(Path(self.folder.name) / "events.jsonl")
        self.private_key = Ed25519PrivateKey.generate()
        self.config = {"collector_id": "collector-a", "device_id": "device-a", "receipt_key_id": "key-1"}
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


    def signed_receipt(self, **changes):
        fields = {"version": 1, "collector_id": "collector-a", "device_id": "device-a",
                  "event_id": 2, "event_digest": hashlib.sha256(self.rows[1]).hexdigest(),
                  "accepted_at": int(time.time()), "receipt_id": "a" * 64, "key_id": "key-1"}
        fields.update(changes)
        signature = self.private_key.sign(MODULE.canonical(fields))
        return {**fields, "signature": base64.b64encode(signature).decode()}

    def test_valid_signed_receipt(self):
        fields = MODULE.verify_receipt(self.signed_receipt(), self.private_key.public_key(), self.config)
        self.assertEqual(fields["event_id"], 2)

    def test_tampered_signed_receipt_rejected(self):
        receipt = self.signed_receipt()
        receipt["event_id"] = 3
        with self.assertRaisesRegex(MODULE.VerificationError, "signature is invalid"):
            MODULE.verify_receipt(receipt, self.private_key.public_key(), self.config)

    def test_wrong_pinned_key_id_rejected(self):
        config = {**self.config, "receipt_key_id": "new-key"}
        with self.assertRaisesRegex(MODULE.VerificationError, "key ID is invalid"):
            MODULE.verify_receipt(self.signed_receipt(), self.private_key.public_key(), config)

    def test_wrong_device_identity_rejected(self):
        receipt = self.signed_receipt(device_id="other-device")
        with self.assertRaisesRegex(MODULE.VerificationError, "identity"):
            MODULE.verify_receipt(receipt, self.private_key.public_key(), self.config)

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
