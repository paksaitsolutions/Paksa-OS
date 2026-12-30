"""System guide: deterministic local advice and approval-gated native routing."""
import ast
import re
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
AI = ROOT / "overlay/usr/lib/paksa-ai"
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(AI))
sys.path.insert(0, str(LIB))
from check_up import wanted_checks
from desktop_experience import ROUTES
from local_assistance import interpret_local_request, local_help_text
from system_assistant import PHRASE_TOPICS, TOPICS, review_hint, system_guidance

SOURCE = (AI / "paksa_ai.py").read_text()
TREE = ast.parse(SOURCE)
WINDOW = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "MainWindow")


def assistant_namespace():
    """Run actual source functions with fake desktop services, no Qt or provider."""
    env = {
        "OS_ID": "paksa", "re": re, "system_guidance": system_guidance,
        "review_hint": review_hint, "interpret_local_request": interpret_local_request,
        "wanted_checks": wanted_checks, "automation_from_words": Mock(return_value=(None, None, "")),
        "shutil": SimpleNamespace(which=Mock(side_effect=lambda name: "/usr/bin/" + name)),
        "subprocess": SimpleNamespace(Popen=Mock(), DEVNULL=subprocess.DEVNULL),
        "_record_local_action_event": Mock(), "_verify_local_action_request": Mock(return_value=False),
        "approve_local_action_request": Mock(return_value=True),
    }
    for node in TREE.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("LOCAL_APPS", "SYSTEM_TOOL_APPS") for t in node.targets):
            exec(ast.get_source_segment(SOURCE, node), env)
        if isinstance(node, ast.FunctionDef) and node.name in (
            "build_local_action_request", "handle_local_command", "local_exchange", "for_the_model", "for_the_cloud"
        ):
            exec(ast.get_source_segment(SOURCE, node), env)
    # Compile the real method, not a copy of its branching logic.
    method = next(n for n in WINDOW.body if isinstance(n, ast.FunctionDef) and n.name == "send_message")
    exec(compile(ast.Module(body=[method], type_ignores=[]), "<send_message>", "exec"), env)
    return env


def fake_window(prompt):
    return SimpleNamespace(prompt=SimpleNamespace(toPlainText=lambda: prompt, clear=Mock()),
                           worker=None, talk=SimpleNamespace(begin=Mock()), messages=[],
                           status=SimpleNamespace(setText=Mock()), append=Mock(),
                           persist_current_session=Mock(), check_up=Mock())


class GuidanceTests(unittest.TestCase):
    def test_index_lists_each_topic_and_no_claim_of_inspection(self):
        text = system_guidance("Please system assistant!")
        for label, aliases, _, _ in TOPICS.values():
            self.assertIn(label, text)
            self.assertIn("Help with " + aliases[0], text)
        self.assertIn("has not inspected or changed", text)
        self.assertIn("system assistant", local_help_text())

    def test_all_aliases_return_fixed_guidance_and_review_command(self):
        for title, aliases, _, command in TOPICS.values():
            for alias in aliases:
                with self.subTest(alias=alias):
                    text = system_guidance("Help with my " + alias.upper() + "?")
                    self.assertIn(title, text)
                    self.assertIn(command, text)
                    self.assertIn("approval", text)
                    self.assertIn("no inspection, repair or change", text)

    def test_common_how_to_questions_route_to_guidance_not_actions(self):
        for phrase, topic in PHRASE_TOPICS.items():
            with self.subTest(phrase=phrase):
                text = system_guidance(phrase + "?")
                self.assertIn(TOPICS[topic][0], text)
                self.assertIn(TOPICS[topic][3], text)
                self.assertIsNone(assistant_namespace()["build_local_action_request"](phrase))

    def test_unknown_and_compound_requests_do_not_select_a_guide(self):
        for prompt in (None, 1, "", "help with", "help with security; disable firewall",
                       "help with recovery and erase all disks", "write an essay about drivers",
                       "help with python", "help with " + "x"*201, "open recovery settings",
                       "check my computer", "help with /etc/passwd"):
            self.assertIsNone(system_guidance(prompt), repr(prompt))

    def test_reset_guidance_is_backup_first_and_retains_native_authority(self):
        text = system_guidance("help with rollback")
        for phrase in ("independent backup", "Guided Offline Recovery", "Secure System Reset and Rollback",
                       "remove data", "revert security settings", "managed computers", "authorization"):
            self.assertIn(phrase, text)

    def test_hints_are_bounded_deduplicated_and_never_interpret_raw_findings(self):
        self.assertIn("system assistant", review_hint(["everything"]))
        self.assertIn("help with startup", review_hint(["startup"]))
        result = review_hint(["printer", "camera", "disk", "network"])
        self.assertIn("help with devices", result)
        self.assertIn("help with storage", result)
        self.assertNotIn("help with internet", result)
        self.assertEqual(result.count("help with devices"), 1)
        self.assertEqual(review_hint(["unexpected", None, []]), "")
        self.assertEqual(review_hint("startup"), "")


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.env = assistant_namespace()

    def test_each_guide_uses_existing_fixed_native_routes(self):
        expected = {
            "device manager": ["paksa-jobs", "--page", "Intelligent Device Manager"],
            "network diagnostics": ["paksa-jobs", "--page", "Network Diagnostics"],
            "update settings": ["paksa-center", "--updates"],
            "storage analyzer": ["paksa-jobs", "--page", "Storage Analyzer"],
            "startup repair": ["paksa-center", "--startup-repair"],
            "recovery settings": ["paksa-center", "--recovery"],
            "paksa settings": ["paksa-center", "--settings"],
            "security center": ["paksa-center", "--security"],
        }
        self.assertEqual(self.env["SYSTEM_TOOL_APPS"], set(expected))
        self.assertEqual({row[3][5:] for row in TOPICS.values()}, set(expected))
        center = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        jobs = (LIB / "jobs_window.py").read_text() + (LIB / "checks_window.py").read_text()
        for name, args in expected.items():
            self.assertEqual(self.env["LOCAL_APPS"][name], args)
            if args[1] == "--page":
                self.assertIn('"' + args[2] + '"', jobs)
            else:
                self.assertTrue(args[1] in ROUTES or ('"' + args[1] + '"') in center)
            request = self.env["build_local_action_request"]("open " + name)
            self.assertEqual(request["action_id"], "app.launch")
            self.assertIn("review screen only", request["impact"])
            self.assertEqual(interpret_local_request("Please open " + name)["command"], "open " + name)
            handled, result = self.env["handle_local_command"]("open " + name)
            self.assertTrue(handled)
            self.assertIn("approval", result)
        self.env["subprocess"].Popen.assert_not_called()

    def test_guidance_never_probes_or_uses_a_provider_and_history_stays_local(self):
        window = fake_window("Help with recovery")
        self.env["send_message"](window)
        self.env["automation_from_words"].assert_not_called()
        self.env["approve_local_action_request"].assert_not_called()
        self.env["shutil"].which.assert_not_called()
        self.env["subprocess"].Popen.assert_not_called()
        window.check_up.assert_not_called()
        self.assertEqual(len(window.messages), 2)
        self.assertTrue(all(item["local"] for item in window.messages))
        self.assertEqual(self.env["for_the_cloud"](window.messages), [])
        self.assertIn("Secure System Reset and Rollback", window.messages[1]["content"])

    def test_declining_each_handoff_never_launches_anything(self):
        self.env["approve_local_action_request"].return_value = False
        for name in self.env["SYSTEM_TOOL_APPS"]:
            window = fake_window("open " + name)
            self.env["send_message"](window)
            self.assertIn("cancelled", window.status.setText.call_args.args[0])
        self.env["subprocess"].Popen.assert_not_called()
        self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "declined")

    def test_approving_each_handoff_passes_only_exact_arguments_and_reports_unverified(self):
        for name in self.env["SYSTEM_TOOL_APPS"]:
            window = fake_window("Please open " + name)
            self.env["send_message"](window)
            args = self.env["LOCAL_APPS"][name]
            self.assertEqual(self.env["subprocess"].Popen.call_args.args[0], ["/usr/bin/" + args[0], *args[1:]])
            self.assertNotIn("shell", self.env["subprocess"].Popen.call_args.kwargs)
            self.assertIn("no repair or change was authorized", window.messages[-1]["content"])
            self.assertIn("Unverified", window.messages[-1]["content"])
            self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "unverified")

    def test_missing_tool_and_failed_process_are_not_success(self):
        self.env["shutil"].which.side_effect = None
        self.env["shutil"].which.return_value = None
        window = fake_window("open recovery settings")
        self.env["send_message"](window)
        self.assertIn("not installed", window.messages[-1]["content"])
        self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "failed")
        self.env["subprocess"].Popen.assert_not_called()
        self.env["shutil"].which.side_effect = None
        self.env["shutil"].which.return_value = "/usr/bin/paksa-center"
        self.env["subprocess"].Popen.side_effect = OSError("launch failed")
        window = fake_window("open recovery settings")
        self.env["send_message"](window)
        self.assertIn("Could not open", window.messages[-1]["content"])
        self.assertEqual(self.env["_record_local_action_event"].call_args.args[1], "failed")

    def test_arbitrary_arguments_are_not_new_actions(self):
        for text in ("open recovery settings --reset", "open device manager; reboot",
                     "open startup repair && sudo systemctl start foo", "reset my system",
                     "install firmware", "rollback now", "disable guard"):
            self.assertIsNone(self.env["build_local_action_request"](text), text)

    def test_existing_diagnostics_still_win_for_diagnostic_prompt(self):
        window = fake_window("check my computer")
        self.env["send_message"](window)
        window.check_up.assert_called_once_with("check my computer", ["everything"])
        self.env["subprocess"].Popen.assert_not_called()

    def test_diagnostic_ui_appends_hint_and_preserves_local_history(self):
        method = next(n for n in WINDOW.body if isinstance(n, ast.FunctionDef) and n.name == "check_up")
        env = self.env
        env["in_background"] = lambda work, done: done("Local findings", None)
        exec(compile(ast.Module(body=[method], type_ignores=[]), "<check_up>", "exec"), env)
        window = fake_window("check startup")
        window.session_id = "session"
        window.send_button = Mock()
        env["check_up"](window, "check startup", ["startup"])
        self.assertIn("Local findings", window.messages[-1]["content"])
        self.assertIn("help with startup", window.messages[-1]["content"])
        self.assertEqual(env["for_the_cloud"](window.messages), [])


if __name__ == "__main__":
    unittest.main()
