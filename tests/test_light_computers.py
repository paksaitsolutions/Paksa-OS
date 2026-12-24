"""Old and small computers: quick login, a lighter desktop, and background work that stays in the background."""
import configparser, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
O = ROOT / "overlay"
CENTER = (O / "usr/bin/@OS_ID@-center").read_text()
LIGHT = O / "etc/xdg/plasma-workspace/env/10-@OS_ID@-light.sh"


class Login(unittest.TestCase):
    """The part of the Center that runs at every login must decide before the big window libraries are loaded."""
    def opens(self, settings, busy="0.00"):
        early = CENTER[:CENTER.index("from PyQt6")] + "\nprint('opens')\n"
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / "cpu").write_text(f"some avg10={busy} avg60=0.00 avg300=0.00 total=1\n"); early = early.replace("/proc/pressure/cpu", f"{home}/cpu").replace("time.sleep(3)", "print('waits')")
            if settings is not None:
                p = Path(home) / ".config/@OS_ID@/center.conf"; p.parent.mkdir(parents=True); p.write_bytes(settings)
            r = subprocess.run([sys.executable, "-I", "-c", early, "--autostart"], env={"HOME": home}, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, "")); self.waits = r.stdout.count("waits"); return "opens" in r.stdout

    def test_first_login_opens(self):
        for s in (None, b"", b"[General]\nautostart=true\n", b"\xff\xfe damaged"): self.assertTrue(self.opens(s), s)

    def test_waits_while_the_desktop_is_still_loading(self):
        self.assertTrue(self.opens(None)); self.assertEqual(self.waits, 0)
        self.assertTrue(self.opens(None, "85.20")); self.assertEqual(self.waits, 20)
        self.assertFalse(self.opens(b"[General]\nfirst_steps=true\n", "85.20")); self.assertEqual(self.waits, 0)

    def test_later_only_when_wanted(self):
        self.assertFalse(self.opens(b"[General]\nfirst_steps=true\n"))
        self.assertFalse(self.opens(b"[General]\nautostart=false\nfirst_steps=true\n"))
        self.assertTrue(self.opens(b"[General]\nautostart=true\nfirst_steps=true\n"))


class Desktop(unittest.TestCase):
    def dirs(self, kb, cores, before=None):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "mem").write_text(f"MemTotal:       {kb} kB\nMemFree: 1 kB\n")
            script = LIGHT.read_text().replace("/proc/meminfo", f"{d}/mem").replace("$(nproc)", str(cores)) + '\necho "${XDG_CONFIG_DIRS:-none}"'
            return subprocess.run(["sh", "-eu", "-c", script], env={"PATH": os.environ["PATH"], **({"XDG_CONFIG_DIRS": before} if before else {})}, capture_output=True, text=True, check=True).stdout.strip()

    def test_which_computers(self):
        self.assertEqual(self.dirs(16000000, 8), "none")
        self.assertEqual(self.dirs(4010000, 4), "/usr/share/@OS_ID@/light:/etc/xdg")
        self.assertEqual(self.dirs(16000000, 2), "/usr/share/@OS_ID@/light:/etc/xdg")
        self.assertEqual(self.dirs(2000000, 2, "/a:/etc/xdg"), "/usr/share/@OS_ID@/light:/a:/etc/xdg")

    def test_company_rules_come_first(self):
        names = sorted(p.name for p in LIGHT.parent.iterdir())
        self.assertLess(names.index(LIGHT.name), names.index("@OS_ID@-company.sh"))

    def test_light_settings_only_change_looks(self):
        self.assertEqual(sorted(p.name for p in (O / "usr/share/@OS_ID@/light").iterdir()), ["kdeglobals", "kwinrc"])


    def test_small_wallpapers(self):
        # Plasma decodes the wallpaper several times at login; with only the 4K one, a slow computer showed a black screen for minutes
        script = (ROOT / "scripts/package.sh").read_text()
        for size in ("1366x768", "1920x1080", "3840x2160"): self.assertIn(size, script)


class Background(unittest.TestCase):
    def test_background_work_is_gentle(self):
        for unit in ("apt-daily", "apt-daily-upgrade", "fwupd-refresh", "clamav-freshclam-once"):
            c = configparser.ConfigParser(); c.optionxform = str
            c.read(O / f"usr/lib/systemd/system/{unit}.service.d/50-@OS_ID@-quiet.conf")
            self.assertGreaterEqual(int(c["Service"]["Nice"]), 10); self.assertLess(int(c["Service"]["CPUWeight"]), 100)

    def test_memory_kept_for_the_desktop_at_every_level(self):
        # One level without it, and the whole promise is void
        for p in ("system/user.slice.d", "system/user-.slice.d", "system/user@.service.d", "user/session.slice.d"):
            self.assertIn("MemoryLow=", (O / "usr/lib/systemd" / p / "50-@OS_ID@-smooth.conf").read_text(), p)


if __name__ == "__main__":
    unittest.main()
