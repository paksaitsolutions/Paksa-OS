"""Regression tests for bounded local storage capacity and safe navigation."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import storage_review as review


class StorageReviewTests(unittest.TestCase):
    def test_capacity_only_queries_root_and_home_and_does_not_expose_path(self):
        gib = 2**30
        probe = Mock(side_effect=[SimpleNamespace(total=100*gib, free=5*gib),
                                  SimpleNamespace(total=200*gib, free=100*gib)])
        result = review.capacity_report(probe, "/private/user/path")
        self.assertEqual([call.args for call in probe.call_args_list], [("/",), ("/private/user/path",)])
        self.assertIn("5.0 GiB free of 100.0 GiB (5% free) — Low free space", result)
        self.assertIn("100.0 GiB free of 200.0 GiB (50% free)", result)
        self.assertIn("Do not add", result)
        self.assertNotIn("/private", result)

    def test_unavailable_capacity_does_not_report_zero(self):
        probe = Mock(side_effect=[OSError("private path"), SimpleNamespace(total=0, free=0)])
        result = review.capacity_report(probe, "/home")
        self.assertEqual(result.count("Unavailable"), 2)
        self.assertNotIn("private", result)

    def test_invalid_capacity_and_low_space_boundary(self):
        gib = 2**30
        for total, free in ((1, 2), (100, -1), (True, 0), ("100", 0)):
            self.assertEqual(review.capacity_line("System", "/", lambda _: SimpleNamespace(total=total, free=free)), "System: Unavailable")
        result = review.capacity_line("System", "/", lambda _: SimpleNamespace(total=10*gib, free=gib))
        self.assertNotIn("Low free space", result)

    def test_routes_and_live_restrictions(self):
        expected = [((review.OS_ID + "-jobs", "--page", "Storage Analyzer"), False),
                    (("dolphin", "trash:/"), False), ("file-quick-access", False),
                    ((review.OS_ID + "-backup",), True), (("timeshift-launcher",), True),
                    ("recovery-center", False)]
        self.assertEqual([(action, flag) for _, _, action, flag in review.ACTIONS], expected)
        for action, flag in expected:
            self.assertEqual(review.available_action(action, flag, False, lambda _: True), action)
            self.assertEqual(review.available_action(action, flag, True, lambda _: True), None if flag else action)
            self.assertEqual(review.available_action(action, flag, False, lambda _: False), action if isinstance(action, str) else None)
        self.assertIsNone(review.available_action(("pkexec", "anything"), False, False, lambda _: True))


if __name__ == "__main__":
    unittest.main()
