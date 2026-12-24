"""The helper that downloads the apps that are not on the ISO, with stand-ins for apt and systemd."""
import os, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class GetApps(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t = Path(t.name); (self.t / "bin").mkdir()
        (self.t / "apps.list").write_text("# apps\nmail   # a note\n\ngone\nvideo\n"); self.wanted = self.t / "state/apps-wanted"; self.log = self.t / "log"
        for name, body in {
            "apt-get": 'echo "$*" >> $T/log; case "$*" in *" update") exit 100 ;; *" -d "*) [ ! -e $T/slow ] ;; *" mail video") [ ! -e $T/broken ] ;; *" video") [ ! -e $T/broken ] ;; esac',
            "apt-cache": '[ "$2" != gone ] && [ ! -e $T/offline ]', "dpkg": "", "busctl": "cat $T/metered 2>/dev/null",
        }.items():
            (self.t / "bin" / name).write_text(f"#!/bin/sh\n{body}\n"); (self.t / "bin" / name).chmod(0o755)
        text = (ROOT / "overlay/usr/libexec/@OS_ID@-get-apps").read_text()
        for a, b in (("PATH=/usr/sbin", f"PATH={self.t}/bin:/usr/sbin"), ("/usr/share/@OS_ID@/download-apps.list", f"{self.t}/apps.list"), ("/var/lib/@OS_ID@/", f"{self.t}/state/"), ("/run/@OS_ID@", f"{self.t}/run")):
            self.assertIn(a, text); text = text.replace(a, b)
        (self.t / "get").write_text(text)

    def run_it(self, how):
        self.log.write_text("")
        code = subprocess.run(["sh", str(self.t / "get"), how], env={**os.environ, "T": str(self.t)}, capture_output=True).returncode
        return code, self.log.read_text()

    def test_installs_what_is_offered_and_is_then_finished(self):
        code, log = self.run_it("installer")
        self.assertEqual(code, 0); self.assertIn("--no-install-recommends mail video\n", log); self.assertNotIn("gone", log); self.assertFalse(self.wanted.exists())
        self.assertEqual(self.run_it("later"), (0, ""))  # an app that somebody removed must not come back

    def test_no_internet_never_stops_the_installation(self):
        for problem in "offline", "slow":
            (self.t / problem).touch(); code, log = self.run_it("installer")
            self.assertEqual(code, 0); self.assertTrue(self.wanted.exists()); self.assertFalse([l for l in log.splitlines() if " install " in l and " -d " not in l])
            (self.t / problem).unlink()
        self.assertEqual(self.run_it("later")[0], 0); self.assertFalse(self.wanted.exists())

    def test_one_bad_app_does_not_hold_back_the_others(self):
        (self.t / "broken").touch(); code, log = self.run_it("installer")
        self.assertEqual(code, 0); self.assertTrue(log.count("--no-install-recommends mail\n")); self.assertTrue(self.wanted.exists())
        self.assertNotEqual(self.run_it("later")[0], 0)

    def test_waits_on_a_paid_connection_unless_asked(self):
        (self.t / "offline").touch(); self.run_it("installer"); (self.t / "offline").unlink(); (self.t / "metered").write_text("u 1\n")
        self.assertEqual(self.run_it("later"), (0, "")); self.assertTrue(self.wanted.exists())
        (self.t / "run-get-apps-now").touch(); self.run_it("later"); self.assertFalse(self.wanted.exists())


if __name__ == "__main__": unittest.main()
