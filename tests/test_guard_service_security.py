"""Regression tests for Paksa Guard's existing systemd isolation boundary."""
import configparser
import unittest
from pathlib import Path

UNIT = Path(__file__).resolve().parents[1] / "overlay/usr/lib/systemd/system/@OS_ID@-guard.service"

class GuardServiceSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.read_string(UNIT.read_text(encoding="utf-8"))
        cls.service = parser["Service"]

    def test_guard_starts_shadow_observer_without_requiring_it(self):
        unit = (UNIT.parent / "@OS_ID@-guard-fanotify.service")
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.read_string(UNIT.read_text(encoding="utf-8"))
        self.assertIn("@OS_ID@-guard-fanotify.service", parser["Unit"].get("Wants", ""))
        self.assertIn("@OS_ID@-guard-fanotify.service", parser["Unit"].get("After", ""))
        self.assertTrue(unit.is_file())

    def test_guard_runs_without_privilege_escalation(self):
        self.assertEqual(self.service.get("NoNewPrivileges"), "yes")

    def test_guard_filesystem_and_home_are_restricted(self):
        self.assertEqual(self.service.get("ProtectSystem"), "strict")
        self.assertEqual(self.service.get("ProtectHome"), "read-only")
        self.assertEqual(self.service.get("PrivateDevices"), "yes")

    def test_guard_kernel_and_control_plane_are_protected(self):
        for option in ("ProtectKernelModules", "ProtectKernelTunables",
                       "ProtectControlGroups", "ProtectClock", "ProtectHostname",
                       "RestrictNamespaces", "RestrictSUIDSGID", "LockPersonality"):
            with self.subTest(option=option):
                self.assertEqual(self.service.get(option), "yes")

    def test_guard_has_no_network_address_families_or_ip_access(self):
        self.assertEqual(self.service.get("RestrictAddressFamilies"), "AF_UNIX")
        self.assertEqual(self.service.get("IPAddressDeny"), "any")

    def test_guard_capability_grant_remains_explicit_and_bounded(self):
        allowed = {"CAP_SYS_ADMIN", "CAP_SYS_PTRACE", "CAP_DAC_READ_SEARCH",
                   "CAP_KILL", "CAP_CHOWN"}
        actual = set(self.service.get("CapabilityBoundingSet", "").split())
        self.assertTrue(actual)
        self.assertEqual(actual, allowed)


    def test_guard_capabilities_are_backed_by_current_source_operations(self):
        source = (Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-guard").read_text(encoding="utf-8")
        # Keep the privileged operations visible to reviewers. This is a
        # regression tripwire, not a substitute for runtime capability tests.
        for operation in ("fanotify_init", "fanotify_mark", "/proc/{pid}/stat",
                          "pidfd_send_signal", "os.fchown"):
            with self.subTest(operation=operation):
                self.assertIn(operation, source)

    def test_guard_has_resource_and_restart_limits(self):
        self.assertEqual(self.service.get("MemoryMax"), "200M")
        self.assertEqual(self.service.get("Restart"), "always")
        self.assertEqual(self.service.get("RestartSec"), "5")

if __name__ == "__main__":
    unittest.main()
