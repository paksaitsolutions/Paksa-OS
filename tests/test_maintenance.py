"""Safety tests for Paksa Maintenance cache selection and deletion."""
import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/maintenance.py"
SPEC = importlib.util.spec_from_file_location("paksa_maintenance", SOURCE)
MAINTENANCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MAINTENANCE)


class CacheMaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / ".cache"
        self.root.mkdir()
        self.cache = self.root / "thumbnails"
        self.cache.mkdir()
        self.old = self.cache / "old.png"
        self.old.write_bytes(b"old thumbnail")
        os.utime(self.old, (time.time() - 40 * 86400, time.time() - 40 * 86400))
        self.new = self.cache / "new.png"
        self.new.write_bytes(b"recent thumbnail")
        self.lock = self.cache / "old.lock"
        self.lock.write_bytes(b"lock")
        os.utime(self.lock, (time.time() - 90 * 86400, time.time() - 90 * 86400))
        self.outside = Path(self.temp.name) / "important.txt"
        self.outside.write_text("keep me")
        try:
            (self.cache / "outside-link").symlink_to(self.outside)
            (self.root / "linked-cache").symlink_to(self.outside.parent, target_is_directory=True)
        except OSError:
            pass

    def test_preview_only_selects_old_allowlisted_regular_files(self):
        plan = MAINTENANCE.cache_plan(30, cache_home=str(self.root))
        self.assertEqual([item["path"] for item in plan], [str(self.old)])
        self.assertEqual(plan[0]["size"], len(b"old thumbnail"))

    def test_cleanup_revalidates_preview_and_keeps_recent_and_unrelated_files(self):
        plan = MAINTENANCE.cache_plan(30, cache_home=str(self.root))
        removed, size = MAINTENANCE.clean_cache(plan, 30, cache_home=str(self.root))
        self.assertEqual((removed, size), (1, len(b"old thumbnail")))
        self.assertFalse(self.old.exists())
        self.assertTrue(self.new.exists())
        self.assertTrue(self.lock.exists())
        self.assertEqual(self.outside.read_text(), "keep me")

    def test_changed_file_after_preview_is_skipped(self):
        plan = MAINTENANCE.cache_plan(30, cache_home=str(self.root))
        self.old.write_bytes(b"changed after preview")
        removed, _ = MAINTENANCE.clean_cache(plan, 30, cache_home=str(self.root))
        self.assertEqual(removed, 0)
        self.assertEqual(self.old.read_bytes(), b"changed after preview")

    def test_rejects_invalid_age_and_oversized_plan(self):
        with self.assertRaises(ValueError):
            MAINTENANCE.cache_plan(1, cache_home=str(self.root))
        with self.assertRaises(ValueError):
            MAINTENANCE.clean_cache([{}] * (MAINTENANCE.MAX_FILES + 1), cache_home=str(self.root))

    def test_symlink_cache_root_is_not_followed(self):
        link = Path(self.temp.name) / "cache-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("symlinks are unavailable")
        self.assertEqual(MAINTENANCE.cache_plan(30, cache_home=str(link)), [])


if __name__ == "__main__":
    unittest.main()
