"""Regression tests for the company agent's systemd privilege boundary."""
import configparser
import unittest
from pathlib import Path

UNIT = (Path(__file__).resolve().parents[1] /
        "overlay/usr/lib/systemd/system/@OS_ID@-console-agent.service")
SOURCE = (Path(__file__).resolve().parents[1] /
          "overlay/usr/libexec/@OS_ID@-console-agent")


class ConsoleAgentServiceSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.read_string(UNIT.read_text(encoding="utf-8"))
        cls.service = parser["Service"]
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_console_agent_has_no_process_inspection_capability(self):
        capabilities = set(self.service.get("CapabilityBoundingSet", "").split())
        self.assertNotIn("CAP_SYS_PTRACE", capabilities)
        # The agent must not acquire process-inspection functionality later
        # without an explicit review of its threat model and service boundary.
        self.assertNotIn("ptrace(", self.source)
        self.assertNotIn("process_vm_readv", self.source)

    def test_console_agent_retains_capabilities_for_documented_operations(self):
        capabilities = set(self.service.get("CapabilityBoundingSet", "").split())
        self.assertEqual(capabilities,
                         {"CAP_NET_ADMIN", "CAP_DAC_READ_SEARCH", "CAP_DAC_OVERRIDE"})

    def test_console_agent_keeps_existing_sandbox_boundary(self):
        for option in ("NoNewPrivileges", "ProtectSystem", "ProtectHome",
                       "ProtectKernelModules", "ProtectKernelTunables",
                       "ProtectControlGroups", "ProtectClock", "ProtectHostname",
                       "RestrictNamespaces", "RestrictSUIDSGID", "LockPersonality",
                       "PrivateTmp"):
            with self.subTest(option=option):
                self.assertEqual(self.service.get(option), "yes")
        self.assertEqual(self.service.get("ProtectSystem"), "strict")
        self.assertEqual(self.service.get("ProtectHome"), "yes")
        self.assertEqual(self.service.get("RestrictAddressFamilies"),
                         "AF_UNIX AF_INET AF_INET6 AF_NETLINK")


if __name__ == "__main__":
    unittest.main()
