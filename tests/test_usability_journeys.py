"""Cross-feature navigation contracts, exercised in source and the packaged payload.

No native command, provider, service, disk mutation or real recovery is run.
PAKSA_USABILITY_USR and PAKSA_USABILITY_OS_ID select an extracted/installed
package tree in a fresh Python process.
"""
import ast
import configparser
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
USR = Path(os.environ.get("PAKSA_USABILITY_USR", ROOT / "overlay/usr"))
OS_ID = os.environ.get("PAKSA_USABILITY_OS_ID", "@OS_ID@")
LIB = USR / "lib" / OS_ID
AI = USR / "lib/paksa-ai"
CENTER = USR / "bin" / (OS_ID + "-center")
SOURCE = CENTER.read_text()
TREE = ast.parse(SOURCE)
sys.path[:0] = [str(LIB), str(AI)]
import catalogue
import desktop_experience as desktop
import folder_locations as folders
from system_assistant import TOPICS, system_guidance


def function(name, env):
    node = next(n for n in ast.walk(TREE) if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(CENTER), "exec"), env)
    return env[name]


def settings_rows(live=False):
    return [row for _key, _name, rows in desktop.section_rows(live=live) for row in rows]


def command_for(action):
    return list(action) if isinstance(action, tuple) else action


def exact_finder(live=False, available=lambda _: True):
    env = {"LIVE": live, "shutil": SimpleNamespace(which=available)}
    return function("found", env)


class JourneyContracts(unittest.TestCase):
    def test_all_visible_settings_labels_open_the_same_destination_from_search(self):
        for live in (False, True):
            found = exact_finder(live)
            for icon, title, description, action in settings_rows(live):
                with self.subTest(live=live, title=title):
                    # No diagnostic collection or app enumeration on an exact match.
                    self.assertEqual(found(None, "  " + title.upper().replace(" ", "  ") + "  "),
                                     [(icon, title, description, "Open", command_for(action))])

    def test_personal_settings_use_existing_catalogue_actions(self):
        entries = {row[1]: row[4] for row in catalogue.THINGS}
        expected = ("Wallpaper", "Text size", "Night light", "Keyboard and languages", "Mouse",
                    "Touchpad", "Language and region", "Date and time", "App permissions")
        routes = {row[1]: command_for(row[3]) for row in settings_rows()}
        for title in expected:
            with self.subTest(title=title):
                self.assertEqual(routes[title], entries[title])
                self.assertEqual(exact_finder()(None, title)[0][4], routes[title])
        self.assertEqual(routes["All system settings"], ["systemsettings"])
        self.assertEqual(len(desktop.SECTIONS), 9)

    def test_restart_reminder_is_not_restart_scheduler(self):
        found = exact_finder()
        self.assertEqual(found(None, "Restart reminder")[0][4], [OS_ID + "-jobs", "--page", "Reminders"])
        self.assertEqual(found(None, "Schedule a restart")[0][4], "restart-schedule")

    def test_exact_recycle_bin_and_native_file_explorer(self):
        found = exact_finder()
        self.assertEqual(found(None, "Recycle bin (Trash)")[0][4], ["dolphin", "trash:/"])
        self.assertEqual(found(None, "File Explorer")[0][4], ["dolphin"])
        self.assertEqual(found(None, "File Explorer Quick Access")[0][4], "file-quick-access")

    def test_live_installed_only_search_never_falls_back_to_an_operation(self):
        found = exact_finder(True)
        hidden = {row[1] for row in settings_rows()} - {row[1] for row in settings_rows(True)}
        self.assertEqual(hidden, {"Back up personal files", "System restore points", "Schedule a restart"})
        for title in hidden:
            with self.subTest(title=title):
                result, = found(None, title)
                self.assertEqual(result[1], title)
                self.assertIn("after installation", result[2])
                self.assertEqual(result[3:], (None, None))

    def test_missing_native_tool_has_no_launch_and_no_fuzzy_substitute(self):
        found = exact_finder(available=lambda _: False)
        for _icon, title, _description, action in settings_rows():
            if isinstance(action, tuple):
                result, = found(None, title)
                self.assertEqual(result[1], title)
                self.assertIn("not currently installed", result[2])
                self.assertEqual(result[3:], (None, None))

    def test_fuzzy_and_folder_navigation_still_work(self):
        env = {"LIVE": False, "HELPER": "/helper", "CHECKS": [], "WARN": "warn",
               "shutil": SimpleNamespace(which=lambda _: True)}
        env.update({key: Mock() for key in ("check_safe_dns", "check_usb", "check_camera",
                    "check_firewall", "check_power")})
        found = function("found", env)
        window = SimpleNamespace(others=[], results={})
        for query, title, command in (
            ("dark mode", "Dark or light colours", "display-controls"),
            ("prnter", "Add a printer", ["systemsettings", "kcm_printer_manager"]),
            ("Downloads", "Downloads folder", "folder:downloads"),
            ("open Desktop", "Desktop folder", "folder:desktop"),
        ):
            with self.subTest(query=query):
                rows = found(window, query)
                self.assertIn((title, command), [(row[1], row[4]) for row in rows[:2]])
        for query in ("", " ", "welcome to another application", "Schedule a restart; reboot",
                      "open /etc", None, 7, "x" * 201):
            self.assertIsNone(desktop.setting_search_result(query))

    def test_keyboard_enter_does_not_launch_mutation_or_unavailable_result(self):
        open_first = function("open_first", {})
        for action in (None, ["pkexec", "/helper", "firewall-on"], ["powerprofilesctl", "set", "performance"]):
            window = SimpleNamespace(first_hit=action, wait=Mock(), open_hit=Mock())
            window.wait.isActive.return_value = False
            open_first(window)
            window.open_hit.assert_not_called()
        window.first_hit = [OS_ID + "-jobs", "--page", "Reminders"]
        open_first(window)
        window.open_hit.assert_called_once_with(window.first_hit)

    def test_all_settings_own_targets_and_jobs_pages_are_packaged(self):
        jobs = "".join((LIB / (name + "_window.py")).read_text() for name in ("jobs", "checks"))
        pages = set(re.findall(r'addTab\([^\n]*?"([A-Z][\w &]+)"\)', jobs))
        for _icon, title, _description, action in settings_rows():
            with self.subTest(title=title):
                if isinstance(action, str):
                    self.assertIn('command == "' + action + '"', SOURCE)
                elif action[0].startswith(OS_ID + "-"):
                    self.assertTrue((USR / "bin" / action[0]).is_file())
                    if action[1:2] == ("--page",):
                        self.assertIn(action[2], pages)
                elif action[:1] == ("/usr/bin/python3",):
                    self.assertTrue((USR / action[1].removeprefix("/usr/")).is_file())
        for name in ("control_dialogs", "display_dialogs", "recovery_dialog", "recovery_media_dialog",
                     "startup_repair_dialog", "offline_recovery_dialog", "reset_recovery_dialog",
                     "file_explorer_dialog"):
            self.assertTrue((LIB / (name + ".py")).is_file(), name)
        self.assertTrue((AI / "folder_locations.py").is_file())

    def test_center_desktop_actions_reach_a_known_cli_route(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(USR / "share/applications" / (OS_ID + "-center.desktop"))
        actions = config["Desktop Entry"]["Actions"].strip(";").split(";")
        for key in actions:
            command = config["Desktop Action " + key]["Exec"].split()
            self.assertEqual(command[0], OS_ID + "-center")
            self.assertEqual(len(command), 2)
            route = command[1]
            self.assertIn(route, set(desktop.ROUTES) | {"--file-explorer", "--apps", "--speed", "--security"})
            self.assertTrue((USR / "bin" / command[0]).is_file())
            if route in desktop.ROUTES:
                self.assertEqual(desktop.requested_section([route]), desktop.ROUTES[route])
            else:
                self.assertIn('"' + route + '"', SOURCE)

    def test_system_assistant_guidance_target_resolves_in_packaged_apps(self):
        ai_source = (AI / "paksa_ai.py").read_text()
        ai_tree = ast.parse(ai_source)
        env = {"OS_ID": OS_ID}
        for node in ai_tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "LOCAL_APPS" for t in node.targets):
                exec(compile(ast.Module(body=[node], type_ignores=[]), str(AI / "paksa_ai.py"), "exec"), env)
        jobs = "".join((LIB / (name + "_window.py")).read_text() for name in ("jobs", "checks"))
        pages = set(re.findall(r'addTab\([^\n]*?"([A-Z][\w &]+)"\)', jobs))
        for title, aliases, _guidance, prompt in TOPICS.values():
            with self.subTest(title=title):
                self.assertIn(prompt, system_guidance("help with " + aliases[0]))
                args = env["LOCAL_APPS"][prompt.removeprefix("open ")]
                self.assertTrue((USR / "bin" / args[0]).is_file(), args)
                if args[0] == OS_ID + "-jobs":
                    self.assertEqual(args[1], "--page")
                    self.assertIn(args[2], pages)
                else:
                    self.assertEqual(args[0], OS_ID + "-center")
                    self.assertEqual(len(args), 2)
                    self.assertTrue(args[1] in desktop.ROUTES or args[1] in ("--startup-repair", "--security"))
        self.assertEqual(env["LOCAL_APPS"]["file quick access"], [OS_ID + "-center", "--file-explorer"])


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtCore import QSettings, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
except ImportError:
    if os.environ.get("PAKSA_REQUIRE_QT") == "1":
        raise
    QApplication = None


@unittest.skipUnless(QApplication is not None, "PyQt6 is required for real widget journeys")
class WidgetJourneys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        module = runpy.run_path(str(CENTER), run_name="_paksa_center_usability")
        cls.center_class = module["Center"]
        cls.env = cls.center_class.__init__.__globals__

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.native = Mock()
        self.native.startDetached.return_value = (True, 42)
        # Do not start any actual diagnostic worker or invoke a native tool.
        for method in ("refresh", "show_attacks", "show_applications", "find_faults"):
            p = patch.object(self.center_class, method)
            p.start()
            self.addCleanup(p.stop)
        globals_patch = patch.dict(self.env, {
            "LIVE": False,
            "shutil": SimpleNamespace(which=lambda _: True),
            "QSettings": lambda *_: QSettings(str(Path(temp.name) / "center.ini"), QSettings.Format.IniFormat),
            "QProcess": self.native,
        })
        globals_patch.start()
        self.addCleanup(globals_patch.stop)
        self.window = self.center_class()
        self.window.others = []
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.wait.stop()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def search(self, title):
        self.window.search.setText(title)
        self.window.wait.stop()
        self.window.show_hits()
        self.app.processEvents()

    def test_settings_card_click_and_search_enter_use_same_native_target(self):
        self.window.open_at({"section": "updates"})
        self.assertEqual(self.window.tabs.currentIndex(), self.env["SETTINGS_TAB"])
        self.assertEqual(self.window.settings_filter.currentData(), "updates")
        cards = self.window.settings_area.widget().findChildren(self.env["Card"])
        reminder = next(card for card in cards if card.title.text() == "Restart reminder")
        self.assertEqual(reminder.button.accessibleName(), "Open: Restart reminder")
        reminder.button.click()
        expected = (OS_ID + "-jobs", ["--page", "Reminders"])
        self.native.startDetached.assert_called_once_with(*expected)
        self.native.reset_mock()
        self.search("Restart reminder")
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_called_once_with(*expected)

    def test_settings_filter_and_category_are_safe_and_reversible(self):
        from PyQt6.QtWidgets import QLabel
        self.window.open_at({"section": ""})
        query = self.window.settings_query
        def visible_cards():
            return {card.title.text(): card for card in
                    self.window.settings_area.widget().findChildren(self.env["Card"])}
        query.setText("trackpad")
        self.app.processEvents()
        self.assertEqual(set(visible_cards()), {"Touchpad"})
        self.native.startDetached.assert_not_called()
        QTest.keyClick(query, Qt.Key.Key_Return)
        self.native.startDetached.assert_not_called()
        visible_cards()["Touchpad"].button.click()
        self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_touchpad"])
        self.native.reset_mock()
        self.window.settings_filter.setCurrentIndex(self.window.settings_filter.findData("recovery"))
        self.app.processEvents()
        self.assertFalse(visible_cards())
        self.assertTrue(any("No settings match" in label.text() for label in
                            self.window.settings_area.widget().findChildren(QLabel)))
        self.window.open_at({"section": "personal"})
        self.assertEqual(query.text(), "")
        self.assertEqual(set(visible_cards()), {"Keyboard and languages", "Mouse", "Touchpad",
                                                "Language and region", "Date and time"})
        self.native.startDetached.assert_not_called()

    def test_favorites_pin_reopen_filter_unpin_and_preserve_native_route(self):
        from PyQt6.QtWidgets import QLabel
        def cards(window):
            return {card.title.text(): card for card in
                    window.settings_area.widget().findChildren(self.env["Card"])}
        self.window.open_at({"section": "favorites"})
        self.assertTrue(any("No favorites" in label.text() for label in
                            self.window.settings_area.widget().findChildren(QLabel)))
        self.window.open_at({"section": "personal"})
        touchpad = cards(self.window)["Touchpad"]
        self.assertEqual(touchpad.pin_button.accessibleName(), "Add to favorites: Touchpad")
        touchpad.pin_button.setFocus()
        QTest.keyClick(touchpad.pin_button, Qt.Key.Key_Space)
        self.assertEqual(touchpad.pin_button.text(), "Unpin")
        self.assertEqual(touchpad.pin_button.accessibleName(), "Remove from favorites: Touchpad")
        self.native.startDetached.assert_not_called()
        self.window.settings.sync()
        reopened = self.center_class()
        try:
            reopened.launch("favorite-settings")
            self.assertEqual(reopened.settings_filter.currentData(), "favorites")
            self.assertEqual(set(cards(reopened)), {"Touchpad"})
            reopened.settings_query.setText("trackpad")
            self.assertEqual(set(cards(reopened)), {"Touchpad"})
            reopened.settings_query.setText("wallpaper")
            self.assertFalse(cards(reopened))
            reopened.settings_query.clear()
            cards(reopened)["Touchpad"].button.click()
            self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_touchpad"])
            self.native.reset_mock()
            cards(reopened)["Touchpad"].pin_button.click()
            self.app.processEvents()
            self.assertFalse(cards(reopened))
            self.native.startDetached.assert_not_called()
            reopened.settings.sync()
            self.window.settings.sync()
            self.window.launch("favorite-settings")
            self.assertFalse(cards(self.window))
        finally:
            reopened.wait.stop()
            reopened.close()
            reopened.deleteLater()

    def test_favorites_hide_installed_only_and_unavailable_actions(self):
        self.window.settings.setValue(desktop.FAVORITES_KEY,
                                      '["Schedule a restart", "Wallpaper", "sh", "Wallpaper"]')
        self.env["LIVE"] = True
        self.env["shutil"].which = lambda _: False
        self.window.launch("favorite-settings")
        cards = self.window.settings_area.widget().findChildren(self.env["Card"])
        self.assertEqual([card.title.text() for card in cards], ["Wallpaper"])
        self.assertTrue(cards[0].button.isHidden())
        self.assertEqual(cards[0].pin_button.text(), "Unpin")
        self.native.startDetached.assert_not_called()

    def test_app_store_status_filters_management_and_diagnostics(self):
        from PyQt6.QtWidgets import QPushButton, QLabel
        window = self.window
        window.application_entries = [
            dict(package_id="fixture-one", name="Photo editor", summary="Edit images", category="graphics"),
            dict(package_id="fixture-two", name="Video editor", summary="Edit videos", category="graphics"),
            dict(package_id="fixture-three", name="Map reader", summary="View maps", category="education"),
            dict(package_id="fixture-four", name="Music player", summary="Play audio", category="audio"),
        ]
        window.application_states = {"fixture-one": "Installed", "fixture-two": "Not installed", "fixture-three": "Needs attention"}
        window.application_ready = True
        window.application_filter.addItem("Graphics", "graphics")
        window.application_filter.addItem("Education", "education")
        window.tabs.setCurrentIndex(self.env["APPLICATIONS_TAB"])
        window.filter_applications()
        def cards():
            return {card.title.text(): card for card in window.application_area.widget().findChildren(self.env["Card"])}
        self.assertEqual({title: card.button.text() for title, card in cards().items()},
                         {"Photo editor": "Manage", "Video editor": "Find", "Map reader": "Review", "Music player": "Review"})
        self.assertIn("Status unavailable", cards()["Music player"].text.text())
        category = window.application_filter
        category.setCurrentIndex(category.findData("graphics"))
        self.assertEqual(set(cards()), {"Photo editor", "Video editor"})
        category.setCurrentIndex(0)
        status = window.application_status_filter
        status.setCurrentIndex(status.findData("Installed"))
        self.assertEqual(set(cards()), {"Photo editor"})
        window.app_search.setText("video")
        self.assertFalse(cards())
        window.app_search.clear()
        cards()["Photo editor"].button.click()
        self.native.startDetached.assert_called_once_with("plasma-discover", ["--search", "Photo editor"])
        self.native.reset_mock()
        status.setCurrentIndex(status.findData("Needs attention"))
        self.assertIn("Software diagnostics", cards()["Map reader"].text.text())
        diagnostic = next(b for b in window.findChildren(QPushButton) if b.text() == "Software diagnostics")
        diagnostic.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Software Diagnostics"])
        self.native.reset_mock()
        self.center_class.show_applications.reset_mock()
        window.application_refresh.click()
        self.center_class.show_applications.assert_called_once()
        window.application_ready = False
        window.filter_applications()
        self.assertFalse(cards())
        self.assertTrue(any("Checking local" in label.text() for label in window.application_area.widget().findChildren(QLabel)))
        window.application_error = "Catalogue unavailable."
        window.filter_applications()
        self.assertTrue(any("Refresh status" in label.text() for label in window.application_area.widget().findChildren(QLabel)))
        self.native.startDetached.assert_not_called()

    def test_first_steps_reviews_resume_and_navigation_never_marks_complete(self):
        from PyQt6.QtWidgets import QCheckBox, QLabel, QPushButton
        window = self.window
        window.first_steps()
        self.app.processEvents()
        dialog = window.steps_window
        def check_for(title):
            return next(c for c in window.steps_window.findChildren(QCheckBox)
                        if c.accessibleName() == "Reviewed: " + title)
        def button_for(title):
            return next(b for b in window.steps_window.findChildren(QPushButton)
                        if b.accessibleName() == "Open: " + title)
        def progress_is(text):
            self.assertTrue(any(label.text() == text for label in window.steps_window.findChildren(QLabel)))
        progress_is("0 of 8 steps reviewed")
        check = check_for("Language, keyboard and time")
        check.setFocus()
        QTest.keyClick(check, Qt.Key.Key_Space)
        progress_is("1 of 8 steps reviewed")
        self.assertEqual(desktop.setup_reviewed(window.settings.value(desktop.SETUP_KEY, "", str)), ("language",))
        self.native.startDetached.assert_not_called()
        dialog.close()
        self.app.processEvents()
        window.first_steps()
        self.assertTrue(check_for("Language, keyboard and time").isChecked())
        button_for("Language, keyboard and time").click()
        self.assertEqual(window.settings_filter.currentData(), "personal")
        self.assertIsNone(window.steps_window)
        window.first_steps()
        self.assertFalse(check_for("Move files from another computer").isChecked())
        with patch.object(window, "file_explorer") as explorer:
            button_for("Move files from another computer").click()
            explorer.assert_called_once_with()
        window.first_steps()
        self.assertFalse(check_for("Move files from another computer").isChecked())
        check_for("Language, keyboard and time").click()
        progress_is("0 of 8 steps reviewed")
        window.steps_window.close()
        self.native.startDetached.assert_not_called()

    def test_privacy_review_uses_cached_results_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        index = self.env["CHECKS"].index(self.env["check_firewall"])
        w.results[index] = (self.env["WARN"], "Firewall status unavailable", "fixture", None, None)
        self.search("Privacy review")
        self.assertEqual(w.first_hit, "privacy-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.privacy_window
        self.assertIn("Firewall: Firewall status unavailable", w.privacy_status.text())
        self.assertIn("Guard: Not checked", w.privacy_status.text())
        self.native.startDetached.assert_not_called()
        action = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Open: Application permissions")
        action.click()
        self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_app-permissions"])
        self.native.reset_mock()
        action = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Open: Guard events")
        action.click()
        self.assertIsNone(w.privacy_window)
        self.assertEqual(w.tabs.currentIndex(), self.env["ATTACKS_TAB"])
        self.native.startDetached.assert_not_called()

    def test_guard_partial_feed_never_displays_all_clear(self):
        from PyQt6.QtWidgets import QLabel
        w = self.window
        render = function("show_attacks", self.env)
        with patch.dict(self.env, {"guard_event_review": lambda: ([], "unavailable")}), patch.object(w, "_probe_status"), patch.object(w, "show_overview"):
            render(w)
            self.assertEqual(w.attack_feed_status, "unavailable")
            labels = w.attacks_area.widget().findChildren(QLabel)
            self.assertTrue(any("missing or incomplete" in label.text() for label in labels))
            self.assertFalse(any("All quiet" in label.text() for label in labels))
        self.native.startDetached.assert_not_called()

    def test_privacy_review_missing_native_tool_has_no_action(self):
        from PyQt6.QtWidgets import QPushButton, QLabel
        w = self.window
        self.env["LIVE"] = True
        self.env["shutil"].which = lambda _: False
        w.launch("privacy-review")
        dialog = w.privacy_window
        self.assertTrue(any("Live media" in label.text() for label in dialog.findChildren(QLabel)))
        action = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Unavailable: Application permissions")
        self.assertFalse(action.isEnabled())
        action.click()
        self.native.startDetached.assert_not_called()
        dialog.close()

    def test_presentation_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Projectors and multiple screens")
        self.assertEqual(w.first_hit, "presentation-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.presentation_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Troubleshoot a missing screen")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Display Diagnostics"])
        dialog.close()
        self.assertIsNone(w.presentation_window)

    def test_presentation_check_is_explicit_and_unavailable_routes_disabled(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["shutil"].which = lambda _: False
        w.launch("presentation-review")
        dialog = w.presentation_window
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Unavailable: Arrange or mirror screens")
        self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.presentation_check.click()
            self.assertFalse(w.presentation_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Mirroring, visible image, scaling and projector privacy: Not verified")
            self.assertTrue(w.presentation_check.isEnabled())
            self.assertIn("Not verified", w.presentation_status.text())
            w.presentation_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._presentation_task)
        self.native.startDetached.assert_not_called()

    def test_meeting_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Audio and meeting readiness")
        self.assertEqual(w.first_hit, "meeting-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.meeting_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Audio diagnostics")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Audio Diagnostics"])
        dialog.close()
        self.assertIsNone(w.meeting_window)

    def test_meeting_check_is_explicit_and_unavailable_routes_disabled(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["shutil"].which = lambda _: False
        w.launch("meeting-review")
        dialog = w.meeting_window
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Unavailable: Sound settings")
        self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.meeting_check.click()
            self.assertFalse(w.meeting_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Sound playback, recording, camera and call quality: Not tested")
            self.assertTrue(w.meeting_check.isEnabled())
            self.assertIn("Not tested", w.meeting_status.text())
            w.meeting_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._meeting_task)
        self.native.startDetached.assert_not_called()

    def test_power_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Battery and sleep overview")
        self.assertEqual(w.first_hit, "power-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.power_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Battery diagnostics")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Battery & Power"])
        dialog.close()
        self.assertIsNone(w.power_window)

    def test_power_check_is_explicit_and_missing_tool_disabled(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["shutil"].which = lambda _: False
        w.launch("power-review")
        dialog = w.power_window
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Unavailable: Power and sleep settings")
        self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.power_check.click()
            self.assertFalse(w.power_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Battery run time and sleep/resume success: Not tested")
            self.assertTrue(w.power_check.isEnabled())
            self.assertIn("Not tested", w.power_status.text())
            w.power_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._power_task)
        self.native.startDetached.assert_not_called()

    def test_health_review_cached_report_copy_and_route(self):
        from PyQt6.QtWidgets import QApplication, QPushButton
        w = self.window
        self.search("System health and diagnostics")
        self.assertEqual(w.first_hit, "health-review")
        w.results[self.env["CHECKS"].index(self.env["check_memory"])] = ("security-medium", "PRIVATE", "PRIVATE", None, None)
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.health_window
        self.native.startDetached.assert_not_called()
        self.assertIn("Memory: Needs review", w.health_status.text())
        self.assertNotIn("PRIVATE", w.health_status.text())
        w.health_copy.click()
        self.assertEqual(QApplication.clipboard().text(), w.health_status.text())
        button = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Open: Hardware and storage health")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Hardware Diagnostics"])
        dialog.close()
        self.assertIsNone(w.health_window)

    def test_health_review_disables_refresh_while_busy_and_missing_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["LIVE"] = True
        self.env["shutil"].which = lambda _: False
        w.checker = Mock()
        w.checker.isRunning.return_value = True
        w.launch("health-review")
        dialog = w.health_window
        self.assertIn("Live session only", w.health_status.text())
        self.assertIn("earlier pass", w.health_status.text())
        self.assertFalse(w.health_refresh.isEnabled())
        button = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Unavailable: Hardware and storage health")
        self.assertFalse(button.isEnabled())
        w.checker.isRunning.return_value = False
        w.update_health_review()
        self.assertTrue(w.health_refresh.isEnabled())
        dialog.close()
        w.checker = None
        self.native.startDetached.assert_not_called()

    def test_identity_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Accounts and identity overview")
        self.assertEqual(w.first_hit, "identity-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.identity_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Manage local accounts")
        button.click()
        self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_users"])
        dialog.close()
        self.assertIsNone(w.identity_window)

    def test_identity_check_is_explicit_and_live_disables_account_mutations(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["LIVE"] = True
        w.launch("identity-review")
        dialog = w.identity_window
        for title in ("Manage local accounts", "Set up screen locking", "Use a work account", "Manage family accounts"):
            button = next(b for b in dialog.findChildren(QPushButton)
                          if b.accessibleName() == "After installation: " + title)
            self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.identity_check.click()
            self.assertFalse(w.identity_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Managed policy record: Unavailable")
            self.assertTrue(w.identity_check.isEnabled())
            self.assertIn("Unavailable", w.identity_status.text())
            w.identity_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._identity_task)
        self.native.startDetached.assert_not_called()

    def test_maintenance_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Update and maintenance overview")
        self.assertEqual(w.first_hit, "maintenance-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.maintenance_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Investigate failed installations")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Software Diagnostics"])
        dialog.close()
        self.assertIsNone(w.maintenance_window)

    def test_maintenance_check_is_explicit_and_live_disables_updates_and_restart(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["LIVE"] = True
        w.launch("maintenance-review")
        dialog = w.maintenance_window
        for title in ("Check and install updates", "Review automatic security updates", "Schedule a restart", "Set a restart reminder"):
            button = next(b for b in dialog.findChildren(QPushButton)
                          if b.accessibleName() == "After installation: " + title)
            self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.maintenance_check.click()
            self.assertFalse(w.maintenance_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Current APT history: Unavailable")
            self.assertTrue(w.maintenance_check.isEnabled())
            self.assertIn("Unavailable", w.maintenance_status.text())
            w.maintenance_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._maintenance_task)
        self.native.startDetached.assert_not_called()

    def test_storage_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Storage and backup")
        self.assertEqual(w.first_hit, "storage-review")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.storage_window
        self.native.startDetached.assert_not_called()
        button = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "Open: Find large files and duplicates")
        button.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Storage Analyzer"])
        dialog.close()
        self.assertIsNone(w.storage_window)

    def test_storage_check_is_explicit_and_live_disables_backup(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.env["LIVE"] = True
        w.launch("storage-review")
        dialog = w.storage_window
        for title in ("Back up personal files", "System restore points"):
            button = next(b for b in dialog.findChildren(QPushButton)
                          if b.accessibleName() == "After installation: " + title)
            self.assertFalse(button.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.storage_check.click()
            self.assertFalse(w.storage_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("System filesystem: Unavailable")
            self.assertTrue(w.storage_check.isEnabled())
            self.assertIn("Unavailable", w.storage_status.text())
            w.storage_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._storage_task)
        self.native.startDetached.assert_not_called()

    def test_printing_guide_search_and_explicit_routes(self):
        w = self.window
        self.search("Printing and scanning")
        self.assertEqual(w.first_hit, "printing-guide")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.printing_window
        self.native.startDetached.assert_not_called()
        w.printing_choice.setCurrentIndex(w.printing_choice.findData("scan"))
        self.native.startDetached.assert_not_called()
        w.printing_open.click()
        self.native.startDetached.assert_called_once_with("skanlite", [])
        self.native.reset_mock()
        w.printing_choice.setCurrentIndex(w.printing_choice.findData("repair"))
        w.printing_open.click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Device Doctor"])
        dialog.close()
        self.assertIsNone(w.printing_window)

    def test_printing_readiness_explicit_and_missing_tool(self):
        w = self.window
        self.env["shutil"].which = lambda _: False
        w.launch("printing-guide")
        dialog = w.printing_window
        w.printing_choice.setCurrentIndex(w.printing_choice.findData("scan"))
        self.assertFalse(w.printing_open.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.printing_check.click()
            self.assertFalse(w.printing_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Printer, queue and scanner readiness: Not tested")
            self.assertTrue(w.printing_check.isEnabled())
            self.assertIn("Not tested", w.printing_status.text())
            w.printing_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._printing_task)
        self.native.startDetached.assert_not_called()

    def test_connectivity_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Network and connectivity")
        self.assertEqual(w.first_hit, "connectivity-guide")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.connectivity_window
        self.native.startDetached.assert_not_called()
        def button(name):
            return next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == name)
        button("Open: Internet and DNS troubleshooting").click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Network Diagnostics"])
        self.native.reset_mock()
        dialog.close()
        self.assertIsNone(w.connectivity_window)

    def test_connectivity_check_is_explicit_and_missing_tools_are_disabled(self):
        from PyQt6.QtWidgets import QPushButton, QLabel
        w = self.window
        self.env["LIVE"] = True
        self.env["shutil"].which = lambda _: False
        w.launch("connectivity-guide")
        dialog = w.connectivity_window
        self.assertTrue(any("Live media" in label.text() for label in dialog.findChildren(QLabel)))
        network = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Unavailable: Wi-Fi, Ethernet and VPN")
        self.assertFalse(network.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.connectivity_check.click()
            self.assertFalse(w.connectivity_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Internet reachability: Not tested")
            self.assertTrue(w.connectivity_check.isEnabled())
            self.assertIn("Not tested", w.connectivity_status.text())
            w.connectivity_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._connectivity_task)
        self.native.startDetached.assert_not_called()

    def test_gaming_guide_search_and_explicit_routes(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("Performance and gaming")
        self.assertEqual(w.first_hit, "gaming-guide")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.gaming_window
        self.native.startDetached.assert_not_called()
        def button(name):
            return next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == name)
        button("Open: Steam").click()
        self.native.startDetached.assert_called_once_with("plasma-discover", ["--search", "Steam"])
        self.native.reset_mock()
        button("Open: Performance monitor").click()
        self.native.startDetached.assert_called_once_with(OS_ID + "-jobs", ["--page", "Performance"])
        self.native.reset_mock()
        dialog.close()
        self.assertIsNone(w.gaming_window)

    def test_gaming_check_is_explicit_and_missing_tools_are_disabled(self):
        from PyQt6.QtWidgets import QPushButton, QLabel
        w = self.window
        self.env["LIVE"] = True
        self.env["shutil"].which = lambda _: False
        w.launch("gaming-guide")
        dialog = w.gaming_window
        self.assertTrue(any("Live media" in label.text() for label in dialog.findChildren(QLabel)))
        steam = next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "Unavailable: Steam")
        self.assertFalse(steam.isEnabled())
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.gaming_check.click()
            self.assertFalse(w.gaming_check.isEnabled())
            callback = task.done.connect.call_args.args[0]
            callback("Thermal sensors: Unavailable")
            self.assertTrue(w.gaming_check.isEnabled())
            self.assertIn("Unavailable", w.gaming_status.text())
            w.gaming_check.click()
            callback = task.done.connect.call_args.args[0]
            dialog.close()
            callback(None)
            self.assertIsNone(w._gaming_task)
        self.native.startDetached.assert_not_called()

    def test_compatibility_guide_explicit_routes_and_missing_tools(self):
        w = self.window
        self.search("Run Windows apps")
        self.assertEqual(w.first_hit, "compatibility-guide")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.compatibility_window
        self.assertIsNotNone(dialog)
        self.native.startDetached.assert_not_called()
        w.compatibility_choice.setCurrentIndex(w.compatibility_choice.findData("spreadsheets"))
        self.native.startDetached.assert_not_called()
        w.compatibility_open.click()
        self.native.startDetached.assert_called_once_with("localc", [])
        self.native.reset_mock()
        w.compatibility_find.click()
        self.native.startDetached.assert_called_once_with("plasma-discover", ["--search", "LibreOffice Calc"])
        self.native.reset_mock()
        w.compatibility_bottles.click()
        self.native.startDetached.assert_called_once_with("xdg-open", ["appstream://com.usebottles.bottles"])
        self.native.reset_mock()
        self.env["shutil"].which = lambda _: False
        w.compatibility_choice.setCurrentIndex(w.compatibility_choice.findData("video"))
        self.assertFalse(w.compatibility_open.isEnabled())
        self.assertFalse(w.compatibility_find.isEnabled())
        self.native.startDetached.assert_not_called()
        dialog.close()
        self.assertIsNone(w.compatibility_window)

    def test_compatibility_inventory_is_explicit_and_handles_closed_dialog(self):
        w = self.window
        w.launch("compatibility-guide")
        with patch.dict(self.env, {"Task": Mock()}) as env:
            task = env["Task"].return_value
            env["Task"].assert_not_called()
            w.compatibility_check.click()
            env["Task"].assert_called_once()
            task.start.assert_called_once()
            self.assertFalse(w.compatibility_check.isEnabled())
            w.compatibility_check.click()
            env["Task"].assert_called_once()
            callback = task.done.connect.call_args.args[0]
            callback("Wine: Found on PATH")
            self.assertIn("does not establish", w.compatibility_status.text())
            self.assertTrue(w.compatibility_check.isEnabled())
            w.compatibility_check.click()
            callback = task.done.connect.call_args.args[0]
            w.compatibility_window.close()
            callback(None)
            self.assertIsNone(w._compatibility_task)
        self.native.startDetached.assert_not_called()

    def test_compatibility_guide_live_mode_does_not_launch_or_probe(self):
        from PyQt6.QtWidgets import QLabel
        self.env["LIVE"] = True
        self.window.launch("compatibility-guide")
        w = self.window
        self.assertTrue(any("live media" in label.text() for label in w.compatibility_window.findChildren(QLabel)))
        self.assertIn("not checked", w.compatibility_status.text())
        self.assertIsNone(getattr(w, "_compatibility_task", None))
        self.native.startDetached.assert_not_called()
        w.compatibility_window.close()

    def test_urdu_search_opens_only_explicit_native_destination(self):
        self.search("اردو کی بورڈ")
        self.native.startDetached.assert_not_called()
        self.assertEqual(self.window.first_hit, ["systemsettings", "kcm_keyboard"])
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_keyboard"])
        self.native.reset_mock()
        self.window.open_at({"section": "personal"})
        self.window.settings_query.setText("اردو کی بورڈ")
        cards = self.window.settings_area.widget().findChildren(self.env["Card"])
        self.assertEqual([card.title.text() for card in cards], ["Keyboard and languages"])
        self.native.startDetached.assert_not_called()

    def test_accessibility_guide_language_switch_and_explicit_route(self):
        from PyQt6.QtWidgets import QPushButton
        w = self.window
        self.search("رسائی اور زبان کی رہنمائی")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        dialog = w.accessibility_window
        self.assertIsNotNone(dialog)
        self.assertEqual(w.guide_body.layoutDirection(), Qt.LayoutDirection.LeftToRight)
        w.guide_language.setCurrentIndex(1)
        self.assertEqual(w.guide_body.layoutDirection(), Qt.LayoutDirection.RightToLeft)
        self.native.startDetached.assert_not_called()
        action = next(b for b in dialog.findChildren(QPushButton)
                      if b.accessibleName() == "کھولیں: کی بورڈ اور زبانیں")
        action.click()
        self.native.startDetached.assert_called_once_with("systemsettings", ["kcm_keyboard"])
        self.native.reset_mock()
        w.guide_language.setCurrentIndex(0)
        self.assertEqual(w.guide_body.layoutDirection(), Qt.LayoutDirection.LeftToRight)
        self.native.startDetached.assert_not_called()
        dialog.close()
        self.assertIsNone(w.accessibility_window)

    def test_phone_guide_requires_explicit_confirmation_and_never_auto_pairs(self):
        from PyQt6.QtWidgets import QMessageBox
        window = self.window
        actual = self.env["os"].path.exists
        with patch.object(self.env["os"].path, "exists", side_effect=lambda path: False if path == self.env["PHONE"] else actual(path)):
            self.search("Phone integration and file sharing")
            QTest.keyClick(window.search, Qt.Key.Key_Return)
            self.assertIsNotNone(window.phone_window)
            self.native.assert_not_called()
            self.native.startDetached.assert_not_called()
            self.assertIn("No Paksa phone-sharing permission", window.phone_status.text())
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as ask:
                window.phone_allow.click()
                self.assertEqual(ask.call_args.args[-1], QMessageBox.StandardButton.No)
                self.native.assert_not_called()
            window.phone_manage.click()
            self.native.startDetached.assert_called_once_with("kdeconnect-app", [])
            self.native.reset_mock()
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                window.phone_allow.click()
            process = self.native.return_value
            process.start.assert_called_once_with("pkexec", [self.env["HELPER"], "phone-on"])
            self.assertFalse(window.phone_allow.isEnabled())
            self.assertFalse(window.phone_revoke.isEnabled())
            self.native.startDetached.assert_not_called()
            with patch.object(QMessageBox, "warning") as warning:
                process.finished.connect.call_args.args[0](1, None)
                warning.assert_called_once()
            self.assertTrue(window.phone_revoke.isEnabled())
            self.assertIsNone(window._phone_process)
            window.phone_window.close()

    def test_phone_guide_missing_native_tool_and_revoke_remain_safe(self):
        from PyQt6.QtWidgets import QMessageBox
        window = self.window
        self.env["shutil"].which = lambda _: False
        window.launch("phone")
        self.assertFalse(window.phone_manage.isEnabled())
        self.assertFalse(window.phone_allow.isEnabled())
        self.assertTrue(window.phone_revoke.isEnabled())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            window.phone_revoke.click()
        process = self.native.return_value
        process.start.assert_called_once_with("pkexec", [self.env["HELPER"], "phone-off"])
        self.native.startDetached.assert_not_called()
        with patch.object(QMessageBox, "warning"):
            process.finished.connect.call_args.args[0](1, None)
        window.phone_window.close()

    def test_actual_search_renders_unavailable_and_enter_does_nothing(self):
        self.env["LIVE"] = True
        self.search("Schedule a restart")
        card = next(card for card in self.window.hits.widget().findChildren(self.env["Card"])
                    if card.title.text() == "Schedule a restart")
        self.assertTrue(card.button.isHidden())
        self.assertIn("after installation", card.text.text())
        self.assertIsNone(self.window.first_hit)
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_not_called()
        self.env["LIVE"] = False
        self.env["shutil"].which = lambda _: False
        self.search("Recycle bin (Trash)")
        self.assertIsNone(self.window.first_hit)
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_not_called()

    def test_real_search_dolphin_folder_and_cancelled_quick_access(self):
        import file_explorer_dialog
        actual = file_explorer_dialog.FileExplorer
        def dialog(parent, desktop=False, live=False):
            return actual(parent, desktop=desktop, live=live, lookup=lambda _: "/home/fixture/My documents",
                          available=lambda _: True)
        self.search("Downloads")
        with patch.object(folders, "_qt_location", return_value="/home/fixture/ڈاؤن لوڈ #1"):
            QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_called_once_with(
            "dolphin", ["file://" + quote("/home/fixture/ڈاؤن لوڈ #1")])
        self.native.reset_mock()
        self.search("File Explorer Quick Access")
        with patch.object(file_explorer_dialog, "FileExplorer", side_effect=dialog), \
             patch.object(actual, "exec", lambda self: self.reject()):
            QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.native.startDetached.assert_not_called()
        self.assertIsNone(self.window._file_explorer_dialog)

    def test_all_recovery_settings_open_the_correct_internal_dialog_without_native_launch(self):
        # Route to each actual dialog class; construction/exec is mocked because
        # these dialogs can start asynchronous probes in the constructor.
        from importlib import import_module
        routes = (
            ("Recovery Center", "recovery_dialog", "RecoveryCenter"),
            ("Secure Startup Repair", "startup_repair_dialog", "StartupRepair"),
            ("Guided Offline Recovery", "offline_recovery_dialog", "OfflineRecovery"),
            ("Secure System Reset and Rollback", "reset_recovery_dialog", "ResetRecovery"),
            ("Create recovery USB", "recovery_media_dialog", "RecoveryMedia"),
        )
        for live in (False, True):
            self.env["LIVE"] = live
            for label, module, cls in routes:
                with self.subTest(live=live, label=label):
                    self.search(label)
                    instance = Mock(target=None)
                    with patch.object(import_module(module), cls, return_value=instance) as opener:
                        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
                        opener.assert_called_once_with(self.window, live=live)
                        instance.exec.assert_called_once()
                    self.native.startDetached.assert_not_called()


@unittest.skipUnless(QApplication is not None, "PyQt6 is required for responsive layout checks")
class ResponsiveLayouts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show(self, widget, width, height, points):
        from PyQt6.QtGui import QFont
        font = QFont(widget.font())
        font.setPointSize(points)
        widget.setFont(font)
        widget.resize(width, height)
        widget.show()
        for _ in range(4):
            QApplication.processEvents()

    def assert_readable(self, widget):
        from PyQt6.QtWidgets import QLabel, QScrollArea
        for label in widget.findChildren(QLabel):
            if label.isVisible() and label.text() and label.wordWrap():
                self.assertGreaterEqual(label.height() + 2, label.heightForWidth(label.width()), label.text())
        for area in widget.findChildren(QScrollArea):
            self.assertEqual(area.horizontalScrollBar().maximum(), 0)

    def ai_class(self, name, **extra):
        # Exercise the actual Qt class without loading provider/network code,
        # desktop secrets or any model. The packaged source is used in the ISO.
        from PyQt6 import QtCore, QtWidgets
        node = next(n for n in ast.parse((AI / "paksa_ai.py").read_text()).body
                    if isinstance(n, ast.ClassDef) and n.name == name)
        env = {**vars(QtCore), **vars(QtWidgets), **extra}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(AI / "paksa_ai.py"), "exec"), env)
        return env[name]

    def test_launcher_grids_keep_long_labels_and_icons_at_normal_and_large_text(self):
        import look
        from PyQt6.QtGui import QIcon, QPixmap
        from PyQt6.QtWidgets import QWidget
        host = QWidget()
        self.addCleanup(host.close)
        host.setStyleSheet(look.style(look.colours(host.palette())))
        grid = look.Cards(100, 10, 4)
        host.setLayout(grid)
        pixmap = QPixmap(28, 28)
        pixmap.fill(Qt.GlobalColor.blue)
        tiles = [look.Tile(QIcon(pixmap), title) for title in
                 ("Everything of mine", "Make a spreadsheet", "Computer settings", "Documents")]
        for tile in tiles:
            grid.addWidget(tile)
        for points in (10, 14):
            for width in (450, 680, 900):
                with self.subTest(points=points, width=width):
                    self.show(host, width, 400, points)
                    for i, tile in enumerate(tiles):
                        self.assertGreaterEqual(tile.width() + 1, tile.minimumSizeHint().width(), tile.text())
                        self.assertGreaterEqual(tile.height() + 1, tile.minimumSizeHint().height(), tile.text())
                        self.assertTrue(host.rect().contains(tile.geometry()))
                        for other in tiles[:i]:
                            self.assertFalse(tile.geometry().intersects(other.geometry()))

    def test_prompt_has_two_visible_lines_and_grows_without_squeezing(self):
        prompt = self.ai_class("PromptEdit")()
        self.addCleanup(prompt.close)
        for points in (10, 14):
            self.show(prompt, 350, 90, points)
            prompt.setPlainText("")
            prompt.grow()
            QApplication.processEvents()
            self.assertGreaterEqual(prompt.viewport().height(), 2 * prompt.fontMetrics().lineSpacing())
            short = prompt.height()
            prompt.setPlainText("\n".join(["hello"] * 6))
            prompt.grow()
            QApplication.processEvents()
            self.assertGreater(prompt.height(), short)
            self.assertGreaterEqual(prompt.height(), prompt.minimumSizeHint().height())

    def test_ai_settings_wrap_recommendation_and_keep_actions_visible(self):
        from PyQt6.QtWidgets import QDialogButtonBox
        with tempfile.TemporaryDirectory() as temp:
            settings = QSettings(str(Path(temp) / "ai.ini"), QSettings.Format.IniFormat)
            cls = self.ai_class("SettingsDialog", QSettings=lambda *_: settings,
                                DEFAULT_MODEL="example", KEYRING_USERNAME="fixture",
                                saved_secret=lambda _: "", recommend_local_model=lambda: "a local model for this computer")
            dialog = cls()
            try:
                for points in (10, 14):
                    self.show(dialog, 580, 420, points)
                    self.assert_readable(dialog)
                    button = dialog.refresh_models_button
                    self.assertGreaterEqual(button.height() + 1, button.minimumSizeHint().height())
                    self.assertGreaterEqual(button.width() + 1, button.minimumSizeHint().width())
                    self.assertTrue(dialog.findChild(QDialogButtonBox).isVisible())
            finally:
                dialog.close()

    def test_ai_privacy_description_reflows_after_resize_and_application_font_change(self):
        from PyQt6.QtCore import QEvent, QPoint
        from PyQt6.QtGui import QFont
        from PyQt6.QtWidgets import QLabel, QDialogButtonBox, QScrollArea
        original_font = QFont(self.app.font())
        self.addCleanup(self.app.setFont, original_font)
        with tempfile.TemporaryDirectory() as temp:
            settings = QSettings(str(Path(temp) / "ai.ini"), QSettings.Format.IniFormat)
            cls = self.ai_class("SettingsDialog", QSettings=lambda *_: settings,
                                DEFAULT_MODEL="example", KEYRING_USERNAME="fixture",
                                saved_secret=lambda _: "", recommend_local_model=lambda: "a local model for this computer")
            dialog = cls()
            try:
                self.app.setFont(QFont("Inter", 10))
                dialog.show()
                note = next(label for label in dialog.findChildren(QLabel)
                            if label.text().startswith("The private AI needs no account"))
                area = dialog.findChild(QScrollArea)
                buttons = dialog.findChild(QDialogButtonBox)
                def settle():
                    for _ in range(8):
                        self.app.sendPostedEvents(None, QEvent.Type.LayoutRequest)
                        self.app.processEvents()
                # Match the installed scanner's application-level font change
                # and 1.4x resize; also exercise short windows and shrinking back.
                heights = []
                widths = []
                for points, width, height in ((10, 580, 450), (14, 812, 630),
                                               (14, 520, 320), (14, 812, 630),
                                               (10, 580, 450)):
                    with self.subTest(points=points, width=width, height=height):
                        self.app.setFont(QFont("Inter", points))
                        settle()
                        dialog.resize(width, height)
                        settle()
                        self.assert_readable(dialog)
                        # Measure an independent, unconstrained QLabel as well.
                        # The production label's explicit minimum can influence
                        # Qt's heightForWidth result and mask a stale constraint.
                        reference = QLabel(note.text())
                        reference.setWordWrap(True)
                        reference.setFont(note.font())
                        required = reference.heightForWidth(note.width())
                        self.assertGreater(required, 0)
                        self.assertGreaterEqual(note.height(), required)
                        self.assertEqual(note.heightForWidth(note.width()), required)
                        heights.append(required)
                        widths.append(note.width())
                        self.assertEqual(note.minimumHeight(), required)
                        self.assertEqual(dialog.size().width(), width)
                        self.assertEqual(dialog.size().height(), height)
                        self.assertFalse(area.isAncestorOf(buttons))
                        self.assertTrue(buttons.isVisible())
                        self.assertTrue(dialog.rect().contains(buttons.geometry()))
                        # On a short screen the bottom of the privacy text
                        # must remain reachable using vertical scrolling.
                        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
                        settle()
                        bottom = note.mapTo(area.viewport(), QPoint(0, note.height() - 1)).y()
                        self.assertLess(bottom, area.viewport().height())
                        self.assertGreaterEqual(bottom, 0)
                        area.verticalScrollBar().setValue(0)
                self.assertGreater(heights[2], heights[1])
                self.assertEqual(widths[1], widths[3], (widths, heights))
                self.assertEqual(widths[0], widths[4], (widths, heights))
                self.assertEqual(heights[1], heights[3], (widths, heights))
                self.assertEqual(heights[0], heights[4], (widths, heights))
            finally:
                dialog.close()

    def test_reset_guidance_remains_readable_and_scrollable_on_small_screens(self):
        from PyQt6.QtWidgets import QLabel, QScrollArea
        import reset_recovery_dialog as recovery
        with patch.object(recovery.ResetRecovery, "refresh"):
            for live in (False, True):
                dialog = recovery.ResetRecovery(None, live=live)
                try:
                    for points in (10, 14):
                        self.show(dialog, 710, 524, points)
                        self.assertLessEqual(dialog.height(), 524)
                        self.assert_readable(dialog)
                        post = next(label for label in dialog.findChildren(QLabel) if label.text() == recovery.POST_RECOVERY)
                        area = next(area for area in dialog.findChildren(QScrollArea) if area.widget().isAncestorOf(post))
                        area.ensureWidgetVisible(post, 0, 0)
                        QApplication.processEvents()
                        from PyQt6.QtCore import QPoint, QRect
                        post_rect = QRect(post.mapTo(area.viewport(), QPoint(0, 0)), post.size())
                        self.assertTrue(area.viewport().rect().intersects(post_rect))
                        self.assertTrue(dialog.buttons.isVisible())
                        self.assertFalse(area.isAncestorOf(dialog.buttons))
                        self.assertIsNone(dialog.target)
                finally:
                    dialog.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)

