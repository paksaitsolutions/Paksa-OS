"""What each program does when its saved files are damaged (a power cut, a full or failing disk) or when others send it strange data.
A protection must not disappear quietly, and no program may stop for good."""
import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
OVERLAY = Path(__file__).resolve().parents[1] / "overlay/usr"
DAMAGE = {"empty": b"", "zeros": b"\0" * 300, "cut off": b'{"a": {"b', "a list": b"[1, 2]", "a word": b'"x"', "null": b"null", "not text": b"\xff\xfe\x00"}


def load(name, folder="libexec", **replace):
    text = (OVERLAY / folder / f"@OS_ID@-{name}").read_text()
    for old, new in replace.items(): text = text.replace(old, new)
    m = {"__name__": name.replace("-", "_"), "__file__": name}; exec(compile(text, name, "exec"), m); return m


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.dir = Path(folder.name)
        self.out = io.StringIO(); out = contextlib.redirect_stdout(self.out); out.__enter__(); self.addCleanup(out.__exit__, None, None, None)

    def damaged(self, *names):
        for how, data in DAMAGE.items():
            for name in names: (self.dir / name).write_bytes(data)
            with self.subTest(how): yield how


class Family(Case):
    def setUp(self):
        super().setUp(); self.m = load("family"); self.m.update(SETTINGS=str(self.dir / "family.json"), COPY=str(self.dir / "copy.json"), STATE=str(self.dir / "state.json"), RUN=str(self.dir))
        self.rules = {**self.m["USUAL"], "web": "only", "allowed": ["example.org"], "limit": True, "minutes": 30}

    def test_copy_is_used_and_repairs_the_file(self):
        for _ in self.damaged("family.json"):
            (self.dir / "copy.json").write_text(json.dumps({"ali": self.rules}))
            self.assertEqual(self.m["settings"](), {"ali": self.rules})
            self.assertEqual(json.loads((self.dir / "family.json").read_text()), {"ali": self.rules})

    def test_without_a_copy_nothing_is_lifted(self):
        self.m["run"] = lambda *a, **k: self.fail("a protection was changed")
        for _ in self.damaged("family.json", "copy.json"):
            with self.assertRaises(self.m["Mistake"]): self.m["watch"]()

    def test_no_settings_is_not_damage(self): self.assertEqual(self.m["settings"](), {})

    def test_service_keeps_a_copy_and_survives_damaged_screen_time(self):
        class Stop(Exception): pass
        def stop(_): raise Stop
        self.m.update(apply=lambda: None, ready=lambda: None, sessions=lambda: [], BLOCKED=str(self.dir / "blocked"), time=types.SimpleNamespace(monotonic=lambda: 0, sleep=stop))
        for _ in self.damaged("state.json"):
            (self.dir / "family.json").write_text(json.dumps({"ali": self.rules}))
            with self.assertRaises(Stop): self.m["watch"]()
            self.assertEqual(json.loads((self.dir / "copy.json").read_text()), {"ali": self.rules})
            self.assertIn("left", json.loads((self.dir / "state.json").read_text())["ali"])


class Guard(Case):
    def setUp(self):
        super().setUp(); self.m = load("guard"); self.m["STATE"] = str(self.dir); self.told = []
        self.guard = types.SimpleNamespace(log=types.SimpleNamespace(add=lambda *a, **k: self.told.append(a)), installing=lambda: False, company_rules=lambda new: False)

    def test_damage_is_told_and_guard_goes_on(self):
        self.m.update(WATCHED={}, people=lambda: [])
        for _ in self.damaged("before.json"):
            self.told.clear(); self.guard.before = self.m["Guard"].remembered(self.guard, True)
            self.assertEqual((self.guard.before, len(self.told)), ({}, 1))
            self.m["Guard"].changes(self.guard)
            self.assertEqual(self.m["Guard"].remembered(self.guard, True), self.guard.before); self.assertEqual(len(self.told), 1)

    def test_removed_notes_are_told_but_not_at_the_first_start(self):
        self.m["Guard"].remembered(self.guard, False); self.assertEqual(self.told, [])
        self.m["Guard"].remembered(self.guard, True); self.assertEqual(len(self.told), 1)

    def test_part_of_the_notes_damaged(self):
        (self.dir / "before.json").write_text('{"admins": null}')
        self.assertEqual(self.m["Guard"].remembered(self.guard, True), {}); self.assertEqual(len(self.told), 1)


class Policy(Case):
    def test_removing_company_settings_still_takes_them_back(self):
        m = load("policy"); done = []
        m.update(STATUS=str(self.dir / "status.json"), FILE=str(self.dir / "policy.conf"), STRICT=str(self.dir / "strict.json"), apply_transaction=lambda p, before: done.append(before["settings"]))
        (self.dir / "strict.json").write_text("{}")
        for _ in self.damaged("status.json"):
            done.clear(); self.assertEqual(m["apply_policy"](), 0)
            self.assertEqual(done, [{"Camera": "off", "SecurityLevel": "strict"}]); self.assertFalse((self.dir / "status.json").exists())
        done.clear(); self.assertEqual(m["apply_policy"](), 0); self.assertEqual(done, [])  # nothing was ever set

    def test_usb_rule_says_why_it_cannot_apply_to_a_system_that_is_not_installed(self):
        m = load("policy"); path = self.dir / "p.conf"; path.write_text("[Policy]\nUsbStorage = block\n")
        for source, disks, wrong in (("/cow", "", "until this system is installed"), ("/dev/sdb2", "sdb2 \nsdb usb\n", "runs from a USB disk"), ("/dev/sda2[/@]", "sda2 \nsda sata\n", None)):
            m["run"] = lambda *c, **k: source if c[0] == "findmnt" else disks
            if wrong:
                with self.assertRaisesRegex(m["Mistake"], wrong): m["load"](str(path), False)
            else: self.assertEqual(m["load"](str(path), False)["UsbStorage"], "block")


class Console(Case):
    def setUp(self): super().setUp(); self.m = load("console"); self.m["HOME"] = str(self.dir)

    def test_book_comes_back_from_its_copy(self):
        for _ in self.damaged("book.json"):
            self.m["write"](f"{self.dir}/book.json.copy", '{"company": "A"}')
            self.assertEqual(self.m["load"](f"{self.dir}/book.json"), {"company": "A"})

    def test_setup_never_replaces_the_signing_key(self):
        (self.dir / "signing.key").write_text("key")
        for _ in self.damaged("book.json", "book.json.copy"):
            with self.assertRaisesRegex(self.m["Mistake"], "damaged"): self.m["setup"]("Company", "192.0.2.1", "a long passphrase")
            self.assertEqual((self.dir / "signing.key").read_text(), "key")


class Agent(Case):
    def setUp(self): super().setUp(); self.m = load("console-agent"); self.m.update(STATE=str(self.dir), SHOWN=str(self.dir / "shown.json"))

    def test_order_comes_back_from_its_copy(self):
        self.m["write"](f"{self.dir}/order.json", '{"text": "cut off"}', copy=True)
        for _ in self.damaged("order.json"):
            if _ == "a list": continue  # valid for other files of this program, and the signature check refuses it
            self.assertEqual(self.m["load"](f"{self.dir}/order.json"), {"text": "cut off"})

    def test_damaged_connection_is_explained(self):
        for _ in self.damaged("config.json"):
            with self.assertRaisesRegex(SystemExit, "damaged|Connect"): self.m["main"]()
            self.assertIn("damaged", json.loads((self.dir / "shown.json").read_text())["failed"])

    def test_report_always_fits_and_keeps_the_newest_alert(self):
        body = {"name": "pc", "facts": {}, "events": [{"id": i, "time": 1, "level": "critical", "title": "نام" * 50, "text": "خفیہ فائل " * 70} for i in range(30)]}
        for events in (body["events"], [{**e, "text": "\u201c\U0001f600" * 350} for e in body["events"]]):
            data = self.m["small"]({**body, "events": events}); self.assertLess(len(data), 65536)
            self.assertEqual(json.loads(data)["events"][-1]["id"], 29)
        self.assertEqual(json.loads(self.m["small"]({"events": [], "name": "a\udcff"}))["name"], "a?")


class LogSender(Case):
    def setUp(self):
        super().setUp()
        with patch.dict(os.environ, CREDENTIALS_DIRECTORY=str(self.dir), STATE_DIRECTORY=str(self.dir)): self.m = load("log-sender", **{"sys.exit(main())": ""})

    def test_strange_lines_do_not_stop_it(self):
        frame = lambda **e: self.m["frame"]({"__REALTIME_TIMESTAMP": "1700000000000000", **e}).decode()
        self.assertIn("a b", frame(MESSAGE=["a", "b"])); self.assertTrue(frame(MESSAGE=[104, 105]).endswith("hi"))
        for odd in ("", "²", "٣", "-1", "999", None, ["1", "2"], [1, 2]):
            with self.subTest(odd): self.assertIn("<86>1 ", frame(MESSAGE="x", PRIORITY=odd, SYSLOG_FACILITY=odd))
        self.assertIn("<34>1 ", frame(MESSAGE="x", PRIORITY="2", SYSLOG_FACILITY="4"))

    def test_damaged_position_sends_again_instead_of_never(self):
        good = "s=0123456789abcdef;i=1a;b=0123;m=1;t=2;x=3"; self.m["cursor"](good); self.assertEqual(self.m["cursor"](), good)
        for _ in self.damaged("cursor"): self.assertEqual(self.m["cursor"](), "damaged")


class Center(unittest.TestCase):
    def test_one_failing_check_does_not_hide_the_others(self):
        text = (OVERLAY / "bin/@OS_ID@-center").read_text(); start = text.index("def look("); m = {"sys": types.SimpleNamespace(stderr=io.StringIO()), "WARN": "warn"}
        exec(text[start:text.index("class Checker", start)], m)
        def check_login(): return {}["domain"]
        self.assertEqual(m["look"](check_login)[0], "warn"); self.assertEqual(len(m["look"](check_login)), 5); self.assertEqual(m["look"](lambda: 7), 7)


if __name__ == "__main__":
    unittest.main()
