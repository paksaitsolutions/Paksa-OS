"""Regression tests for the Paksa Guard event-log verifier.

The final hash in the current chain is intentionally documented as unanchored.
"""
import contextlib
import hashlib
import io
import json
import pathlib
import stat
import tempfile
import unittest

GUARD = pathlib.Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-guard"
MODULE = {"__name__": "guard_test_module"}
exec(compile(GUARD.read_text(), str(GUARD), "exec"), MODULE)


class GuardLogIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state = pathlib.Path(self.temp.name)
        MODULE["STATE"] = str(self.state)
        MODULE["LOG"] = str(self.state / "events.jsonl")
        (self.state / "events.jsonl").write_bytes(b"")

    def tearDown(self):
        self.temp.cleanup()

    def event(self, number, previous, title="Guard test"):
        return {
            "id": number,
            "time": 1700000000 + number,
            "level": "notice",
            "title": title,
            "text": "Synthetic test event",
            "uid": None,
            "frozen": [],
            "decided": None,
            "previous": previous,
        }

    def append_event(self, number, previous, title="Guard test"):
        line = (json.dumps(self.event(number, previous), separators=(",", ":")) + "\n").encode()
        with open(MODULE["LOG"], "ab") as target:
            target.write(line)
        return line

    def status(self):
        return json.loads((self.state / "log-integrity.json").read_text())

    def check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = MODULE["check_log"]()
        self.last_output = output.getvalue()
        return result

    def test_valid_internal_links_publish_unanchored_result(self):
        first = self.append_event(1, hashlib.sha256(b"").hexdigest())
        self.append_event(2, hashlib.sha256(first).hexdigest())
        self.assertEqual(self.check(), 0, getattr(self, "last_output", ""))
        result = self.status()
        self.assertEqual(result["result"], "consistent_unanchored")
        self.assertEqual(result["events"], 2)
        self.assertEqual(len(result["last_checksum"]), 64)
        self.assertEqual(stat.S_IMODE((self.state / "log-integrity.json").stat().st_mode), 0o644)

    def test_middle_event_edit_is_detected(self):
        first = self.append_event(1, hashlib.sha256(b"").hexdigest())
        self.append_event(2, hashlib.sha256(first).hexdigest())
        lines = pathlib.Path(MODULE["LOG"]).read_bytes().splitlines(keepends=True)
        changed = json.loads(lines[0])
        changed["title"] = "Modified event"
        lines[0] = (json.dumps(changed, separators=(",", ":")) + "\n").encode()
        pathlib.Path(MODULE["LOG"]).write_bytes(b"".join(lines))
        self.assertEqual(self.check(), 1, getattr(self, "last_output", ""))
        result = self.status()
        self.assertEqual(result["result"], "mismatch")
        self.assertEqual(result["failure_line"], 2)

    def test_malformed_event_schema_is_rejected(self):
        event = self.event(1, hashlib.sha256(b"").hexdigest())
        event["level"] = []
        pathlib.Path(MODULE["LOG"]).write_text(json.dumps(event) + "\n")
        self.assertEqual(self.check(), 1)
        self.assertEqual(self.status()["result"], "mismatch")

    def test_empty_log_is_not_reported_as_verified(self):
        self.assertEqual(self.check(), 0)
        self.assertEqual(self.status()["result"], "empty_log")

    def test_log_read_error_is_not_misreported_as_tampering(self):
        MODULE["LOG"] = str(self.state)
        self.assertEqual(self.check(), 2, getattr(self, "last_output", ""))
        self.assertEqual(self.status()["result"], "error")

    def test_last_event_edit_is_explicitly_unanchored(self):
        self.append_event(1, hashlib.sha256(b"").hexdigest())
        event = json.loads(pathlib.Path(MODULE["LOG"]).read_text())
        event["title"] = "Changed final event"
        pathlib.Path(MODULE["LOG"]).write_text(json.dumps(event) + "\n")
        self.assertEqual(self.check(), 0)
        self.assertEqual(self.status()["result"], "consistent_unanchored")


if __name__ == "__main__":
    unittest.main()
