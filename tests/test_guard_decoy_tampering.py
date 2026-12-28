"""Regression tests for missing or replaced Paksa Guard decoy files."""
import importlib.util
import importlib.machinery
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-guard"
SPEC = importlib.util.spec_from_loader("paksa_guard_decoy_tampering", importlib.machinery.SourceFileLoader("paksa_guard_decoy_tampering", str(SOURCE)))
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)


class Log:
    def __init__(self):
        self.events = []

    def add(self, *args):
        self.events.append(args)


class DecoyTamperingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.person = SimpleNamespace(pw_dir=str(self.home), pw_uid=os.getuid())
        self.log = Log()
        self.decoys = GUARD.Decoys.__new__(GUARD.Decoys)
        self.decoys.guard = SimpleNamespace(log=self.log)
        self.decoys.libc = SimpleNamespace(fanotify_mark=lambda *args: 0, inotify_add_watch=lambda *args: 7)
        self.decoys.fan = 10
        self.decoys.ino = 11
        self.decoys.watched = {}
        self.decoys.names = {}
        self.decoys.readers = []
        self.decoys.gone = []
        self.decoys.done = {}
        self.decoys.tampered = set()

    def test_missing_decoy_is_reported_without_freezing_process(self):
        path = str(self.home / GUARD.DECOYS[0])
        self.decoys.watched[path] = 99
        with patch.object(GUARD, "people", return_value=[self.person]):
            self.decoys.find()
        self.assertEqual(len(self.log.events), 1)
        self.assertEqual(self.log.events[0][0:2], ("warning", "A ransomware warning file is missing"))
        self.assertEqual(self.log.events[0][3], os.getuid())
        self.assertEqual(self.decoys.watched[path], 99)

    def test_replaced_decoy_is_reported_and_new_inode_is_watched(self):
        path = self.home / GUARD.DECOYS[0]
        path.write_text("replacement", encoding="utf-8")
        self.decoys.watched[str(path)] = path.stat().st_ino + 1000
        with patch.object(GUARD, "people", return_value=[self.person]), patch.object(GUARD.glob, "glob", return_value=[]):
            self.decoys.find()
        self.assertEqual(len(self.log.events), 1)
        self.assertEqual(self.log.events[0][0:2], ("warning", "A ransomware warning file was replaced"))
        self.assertEqual(self.decoys.watched[str(path)], path.stat().st_ino)
        self.assertIn(str(path), self.decoys.tampered)

    def test_missing_decoy_alert_is_not_repeated(self):
        path = str(self.home / GUARD.DECOYS[0])
        self.decoys.watched[path] = 99
        with patch.object(GUARD, "people", return_value=[self.person]):
            self.decoys.find()
            self.decoys.find()
        self.assertEqual(len(self.log.events), 1)


if __name__ == "__main__":
    unittest.main()
