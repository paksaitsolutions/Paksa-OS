"""Security statuses are conservative and fixed privacy routes never mutate policy."""
import ast
import pathlib
import sys
import unittest
from unittest.mock import Mock
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/usr/lib/@OS_ID@"))
import privacy_review as P

class PrivacyReviewTests(unittest.TestCase):
    def test_unknown_service_and_config_are_not_off_or_on(self):
        for raw in ("", "unknown", "activating", "deactivating", "not-found", None):
            self.assertEqual(P.service_state(raw), "unknown")
        for config, status in (("", "active"), ("# ENABLED=yes", "active"),
                               ("ENABLED=yes\nENABLED=no", "active"), ("ENABLED=yes", "")):
            self.assertEqual(P.firewall_state(config, status), "unknown")
        self.assertEqual(P.firewall_state("ENABLED=yes\n", "active"), "active")
        self.assertEqual(P.firewall_state("ENABLED=no", "active"), "inactive")
        self.assertEqual(P.firewall_state("ENABLED=yes", "inactive"), "inactive")

    def test_secure_boot_missing_or_malformed_is_unknown(self):
        self.assertEqual(P.secure_boot_state(False, None), "not-uefi")
        for data in (None, b"", b"\x01", b"\x00" * 6, b"\x00" * 4 + b"\x02"):
            self.assertEqual(P.secure_boot_state(True, data), "unknown")
        self.assertEqual(P.secure_boot_state(True, b"\x00" * 5), "inactive")
        self.assertEqual(P.secure_boot_state(True, b"\x00" * 4 + b"\x01"), "active")

    def test_guard_event_feed_distinguishes_unknown_empty_partial(self):
        import json
        for raw in ("", "not json", "{}", None, "x" * (4 * 1024 * 1024 + 1)):
            self.assertEqual(P.parse_guard_events(raw), ([], "unavailable"))
        self.assertEqual(P.parse_guard_events("[]"), ([], "complete"))
        event = {"id": 1, "time": 1, "level": "warning", "title": "fixture", "text": "fixture", "frozen": [], "decided": None}
        self.assertEqual(P.parse_guard_events(json.dumps([event, {"id": 2}])), ([event], "partial"))
        bad = {**event, "time": 10 ** 100}
        self.assertEqual(P.parse_guard_events(json.dumps([bad])), ([], "partial"))

    def test_unknown_firewall_and_guard_never_offer_privileged_repair(self):
        source = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        env = {"GOOD": "good", "WARN": "warn", "INFO": "info", "HELPER": "/helper", "OS_ID": "@OS_ID@",
               "read": Mock(return_value=""), "run": Mock(return_value="")}
        for name in ("check_firewall", "check_guard", "check_isolation"):
            node = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == name)
            exec(compile(ast.Module(body=[node], type_ignores=[]), "<center>", "exec"), env)
            result = env[name]()
            self.assertIn("unavailable", result[1])
            self.assertFalse(isinstance(result[4], list) and result[4][0] == "pkexec")

    def test_routes_review_existing_tools_only(self):
        for title, detail, action in P.ROUTES:
            self.assertTrue(title and detail)
            if isinstance(action, str):
                self.assertIn(action, ("security", "attacks", "phone"))
            else:
                self.assertIn(action[0], ("systemsettings", "/usr/bin/python3", P.OS_ID + "-safe-banking"))

if __name__ == "__main__":
    unittest.main()
