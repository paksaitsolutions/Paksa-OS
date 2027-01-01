"""Read-only presentation readiness regression tests."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import presentation_review as review


class PresentationReviewTests(unittest.TestCase):
    def test_missing_or_malformed_data_is_unknown(self):
        for data in (None, {}, {"probe_available": True, "probe": "kscreen-doctor",
                                "monitors": [{}]}):
            result = review.summarize(data)
            self.assertIn("Connected and active outputs: Unknown", result)
            self.assertIn("Not verified", result)

    def test_connected_active_and_inactive_counts_and_redaction(self):
        result = review.summarize({"session_type": "wayland", "probe_available": True,
            "probe": "kscreen-doctor", "monitors": [
                {"name": "private-connector", "connected": True, "enabled": True,
                 "resolution": "1920x1080", "refresh_hz": 59.94},
                {"connected": True, "enabled": False},
                {"connected": False, "enabled": True}]})
        for item in ("Wayland", "Connected outputs: 2 reported", "Active outputs: 1 reported",
                     "Connected but inactive: 1 reported", "1920x1080 — 59.94 Hz"):
            self.assertIn(item, result)
        self.assertNotIn("private", result)

    def test_fallback_and_invalid_mode_are_qualified(self):
        result = review.summarize({"session_type": "wayland", "probe_available": True,
            "probe": "xrandr", "monitors": [{"connected": True, "enabled": True,
             "resolution": "<private>", "refresh_hz": float("nan")}]})
        self.assertIn("Unknown mode — Unknown refresh", result)
        self.assertIn("may report virtual outputs", result)
        self.assertNotIn("private", result)

    def test_summary_is_bounded_and_no_mirroring_claim(self):
        result = review.summarize({"probe_available": True, "probe": "kscreen-doctor",
            "monitors": [{"connected": True, "enabled": True}] * 12})
        self.assertIn("Active outputs: 12 reported", result)
        self.assertIn("Plus 4 more", result)
        self.assertNotIn("Active output 9:", result)
        self.assertIn("Mirroring, visible image, scaling and projector privacy: Not verified", result)

    def test_reuses_read_only_helper_and_fixed_routes(self):
        with patch.object(review, "collect_display", return_value={}) as collect:
            review.local_report()
            collect.assert_called_once_with()
        self.assertEqual([route for _, _, route in review.ACTIONS],
            [("systemsettings", "kcm_kscreen"), "display-controls",
             (review.OS_ID + "-jobs", "--page", "Display Diagnostics"),
             ("systemsettings", "kcm_notifications"), "meeting-review"])
