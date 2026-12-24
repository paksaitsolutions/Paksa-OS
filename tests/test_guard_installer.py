"""The attack detection stays quiet about the installer's own programs, and about nothing else."""
import os, re, tempfile, types, unittest
from pathlib import Path

TEXT = (Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-guard").read_text()


class Installer(unittest.TestCase):
    def look(self, root, live=True, uid=0):
        fake = types.SimpleNamespace(stat=lambda _: types.SimpleNamespace(st_uid=uid))
        m = {"re": re, "os": fake, "link": lambda _: root, "read": lambda _: "boot=casper quiet" if live else "quiet"}
        part = TEXT[TEXT.index("INSTALLING ="):]; exec(part[:part.index("\nclass ")], m); return m["installing"](7)

    def test_only_the_installer(self):
        self.assertTrue(self.look("/tmp/calamares-root-2d3a1w5v"))
        self.assertFalse(self.look("/tmp/calamares-root-2d3a1w5v", live=False))
        self.assertFalse(self.look("/tmp/calamares-root-2d3a1w5v", uid=1000))
        self.assertFalse(self.look("/")); self.assertFalse(self.look("/tmp/other"))


if __name__ == "__main__": unittest.main()
