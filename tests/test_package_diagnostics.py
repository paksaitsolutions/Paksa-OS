"""Tests for read-only APT and dpkg package diagnostics."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/package_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_package_diagnostics", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PackageDiagnosticsTests(unittest.TestCase):
    def test_dpkg_and_apt_healthy_state(self):
        outputs = [
            {"returncode": 0, "stdout": "", "stderr": ""},
            {"returncode": 0, "stdout": "Reading package lists... Done", "stderr": ""},
            {"returncode": 0, "stdout": "Reading package lists... Done", "stderr": ""}
        ]
        with patch.object(MODULE, "_run", side_effect=outputs), \
             patch.object(MODULE, "_source_inventory", return_value=3):
            result = MODULE.collect_package_health()
        self.assertFalse(result["dpkg_audit_findings"])
        self.assertEqual(result["apt_check_returncode"], 0)
        self.assertEqual(result["simulation_proposals"]["remove"], 0)

    def test_incomplete_dpkg_state_is_flagged(self):
        result = MODULE.diagnose_package_health({"dpkg_available": True,
                                                 "dpkg_audit_findings": True,
                                                 "apt_check_returncode": 1,
                                                 "simulation_returncode": 1})
        self.assertEqual(result[0]["level"], "warning")
        self.assertIn("unfinished", result[0]["title"].lower())

    def test_dependency_and_interrupted_install_errors_are_classified(self):
        code, _ = MODULE._classify("dpkg was interrupted, you must manually run dpkg --configure -a")
        self.assertEqual(code, "interrupted")
        code, _ = MODULE._classify("Unmet dependencies. held broken packages.")
        self.assertEqual(code, "dependencies")

    def test_repository_signature_failure_is_not_advised_to_be_bypassed(self):
        code, detail = MODULE._classify("The repository is not signed")
        self.assertEqual(code, "repository")
        self.assertIn("Do not bypass signature checks", detail)

    def test_simulation_counts_removals_and_warns(self):
        result = {"dpkg_available": True, "dpkg_audit_findings": False,
                  "apt_check_returncode": 0, "simulation_returncode": 0,
                  "simulation_proposals": {"install": 2, "remove": 1, "configure": 1}}
        findings = MODULE.diagnose_package_health(result)
        warning = next(item for item in findings if "removals" in item["title"])
        self.assertEqual(warning["level"], "warning")
        self.assertIn("Do not approve", warning["detail"])

    def test_no_broken_packages_reports_success(self):
        result = {"dpkg_available": True, "dpkg_audit_findings": False,
                  "apt_check_returncode": 0, "simulation_returncode": 0,
                  "simulation_proposals": {"install": 0, "remove": 0, "configure": 0},
                  "source_definitions": 1}
        titles = [item["title"] for item in MODULE.diagnose_package_health(result)]
        self.assertIn("APT dependency check passed", titles)
        self.assertIn("No dependency repair is currently proposed", titles)

    def test_missing_repositories_is_reported_without_showing_urls(self):
        findings = MODULE.diagnose_package_health({"source_definitions": 0})
        self.assertTrue(any("No active APT source" in item["title"] for item in findings))

    def test_tool_unavailable_is_reported(self):
        with patch.object(MODULE, "_run", return_value={"returncode": None, "stdout": "", "stderr": "tool unavailable"}), \
             patch.object(MODULE, "_source_inventory", return_value=0):
            result = MODULE.collect_package_health()
        self.assertFalse(result["dpkg_available"])
        self.assertIsNone(result["apt_check_returncode"])

    def test_only_fixed_read_only_package_commands_are_invoked(self):
        calls = []
        def fake(args, timeout=MODULE.TIMEOUT):
            calls.append(args)
            return {"returncode": 0, "stdout": "", "stderr": ""}
        with patch.object(MODULE, "_run", side_effect=fake), patch.object(MODULE, "_source_inventory", return_value=1):
            MODULE.collect_package_health()
        self.assertEqual(calls[0], ["dpkg", "--audit"])
        self.assertEqual(calls[1][-1], "check")
        self.assertIn("-s", calls[2])
        self.assertIn("--no-download", calls[2])
        self.assertNotIn("install", calls[1])
        self.assertIn("install", calls[2])  # simulation only: -s prevents transactions

    def test_report_does_not_disclose_repository_urls_or_raw_output(self):
        report = MODULE.format_package_health({"dpkg_available": True,
                                               "dpkg_audit_findings": False,
                                               "apt_check_returncode": 0,
                                               "simulation_returncode": 0,
                                               "simulation_proposals": {"install": 0, "remove": 0, "configure": 0},
                                               "source_definitions": 1,
                                               "raw_output": "https://user:password@example.invalid/private"})
        self.assertNotIn("password", report)
        self.assertNotIn("example.invalid", report)
        self.assertIn("No package was installed", report)


if __name__ == "__main__":
    unittest.main()
