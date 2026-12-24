"""Tests for safe, read-only storage analysis."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/storage_tools.py"
SPEC = importlib.util.spec_from_file_location("paksa_storage_tools", SOURCE)
STORAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STORAGE)


class StorageToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_finds_largest_files_and_exact_duplicates(self):
        (self.root / "one.bin").write_bytes(b"same-content")
        (self.root / "two.bin").write_bytes(b"same-content")
        (self.root / "different.bin").write_bytes(b"different")
        result = STORAGE.scan_storage(str(self.root))
        self.assertEqual(result["files_scanned"], 3)
        self.assertEqual(result["total_bytes"], 33)
        self.assertEqual(result["duplicates"][0]["paths"], [str(self.root / "one.bin"), str(self.root / "two.bin")])
        self.assertEqual(result["largest"][0]["path"], str(self.root / "two.bin"))

    def test_skips_symbolic_links(self):
        target = self.root / "target.txt"
        target.write_text("do not count twice")
        link = self.root / "link.txt"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("symbolic links unavailable")
        result = STORAGE.scan_storage(str(self.root))
        self.assertEqual(result["files_scanned"], 1)
        self.assertEqual(result["skipped"], 1)

    def test_rejects_symbolic_link_root(self):
        target = self.root / "real"
        target.mkdir()
        link = self.root / "alias"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("symbolic links unavailable")
        with self.assertRaises(ValueError):
            STORAGE.scan_storage(str(link))

    def test_respects_file_limit(self):
        for index in range(5):
            (self.root / f"{index}.txt").write_text(str(index))
        result = STORAGE.scan_storage(str(self.root), max_files=3)
        self.assertEqual(result["files_scanned"], 3)
        self.assertTrue(result["truncated"])

    def test_does_not_hash_oversized_files(self):
        original = STORAGE.MAX_HASH_BYTES
        try:
            STORAGE.MAX_HASH_BYTES = 4
            (self.root / "a").write_bytes(b"12345")
            (self.root / "b").write_bytes(b"12345")
            result = STORAGE.scan_storage(str(self.root))
            self.assertEqual(result["duplicates"], [])
        finally:
            STORAGE.MAX_HASH_BYTES = original


if __name__ == "__main__":
    unittest.main()
