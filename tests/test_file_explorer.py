"""Native File Explorer Quick Access, configured folder resolution and AI consent."""
import ast
import configparser
import json
import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
AI = ROOT / "overlay/usr/lib/paksa-ai"
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
CENTER = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
sys.path.insert(0, str(AI))
sys.path.insert(0, str(LIB))
import folder_locations as folders
import catalogue
import desktop_experience
from local_assistance import explain_local_error, interpret_local_request
from test_system_assistant import assistant_namespace, fake_window

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = GUI = None
else:
    import file_explorer_dialog as GUI


class FolderResolutionTests(unittest.TestCase):
    def setUp(self):
        self.locations = {
            "HomeLocation": "/home/example",
            "DesktopLocation": "/home/example/ڈیسک ٹاپ",
            "DocumentsLocation": "/home/example/My documents",
            "DownloadLocation": "/media/storage/ڈاؤن لوڈ #1",
            "PicturesLocation": "/home/example",
            "MusicLocation": "",
            "MoviesLocation": "/home/example/Films",
        }

    def test_seven_fixed_locations_use_native_resolver_not_english_paths(self):
        lookup = Mock(side_effect=self.locations.get)
        rows = folders.folder_rows(lookup)
        self.assertEqual(len(rows), 7)
        observed = {key: path for key, _, _, path in rows}
        self.assertEqual(observed["desktop"], self.locations["DesktopLocation"])
        self.assertEqual(observed["downloads"], self.locations["DownloadLocation"])
        self.assertEqual(observed["pictures"], observed["home"])
        self.assertIsNone(observed["music"])
        self.assertEqual(lookup.call_count, 7)

    def test_invalid_keys_never_call_provider(self):
        lookup = Mock()
        for key in ("../../etc", "--new-window", "file:///tmp", "Downloads", "", [], None):
            self.assertIsNone(folders.resolve_folder(key, lookup))
            self.assertIsNone(folders.folder_command(key, lookup))
        lookup.assert_not_called()

    def test_nonlocal_malformed_or_unavailable_locations_fail_closed(self):
        for path in ("", None, [], 3, "relative/path", "https://example.org",
                     "//server/share", "/tmp/a\nnext", "/tmp/a\0b", "/tmp/" + "x"*4096):
            self.assertIsNone(folders.resolve_folder("downloads", lambda _: path), repr(path))
            self.assertIsNone(folders.folder_command("downloads", lambda _: path))
        for err in (OSError("missing"), RuntimeError("unavailable"), ImportError("no Qt")):
            self.assertIsNone(folders.resolve_folder("desktop", Mock(side_effect=err)))

    def test_file_url_encodes_literal_name_without_extra_arguments(self):
        name = "/home/example/ڈاؤن لوڈ #1?x=1% ; $(not a command)"
        command = folders.folder_command("downloads", lambda _: name)
        self.assertEqual(command[0], "dolphin")
        self.assertEqual(len(command), 2)
        url = urlsplit(command[1])
        self.assertEqual((url.scheme, url.netloc, url.query, url.fragment), ("file", "", "", ""))
        self.assertEqual(unquote(url.path), name)

    def test_resolution_does_not_check_contents_or_create_paths(self):
        with patch("os.stat", side_effect=AssertionError("No file investigation")),                 patch("os.scandir", side_effect=AssertionError("No scan")),                 patch("os.mkdir", side_effect=AssertionError("No creation")):
            self.assertEqual(folders.resolve_folder("downloads", lambda _: "/nonexistent/configured"),
                             "/nonexistent/configured")
            self.assertEqual(folders.folder_command("desktop", lambda _: "/nonexistent/desktop"),
                             ("dolphin", "file:///nonexistent/desktop"))

    def test_search_shortcuts_are_exact_labels_not_path_or_general_queries(self):
        for query, key in (("Downloads", "downloads"), ("Open my Documents folder", "documents"),
                           ("home folder", "home"), ("go to Desktop", "desktop"), ("music", "music")):
            row = folders.folder_search_result(query)
            self.assertEqual(row[4], "folder:" + key)
            self.assertEqual(row[3], "Open")
        for query in ("Desktop", "Home", "file:///tmp", "downloads; reboot",
                      "find documents named report", "downloads and music", "", None, "x"*101):
            self.assertIsNone(folders.folder_search_result(query), repr(query))

    def test_approval_contains_only_fixed_label_not_user_path(self):
        for key, label, _, _ in folders.FOLDERS:
            approval = folders.folder_approval(label)
            self.assertEqual(approval["action_id"], "folder.open")
            self.assertEqual(approval["title"], "Open " + label)
            self.assertIn("No files are created, moved or deleted", approval["impact"])
        for bad in (None, [], "/tmp", "Downloads; reboot"):
            self.assertIsNone(folders.folder_approval(bad))


class NativeIntegrationTests(unittest.TestCase):
    def test_existing_settings_and_catalogue_link_to_new_hub(self):
        for live in (False, True):
            files = desktop_experience.section_rows("files", live)[0][2]
            desktop = desktop_experience.section_rows("desktop", live)[0][2]
            self.assertIn("file-quick-access", [row[3] for row in files])
            self.assertIn("desktop-guide", [row[3] for row in desktop])
            self.assertIn(("dolphin",), [row[3] for row in files])
            self.assertIn(("dolphin", "trash:/"), [row[3] for row in files])
        self.assertEqual(catalogue.find("File Explorer Quick Access")[0][4], "file-quick-access")
        self.assertEqual(catalogue.find("Desktop guide")[0][4], "desktop-guide")
        self.assertIn('("folder-favorites", "Quick Access", "file-quick-access")', CENTER)
        self.assertEqual(next(task[3] for task in desktop_experience.SETUP_TASKS if task[0] == "migration"), "file-quick-access")
        self.assertIn('self.launch(route)', CENTER)

    def test_center_search_and_handoff_resolve_only_allowlisted_folder(self):
        method = next(n for n in ast.walk(ast.parse(CENTER)) if isinstance(n, ast.FunctionDef) and n.name == "launch")
        env = {"OS_NAME": "Paksa", "QMessageBox": Mock()}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "center", "exec"), env)
        window = SimpleNamespace(launch=Mock())
        with patch.object(folders, "folder_command", side_effect=lambda key: folders.resolve_folder(key, lambda _: "/home/test") and ("dolphin", "file:///home/test")):
            env["launch"](window, "folder:downloads")
            window.launch.assert_called_once_with(["dolphin", "file:///home/test"])
            window.launch.reset_mock()
            env["launch"](window, "folder:../../etc")
            window.launch.assert_not_called()
            env["QMessageBox"].information.assert_called_once()
        self.assertIn("shortcut = folder_search_result(text)", CENTER)
        self.assertIn("rows.insert(0, shortcut)", CENTER)

    def test_launcher_and_single_instance_route(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(ROOT / "overlay/usr/share/applications/@OS_ID@-center.desktop")
        self.assertIn("QuickAccess;", config["Desktop Entry"]["Actions"])
        self.assertEqual(config["Desktop Action QuickAccess"]["Exec"], "@OS_ID@-center --file-explorer")
        self.assertIn('"file_explorer": "--file-explorer" in sys.argv', CENTER)
        method = next(n for n in ast.walk(ast.parse(CENTER)) if isinstance(n, ast.FunctionDef) and n.name == "open_at")
        parent = MagicMock()
        timer = Mock()
        env = {"QTimer": timer, "HOME_TAB": 0, "SETTINGS_TAB": 6, "SECURITY_TAB": 2}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "center", "exec"), env)
        for request in ({"file_explorer": "true"}, {"file_explorer": 1}, {"file_explorer": False}):
            env["open_at"](parent, request)
        timer.singleShot.assert_not_called()
        env["open_at"](parent, {"file_explorer": True})
        timer.singleShot.assert_called_once()
        timer.singleShot.call_args.args[1]()
        parent.launch.assert_called_once_with("file-quick-access")

    def test_center_handoff_accepts_only_selected_dialog_target_and_reuses_dialog(self):
        method = next(n for n in ast.walk(ast.parse(CENTER)) if isinstance(n, ast.FunctionDef) and n.name == "file_explorer")
        env = {"LIVE": True}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "center", "exec"), env)
        window = SimpleNamespace(_file_explorer_dialog=None, launch=Mock())
        dialog = Mock(target=None)
        ui = Mock(return_value=dialog)
        with patch.dict(sys.modules, {"file_explorer_dialog": SimpleNamespace(FileExplorer=ui)}):
            env["file_explorer"](window)
            ui.assert_called_once_with(window, desktop=False, live=True)
            window.launch.assert_not_called()
            dialog.target = ["dolphin", "file:///home/test"]
            env["file_explorer"](window, desktop=True)
            window.launch.assert_called_once_with(dialog.target)
            self.assertIsNone(window._file_explorer_dialog)
            window._file_explorer_dialog = dialog
            env["file_explorer"](window, desktop=True)
            dialog.select_page.assert_called_once_with(True)
            dialog.raise_.assert_called_once()
            self.assertEqual(ui.call_count, 2)


class AIFolderTests(unittest.TestCase):
    def setUp(self):
        self.env = assistant_namespace()
        self.env.update(folder_approval=folders.folder_approval,
                        folder_command=Mock(side_effect=lambda key: folders.folder_command(key, lambda _: "/home/actual/Localized #1")),
                        explain_local_error=explain_local_error)

    def test_home_and_configured_folder_requests_remain_explicit_intents(self):
        self.assertEqual(interpret_local_request("open my Home"), {"kind": "folder", "folder": "Home"})
        self.assertEqual(interpret_local_request("please open Downloads"), {"kind": "folder", "folder": "Downloads"})
        self.assertNotEqual(interpret_local_request("open Downloads; rm -rf /"), {"kind": "folder", "folder": "Downloads"})

    def test_without_approval_no_path_resolution_or_launch(self):
        handled, reply = self.env["handle_local_command"]("open my Downloads")
        self.assertTrue(handled)
        self.assertIn("approval", reply)
        self.env["folder_command"].assert_not_called()
        self.env["subprocess"].Popen.assert_not_called()

    def test_decline_folder_request_has_no_side_effects(self):
        self.env["approve_local_action_request"].return_value = False
        window = fake_window("open my Downloads")
        self.env["send_message"](window)
        request = self.env["approve_local_action_request"].call_args.args[1]
        self.assertEqual(request["action_id"], "folder.open")
        self.env["folder_command"].assert_not_called()
        self.env["subprocess"].Popen.assert_not_called()
        self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "declined")

    def test_approved_request_opens_configured_location_and_stays_local(self):
        window = fake_window("open my Downloads")
        self.env["send_message"](window)
        self.env["folder_command"].assert_called_once_with("downloads")
        args = self.env["subprocess"].Popen.call_args.args[0]
        self.assertEqual(args, ["/usr/bin/dolphin", "file:///home/actual/Localized%20%231"])
        self.assertNotIn("shell", self.env["subprocess"].Popen.call_args.kwargs)
        self.assertIn("Unverified", window.messages[-1]["content"])
        self.assertEqual(self.env["for_the_cloud"](window.messages), [])
        self.assertNotIn("/home/actual", str(self.env["_record_local_action_event"].call_args_list))

    def test_missing_location_or_dolphin_reports_failure(self):
        self.env["folder_command"].side_effect = None
        self.env["folder_command"].return_value = None
        window = fake_window("open Downloads")
        self.env["send_message"](window)
        self.assertIn("unavailable", window.messages[-1]["content"])
        self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "failed")
        self.env["subprocess"].Popen.assert_not_called()
        self.env["folder_command"].return_value = ("dolphin", "file:///home/actual")
        self.env["shutil"].which.side_effect = None
        self.env["shutil"].which.return_value = None
        window = fake_window("open Downloads")
        self.env["send_message"](window)
        self.assertIn("Dolphin is not installed", window.messages[-1]["content"])
        self.env["subprocess"].Popen.assert_not_called()

    def test_quick_access_uses_existing_app_approval(self):
        window = fake_window("open file quick access")
        self.env["send_message"](window)
        self.assertEqual(self.env["approve_local_action_request"].call_args.args[1]["action_id"], "app.launch")
        self.assertEqual(self.env["subprocess"].Popen.call_args.args[0], ["/usr/bin/paksa-center", "--file-explorer"])
        self.assertIn("Unverified", window.messages[-1]["content"])


@unittest.skipUnless(GUI is not None, "PyQt6 is required for offscreen widget tests")
class QuickAccessWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.locations = {item[3]: "/home/test/" + item[1] for item in folders.FOLDERS}
        self.locations["HomeLocation"] = "/home/test"
        self.locations["DownloadLocation"] = "/home/test/Localized Downloads"
        self.available = {"dolphin", "@OS_ID@-jobs", "systemsettings"}

    def dialog(self, **options):
        view = GUI.FileExplorer(lookup=self.locations.get, available=lambda name: name in self.available, **options)
        self.addCleanup(view.deleteLater)
        return view

    def test_native_qt_resolver_reads_localized_xdg_configuration(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            config = home / ".config"
            config.mkdir(parents=True)
            (home / "Localized Downloads").mkdir()
            (home / "دستاویزات").mkdir()
            (config / "user-dirs.dirs").write_text(
                'XDG_DOWNLOAD_DIR="$HOME/Localized Downloads"\n'
                'XDG_DOCUMENTS_DIR="$HOME/دستاویزات"\n'
                'XDG_DESKTOP_DIR="$HOME"\n', encoding="utf-8")
            env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(config), PYTHONPATH=str(AI))
            completed = subprocess.run([sys.executable, "-c",
                "import json; from folder_locations import resolve_folder; "
                "print(json.dumps([resolve_folder(x) for x in ('home','downloads','documents','desktop')]))"],
                env=env, capture_output=True, text=True, check=True, timeout=15)
            self.assertEqual(json.loads(completed.stdout),
                             [str(home), str(home / "Localized Downloads"), str(home / "دستاویزات"), str(home)])

    def test_click_hands_off_exactly_one_reviewed_folder(self):
        view = self.dialog()
        self.assertEqual(len(view.folder_buttons), 7)
        self.assertIn("Localized Downloads", view.folder_labels["downloads"].text())
        view.folder_buttons["downloads"].click()
        self.assertEqual(view.target, ["dolphin", "file:///home/test/Localized%20Downloads"])
        self.assertEqual(view.result(), QDialog.DialogCode.Accepted.value)

    def test_changed_location_requires_second_explicit_click(self):
        view = self.dialog()
        self.locations["DownloadLocation"] = "/home/test/New folder"
        view.folder_buttons["downloads"].click()
        self.assertIsNone(view.target)
        self.assertIn("changed", view.status.text())
        self.assertIn("New folder", view.folder_labels["downloads"].text())
        view.folder_buttons["downloads"].click()
        self.assertEqual(view.target, ["dolphin", "file:///home/test/New%20folder"])

    def test_missing_location_and_missing_app_are_disabled(self):
        self.locations["MusicLocation"] = ""
        view = self.dialog()
        self.assertFalse(view.folder_buttons["music"].isEnabled())
        view.open_folder("music")
        self.assertIsNone(view.target)
        self.available.remove("dolphin")
        view.refresh()
        self.assertFalse(view.folder_buttons["home"].isEnabled())
        self.assertFalse(view.tool_buttons["trash"].isEnabled())
        self.assertTrue(view.tool_buttons["storage"].isEnabled())

    def test_home_redirect_is_reported_without_creating_directory(self):
        self.locations["DocumentsLocation"] = self.locations["HomeLocation"]
        view = self.dialog()
        self.assertIn("same location as Home", view.folder_labels["documents"].text())

    def test_only_fixed_native_tools_and_desktop_guide_are_reachable(self):
        view = self.dialog(desktop=True, live=True)
        self.assertEqual(view.tabs.currentIndex(), 1)
        view.open_tool(("dolphin", "file:///etc"))
        self.assertIsNone(view.target)
        view.desktop_buttons[0][0].click()
        self.assertEqual(view.target, ["systemsettings", "kcm_keys"])

    def test_cancel_leaves_no_handoff(self):
        view = self.dialog()
        view.reject()
        self.assertIsNone(view.target)

    def test_storage_and_trash_handoff_use_existing_tools(self):
        view = self.dialog()
        view.tool_buttons["storage"].click()
        self.assertEqual(view.target, ["@OS_ID@-jobs", "--page", "Storage Analyzer"])
        view = self.dialog()
        view.tool_buttons["trash"].click()
        self.assertEqual(view.target, ["dolphin", "trash:/"])


if __name__ == "__main__":
    unittest.main()
