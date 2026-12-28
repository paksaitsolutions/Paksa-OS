"""The Backup app: choosing drives, keeping old versions, and a real round trip when restic is installed."""
import contextlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "overlay/usr/bin/@OS_ID@-backup").read_text().replace("@OS_ID@", "paksa").replace("@OS_NAME@", "Paksa OS")
DAY = 86400


def program(home):
    old = {k: os.environ.pop(k, None) for k in ("XDG_CONFIG_HOME", "XDG_STATE_HOME")}; before = os.environ.get("HOME"); os.environ["HOME"] = home
    m = {"__name__": "backup"}
    try: exec(compile(SOURCE, "backup", "exec"), m)
    finally:
        os.environ["HOME"] = before or "/"; os.environ.update({k: v for k, v in old.items() if v})
    m["tell"] = lambda *a: m.setdefault("told", []).append(a)
    m["EVENTS"] = f"{home}/events.json"
    return m


class Backup(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.home = self.dir / "home"; self.drive = self.dir / "drive"
        self.home.mkdir(); self.drive.mkdir(); self.m = program(str(self.home))
        self.m["drives"] = lambda: [{"uuid": "U-1", "path": "/dev/none", "at": str(self.drive), "name": "Stick", "size": 1}]

    def test_only_external_drives(self):
        part = lambda **k: {"path": "/dev/x", "uuid": "a", "fstype": "ext4", "mountpoints": [None], **k}
        tree = {"blockdevices": [
            {"path": "/dev/sda", "tran": "sata", "children": [part(uuid="inside", mountpoints=["/"])]},
            {"path": "/dev/sdb", "tran": "usb", "hotplug": True, "children": [part(uuid="stick", label="Stick", size=9), part(uuid="installer", fstype="iso9660"), part(uuid="locked", ro=True), part(uuid="nothing", fstype=None),
                part(uuid="luks", fstype="crypto_LUKS", children=[part(uuid="opened", mountpoints=["/media/sara/x"])])]},
            {"path": "/dev/sdc", "tran": "usb", "children": [part(uuid="system-on-usb", mountpoints=["/"]), part(uuid="boot", mountpoints=["/boot/efi"], fstype="vfat")]},
            part(uuid="whole", tran="usb", fstype="exfat")]}
        self.assertEqual([d["uuid"] for d in self.m["find_drives"](tree)], ["stick", "opened", "whole"])
        self.assertEqual(self.m["find_drives"]({}), [])

    def test_partitions_come_with_their_drive(self):
        self.assertIn('"-Jbo", "NAME,PATH,', SOURCE)

    def test_damaged_settings_and_state(self):
        for bad in ("", "[]", '{"uuid": 5}', '{"uuid":"a","name":"b","folder":"../../etc"}', '{"uuid":"a","name":"b","folder":""}'):
            self.m["write"](f"{self.m['CONFIG']}/backup.json", bad); self.assertEqual(self.m["settings"](), {})
        for bad in ("", "7", '{"last": "x", "cleaned": []}'):
            self.m["write"](f"{self.m['STATE']}/backup.json", bad); self.assertTrue(self.m["due"](self.m["state"](), time.time()))

    def test_when_it_is_due(self):
        due, now = self.m["due"], time.time()
        self.assertTrue(due({}, now)); self.assertFalse(due({"last": now - 3600}, now)); self.assertTrue(due({"last": now - DAY}, now))
        self.assertFalse(due({"last": now - DAY, "error_time": now - 60}, now)); self.assertTrue(due({"last": now + 9 * DAY}, now))  # the clock was wrong

    def test_old_versions_stay_after_an_attack(self):
        clean, now = self.m["may_clean"], time.time()
        self.assertTrue(clean({}, [], now)); self.assertFalse(clean({"cleaned": now - DAY}, [], now)); self.assertFalse(clean({"strange": now - 20 * DAY}, [], now))
        self.assertFalse(clean({}, [{"level": "critical", "time": now - DAY}], now)); self.assertTrue(clean({}, [{"level": "warning", "time": now - DAY}, {"level": "critical", "time": now - 90 * DAY}], now))

    def test_waits_while_guard_holds_a_program(self):
        self.m["write"](f"{self.m['CONFIG']}/backup.json", json.dumps({"uuid": "U-1", "folder": "a", "name": "Stick"}))
        Path(self.m["EVENTS"]).write_text(json.dumps([{"level": "critical", "frozen": [[5, 5]], "decided": None, "time": 1}]))
        with self.assertRaisesRegex(self.m["Problem"], "Guard"): self.m["back_up"]()
        self.assertIn("Guard", self.m["state"]()["error"])

    def test_password_rules(self):
        for password, folder in (("short", ""), ("long enough", "../x")):
            with self.assertRaises(self.m["Problem"]): self.m["set_up"]("U-1", folder, password)
        self.assertEqual(os.listdir(self.drive), []); self.assertFalse(os.path.exists(self.m["KEY"]))

    def test_new_backup_requires_twelve_character_password(self):
        for password in ("12345678", "elevenchars"):
            with self.subTest(password=password):
                with self.assertRaisesRegex(self.m["Problem"], "12"):
                    self.m["set_up"]("U-1", "", password)
        self.assertEqual(os.listdir(self.drive), [])
        self.assertFalse(os.path.exists(self.m["KEY"]))

    def test_existing_backup_keeps_legacy_password_compatibility(self):
        # The minimum for opening an existing repository stays at eight
        # characters so users never lose access to older backups.
        with self.assertRaisesRegex(self.m["Problem"], "not connected"):
            self.m["set_up"]("missing", "existing-backup", "old pass")

    def test_exact_minimum_passwords_are_accepted_without_restic(self):
        # Exercise the actual setup logic even when restic is unavailable.
        calls = []
        def ask(place, *args, key):
            calls.append((place, args, Path(key).read_text()))
        self.m["ask"] = ask
        self.m["set_up"]("U-1", "", "green river!")
        folder = self.m["settings"]()["folder"]
        self.assertEqual(calls[-1][1:], (("init",), "green river!\n"))
        self.assertEqual(Path(self.m["KEY"]).read_text(), "green river!\n")
        self.m["set_up"]("U-1", folder, "old pass")
        self.assertEqual(calls[-1][1:], (("cat", "config"), "old pass\n"))
        self.assertEqual(Path(self.m["KEY"]).read_text(), "old pass\n")

    @unittest.skipUnless(shutil.which("restic"), "restic is not installed")
    def test_round_trip(self):
        m = self.m; docs = self.home / "Documents"; docs.mkdir()
        for i in range(250): (docs / f"{i}.txt").write_text(f"letter {i}")
        (self.home / ".cache").mkdir(exist_ok=True); (self.home / ".cache/x").write_text("x"); (docs / ".000-accounts.xlsx").write_text("decoy")
        m["set_up"]("U-1", "", "green river!"); self.assertEqual(os.stat(m["KEY"]).st_mode & 0o777, 0o600)
        folder = m["settings"]()["folder"]; place = m["place_of"](m["settings"](), str(self.drive))
        steps = []; m["back_up"](steps.append); self.assertIn("clean", steps); self.assertEqual((m["state"]()["error"], m.get("told")), ("", None))
        held = subprocess.run(["restic", "ls", "latest"], env=m["restic"](place)[1], capture_output=True, text=True).stdout
        self.assertIn("/Documents/7.txt", held); self.assertNotIn(".cache/x", held); self.assertNotIn(".000-accounts", held)
        self.assertNotIn(b"letter 7", b"".join(p.read_bytes() for p in self.drive.rglob("*") if p.is_file()))
        # Ransomware: everything is replaced. The old version stays, the user hears about it, and nothing is cleaned up any more.
        for p in list(docs.glob("*.txt")): p.unlink(); (docs / (p.name + ".locked")).write_text("?")
        m["remember"](cleaned=0); steps.clear(); m["back_up"](steps.append); self.assertEqual(len(m["told"]), 1); self.assertEqual(m["state"]()["cleaned"], 0)
        all_of_them = m["versions"](place); self.assertEqual(len(all_of_them), 2)
        out = self.dir / "back"; m["ask"](place, "restore", all_of_them[-1]["id"], "--target", str(out)); self.assertEqual((out / str(docs)[1:] / "7.txt").read_text(), "letter 7")
        # On another computer: found on the drive, and only opens with its password. A wrong one changes nothing.
        self.assertEqual(m["folders"](str(self.drive)), [folder]); key = Path(m["KEY"]).read_text()
        with self.assertRaisesRegex(m["Problem"], "not the password"): m["set_up"]("U-1", folder, "wrong river")
        self.assertEqual(Path(m["KEY"]).read_text(), key); m["set_up"]("U-1", folder, "green river!"); self.assertEqual(m["settings"]()["folder"], folder)
        # A second backup never replaces the first
        m["set_up"]("U-1", "", "blue river 2"); self.assertEqual(m["settings"]()["folder"], folder + "-2")
        # The backup is gone from the drive
        shutil.rmtree(self.drive / "Paksa OS Backup"); self.assertRaisesRegex(m["Problem"], "no longer", m["back_up"])

    @unittest.skipUnless(shutil.which("restic") and os.getuid(), "needs restic and an ordinary user")
    def test_names_files_that_cannot_be_read(self):
        m = self.m; (self.home / "good").write_text("x"); (self.home / "secret").write_text("x"); (self.home / "secret").chmod(0)
        m["set_up"]("U-1", "", "green river!"); m["back_up"](); self.assertEqual((m["state"]()["unread"], m["state"]()["error"]), (["secret"], ""))

    def test_files_that_vanish_are_not_missed(self):
        (self.home / "here").touch(); say = lambda n: json.dumps({"message_type": "error", "error": {"message": "x"}, "item": f"{self.home}/{n}"})
        self.assertEqual(self.m["unreadable"]("\n".join([say("gone"), say("here"), "odd", "[]", '{"message_type":"error"}'])), ["here"])

    @unittest.skipUnless(shutil.which("restic"), "restic is not installed")
    def test_full_or_damaged_drive(self):
        m = self.m; (self.home / "a").write_bytes(os.urandom(200000)); m["set_up"]("U-1", "", "green river!"); m["back_up"]()
        for p in self.drive.rglob("data/*/*"): p.chmod(0o600); p.write_bytes(p.read_bytes()[:50])
        m["remember"](cleaned=0)
        with self.assertRaisesRegex(m["Problem"], "damaged|finished"): m["back_up"]()
        self.assertTrue(m["state"]()["error"])

    def test_a_layered_disk_loses_no_files(self):
        """Started from USB, changed files seem to be on another disk than their folder."""
        real = self.m["subprocess"].run
        for kind, expected in (("overlay\n", []), ("ext4\n", ["--one-file-system"]), ("", ["--one-file-system"])):
            self.m["subprocess"].run = lambda *a, **k: subprocess.CompletedProcess(a, 0, kind, "")
            try: self.assertEqual(self.m["one_disk"](), expected)
            finally: self.m["subprocess"].run = real

    def test_ghostscript_writes_where_its_own_rule_allows(self):
        overlay = Path(__file__).resolve().parents[1] / "overlay/usr"
        self.assertIn('f"-sOutputFile={HOME}/out/result.pdf"', (overlay / "bin/@OS_ID@-pdf").read_text())
        self.assertIn('"--bind", out, f"{HOME}/out"', (overlay / "lib/@OS_ID@/documents.py").read_text())


if __name__ == "__main__":
    unittest.main()
