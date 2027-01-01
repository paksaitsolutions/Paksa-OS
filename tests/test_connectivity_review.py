"""Regression tests for the local-only connectivity guide."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import connectivity_review as review


class ConnectivityReviewTests(unittest.TestCase):
    def test_missing_state_is_unknown(self):
        result = review.summarize({}, {}, {}, {}, {})
        self.assertEqual(result.count("Unknown"), 6)
        self.assertIn("Internet reachability: Not tested", result)

    def test_counts_and_no_sensitive_names(self):
        devices = {"status": "ok", "devices": [
            {"type": "wifi", "state": "connected", "device": "secret-interface", "connection": "secret-ssid"},
            {"type": "ethernet", "state": "disconnected", "connection": "secret-profile"},
            {"type": "loopback", "state": "connected"}]}
        enabled = {"status": "ok", "enabled": True}
        result = review.summarize(devices, enabled,
                                  {"status": "ok", "hard_blocked": True, "soft_blocked": True},
                                  enabled, {"status": "active", "active": ["secret-vpn"]})
        self.assertIn("Wi-Fi: 1 connected / 1 detected", result)
        self.assertIn("Ethernet: 0 connected / 1 detected", result)
        self.assertIn("Hardware blocked", result)
        self.assertIn("VPN: Active connection reported", result)
        self.assertNotIn("secret", result)

    def test_local_report_calls_only_local_helpers(self):
        with patch.object(review, "diagnostics") as d:
            d.active_devices.return_value = {"status": "ok", "devices": []}
            d.active_connections.return_value = {"status": "ok", "connections": []}
            d.networking_status.return_value = {"status": "ok", "enabled": False}
            d.wifi_radio_status.return_value = {"status": "ok", "soft_blocked": True, "hard_blocked": False}
            d.wifi_power_status.return_value = {"status": "ok", "enabled": False}
            d.vpn_status.return_value = {"status": "inactive"}
            result = review.local_report()
            self.assertEqual([call[0] for call in d.mock_calls],
                             ["active_devices", "active_connections", "networking_status",
                              "wifi_radio_status", "wifi_power_status", "vpn_status"])
            self.assertIn("Networking: Disabled", result)
            self.assertIn("Software blocked", result)
            self.assertIn("Internet reachability: Not tested", result)

    def test_routes_are_fixed(self):
        self.assertEqual([action for _, _, action in review.ACTIONS],
                         [("systemsettings", "kcm_networkmanagement"), "quick-controls",
                          (f"{review.OS_ID}-jobs", "--page", "Network Diagnostics"),
                          ("systemsettings",), "phone", "privacy-review"])


if __name__ == "__main__":
    unittest.main()

