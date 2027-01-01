"""Redacted identity review contracts, with no real account changes."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import identity_review as identity


class IdentityReviewTests(unittest.TestCase):
    def test_group_membership_without_identifiers(self):
        data = "sudo:x:27:PRIVATE_USER\nusers:x:100:OTHER_PERSON\n"
        self.assertEqual(identity.local_group_status(data, {27}), "Reported in current process groups")
        self.assertEqual(identity.local_group_status(data, {100}), "Not reported in current process groups")

    def test_missing_duplicate_and_invalid_groups(self):
        for data in ("", "sudo:x:27:a\nsudo:x:28:b", "sudo:x:bad:a", "sudo:x:27", "sudo:x:１２:a"):
            self.assertEqual(identity.local_group_status(data, {27}), "Unavailable")

    def test_group_file_bounded_and_regular(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "group"
            self.assertEqual(identity.group_status(path, {27}), "Unavailable")
            path.write_text("sudo:x:27:PRIVATE\n")
            self.assertEqual(identity.group_status(path, {27}), "Reported in current process groups")
            link = Path(tmp) / "link"
            link.symlink_to(path)
            self.assertEqual(identity.group_status(link, {27}), "Unavailable")
            path.write_bytes(b"x" * (identity.GROUP_LIMIT + 1))
            self.assertEqual(identity.group_status(path, {27}), "Unavailable")
            fifo = Path(tmp) / "fifo"
            os.mkfifo(fifo)
            self.assertEqual(identity.group_status(fifo, {27}), "Unavailable")

    def test_marker_metadata_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record"
            self.assertEqual(identity.marker_status(path), "Not found")
            path.write_text("PRIVATE_COMPANY_PASSWORD")
            self.assertEqual(identity.marker_status(path), "Present")
            with patch("identity_review.os.lstat", side_effect=PermissionError):
                self.assertEqual(identity.marker_status(path), "Unavailable")
            link = Path(tmp) / "link"
            link.symlink_to(path)
            self.assertEqual(identity.marker_status(link), "Unavailable")

    def test_report_redaction_and_limits(self):
        with patch("identity_review.os.getuid", return_value=1001), patch("identity_review.os.geteuid", return_value=1001), patch("identity_review.group_status", return_value="Unavailable"), patch("identity_review.marker_status", return_value="Present"):
            report = identity.local_report()
        self.assertIn("Non-root process", report)
        self.assertIn("Company login record: Present", report)
        self.assertIn("Not verified", report)
        self.assertNotIn("1001", report)

    def test_fixed_routes_live_guard_missing_program_and_injection(self):
        for _, _, route, installed in identity.ACTIONS:
            self.assertEqual(identity.available_action(route, installed, False, lambda _: True), route)
            self.assertEqual(identity.available_action(route, installed, True, lambda _: True), None if installed else route)
            if isinstance(route, tuple):
                self.assertIsNone(identity.available_action(route, installed, False, lambda _: False))
        self.assertIsNone(identity.available_action(("pkexec", "passwd"), False, False, lambda _: True))
        self.assertIsNone(identity.available_action(("systemsettings", "kcm_users"), False, True, lambda _: True))


if __name__ == "__main__":
    unittest.main()
