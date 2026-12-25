"""Automations: what a rule may do, what a sentence means, and that nothing is lost or done twice."""
import json, os, re, sys, tempfile, time, types, unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).parents[1]; LIB = ROOT / "overlay/usr/lib/@OS_ID@"


def module(name="automations"):
    m = types.ModuleType(name); exec(compile((LIB / f"{name}.py").read_text(encoding="utf-8").replace("@OS_ID@", "test").replace("@OS_NAME@", "Test"), name, "exec"), m.__dict__); return m


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.home = Path(t.name).resolve(); self.a = a = module(); a.HOME = str(self.home); a.FILE = str(self.home / ".config/test/automations.json")
        for n in ("Downloads", "Documents", "Pictures"): (self.home / n).mkdir()
        a.apps = lambda: [("firefox", "Firefox"), ("org.gnome.Evolution", "Evolution")]; a.charger = lambda: self.power; self.power = (None, None)
        a.session_start = lambda: self.began; self.began = 0; d = module("documents"); self.said, self.history, self.trashed = [], [], []

        def trash(paths, note=None): self.trashed.extend(paths); self.history.append((note, [])); [os.unlink(p) for p in paths]; return len(paths)

        def one_pdf(p):
            if p.endswith(".pdf"): return p
            new = d.free_name(p.rsplit(".", 1)[0] + ".pdf"); Path(new).write_text("pdf"); return new

        def save(path, data): Path(path).parent.mkdir(parents=True, exist_ok=True); Path(path).write_text(json.dumps(data))

        def load(path, usual):
            try: return json.loads(Path(path).read_text())
            except (OSError, ValueError): return usual

        def last_due(clock, days, now):
            import datetime as t
            for back in range(8):
                m = (t.datetime.fromtimestamp(now) - t.timedelta(back)).replace(hour=int(clock[:2]), minute=int(clock[3:]), second=0, microsecond=0)
                if m.timestamp() <= now and m.weekday() in days: return m.timestamp()
        self.jobs = types.SimpleNamespace(STATE=str(self.home / ".state"), free_name=d.free_name, move=d.move, one_pdf=one_pdf, trash=trash, save=save, load=load, last_due=last_due, count=lambda n, w: f"{n} {w}",
                                          tell=lambda *x, **k: self.said.append(x), remember=lambda job, text, moves=(): self.history.append((text, moves)))

    def rule(self, *do, folder="Downloads", since=1, **when): return self.a.checked({"id": len(do) * 1000 + 7, "since": since, "when": {"kind": "file", "folder": folder, **when}, "do": list(do)})
    def twice(self, runner):
        """Files must be left alone for a moment before they count."""
        with patch.object(self.a.time, "time", lambda: time.time_ns() / 1e9 + 60): runner.look(); runner.look()


class Rules(Case):
    def test_folders_outside_the_home_folder_are_refused(self):
        (self.home / "Trick").symlink_to("/etc"); (self.home / ".ssh").mkdir()
        for bad in ("/etc", "../other", "Documents/../..", ".", "", ".ssh", "Documents/.git", "Trick", "Trick/x", ".config/autostart", "a\0b", None, 5):
            with self.assertRaises((self.a.Mistake, ValueError), msg=repr(bad)): self.rule({"kind": "move", "folder": bad})

    def test_only_known_steps_and_apps_of_the_system(self):
        for bad in ({"kind": "run", "command": "rm"}, {"kind": "open", "app": "../../x"}, {"kind": "open", "app": "/tmp/x"}, {"kind": "open"}, {"kind": "volume", "percent": 900}, {"kind": "volume", "percent": True}, {"kind": "power", "mode": "x; rm"}, "open", None):
            with self.assertRaises(self.a.Mistake, msg=str(bad)): self.rule(bad)
        self.assertNotIn("extra", self.rule({"kind": "lock", "extra": 1})["do"][0])
        local = self.home / ".local/share/applications"; local.mkdir(parents=True); (local / "evil.desktop").write_text("[Desktop Entry]\nExec=evil"); self.assertIsNone(self.a.app_file("evil"))

    def test_damaged_rules_are_left_out_and_the_others_stay(self):
        good = self.a.put({"when": {"kind": "login"}, "do": [{"kind": "lock"}]})
        Path(self.a.FILE).write_text(json.dumps([good, {}, None, 5, {"when": []}, {**good, "id": 9, "do": []}, good])); self.assertEqual(self.a.load(), [good])
        for broken in ("", "{", "null", '"x"', "{}"): Path(self.a.FILE).write_text(broken); self.assertEqual(self.a.load(), [])

    def test_every_ready_made_rule_and_example_is_in_order(self):
        for name, _, rule in self.a.READY: self.assertTrue(self.a.sentence(self.a.checked(rule)).endswith("."), name)
        for text in self.a.EXAMPLES: self.assertTrue(self.a.looks_like_rule(text), text); self.a.from_words(text)
        for table in (self.a.WHEN, self.a.STEPS):
            for kind, (_, fields) in table.items():
                if kind in ("open", "notify"): continue
                self.a._part({"kind": kind}, table, "part")

    def test_two_rules_made_at_once_both_stay(self):
        with patch.object(self.a.time, "time", lambda: 1000.0): [self.a.put({"when": {"kind": "login"}, "do": [{"kind": "lock"}]}) for _ in range(3)]
        self.assertEqual(len(self.a.load()), 3)


class Words(Case):
    def test_sentences(self):
        for text, when, do in (
            ("Back up my files every Friday at 5 pm", {"kind": "time", "time": "17:00", "days": [4]}, ["backup"]),
            ("every weekday at 9:30 remind me to call Ann and Bob", {"time": "09:30", "days": [0, 1, 2, 3, 4]}, ["notify"]),
            ("When I plug in my USB stick called BACKUP, back up my files", {"kind": "usb", "name": "BACKUP"}, ["backup"]),
            ("when an invoice arrives in downloads, scan it, then move it to Documents/Tax 2026 by year", {"kind": "file", "folder": "Downloads", "name": "invoice"}, ["scan", "move"]),
            ("when the battery is below 15%, save power", {"kind": "battery", "below": 15}, ["power"]),
            ("when I connect to the network Office, open my mail and set volume to 0%", {"kind": "network", "name": "Office"}, ["open", "volume"]),
            ("daily at noon mute", {"time": "12:00", "days": list(range(7))}, ["volume"])):
            r = self.a.from_words(text); self.assertEqual({k: r["when"][k] for k in when}, when, text); self.assertEqual([s["kind"] for s in r["do"]], do, text)
        self.assertEqual(self.a.from_words("every weekday at 9:30 remind me to call Ann and Bob")["do"][0]["text"], "call Ann and Bob")

    def test_what_is_not_understood_is_said_and_never_guessed(self):
        for text in ("every day at 25:00 lock the screen", "every day at 8 dance", "when pigs fly lock the screen", "when I log in open Photoshop", "every Friday delete all my files", "when a file arrives in Downloads, move it to /etc", "when I log in", "x"):
            with self.assertRaises(self.a.Mistake, msg=text): self.a.from_words(text)
        for text in ("why is my internet slow?", "when is Easter?", "write a story about every king", "my printer doesn't work"): self.assertFalse(self.a.looks_like_rule(text), text)


class Doing(Case):
    def test_files_are_moved_once_never_replaced_and_can_go_back(self):
        d, inv = self.home / "Downloads", self.home / "Documents/Invoices"; inv.mkdir(); (inv / "invoice.pdf").write_text("old")
        run = self.a.Runner([self.rule({"kind": "move", "folder": "Documents/Invoices"}, type="pdf", name="INVOICE")], self.jobs)
        for name in ("invoice.pdf", "letter.pdf", "invoice.txt", ".invoice.pdf", "invoice2.pdf", "invoice2.pdf.part"): (d / name).write_text("new")
        self.twice(run); self.assertEqual((inv / "invoice.pdf").read_text(), "old"); self.assertEqual((inv / "invoice (2).pdf").read_text(), "new"); self.assertEqual(sorted(os.listdir(d)), [".invoice.pdf", "invoice.txt", "invoice2.pdf", "invoice2.pdf.part", "letter.pdf"])
        moves = self.history[-1][1]; self.jobs.move(moves[0][1], moves[0][0]); self.twice(run); self.assertTrue((d / "invoice.pdf").exists())  # put back by the user, so it stays
        self.twice(self.a.Runner(run.rules, self.jobs)); self.assertTrue((d / "invoice.pdf").exists())  # also after a restart

    def test_files_from_before_the_rule_are_left_alone(self):
        (self.home / "Downloads/a.pdf").write_text("x"); time.sleep(.01)
        self.twice(self.a.Runner([self.rule({"kind": "move", "folder": "Documents"}, since=int(time.time() * 1000) + 5)], self.jobs)); self.assertTrue((self.home / "Downloads/a.pdf").exists())

    def test_a_file_that_still_grows_waits(self):
        f = self.home / "Downloads/a.pdf"; f.write_text("x"); run = self.a.Runner([self.rule({"kind": "move", "folder": "Documents"})], self.jobs)
        with patch.object(self.a.time, "time", lambda: time.time_ns() / 1e9 + 60): run.look(); f.write_text("xy" * 9); run.look(); self.assertTrue(f.exists()); run.look(); self.assertFalse(f.exists())

    def test_copies_never_go_round_in_circles(self):
        one = self.rule({"kind": "copy", "folder": "Documents"}); two = {**self.rule({"kind": "copy", "folder": "Downloads"}, folder="Documents"), "id": 8}; (self.home / "Downloads/a.txt").write_text("x"); run = self.a.Runner([one, two], self.jobs)
        for _ in range(4): self.twice(run)
        self.assertEqual(len(os.listdir(self.home / "Downloads")) + len(os.listdir(self.home / "Documents")), 2)
        with self.assertRaises(self.a.Mistake): self.rule({"kind": "copy", "folder": "Downloads"})

    def test_a_pdf_is_made_once(self):
        (self.home / "Downloads/a.docx").write_text("x"); run = self.a.Runner([self.rule({"kind": "pdf"})], self.jobs)
        for _ in range(3): self.twice(run)
        self.assertEqual(sorted(os.listdir(self.home / "Downloads")), ["a.docx", "a.pdf"])

    def test_viruses_are_found_first_and_the_file_goes_nowhere_else(self):
        for name in ("good.zip", "bad.zip"): (self.home / "Downloads" / name).write_text(name)
        self.a.scan = lambda paths: {p for p in paths if Path(p).read_text() == "bad.zip"}
        move = self.rule({"kind": "move", "folder": "Documents"}, {"kind": "notify", "text": "moved"}); self.twice(self.a.Runner([move, self.rule({"kind": "scan"})], self.jobs))
        self.assertEqual(os.listdir(self.home / "Documents"), ["good.zip"]); self.assertEqual([os.path.basename(p) for p in self.trashed], ["bad.zip"]); self.assertIn("virus", " ".join(self.said[0]))

    def test_a_check_that_fails_is_never_called_clean(self):
        (self.home / "Downloads/a.zip").write_text("x"); answer = types.SimpleNamespace(returncode=2, stdout="ERROR: No supported database files found", stderr="")
        with patch.object(self.a.subprocess, "run", lambda *a, **k: answer): self.twice(self.a.Runner([self.rule({"kind": "scan"}, {"kind": "move", "folder": "Documents"})], self.jobs))
        self.assertTrue((self.home / "Downloads/a.zip").exists()); self.assertIn("could not be checked", self.said[-1][1]); self.assertNotIn("no virus", str(self.history))

    def test_an_opened_app_stays_open(self):
        ran = []; self.a._run = lambda *c, **k: ran.append(c); self.a.app_file = lambda app: "/x.desktop"; r = self.rule({"kind": "open", "app": "firefox"}, {"kind": "show", "folder": "Documents"}); self.a.carry_out(r, [], self.jobs)
        self.assertEqual([("--property=KillMode=process" in c, c[-1]) for c in ran], [(True, "/x.desktop"), (True, str(self.home / "Documents"))])

    def test_many_files_give_one_message_and_one_line_in_the_history(self):
        for i in range(30): (self.home / f"Downloads/{i}.jpg").write_text("x")
        self.twice(self.a.Runner([self.rule({"kind": "move", "folder": "Pictures", "sort": "year"}, {"kind": "notify", "text": "New pictures"}, type="picture")], self.jobs))
        self.assertEqual((len(self.said), len(self.history), len(self.history[0][1])), (1, 1, 30))


class Events(Case):
    def event(self, kind, **more): return self.a.checked({"id": 5, "since": 1, "when": {"kind": kind, **more}, "do": [{"kind": "notify", "text": "now"}]})
    def test_battery_and_charger(self):
        self.power = (False, 50); run = self.a.Runner([self.event("battery", below=20), {**self.event("power", state="plugged"), "id": 6}], self.jobs)
        for power, said in (((False, 50), 0), ((False, 19), 1), ((False, 20), 1), ((False, 19), 1), ((True, 19), 2), ((False, 18), 3), ((False, 18), 3)): self.power = power; run.look(); self.assertEqual(len(self.said), said, power)
        self.a.Runner(run.rules, self.jobs).look(); self.assertEqual(len(self.said), 3)  # a restart of the service is not news

    def test_usb_and_networks(self):
        drives, nets = {"1": "OLD"}, {"a": "Home"}; self.a.usb_drives = lambda: dict(drives); self.a.networks = lambda active=True: dict(nets) if active else {"a": "Home", "o": "Office"}; self.a.read = lambda p: str(nets)
        run = self.a.Runner([self.event("usb", name="back"), {**self.event("new_network"), "id": 6}, {**self.event("network", name="office"), "id": 7}], self.jobs); run.look(); self.assertEqual(self.said, [])
        run.watcher.again = time.time() + 99; drives["2"] = "PHOTOS"; run.look(); self.assertEqual(self.said, []); drives["3"] = "Backup"; run.look(); self.assertEqual(len(self.said), 1)
        nets["o"] = "Office"; run.look(); self.assertEqual(len(self.said), 2); nets["x"] = "Café"; run.look(); self.assertEqual(len(self.said), 3); del nets["x"]; run.look(); nets["x"] = "Café"; run.look(); self.assertEqual(len(self.said), 3)

    def test_times_once_and_a_lock_not_hours_later(self):
        noon = time.mktime((2026, 12, 25, 12, 0, 0, 0, 0, -1)); rule = self.event("time", time="12:00", days=[4]); did = []; self.a._general = lambda s, r, j: did.append(s["kind"]) or "x"
        run = self.a.Runner([rule, {**rule, "id": 6, "do": [{"kind": "lock"}]}, {**rule, "id": 7, "do": [{"kind": "backup"}]}], self.jobs)
        run.look(noon - 60); self.assertEqual((self.said, did), ([], [])); run.look(noon + 30); run.look(noon + 90); self.assertEqual((len(self.said), did), (1, ["lock", "backup"]))
        run.look(noon + 7 * 86400 + 7200); self.assertEqual((len(self.said), did), (1, ["lock", "backup", "backup"]))  # the computer was off at noon

    def test_login_counts_once_and_not_for_a_rule_made_later(self):
        now = time.time(); self.began = int(now) - 5; run = lambda since: self.a.Runner([{**self.event("login"), "since": since}], self.jobs).look(now)
        run(int(now * 1000)); self.assertEqual(self.said, []); self.began += 1; run(1); run(1); self.assertEqual(len(self.said), 1)

    def test_conditions(self):
        friday = time.mktime((2026, 12, 25, 12, 0, 0, 0, 0, -1)); check = lambda only: self.a.allowed({"only": only}, friday); self.power = (False, 50)
        self.assertEqual([check(o) for o in ("", "plugged", "unplugged", "work", "weekend")], [True, False, True, True, False])


class Assistant(unittest.TestCase):
    def test_paksa_ai_asks_before_it_creates_one(self):
        s = (ROOT / "overlay/usr/lib/paksa-ai/paksa_ai.py").read_text(encoding="utf-8"); send = s[s.index("def send_message"):]
        self.assertRegex(send, r"approved = approve_local_action_request\(self, rule_request\)[\s\S]*save_automation\(rule\) if approved else"); self.assertEqual(len(re.findall(r"save_automation\(", s)), 2)


if __name__ == "__main__": unittest.main()
