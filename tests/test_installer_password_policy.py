"""Regression tests for the installer account password policy."""
import re
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "overlay/etc/calamares/modules/users.conf"

class InstallerPasswordPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = CONFIG.read_text(encoding="utf-8")

    def test_installer_requires_twelve_character_minimum(self):
        self.assertRegex(self.text, r"(?m)^passwordRequirements:.*minLength:\s*12")
        self.assertRegex(self.text, r'"minlen=12"')

    def test_installer_checks_dictionary_repeats_and_sequences(self):
        for check in ('"dictcheck=1"', '"maxrepeat=3"', '"maxsequence=3"'):
            with self.subTest(check=check):
                self.assertIn(check, self.text)

    def test_weak_password_bypass_is_disabled(self):
        self.assertRegex(self.text, r"(?m)^allowWeakPasswords:\s*false\s*$")
        self.assertRegex(self.text, r"(?m)^allowWeakPasswordsDefault:\s*false\s*$")

    def test_password_policy_does_not_enable_autologin_or_root_password(self):
        self.assertRegex(self.text, r"(?m)^doAutologin:\s*false\s*$")
        self.assertRegex(self.text, r"(?m)^setRootPassword:\s*false\s*$")

if __name__ == "__main__":
    unittest.main()
