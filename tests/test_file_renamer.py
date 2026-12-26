"""Safety and behaviour tests for preview-first bulk file renaming."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/file_renamer.py"
SPEC = importlib.util.spec_from_file_location("paksa_file_renamer", SOURCE)
RENAMER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RENAMER)


class BulkRenameTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "photo old.jpg").write_bytes(b"image")
        (self.root / "report old.pdf").write_bytes(b"pdf")
        (self.root / "folder").mkdir()
        (self.root / "ignored-link").symlink_to(self.root / "photo old.jpg")

    def test_preview_does_not_change_files_and_preserves_extensions(self):
        plan = RENAMER.build_plan(self.root, "old", "final", prefix="2026_")
        self.assertEqual([x["new_name"] for x in plan["entries"]], ["2026_photo final.jpg", "2026_report final.pdf"])
        self.assertTrue((self.root / "photo old.jpg").exists())

    def test_apply_and_undo(self):
        plan = RENAMER.build_plan(self.root, "old", "new")
        history = RENAMER.apply_plan(plan)
        self.assertTrue((self.root / "photo new.jpg").exists())
        RENAMER.undo_renames(history)
        self.assertTrue((self.root / "photo old.jpg").exists())

    def test_rejects_collisions_and_existing_destinations(self):
        with self.assertRaises(ValueError):
            RENAMER.build_plan(self.root, "photo old", "report old")
        (self.root / "photo new.jpg").write_bytes(b"occupied")
        with self.assertRaises(FileExistsError):
            RENAMER.build_plan(self.root, "old", "new")

    def test_rejects_changed_source_after_preview(self):
        plan = RENAMER.build_plan(self.root, "old", "new")
        (self.root / "photo old.jpg").write_bytes(b"changed")
        with self.assertRaises(RuntimeError):
            RENAMER.apply_plan(plan)

    def test_rejects_invalid_patterns_and_symlink_directory(self):
        with self.assertRaises(ValueError):
            RENAMER.build_plan(self.root, "../", "x")
        with tempfile.TemporaryDirectory() as outer:
            link = Path(outer) / "link"
            link.symlink_to(self.root, target_is_directory=True)
            with self.assertRaises(ValueError):
                RENAMER.build_plan(link, "old", "new")

    def test_skips_directories_and_symlinks(self):
        plan = RENAMER.build_plan(self.root, "old", "new")
        self.assertEqual(len(plan["entries"]), 2)

    def test_undo_refuses_changed_or_occupied_files(self):
        history = RENAMER.apply_plan(RENAMER.build_plan(self.root, "old", "new"))
        (self.root / "photo new.jpg").write_bytes(b"changed")
        with self.assertRaises(RuntimeError):
            RENAMER.undo_renames(history)

    def test_numbering_is_deterministic(self):
        plan = RENAMER.build_plan(self.root, prefix="file", number_start=1)
        self.assertEqual([x["new_name"] for x in plan["entries"]], ["001_filephoto old.jpg", "002_filereport old.pdf"])


if __name__ == "__main__":
    unittest.main()
