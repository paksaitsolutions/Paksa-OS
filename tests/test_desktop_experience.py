"""Regression contracts for the original Paksa desktop experience."""
import ast
import configparser
import json
import pathlib
import runpy
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "overlay/usr"
MODULE_PATH = OVERLAY / "lib/@OS_ID@/desktop_experience.py"
CENTER = (OVERLAY / "bin/@OS_ID@-center").read_text()
M = SimpleNamespace(**{k: v for k, v in runpy.run_path(str(MODULE_PATH)).items() if not k.startswith("__")})


class DesktopExperienceTests(unittest.TestCase):
    def test_urdu_search_and_safe_aliases(self):
        self.assertEqual(M.normalize_setting_query("  كِی  بورڈ "), "کی بورڈ")
        all_titles = {row[1] for _, _, rows in M.SECTIONS for row in rows}
        seen = set()
        for title, aliases in M.URDU_ALIASES.items():
            self.assertIn(title, all_titles)
            expected = M.setting_search_result(title)
            for alias in aliases:
                normalized = M.normalize_setting_query(alias)
                self.assertNotIn(normalized, seen)
                seen.add(normalized)
                self.assertEqual(M.setting_search_result(alias), expected)
        self.assertIsNone(M.setting_search_result("اردو کی بورڈ; reboot"))
        self.assertIsNone(M.setting_search_result("ک" * 201))
        self.assertIsNone(M.setting_search_result("بیک اپ", live=True)[4])
        self.assertIsNone(M.setting_search_result("اردو کی بورڈ", available=lambda _: False)[4])
        rows = M.filter_section_rows("personal", query="اردو کی بورڈ")
        self.assertEqual([row[1] for _, _, group in rows for row in group], ["Keyboard and languages"])
        self.assertEqual(M.filter_section_rows("recovery", live=True, query="بیک اپ"), ())

    def test_route_allowlist(self):
        self.assertEqual(M.ROUTES, {"--settings": "", "--devices": "network", "--updates": "updates",
                                    "--recovery": "recovery", "--notifications": "apps", "--files": "files"})
        for flag, section in M.ROUTES.items():
            self.assertEqual(M.requested_section(["--unknown", flag]), section)
            self.assertTrue(M.section_rows(section))
        self.assertIsNone(M.requested_section(["--security", "--unknown", "--settings=network"]))
        self.assertIsNone(M.requested_section([]))

    def test_categories_and_actions(self):
        self.assertEqual(len(M.SECTIONS), 9)
        self.assertEqual(len(M.SECTION_IDS), len(M.SECTIONS))
        titles = set()
        for key, name, actions in M.SECTIONS:
            self.assertTrue(name and actions)
            self.assertEqual(M.section_rows(key), ((key, name, actions),))
            for icon, title, description, action in actions:
                self.assertTrue(icon and title and description)
                self.assertNotIn(title, titles)
                titles.add(title)
                if isinstance(action, str):
                    self.assertIn('command == "' + action + '"', CENTER)
                else:
                    self.assertIsInstance(action, tuple)
                    self.assertTrue(all(isinstance(arg, str) and arg for arg in action))
                    self.assertNotIn(action[0], {"sudo", "pkexec", "sh", "bash", "reboot", "systemctl"})
        for invalid in ("unknown", "../", None, [], 6):
            self.assertEqual(M.section_rows(invalid), ())

    def test_filter_only_returns_existing_visible_rows(self):
        def titles(query, section="", live=False):
            return {row[1] for _, _, rows in M.filter_section_rows(section, live, query) for row in rows}
        self.assertIn("Keyboard and languages", titles("typing urdu"))
        self.assertIn("Touchpad", titles("trackpad"))
        self.assertIn("Night light", titles("blue light"))
        self.assertIn("Date and time", titles("TIMEZONE"))
        self.assertIn("Wallpaper", titles("background picture", "desktop"))
        self.assertEqual(titles("trackpad", "recovery"), set())
        self.assertNotIn("Schedule a restart", titles("schedule restart", live=True))
        self.assertEqual(titles("nonsense123"), set())
        self.assertEqual(titles(""), {row[1] for _, _, rows in M.section_rows() for row in rows})
        self.assertEqual(M.filter_section_rows(query=None), ())
        self.assertEqual(M.filter_section_rows(query="x" * 201), ())

    def test_favorites_accept_only_known_titles_and_keep_live_restrictions(self):
        raw = json.dumps(["Wallpaper", "Wallpaper", "Schedule a restart", "unknown", ["sh"], 3])
        self.assertEqual(M.favorite_titles(raw), ("Wallpaper", "Schedule a restart"))
        for malformed in ("", "{", "null", '"Wallpaper"', "x" * 16385, None):
            self.assertEqual(M.favorite_titles(malformed), ())
        def titles(live=False, query=""):
            return {r[1] for _, _, rows in M.filter_section_rows("favorites", live, query, raw) for r in rows}
        self.assertEqual(titles(), {"Wallpaper", "Schedule a restart"})
        self.assertEqual(titles(True), {"Wallpaper"})
        self.assertEqual(titles(query="background picture"), {"Wallpaper"})
        self.assertEqual(titles(query="trackpad"), set())
        updated, pinned = M.toggle_favorite(raw, "Wallpaper")
        self.assertFalse(pinned)
        self.assertEqual(M.favorite_titles(updated), ("Schedule a restart",))
        updated, pinned = M.toggle_favorite(updated, "Touchpad")
        self.assertTrue(pinned)
        self.assertEqual(M.favorite_titles(updated), ("Schedule a restart", "Touchpad"))
        for title in ("unknown", "Back up personal files", "Schedule a restart"):
            unchanged, pinned = M.toggle_favorite(updated, title, live=True)
            self.assertFalse(pinned)
            self.assertEqual(M.favorite_titles(unchanged), M.favorite_titles(updated))

    def test_live_recovery_and_restart(self):
        installed = [r[1] for _, _, rows in M.section_rows("recovery") for r in rows]
        live = [r[1] for _, _, rows in M.section_rows("recovery", live=True) for r in rows]
        self.assertIn("Back up personal files", installed)
        self.assertIn("System restore points", installed)
        self.assertEqual(live, ["Recovery Center", "Secure Startup Repair", "Guided Offline Recovery", "Secure System Reset and Rollback", "Create recovery USB", "Check and repair"])
        self.assertIn("required", M.reboot_message(True))
        self.assertIn("No restart", M.reboot_message(False))
        self.assertIn("live session", M.reboot_message(True, live=True))

    def test_desktop_launchers(self):
        c = configparser.ConfigParser(interpolation=None)
        c.read(OVERLAY / "share/applications/@OS_ID@-center.desktop")
        actions = c["Desktop Entry"]["Actions"].strip(";").split(";")
        for name in actions:
            command = c["Desktop Action " + name]["Exec"].split()
            self.assertEqual(command[0], "@OS_ID@-center")
            self.assertIn(command[1], set(M.ROUTES) | {"--apps", "--security", "--speed", "--file-explorer"})
        self.assertEqual(len(actions), 10)
        c = configparser.ConfigParser(interpolation=None)
        c.read(OVERLAY / "share/applications/@OS_ID@-settings.desktop")
        self.assertEqual(c["Desktop Entry"]["Exec"], "@OS_ID@-center --settings")

    def test_real_navigation_method_with_mock_window(self):
        tree = ast.parse(CENTER)
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "open_at")
        namespace = {"HOME_TAB": 0, "SETTINGS_TAB": 6, "SECURITY_TAB": 2}
        with patch.dict(sys.modules, {"desktop_experience": M}):
            exec(compile(ast.Module(body=[method], type_ignores=[]), "center", "exec"), namespace)
            window = MagicMock()
            for section in M.ROUTES.values():
                namespace["open_at"](window, {"section": section, "page": None})
                window.settings_filter.findData.assert_called_with(section)
                window.tabs.setCurrentIndex.assert_called_with(6)
            window.reset_mock()
            namespace["open_at"](window, {"section": ["network"], "page": True})
            window.tabs.setCurrentIndex.assert_not_called()
            namespace["open_at"](window, {"page": 1})
            window.tabs.setCurrentIndex.assert_called_with(1)

    def test_phone_permission_review_is_honest_and_allowlisted(self):
        for configured in (True, False):
            for available in (True, False):
                summary = M.phone_permission_summary(configured, available)
                self.assertIn("not a check of firewall activity or device pairing", summary)
                self.assertEqual("not currently available" in summary, not available)
                self.assertEqual(summary.startswith("No Paksa"), not configured)
        self.assertEqual(M.phone_permission_action(True), "phone-on")
        self.assertEqual(M.phone_permission_action(False), "phone-off")
        for invalid in (0, 1, None, "phone-on", [], {}):
            self.assertIsNone(M.phone_permission_action(invalid))
        found = M.filter_section_rows("network", query="android clipboard")
        self.assertEqual([row[3] for _, _, rows in found for row in rows], ["phone"])

    def test_setup_review_markers_are_bounded_and_routes_allowlisted(self):
        ids = [task[0] for task in M.SETUP_TASKS]
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(set(ids)), len(ids))
        for key, title, description, route in M.SETUP_TASKS:
            self.assertTrue(title and description)
            self.assertTrue(route in M.SECTION_IDS or route in {"file-quick-access", "apps", "compatibility-guide"})
        raw = '["backup", "migration", "migration", "unknown", 2, ["apps"]]'
        self.assertEqual(M.setup_reviewed(raw), ("migration", "backup"))
        for invalid in (None, "null", "{}", "{", "x" * 4097):
            self.assertEqual(M.setup_reviewed(invalid), ())
        value = M.set_setup_reviewed(raw, "language", True)
        self.assertEqual(M.setup_reviewed(value), ("language", "migration", "backup"))
        self.assertEqual(M.setup_reviewed(M.set_setup_reviewed(value, "migration", False)), ("language", "backup"))
        self.assertEqual(M.setup_reviewed(M.set_setup_reviewed(value, "unknown", True)), M.setup_reviewed(value))
        self.assertEqual(M.setup_reviewed(M.set_setup_reviewed(value, "apps", "yes")), M.setup_reviewed(value))

    def test_welcome_store_and_settings_connected(self):
        ast.parse(CENTER)
        self.assertIn('self.tabs.addTab(self.settings_page()', CENTER)
        self.assertIn('self.refresh_settings() if page == SETTINGS_TAB', CENTER)
        self.assertIn('self.app_search.textChanged.connect(self.filter_applications)', CENTER)
        self.assertIn('["plasma-discover", "--mode", "update"]', CENTER)
        self.assertIn('for key, title, description, route in SETUP_TASKS', CENTER)
        self.assertIn('self.open_at({"section": route})', CENTER)
        self.assertIn('self.launch(route)', CENTER)


if __name__ == "__main__":
    unittest.main()
