"""Regressions for the read-only battery/sleep guide."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import power_review as review


class PowerReviewTests(unittest.TestCase):
    def test_missing_data_and_unverified_sleep(self):
        result = review.summarize({}, {})
        self.assertIn("System battery: None reported", result)
        self.assertIn("External power: Unknown", result)
        self.assertIn("Kernel sleep states: Unknown", result)
        self.assertIn("sleep/resume success: Not tested", result)

    def test_known_states_and_numeric_estimates(self):
        result = review.summarize({"ac_detected": True, "ac_online": True, "power_profile": "balanced",
                                   "batteries": [{"capacity_percent": 45, "status": "Charging", "health_percent": 82}]},
                                  {"supported_states": ["mem", "disk"], "inhibitor_count": 2})
        for expected in ("Connected", "Balanced", "45% charge — Charging", "capacity estimate: 82%",
                         "suspend, hibernate", "Reported sleep blockers: 2"):
            self.assertIn(expected, result)

    def test_no_raw_identifiers_and_invalid_values(self):
        result = review.summarize({"power_profile": "private", "batteries": [
                                   {"capacity_percent": float("nan"), "status": "private", "health_percent": -1}]},
                                  {"supported_states": ["private"], "inhibitor_count": True})
        self.assertNotIn("private", result)
        self.assertIn("Unknown charge — Unknown", result)
        self.assertIn("Reported capacity estimate: Unknown", result)
        self.assertIn("Reported sleep blockers: Unknown", result)

    def test_only_existing_local_helpers_and_fixed_routes(self):
        with patch.object(review, "collect_power", return_value={}) as power, \
                patch.object(review, "collect_sleep", return_value={}) as sleep:
            review.local_report()
            power.assert_called_once_with()
            sleep.assert_called_once_with()
        self.assertEqual([route for _, _, route in review.ACTIONS],
                         [("systemsettings", "kcm_powerdevilprofilesconfig"),
                          (review.OS_ID + "-jobs", "--page", "Battery & Power"),
                          "display-controls", "gaming-guide"])


if __name__ == "__main__":
    unittest.main()
