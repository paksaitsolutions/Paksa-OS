"""Regression tests for the Family service's privileged boundary."""
import configparser
import unittest
from pathlib import Path

UNIT = Path(__file__).resolve().parents[1] / "overlay/usr/lib/systemd/system/@OS_ID@-family.service"

class FamilyServiceSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.read_string(UNIT.read_text(encoding="utf-8"))
        cls.service = parser["Service"]

    def test_family_service_disables_privilege_escalation(self):
        self.assertEqual(self.service.get("NoNewPrivileges"), "yes")

    def test_family_service_protects_kernel_and_control_plane(self):
        for option in ("ProtectKernelModules", "ProtectKernelTunables",
                       "ProtectControlGroups", "ProtectClock", "ProtectHostname",
                       "RestrictNamespaces", "RestrictSUIDSGID", "LockPersonality"):
            with self.subTest(option=option):
                self.assertEqual(self.service.get(option), "yes")

    def test_family_capabilities_are_explicit_and_bounded(self):
        expected = {"CAP_SYS_ADMIN", "CAP_NET_ADMIN", "CAP_SETUID", "CAP_SETGID",
                    "CAP_DAC_OVERRIDE", "CAP_DAC_READ_SEARCH", "CAP_KILL",
                    "CAP_FOWNER", "CAP_CHOWN"}
        actual = set(self.service.get("CapabilityBoundingSet", "").split())
        self.assertEqual(actual, expected)

    def test_family_service_keeps_required_system_mount_and_settings_visibility(self):
        # Family applies mount restrictions to shared folders and writes its
        # administrator-owned settings. PrivateTmp or ProtectSystem=strict
        # would change those semantics without explicit writable-path design.
        self.assertNotEqual(self.service.get("PrivateTmp"), "yes")
        self.assertNotEqual(self.service.get("ProtectSystem"), "strict")
        self.assertEqual(self.service.get("RestrictAddressFamilies"), "AF_UNIX AF_NETLINK")

if __name__ == "__main__":
    unittest.main()
