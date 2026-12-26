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
                        me.answer_private = me.answer_online = me.answer_ollama = me.chatgpt_account_label = me.online_voice_button = entry(); me.online_voice_button.isChecked = lambda: False; me.voice_selector = type("V", (), {"menuAction": lambda _: entry()})()
                        scope = {"QSettings": Settings, "private_ai": type("P", (), {"ready": staticmethod(lambda: ready)})}
                        for name in ("uses_private", "show_source"): exec(__import__("textwrap").dedent("    " + source(name)), scope)
                        me.notice = entry(); me.about = type("L", (), {"setText": lambda *_: None})()
                        me.uses_private = lambda: scope["uses_private"](me); scope["show_source"](me)
                        # The same decision as in send_message
                        send = source("send_message"); part = send[send.index("        if self.uses_private():\n            auth_type = 'private'"):send.index("        if not auth_type and not not_understood")]
                        me.show_source = lambda: None; Settings.setValue = lambda *_: None
                        run = {**scope, "self": me, "provider": Settings().value("provider", "cloud"), "auth_type": None, "saved_secret": lambda _: key, "KEYRING_USERNAME": ""}; exec(__import__("textwrap").dedent(part), run)
                        wanted = {"private": "Private AI", "ollama": "Ollama", "chatgpt": "ChatGPT, online", "api": "OpenAI, online", None: "Choose an AI"}[run["auth_type"]]
                        self.assertEqual(shown["text"], wanted, (provider, profile, key, ready)); self.assertEqual(shown["online"], "online" in wanted)


    def test_tools_are_reachable_with_and_without_the_side_panel(self):
        fit = source("fit_side"); self.assertIn("self.side.setVisible(shown)", fit); self.assertIn("for button in self.top_buttons[:2]:", fit); self.assertIn("button.setVisible(not shown)", fit)
        side, menus = source("build_side"), source("build_menus")
        tools = menus[menus.index("self.top_buttons = [new,"):menus.index("            self.source_button,")]; self.assertIn("'Tools'", tools); names = re.findall(r"do\('(\w+)'", tools); self.assertGreaterEqual(len(names), 8)
        for name in names: self.assertIn(f"self.{name}", side if name != "save_plan_button" else menus[menus.index("self.busy_buttons"):], name)

    def test_nothing_is_replaced_without_asking_unless_it_is_saved(self):
        self.assertIn("if self.messages and not self.auto_save_enabled and QMessageBox.question", source("restore_saved_session")); self.assertIn("if self.auto_save_enabled and not self.persist_current_session():", source("restore_saved_session"))

    def test_recent_list_is_empty_when_nothing_is_saved(self): self.assertIn("recent_chats() if self.auto_save_enabled else []", source("refresh_side"))

    def test_title_is_the_first_question(self):
        scope = {"re": re}; exec(next(ast.get_source_segment(TEXT, n) for n in ast.parse(TEXT).body if getattr(n, "name", "") == "chat_title"), scope); title = scope["chat_title"]
        self.assertEqual(title([{"role": "assistant", "content": "Hi"}, {"role": "user", "content": " A\n  question "}]), "A question"); self.assertEqual(title([{"role": "user", "content": [{"type": "input_text", "text": "With a file"}, {"text": "secret"}]}]), "With a file"); self.assertEqual(title([]), "")

    def test_own_icon(self):
        root = AI.parents[1] / "share"; self.assertIn("Icon=paksa-ai\n", (root / "applications/paksa-ai.desktop").read_text()); self.assertTrue((root / "icons/hicolor/scalable/apps/paksa-ai.svg").is_file())


class Look(unittest.TestCase):
    def test_colours_can_be_read_in_every_scheme(self):
        class Colour:
            def __init__(self, name): self.n = name.lstrip("#")
            def getRgb(self): return (*(int(self.n[i:i + 2], 16) for i in (0, 2, 4)), 255)
            def name(self): return "#" + self.n
        text = (AI / "look.py").read_text(); role = type("R", (), {"Window": 0, "Base": 1, "WindowText": 2, "Highlight": 3}); group = type("G", (), {"Active": 0}); scope = {"QColor": Colour, "QPalette": type("P", (), {"ColorRole": role, "ColorGroup": group})}
        exec(text[text.index("def mix"):text.index("def style")], scope); schemes = {}
        schemes.update({"light": ["#eff0f1", "#ffffff", "#232629", "#2f9e8f"], "dark": ["#202326", "#141618", "#fcfcfc", "#2f9e8f"], "contrast": ["#000000", "#000000", "#ffffff", "#ffff00"], "pale accent": ["#eff0f1", "#ffffff", "#232629", "#f5d76e"], "breeze": ["#eff0f1", "#ffffff", "#232629", "#3daee9"]})
        for name, scheme in schemes.items():
            c = scope["colours"](type("Pal", (), {"color": lambda s, g, r: Colour(scheme[r])})()); ratio = lambda a, b: scope["contrast"](Colour(c[a]), Colour(c[b]))
            for a, b in (("text", "page"), ("text", "side"), ("text", "soft"), ("text", "chosen"), ("text", "card"), ("muted", "side"), ("on_accent", "accent"), ("on_accent", "accent_hover"), ("text", "warn"), ("text", "bad"), ("text", "chosen")): self.assertGreaterEqual(ratio(a, b), 4.5, (name, a, b))
            self.assertGreaterEqual(ratio("muted", "page"), 4.0, name)

    def test_dialogs_keep_the_look_of_the_desktop(self):
        text = (AI / "look.py").read_text(); css = text[text.index('return """') + 10:text.index('""" % {')]
        for rule in re.findall(r"([^{}]+)\{", css):
            for part in rule.split(","): self.assertRegex(part.strip(), r"^(Q\w+)?#\w")


class Answers(unittest.TestCase):
    def setUp(self): scope = {"re": re}; exec(VIEW[VIEW.index("def tidy"):VIEW.index("class Attached")], scope); self.tidy = scope["tidy"]

    def test_line_ends_stay_but_code_and_tables_are_left_alone(self):
        self.assertEqual(self.tidy("Dear Ali,\nthank you\n\n- a\n- b"), "Dear Ali,  \nthank you\n\n- a  \n- b")
        self.assertEqual(self.tidy("|a|b|\n|-|-|\n|1|2|"), "|a|b|\n|-|-|\n|1|2|"); self.assertEqual(self.tidy("```\nx\ny\n```\nz"), "```\nx\ny\n```\nz"); self.assertTrue(self.tidy("```\nx").endswith("\n```"))

    def test_nothing_in_an_answer_is_fetched_or_run(self):
        self.assertNotIn("![", self.tidy("![a](http://evil.example/x.png)")); self.assertIn("def loadResource(self, _kind, _address): return None", VIEW); self.assertIn("MarkdownNoHTML", VIEW); self.assertNotIn("QTextBrowser", VIEW)


if __name__ == "__main__": unittest.main()
