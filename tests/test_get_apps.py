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
        self.assertEqual((code, log), (0, "")); self.assertTrue(self.wanted.exists())
        code, log = self.run_it("later")
        self.assertEqual(code, 0); self.assertIn("--no-install-recommends mail video\n", log); self.assertNotIn("gone", log); self.assertFalse(self.wanted.exists())
        self.assertEqual(self.run_it("later"), (0, ""))  # an app that somebody removed must not come back

    def test_no_internet_never_stops_the_installation(self):
        for problem in "offline", "slow":
            (self.t / problem).touch(); code, log = self.run_it("installer")
            self.assertEqual((code, log), (0, "")); self.assertTrue(self.wanted.exists())
            self.assertNotEqual(self.run_it("later")[0], 0)
            (self.t / problem).unlink()
        self.assertEqual(self.run_it("later")[0], 0); self.assertFalse(self.wanted.exists())

    def test_one_bad_app_does_not_hold_back_the_others(self):
        (self.t / "broken").touch(); self.assertEqual(self.run_it("installer"), (0, "")); code, log = self.run_it("later")
        self.assertNotEqual(code, 0); self.assertTrue(log.count("--no-install-recommends mail\n")); self.assertTrue(self.wanted.exists())
        self.assertNotEqual(self.run_it("later")[0], 0)

    def test_waits_on_a_paid_connection_unless_asked(self):
        (self.t / "offline").touch(); self.run_it("installer"); (self.t / "offline").unlink(); (self.t / "metered").write_text("u 1\n")
        self.assertEqual(self.run_it("later"), (0, "")); self.assertTrue(self.wanted.exists())
        (self.t / "run-get-apps-now").touch(); self.run_it("later"); self.assertFalse(self.wanted.exists())

    def test_one_part_that_is_needed_now(self):
        code = lambda *how: subprocess.run(["sh", str(self.t / "get"), *how], env={**os.environ, "T": str(self.t)}, capture_output=True).returncode
        for part, package in (("private-ai", "llama.cpp-tools"), ("private-voice", "whisper.cpp libonnxruntime1.23"), ("scans", "ocrmypdf tesseract-ocr-eng tesseract-ocr-osd")):
            self.log.write_text(""); self.assertEqual(code("part", part), 0); self.assertIn(f"install --no-install-recommends {package}\n", self.log.read_text())
        self.log.write_text("")
        for wrong in ((), ("bash",), ("-y",)): self.assertEqual(code("part", *wrong), 2)
        self.assertEqual(self.log.read_text(), "")


class SmallIso(unittest.TestCase):
    """The ISO stays under 2 GB: big parts are downloaded during or after the installation."""
    BIG = ("ocrmypdf", "tesseract-ocr-eng", "keepassxc", "llama.cpp-tools", "whisper.cpp", "libonnxruntime1.23")

    def test_only_the_big_old_nvidia_file_is_left_out(self):
        rules = [line for line in (ROOT / "overlay/etc/dpkg/dpkg.cfg.d/@OS_ID@-firmware").read_text().splitlines() if "/nvidia/" in line and not line.startswith("#")]
        self.assertEqual(rules, ["path-exclude=/usr/lib/firmware/nvidia/*/gsp/gsp-535.*"])  # the small 535 files are what parts of 570 link to
        self.assertIn('find "$FS/usr/lib/firmware/nvidia" -xtype l', (ROOT / "scripts/40-iso.sh").read_text())

    def test_big_parts_come_later(self):
        names = lambda f: [l.split("#")[0].strip() for l in (ROOT / "config" / f).read_text().splitlines()]
        pack = (ROOT / "scripts/package.sh").read_text(); desktop = pack[pack.index('pack "$D"'):].splitlines()[0]
        for name in self.BIG: self.assertIn(name, names("download.list")); self.assertNotIn(name, names("packages.list")); self.assertNotIn(name, desktop)  # what our package depends on would be on the ISO

    def test_the_build_stops_at_2_gb(self):
        self.assertRegex((ROOT / "scripts/40-iso.sh").read_text(), r"-lt 2000000000 \] \|\| \{ .*exit 1; \}"); self.assertIn("LIMIT:-2000000000", (ROOT / "scripts/release.sh").read_text())


if __name__ == "__main__": unittest.main()
