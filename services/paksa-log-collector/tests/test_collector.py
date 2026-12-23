"""Tests for the independent Paksa Guard remote log collector."""
import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from collector import Collector, Reject, canonical


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.private = Ed25519PrivateKey.generate()
        self.collector = Collector(
            self.root / "state" / "events.sqlite3",
            {"key_id": "test-key-1", "private": self.private},
            {"a" * 64: "test-device"},
            "test-collector",
        )

    def tearDown(self):
        self.temp.cleanup()

    def event_line(self, event_id, previous_line, title=None):
        event = {
            "id": event_id, "time": 1700000000 + event_id, "level": "notice",
            "title": title or f"Event {event_id}", "text": "Synthetic event",
            "uid": None, "frozen": [], "decided": None,
            "previous": hashlib.sha256(previous_line).hexdigest(),
        }
        return json.dumps(event, ensure_ascii=True, separators=(",", ":"))

    def batch(self, lines, first=1):
        final = (lines[-1] + "\n").encode()
        last = first + len(lines) - 1
        return {
            "version": 1, "first_event": first, "last_event": last,
            "event_lines": lines, "last_checksum": hashlib.sha256(final).hexdigest(),
            "idempotency_key": hashlib.sha256(f"test-device:{first}:{last}".encode()).hexdigest(),
        }

    def verify_receipt(self, response):
        receipt = response["receipt"]
        signature = base64.b64decode(receipt.pop("signature"), validate=True)
        self.private.public_key().verify(signature, canonical(receipt))
        return receipt

    def test_accepts_batch_and_returns_signed_receipt(self):
        first = self.event_line(1, b"")
        second = self.event_line(2, (first + "\n").encode())
        response = self.collector.accept("test-device", self.batch([first, second]))
        receipt = self.verify_receipt(response)
        self.assertEqual(receipt["collector_id"], "test-collector")
        self.assertEqual(receipt["device_id"], "test-device")
        self.assertEqual(receipt["event_id"], 2)
        self.assertEqual(len(receipt["event_digest"]), 64)

    def test_duplicate_idempotent_batch_returns_same_receipt(self):
        line = self.event_line(1, b"")
        payload = self.batch([line])
        first = self.collector.accept("test-device", payload)
        second = self.collector.accept("test-device", payload)
        self.assertEqual(first, second)

    def test_rejects_interior_batch_mutation_even_when_final_line_unchanged(self):
        first = self.event_line(1, b"")
        second = self.event_line(2, (first + "\\n").encode())
        payload = self.batch([first, second])
        self.collector.accept("test-device", payload)
        changed_first = self.event_line(1, b"", "mutated first event")
        payload["event_lines"] = [changed_first, second]
        with self.assertRaisesRegex(Reject, "reused with different content"):
            self.collector.accept("test-device", payload)

    def test_rejects_sequence_gap(self):
        line = self.event_line(2, b"")
        with self.assertRaisesRegex(Reject, "sequence gap"):
            self.collector.accept("test-device", self.batch([line], first=2))

    def test_rejects_changed_duplicate_batch_content(self):
        line = self.event_line(1, b"")
        payload = self.batch([line])
        self.collector.accept("test-device", payload)
        changed = self.event_line(1, b"", "changed")
        payload["event_lines"] = [changed]
        payload["last_checksum"] = hashlib.sha256((changed + "\n").encode()).hexdigest()
        with self.assertRaisesRegex(Reject, "reused with different content"):
            self.collector.accept("test-device", payload)

    def test_rejects_invalid_chain_link(self):
        line = self.event_line(1, b"wrong previous")
        with self.assertRaisesRegex(Reject, "chain validation"):
            self.collector.accept("test-device", self.batch([line]))

    def test_rejects_unhashable_severity_without_internal_error(self):
        line = self.event_line(1, b"")
        event = json.loads(line)
        event["level"] = []
        payload = self.batch([json.dumps(event, separators=(",", ":"))])
        with self.assertRaisesRegex(Reject, "schema or chain"):
            self.collector.accept("test-device", payload)

    def test_rejects_wrong_final_checksum(self):
        line = self.event_line(1, b"")
        payload = self.batch([line])
        payload["last_checksum"] = "0" * 64
        with self.assertRaisesRegex(Reject, "final checksum"):
            self.collector.accept("test-device", payload)

    def test_rejects_unenrolled_device(self):
        line = self.event_line(1, b"")
        with self.assertRaisesRegex(Reject, "not enrolled"):
            self.collector.accept("unknown-device", self.batch([line]))

    def test_rejects_gap_after_existing_checkpoint(self):
        first = self.event_line(1, b"")
        self.collector.accept("test-device", self.batch([first]))
        third = self.event_line(3, (first + "\\n").encode())
        with self.assertRaisesRegex(Reject, "sequence gap"):
            self.collector.accept("test-device", self.batch([third], first=3))



if __name__ == "__main__":
    unittest.main()
