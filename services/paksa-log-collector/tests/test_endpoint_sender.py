#!/usr/bin/env python3
"""Focused tests for endpoint receipt verification and local batch integrity."""
import base64
import hashlib
import importlib.util
import json
import os
import tempfile
import time
import types
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SOURCE = Path(__file__).parents[3] / "overlay" / "usr" / "libexec" / "@OS_ID@-guard-anchor"
MODULE = types.ModuleType("guard_anchor")  # a real module, so that setting MODULE.LOG reaches the code
exec(compile(SOURCE.read_text(encoding="utf-8"), str(SOURCE), "exec"), MODULE.__dict__)


class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key()
        self.config = {"collector_id": "collector-a", "device_id": "device-a", "receipt_key_id": "key-1"}

    def signed(self, **changes):
        fields = {"version": 1, "collector_id": "collector-a", "device_id": "device-a",
                  "event_id": 3, "event_digest": "a" * 64, "accepted_at": int(time.time()),
                  "receipt_id": "b" * 64, "key_id": "key-1"}
        fields.update(changes)
        return {**fields, "signature": base64.b64encode(self.key.sign(MODULE.canonical(fields))).decode()}

    def test_valid_receipt(self):
        receipt = self.signed()
        self.assertEqual(MODULE.verify_receipt(receipt, self.public, self.config, 2)["event_id"], 3)

    def test_tampered_receipt_rejected(self):
        receipt = self.signed()
        receipt["event_id"] = 4
        with self.assertRaises(MODULE.AnchorError):
            MODULE.verify_receipt(receipt, self.public, self.config, 2)

    def test_wrong_collector_rejected(self):
        with self.assertRaises(MODULE.AnchorError):
            MODULE.verify_receipt(self.signed(collector_id="other"), self.public, self.config, 2)

    def test_receipt_rollback_rejected(self):
        with self.assertRaises(MODULE.AnchorError):
            MODULE.verify_receipt(self.signed(event_id=2), self.public, self.config, 2)

    def test_wrong_pinned_key_id_rejected(self):
        config = {**self.config, "receipt_key_id": "rotated-key"}
        with self.assertRaises(MODULE.AnchorError):
            MODULE.verify_receipt(self.signed(), self.public, config, 2)

    def test_local_event_chain_and_batch(self):
        with tempfile.TemporaryDirectory() as folder:
            MODULE.LOG = str(Path(folder) / "events.jsonl")
            previous = b""
            rows = []
            for number in range(1, 4):
                event = {"id": number, "time": 1, "level": "notice", "title": "test",
                         "text": "event", "uid": None, "frozen": [],
                         "previous": hashlib.sha256(previous).hexdigest()}
                raw = json.dumps(event).encode() + b"\n"
                rows.append(raw)
                previous = raw
            Path(MODULE.LOG).write_bytes(b"".join(rows))
            os.chmod(MODULE.LOG, 0o600)
            self.assertEqual(MODULE.read_batch(1, expected_owner=os.getuid()), rows[1:])

    def test_tampered_local_prefix_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            MODULE.LOG = str(Path(folder) / "events.jsonl")
            original_first = json.dumps({"id": 1, "time": 1, "level": "notice", "title": "x",
                                         "text": "original", "uid": None, "frozen": [],
                                         "previous": hashlib.sha256(b"").hexdigest()}).encode() + b"\n"
            changed_first = json.dumps({"id": 1, "time": 1, "level": "notice", "title": "x",
                                        "text": "tampered", "uid": None, "frozen": [],
                                        "previous": hashlib.sha256(b"").hexdigest()}).encode() + b"\n"
            second = json.dumps({"id": 2, "time": 1, "level": "notice", "title": "x",
                                 "text": "second", "uid": None, "frozen": [],
                                 "previous": hashlib.sha256(original_first).hexdigest()}).encode() + b"\n"
            Path(MODULE.LOG).write_bytes(changed_first + second)
            os.chmod(MODULE.LOG, 0o600)
            with self.assertRaisesRegex(MODULE.AnchorError, "hash link mismatch"):
                MODULE.read_batch(1, expected_owner=os.getuid())

    def test_local_prefix_must_match_signed_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            MODULE.LOG = str(Path(folder) / "events.jsonl")
            previous = b""
            rows = []
            for number in range(1, 3):
                event = {"id": number, "time": 1, "level": "notice", "title": "test",
                         "text": "event", "uid": None, "frozen": [],
                         "previous": hashlib.sha256(previous).hexdigest()}
                raw = json.dumps(event).encode() + b"\n"
                rows.append(raw)
                previous = raw
            Path(MODULE.LOG).write_bytes(b"".join(rows))
            os.chmod(MODULE.LOG, 0o600)
            with self.assertRaisesRegex(MODULE.AnchorError, "conflicts with the last signed"):
                MODULE.read_batch(1, "f" * 64, expected_owner=os.getuid())


    def test_secure_read_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "target"
            link = Path(folder) / "link"
            target.write_text("protected", encoding="utf-8")
            os.chmod(target, 0o600)
            link.symlink_to(target)
            with self.assertRaisesRegex(MODULE.AnchorError, "cannot safely open"):
                MODULE.secure_read(str(link), owner=os.getuid(), max_size=64)

    def test_secure_read_enforces_size_after_open(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config"
            path.write_bytes(b"x" * 65)
            os.chmod(path, 0o600)
            with self.assertRaisesRegex(MODULE.AnchorError, "too large"):
                MODULE.secure_read(str(path), owner=os.getuid(), max_size=64)

    def test_secure_read_returns_verified_descriptor_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config"
            path.write_bytes(b"safe-content")
            os.chmod(path, 0o600)
            self.assertEqual(
                MODULE.secure_read(str(path), owner=os.getuid(), max_size=64),
                b"safe-content",
            )


if __name__ == "__main__":
    unittest.main()
