"""Tests for validation of signed company-console orders."""
import importlib.util
import importlib.machinery
import json
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-console-agent"
SPEC = importlib.util.spec_from_loader("paksa_console_agent_security", importlib.machinery.SourceFileLoader("paksa_console_agent_security", str(SOURCE)))
AGENT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AGENT)

def order(**changes):
    value = {"computer":"0123456789abcdef","serial":4,"policy":"[Policy]\nCompany = Example\n",
             "cut_off":False,"actions":[{"id":"0123456789abcdef","do":"lock","until":1900000000}]}
    value.update(changes)
    return json.dumps(value)

class ConsoleOrderValidationTests(unittest.TestCase):
    def test_accepts_well_formed_signed_payload(self):
        found = AGENT.checked_order({"id":"0123456789abcdef"}, order())
        self.assertEqual(found["serial"], 4)
        self.assertEqual(found["actions"][0]["do"], "lock")

    def test_rejects_wrong_device_or_missing_required_fields(self):
        self.assertIsNone(AGENT.checked_order({"id":"different"}, order()))
        for field in ("computer","serial","policy","cut_off","actions"):
            value = json.loads(order())
            del value[field]
            with self.subTest(field=field):
                self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, json.dumps(value)))

    def test_rejects_wrong_types_in_privileged_fields(self):
        cases = [{"serial":True},{"serial":"4"},{"cut_off":1},{"policy":[]},{"actions":{}},{"actions":[None]}]
        for change in cases:
            with self.subTest(change=change):
                self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, order(**change)))

    def test_only_allowlisted_action_types_are_accepted(self):
        for action in ("shell","run","delete","update; reboot",""):
            with self.subTest(action=action):
                self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, order(
                    actions=[{"id":"0123456789abcdef","do":action,"until":1900000000}])))

    def test_rejects_duplicate_or_malformed_action_ids_and_expiry(self):
        good = {"id":"0123456789abcdef","do":"lock","until":1900000000}
        bad = [
            [good, good],
            [{"id":"../etc/passwd","do":"lock","until":1900000000}],
            [{"id":"0123456789abcdef","do":"lock","until":True}],
            [{"id":"0123456789abcdef","do":"lock","until":0}],
        ]
        for actions in bad:
            with self.subTest(actions=actions):
                self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, order(actions=actions)))

    def test_bounds_policy_and_action_collection(self):
        self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, order(policy="x"*60001)))
        actions = [{"id":f"{i:016x}","do":"lock","until":1900000000} for i in range(201)]
        self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, order(actions=actions)))

    def test_malformed_json_is_rejected_without_exception(self):
        for text in ("{", "[]", "null", "0"):
            with self.subTest(text=text):
                self.assertIsNone(AGENT.checked_order({"id":"0123456789abcdef"}, text))

if __name__ == "__main__": unittest.main()
