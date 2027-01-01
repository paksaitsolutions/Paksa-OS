"""Regressions for non-recording meeting readiness."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import meeting_review as review


class MeetingReviewTests(unittest.TestCase):
    def test_missing_data_is_unknown_and_no_quality_claim(self):
        result = review.summarize({})
        self.assertEqual(result.count("Unknown"), 5)
        self.assertIn("call quality: Not tested", result)

    def test_device_counts_and_default_presence_without_identifiers(self):
        result = review.summarize({"server_available": True,
            "sinks": {"available": True, "devices": [{"name": "private-output"}]},
            "sources": {"available": True, "devices": [{"name": "private-mic"}]},
            "default_sink": "private-output", "default_source": "missing-private",
            "sink_volume": {"available": True, "level_percent": 45, "muted": False},
            "source_volume": {"available": True, "level_percent": 0, "muted": True}})
        for expected in ("Responded", "Output devices: 1 reported; default reported",
                         "Input devices: 1 reported; default not confirmed",
                         "45% — Not muted", "0% — Muted"):
            self.assertIn(expected, result)
        self.assertNotIn("private", result)

    def test_invalid_readings_and_unknown_mute(self):
        result = review.summarize({"server_available": False,
            "sinks": {"available": True, "devices": []},
            "sink_volume": {"available": True, "level_percent": -1, "muted": None}})
        self.assertIn("Did not respond", result)
        self.assertIn("0 reported; default not confirmed", result)
        self.assertIn("Unknown level — Mute unknown", result)

    def test_only_existing_read_only_helper_and_fixed_routes(self):
        with patch.object(review, "collect_audio", return_value={}) as collect:
            review.local_report()
            collect.assert_called_once_with()
        self.assertEqual([route for _, _, route in review.ACTIONS],
                         [("systemsettings", "kcm_pulseaudio"),
                          (review.OS_ID + "-jobs", "--page", "Audio Diagnostics"),
                          ("systemsettings", "kcm_bluetooth"), "privacy-review",
                          ("systemsettings", "kcm_app-permissions"), "connectivity-guide"])


if __name__ == "__main__":
    unittest.main()
