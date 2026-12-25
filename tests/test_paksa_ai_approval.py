"""Every way of asking Paksa AI for a change must lead to the approval question."""
import ast, os, re, sys, types, unittest
from pathlib import Path
ROOT = Path(__file__).parents[1]; A = ROOT / "overlay/usr/lib/paksa-ai"; sys.path.insert(0, str(A))
import local_assistance as local

def parts(*names):
    tree = ast.parse((A / "paksa_ai.py").read_text(encoding="utf-8")); calls = []
    space = {"re": re, "OS_ID": "test", "interpret_local_request": local.interpret_local_request, "explain_local_error": local.explain_local_error,
             "local_help_text": local.local_help_text, "search_home": lambda q: ([], False), "calls": calls, "os": os, "OSError": OSError,
             "shutil": types.SimpleNamespace(which=lambda name: "/usr/bin/" + name),
             "subprocess": types.SimpleNamespace(Popen=lambda a, **k: calls.append(a), run=lambda a, **k: calls.append(a), DEVNULL=0, PIPE=0, SubprocessError=RuntimeError, TimeoutExpired=TimeoutError),
             "_run_local_command": lambda a, timeout=8: calls.append(a) or ""}
    body = [n for n in tree.body if getattr(n, "name", None) in names or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LOCAL_APPS")]
    exec(compile(ast.Module(body, []), "paksa_ai", "exec"), space); return space

class Approval(unittest.TestCase):
    def setUp(self): self.space = parts("handle_local_command", "build_local_action_request", "_missing_hardware")
    def request(self, text):
        intent = local.interpret_local_request(text)
        return self.space["build_local_action_request"](intent["command"] if intent and intent["kind"] == "command" else text)
    changes = ["mute", "wifi off", "open browser", "open software center", "notify me tea", "disable wifi", "please turn off wifi", "make it louder", "open mail", "could you lock my pc"]
    changes += [k for k, v in local.COMMAND_ALIASES.items() if not re.search("status|check for", v)]
    def test_without_approval_nothing_happens(self):
        for text in self.changes:
            handled, answer = self.space["handle_local_command"](text)
            self.assertTrue(handled, text); self.assertIn("approval", answer, text)
        self.assertEqual(self.space["calls"], [])
    def test_every_change_asks_first(self):
        for text in self.changes: self.assertIsNotNone(self.request(text), text)
    def test_approved_change_is_made(self):
        self.space["handle_local_command"]("disable wifi", approved=True)
        self.assertEqual(self.space["calls"], [["nmcli", "radio", "wifi", "off"]])
    def test_missing_hardware_is_said_and_not_tried(self):
        self.space["_missing_hardware"] = lambda program: "nothing there" if program == "brightnessctl" else ""
        self.assertIn("nothing there", self.space["handle_local_command"]("dim the screen", approved=True)[1]); self.assertEqual(self.space["calls"], [])
    def test_questions_go_to_the_ai(self):
        for text in ["where is Paris", "where is the capital of France", "start a story about a cat", "start writing my essay", "open a bank account for my child", "how do I write a letter"]:
            self.assertEqual(self.space["handle_local_command"](text), (False, ""), text)
    def test_window_uses_the_approval(self):
        source = (A / "paksa_ai.py").read_text(encoding="utf-8")
        self.assertIn("handle_local_command(prompt, approved=bool(action_request))", source)

if __name__ == "__main__": unittest.main()
