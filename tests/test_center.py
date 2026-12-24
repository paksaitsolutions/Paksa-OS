"""The Center's “Protect me” button, its helper, and what it reads from the virus scanner."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

OVERLAY = Path(__file__).resolve().parents[1] / "overlay/usr"
TEXT = (OVERLAY / "bin/@OS_ID@-center").read_text()
M = {"re": re, "os": os, "HELPER": "/helper", "WARN": "warn"}
exec(TEXT[TEXT.index("PROTECT = {"):TEXT.index("GOOD, WARN, INFO, BAD")], M)
exec(TEXT[TEXT.index("def can_protect"):TEXT.index("class Checker")], M)


class Center(unittest.TestCase):
    def test_offers_only_what_protects(self):
        on = lambda what, icon="info": (icon, "", "", "Turn on", ["pkexec", "/helper", what])
        found = M["can_protect"]([on("firewall-on", "warn"), on("usb-lock-on"), on("usb-lock-off"), on("camera-off"), on("network-off"), on("clean-up"), ("info", "", "", None, None), ("info", "", "", "Scan", "scan"),
                                  ("warn", "", "", "Stop", ["pkexec", "/helper", "guard-stop", "4"]), ("info", "", "", "Open", ["timeshift-launcher"])])
        self.assertEqual(found, [("firewall-on", True), ("usb-lock-on", False)])

    def test_every_offer_can_be_reached_and_done(self):
        helper = (OVERLAY / "libexec/@OS_ID@-helper").read_text(); allowed = re.search(r"case \"\$what\" in (\S+)\)", helper)[1].split("|")
        self.assertEqual(set(allowed), set(M["PROTECT"]))
        for what in allowed: self.assertIn(f"\n  {what})", helper); self.assertIn(f'HELPER, "{what}"]', TEXT)

    def test_infected_files(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("a.exe", "b: x FOUND.zip"): Path(d, n).touch()
            out = f"{d}/a.exe: Win.Test.EICAR_HDB-1 FOUND\n{d}/b: x FOUND.zip: Eicar FOUND\n{d}/gone: Eicar FOUND\n{d}/a.exe: Access denied ERROR\nLibClamAV Warning: old\nrelative: Eicar FOUND"
            self.assertEqual(M["infected"](out), [f"{d}/a.exe", f"{d}/b: x FOUND.zip"])


class Helper(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        for tool in ("systemctl", "ufw"):
            f = self.dir / tool; f.write_text(f'#!/bin/sh\necho "{tool} $*" >> {self.dir}/done\ncase "$*" in *"$FAIL"*) [ -z "$FAIL" ] || exit 1;; esac\n'); f.chmod(0o755)
        self.helper = self.dir / "helper"; text = (OVERLAY / "libexec/@OS_ID@-helper").read_text().replace("PATH=/usr/sbin", f"PATH={self.dir}:/usr/sbin").replace("/etc/", f"{self.dir}/etc/")
        self.helper.write_text(text); self.helper.chmod(0o755); (self.dir / "etc/apt/apt.conf.d").mkdir(parents=True)

    def run_it(self, *what, fail=""):
        (self.dir / "done").unlink(missing_ok=True); r = subprocess.run([self.helper, "protect", *what], capture_output=True, text=True, env={**os.environ, "FAIL": fail})
        return r, (self.dir / "done").read_text().splitlines() if (self.dir / "done").exists() else []

    def test_turns_on_all_that_was_chosen(self):
        r, done = self.run_it("firewall-on", "updates-on", "usb-lock-on"); self.assertEqual((r.returncode, len(done)), (0, 3))
        self.assertEqual((self.dir / "etc/apt/apt.conf.d/20auto-upgrades").read_text(), (OVERLAY.parent / "etc/apt/apt.conf.d/20auto-upgrades").read_text())

    def test_one_failure_does_not_stop_the_rest_and_is_named(self):
        r, done = self.run_it("firewall-on", "guard-on", "usb-lock-on", fail="guard"); self.assertEqual((r.returncode, len(done)), (1, 3))
        self.assertEqual(r.stderr.split(), ["guard-on"])

    def test_nothing_else_gets_through(self):
        for odd in ("network-off", "protect", "firewall-on;id", "", "guard-stop"):
            r, done = self.run_it("firewall-on", odd); self.assertEqual((r.returncode, done), (2, []))


if __name__ == "__main__":
    unittest.main()
