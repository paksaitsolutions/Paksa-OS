"""Tests for cached, redacted health review without privileged actions."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import health_review as health


class HealthReviewTests(unittest.TestCase):
    def test_empty_results_never_claim_all_clear(self):
        result = health.report({})
        self.assertIn("10 not checked or unavailable", result)
        self.assertIn("Last completed Center check: Unknown", result)
        self.assertIn("not a complete diagnostic", result)
        self.assertNotIn("No warning reported", result)

    def test_selected_states_and_redaction(self):
        result = health.report({"check_memory": ("security-medium", "PRIVATE", "PRIVATE", "PRIVATE", ["pkexec"]),
            "check_guard": ("dialog-information", "sensitive"), "check_space": ("security-high", "disk"),
            "check_backup": ("security-low", "secret"), "check_company": ("security-high", "private-domain")},
            age_seconds=123)
        for item in ("Memory: Needs review", "Guard: Information / review", "System storage: No warning reported",
                     "Personal backup: Needs review", "2 need review; 1 informational; 6 not checked",
                     "2 minute(s) ago"):
            self.assertIn(item, result)
        for sensitive in ("PRIVATE", "sensitive", "pkexec", "private-domain", "secret"):
            self.assertNotIn(sensitive, result)

    def test_refreshing_and_live_scope(self):
        result = health.report({}, refreshing=True, live=True, age_seconds=0)
        self.assertIn("Live session only", result)
        self.assertIn("earlier pass", result)
        self.assertNotIn("0 minute(s)", result)

    def test_malformed_values_are_unknown(self):
        result = health.report({"check_memory": ([],), "check_space": "security-high", "check_guard": None},
                               age_seconds=float("nan"))
        self.assertIn("10 not checked or unavailable", result)
        self.assertIn("Last completed Center check: Unknown", result)

    def test_fixed_routes_have_no_direct_mutations(self):
        self.assertEqual(len(health.ACTIONS), 8)
        for _, _, route in health.ACTIONS:
            if isinstance(route, tuple):
                self.assertEqual(route[0], health.OS_ID + "-jobs")
                self.assertEqual(route[1], "--page")
            else:
                self.assertIn(route, ("repair", "maintenance-review", "connectivity-guide",
                    "presentation-review", "privacy-review", "recovery-center"))
