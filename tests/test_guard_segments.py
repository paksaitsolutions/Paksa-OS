"""Guard's log in several files: the log check, the sender to a company's collector and the console agent must all cope with it."""
import contextlib
import io
import json
import os
import runpy
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

try: import cryptography
except ImportError: cryptography = None

LIBEXEC = Path(__file__).resolve().parents[1] / "overlay/usr/libexec"


def load(name): return runpy.run_path(str(LIBEXEC / f"@OS_ID@-{name}"))


class Segments(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.state = Path(folder.name)
        self.g = load("guard")["Log"].add.__globals__
        self.g.update(STATE=str(self.state), LOG=str(self.state / "events.jsonl"), LOG_LIMIT=1, KEEP_ARCHIVES=2,
                      ANCHOR=str(self.state / "anchor.json"), people=lambda: [], boot_id=lambda: "test")
        self.log = self.g["Log"]()
        out = contextlib.redirect_stdout(io.StringIO()); out.__enter__(); self.addCleanup(out.__exit__, None, None, None)

    def add(self, count):
        for n in range(count): last = self.log.add("notice", f"Event {n}", "test")
        return last

    def status(self): return json.loads((self.state / "log-integrity.json").read_text())

    def test_everyone_gets_a_list_even_when_nothing_happened(self):
        """Otherwise the Center can't tell "nothing happened" from "can't be read"."""
        people = [types.SimpleNamespace(pw_uid=os.getuid(), pw_gid=os.getgid(), pw_dir="/")]
        self.g["people"] = lambda: people
        mine = self.state / f"users/{os.getuid()}.json"
        self.log.newcomers()
        self.assertEqual(json.loads(mine.read_text()), [])
        self.add(1); self.assertEqual(len(json.loads(mine.read_text())), 1)
        before = mine.stat().st_ino
        self.log.newcomers()
        self.assertEqual(mine.stat().st_ino, before)  # written once, not every 20 seconds
        mine.unlink(); self.log.newcomers()
        self.assertEqual(len(json.loads(mine.read_text())), 1)

    def test_status_after_rotation(self):
        self.add(6)
        self.assertEqual(self.g["check_log"](), 0)
        self.assertEqual((self.status()["result"], self.status()["events"]), ("consistent_unanchored", 2))

    def test_wrong_expected_value_is_not_published(self):
        self.add(1); self.g["check_log"]()
        self.assertEqual(self.g["check_log"]({"id": 1, "hash": "0" * 64}), 1)
        self.assertEqual(self.status()["result"], "consistent_unanchored")

    def test_damaged_log_is_kept_and_guard_goes_on(self):
        self.add(4)
        newest = sorted(self.state.glob("events-*.jsonl"))[-1]
        newest.write_bytes(b"\0" * 50)
        self.assertEqual(self.g["check_log"](), 1)
        self.assertEqual(self.log.add("notice", "Next", "test"), 6)  # 5 tells about the damage
        (folder,) = self.state.glob("damaged-*")
        self.assertEqual((folder / newest.name).read_bytes(), b"\0" * 50)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.g["check_log"](), 0)
        with self.g["log_lock"](): records = self.g["scan_log"]()[1]
        self.assertEqual([(e["id"], e["level"]) for e in records], [(5, "critical"), (6, "notice")])

    def test_removed_log_is_noticed(self):
        self.g["LOG_LIMIT"] = 10**6; self.add(3); (self.state / "events.jsonl").unlink()
        self.assertEqual(self.log.add("notice", "Next", "test"), 5)

    def test_events_wait_for_the_collector(self):
        (self.state / "anchor.json").write_text("{}"); self.add(6)
        self.assertEqual(len(list(self.state.glob("events-*.jsonl"))), 6)
        (self.state / "remote-anchor-receipt.json").write_text('{"event_id": 5}'); self.add(1)
        self.assertEqual(json.loads((self.state / "base.json").read_text())["id"], 5)
        self.g["ANCHOR_ARCHIVES"] = 4; self.add(9)  # but not for ever
        self.assertEqual(len(list(self.state.glob("events-*.jsonl"))), 4)

    def test_long_texts_stay_within_what_the_collector_takes(self):
        self.log.add("notice", "t" * 500, "x" * 5000)
        self.assertEqual(self.g["check_log"](), 0)

    @unittest.skipUnless(cryptography, "python3-cryptography not installed")
    def test_sender_reads_all_parts(self):
        sender = load("guard-anchor"); read = sender["read_batch"]; names = read.__globals__
        names["LOG"] = self.g["LOG"]; me = os.getuid()
        self.g["KEEP_ARCHIVES"] = 9; self.add(3); self.g["LOG_LIMIT"] = 10**6; self.add(2)
        lines = read(0, expected_owner=me)
        self.assertEqual([json.loads(line)["id"] for line in lines], [1, 2, 3, 4, 5])
        digest = names["sha"](lines[1])
        self.assertEqual(read(2, digest, expected_owner=me), lines[2:])
        self.assertEqual(len(read(0, limit=2, expected_owner=me)), 2)
        self.g.update(LOG_LIMIT=1, KEEP_ARCHIVES=2); self.add(3)
        base = json.loads((self.state / "base.json").read_text())
        self.assertEqual(base["id"], 6)
        self.assertEqual([json.loads(line)["id"] for line in read(6, base["hash"], expected_owner=me)], [7, 8])
        with self.assertRaisesRegex(names["AnchorError"], "conflicts"): read(6, "f" * 64, expected_owner=me)
        with self.assertRaisesRegex(names["AnchorError"], "no longer keeps"): read(3, expected_owner=me)
        with self.assertRaisesRegex(names["AnchorError"], "shorter"): read(99, expected_owner=me)

    @unittest.skipUnless(cryptography, "python3-cryptography not installed")
    def test_receipt_check_reads_all_parts(self):
        check = load("guard-anchor-check")["verify_local"]; names = check.__globals__
        names["LOG"] = self.g["LOG"]; me = os.getuid(); sha = lambda b: __import__("hashlib").sha256(b).hexdigest()
        (self.state / "anchor.json").write_text("{}"); self.add(5)
        third = (self.state / "events-3-3.jsonl").read_bytes(); fields = {"event_id": 3, "event_digest": sha(third)}
        self.assertEqual(check(fields, me), 5)
        (self.state / "remote-anchor-receipt.json").write_text(json.dumps(fields)); self.add(1)
        self.assertEqual(json.loads((self.state / "base.json").read_text())["id"], 3)
        self.assertEqual(check(fields, me), 6)  # the confirmed event itself is gone, its checksum is not
        for wrong, text in (({"event_id": 3, "event_digest": "f" * 64}, "conflicts"), ({**fields, "event_id": 2}, "no longer"), ({**fields, "event_id": 9}, "shorter")):
            with self.assertRaisesRegex(names["VerificationError"], text): check(wrong, me)

    def test_console_agent_reads_past_a_rotation(self):
        self.g["KEEP_ARCHIVES"] = 20; self.add(12)
        agent = load("console-agent")["events"]; real = open; real_glob = __import__("glob").glob
        there = lambda p: str(p).replace("/var/lib/@OS_ID@-guard", str(self.state))
        with patch.dict(agent.__globals__, open=lambda p, *a: real(there(p), *a), glob=types.SimpleNamespace(glob=lambda p: real_glob(there(p)))):
            self.assertEqual([e["id"] for e in agent()], [12])


class Policy(unittest.TestCase):
    def setUp(self):
        self.g = load("policy")["apply"].__globals__; self.calls = []
        self.usual = {k: usual for k, (_, usual) in self.g["RULES"].items()}

    def test_camera_in_use_does_not_stop_the_other_settings(self):
        def run(*cmd, check=True, **_):
            self.calls.append(cmd)
            if cmd[0] == "modprobe" and check: raise self.g["Mistake"]("in use")
            return ""
        with patch.dict(self.g, run=run, write=lambda *a: None, flag=lambda *a: None, hosts=lambda names: self.calls.append("hosts")), \
             patch.object(os.path, "isdir", return_value=True), contextlib.redirect_stdout(io.StringIO()):
            self.g["apply"]({**self.usual, "Camera": "off"}, {}, {})
        self.assertIn("hosts", self.calls)

    def test_failure_puts_the_strict_rules_back(self):
        with tempfile.TemporaryDirectory() as folder:
            mark = Path(folder) / "strict.json"
            def apply(*_): mark.write_text("{}"); raise self.g["Mistake"]("fixture")
            with patch.dict(self.g, STRICT=str(mark), log_config=lambda p: {}, snapshot_files=dict, unit_state=lambda u: ("", ""), apply=apply,
                            restore_files=lambda s: [], restore_units=lambda s: [], run=lambda *cmd, **_: self.calls.append(cmd)):
                with self.assertRaises(self.g["Mistake"]): self.g["apply_transaction"](self.usual, {})
        self.assertEqual(self.calls, [("/usr/libexec/@OS_ID@-strict", "off")])


if __name__ == "__main__":
    unittest.main()
