"""Paksa AI's window: every function can still be reached, the button at the top agrees with where a question goes, and answers are shown safely."""
import ast, re, unittest
from pathlib import Path
AI = Path(__file__).resolve().parents[1] / "overlay/usr/lib/paksa-ai"
TEXT = (AI / "paksa_ai.py").read_text(); VIEW = (AI / "chat_view.py").read_text()
WINDOW = next(n for n in ast.parse(TEXT).body if isinstance(n, ast.ClassDef) and n.name == "MainWindow")
METHODS = {n.name: n for n in WINDOW.body if isinstance(n, ast.FunctionDef)}


def source(name): return ast.get_source_segment(TEXT, METHODS[name])


class Window(unittest.TestCase):
    def test_every_function_is_in_a_menu(self):
        menus = source("build_menus")
        for work in ("new_chat open_private_ai toggle_chatgpt_signin open_settings open_file_tools open_workflows open_script_review save_plan open_task_checklist open_memory open_knowledge_library export_chat resume_chat toggle_auto_save "
                     "open_conversation_history open_action_history attach_office_document attach_pdf attach_image attach_clipboard_text capture_screen capture_app_window select_workspace_window toggle_voice_input toggle_voice_conversation "
                     "end_voice_session read_aloud stop_audio copy_answer choose_private choose_online").split():
            self.assertIn(f"self.{work}", menus); self.assertIn(work, METHODS)

    def test_every_button_that_is_used_exists(self):
        made = set(re.findall(r"do\('(\w+)'", source("build_menus"))) | set(re.findall(r"self\.(\w+)\s*=", "\n".join(ast.get_source_segment(TEXT, m) for m in METHODS.values())))
        used = set(re.findall(r"self\.(\w+_(?:button|label|selector))\b(?!\()", ast.get_source_segment(TEXT, WINDOW)))
        self.assertEqual(used - made, set())

    def test_what_is_going_on_stays_visible(self):
        busy = source("build_menus"); busy = busy[busy.index("self.busy_buttons"):]
        for name in ("voice_button", "conversation_voice_button", "end_voice_session_button", "stop_audio_button", "save_plan_button"): self.assertIn(f"self.shown_while(self.{name}", busy)
        for name, idle in (("voice_button", "Record voice"), ("conversation_voice_button", "Voice conversation")):
            self.assertIn(f"self.{name}.text() != '{idle}'", busy); self.assertIn(f"self.{name}.setText('{idle}')", TEXT); self.assertIn(f"do('{name}', '{idle}'", TEXT)

    def test_new_conversation_takes_nothing_along(self):
        new = source("new_chat"); self.assertIn("self.leave_answer()", new); self.assertIn("self.pending_attachments.clear()", new)
        for name in ("restore_saved_session", "restore_auto_saved_session", "resume_chat"): self.assertIn("self.leave_answer()", source(name))

    def test_reading_aloud_asks_before_a_private_answer_leaves(self):
        read = source("read_aloud"); self.assertLess(read.index("self.messages[-1].get('local') and QMessageBox.question"), read.index("SpeechWorker("))

    def test_who_answers_agrees_with_send(self):
        class Settings:
            values = {}
            def __init__(self, *_): pass
            def value(self, key, default=None, type=None): return self.values.get(key, default)
        for provider in ("", "cloud", "private", "ollama"):
            for profile in ({}, {"client_id": "x", "sharing": True}, {"client_id": "x"}):
                for key in (None, "sk"):
                    for ready in (False, True):
                        Settings.values = {"api_key_saved": bool(key), **({"provider": provider} if provider else {})}; shown = {}
                        me = type("Me", (), {})(); me.chatgpt_profile = profile; me.source_button = type("B", (), {"setProperty": lambda s, k, v: shown.update(online=v)})(); me.dress = lambda b, text, icon, tip: shown.update(text=text)
                        entry = type("E", (), {"setChecked": lambda *_: None, "setVisible": lambda *_: None})
                        me.answer_private = me.answer_online = me.answer_ollama = me.chatgpt_account_label = entry()
                        scope = {"QSettings": Settings, "private_ai": type("P", (), {"ready": staticmethod(lambda: ready)})}
                        for name in ("uses_private", "show_source"): exec(__import__("textwrap").dedent("    " + source(name)), scope)
                        me.uses_private = lambda: scope["uses_private"](me); scope["show_source"](me)
                        # The same decision as in send_message
                        send = source("send_message"); part = send[send.index("        if self.uses_private():\n            auth_type = 'private'"):send.index("        if not auth_type and not not_understood")]
                        me.show_source = lambda: None; Settings.setValue = lambda *_: None
                        run = {**scope, "self": me, "provider": Settings().value("provider", "cloud"), "auth_type": None, "saved_secret": lambda _: key, "KEYRING_USERNAME": ""}; exec(__import__("textwrap").dedent(part), run)
                        wanted = {"private": "Private AI", "ollama": "Ollama", "chatgpt": "ChatGPT, online", "api": "OpenAI, online", None: "Choose an AI"}[run["auth_type"]]
                        self.assertEqual(shown["text"], wanted, (provider, profile, key, ready)); self.assertEqual(shown["online"], "online" in wanted)


class Answers(unittest.TestCase):
    def setUp(self): scope = {"re": re}; exec(VIEW[VIEW.index("def tidy"):VIEW.index("class Attached")], scope); self.tidy = scope["tidy"]

    def test_line_ends_stay_but_code_and_tables_are_left_alone(self):
        self.assertEqual(self.tidy("Dear Ali,\nthank you\n\n- a\n- b"), "Dear Ali,  \nthank you\n\n- a  \n- b")
        self.assertEqual(self.tidy("|a|b|\n|-|-|\n|1|2|"), "|a|b|\n|-|-|\n|1|2|"); self.assertEqual(self.tidy("```\nx\ny\n```\nz"), "```\nx\ny\n```\nz"); self.assertTrue(self.tidy("```\nx").endswith("\n```"))

    def test_nothing_in_an_answer_is_fetched_or_run(self):
        self.assertNotIn("![", self.tidy("![a](http://evil.example/x.png)")); self.assertIn("def loadResource(self, _kind, _address): return None", VIEW); self.assertIn("MarkdownNoHTML", VIEW); self.assertNotIn("QTextBrowser", VIEW)


if __name__ == "__main__": unittest.main()
