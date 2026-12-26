"""Speaking to type in any app: only with the user's permission, and never more than words."""
import ast, re, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; CODE = (ROOT / "overlay/usr/lib/paksa-ai/dictate.py").read_text(); TREE = ast.parse(CODE)


def function(name): return next(ast.get_source_segment(CODE, n) for n in ast.walk(TREE) if isinstance(n, ast.FunctionDef) and n.name == name)


class Dictate(unittest.TestCase):
    def test_only_one_line_of_plain_words(self):
        scope = {"re": re}; exec(function("ready_to_type"), scope); ready = scope["ready_to_type"]
        self.assertEqual(ready("Dear Ali,\nthank  you.\r\n"), "Dear Ali, thank you. "); self.assertEqual(ready(" \n"), "")
        self.assertEqual(ready("a\x1b[31m\x03b\x7f\u202ec"), "a[31mbc "); self.assertEqual(ready("میں کل آؤں گا۔"), "میں کل آؤں گا۔ "); self.assertEqual(ready("می\u200cخواهم"), "می\u200cخواهم ")

    def test_the_keyboard_only_through_the_permission_of_the_desktop(self):
        self.assertIn('"org.freedesktop.portal.RemoteDesktop"', CODE); self.assertIn('{"types": V("u", 1)', CODE)  # the keyboard only: no mouse, no screen
        for other in ("fake_input", "uinput", "ydotool", "wtype", "xdotool", "kde-authorized"): self.assertNotIn(other, CODE)
        self.assertEqual(CODE.count("NotifyKeyboard"), 1); self.assertIn("(SHIFT, 1), (INSERT, 1), (INSERT, 0), (SHIFT, 0)", CODE); self.assertIn("self.desktop_caught_up() if down", function("paste")); self.assertIn("0o600", CODE)

    def test_a_no_is_kept_and_an_error_is_no_answer(self):
        self.assertIn("self.fail(code == 1)", CODE); self.assertIn("if given is not None: self.settings.setValue", function("permission")); self.assertIn("types = bool(self.keys and self.keys.allowed)", function("insert"))

    def test_the_session_and_the_microphone_end(self):
        self.assertIn("self.keys.close()", function("close_keys")); self.assertIn("self.close_keys()", function("leave")); self.assertIn("self.close_keys() if self.state", CODE); self.assertIn("self.stop_listening()", function("leave")); self.assertIn('"Close"', function("close")); self.assertIn("x-kde-passwordManagerHint", function("insert"))

    def test_it_has_a_key(self):
        entry = (ROOT / "overlay/usr/share/applications/@OS_ID@-dictate.desktop").read_text(); self.assertIn("X-KDE-Shortcuts=Meta+H\n", entry); self.assertIn("/usr/lib/paksa-ai/dictate.py", entry)


if __name__ == "__main__": unittest.main()
