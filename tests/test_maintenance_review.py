"""Maintenance status must stay read-only, qualified and redacted."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@"))
import maintenance_review as review


class MaintenanceReviewTests(unittest.TestCase):
    def test_history_reports_dates_and_errors_not_identifiers(self):
        text = ("Start-Date: 2026-12-31  10:00:00\nCommandline: private-command\n"
                "Requested-By: private-user\nUpgrade: private-package\nEnd-Date: 2026-12-31  10:01:00\n"
                "Start-Date: 2027-01-01  09:00:00\nError: private-error\n")
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "history"
            path.write_text(text)
            result = "\n".join(review.history_lines(path))
        self.assertIn("End not recorded", result)
        self.assertIn("Error recorded", result)
        self.assertIn("Latest upgrade with end recorded: 2026-12-31 10:01:00", result)
        self.assertNotIn("private", result)

    def test_upgrade_with_end_is_not_success_claim(self):
        latest, upgrade = review.parse_history("Start-Date: 2027-01-01  09:00:00\n"
            "Upgrade: example\nError: failed\nEnd-Date: 2027-01-01  09:03:00\n")
        self.assertTrue(upgrade["error"])
        self.assertEqual(latest, upgrade)
        for text in ("Start-Date: 2027-02-31  10:00:00\nUpgrade: x\nEnd-Date: 2027-03-01  10:00:00",
                     "Start-Date: 2027-01-01  09:00:00\nUpgrade: x\nEnd-Date: 2026-12-31  09:00:00"):
            self.assertIsNone(review.parse_history(text)[1])

    def test_log_tail_is_bounded_and_symlink_or_fifo_is_unavailable(self):
        import os
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "history"
            path.write_bytes(b"Start-Date: 2020-01-01  00:00:00\n" + b"x" * review.HISTORY_LIMIT +
                             b"\nStart-Date: 2027-01-01  09:00:00\n")
            self.assertIn("recent portion", review.history_lines(path)[0])
            self.assertNotIn("2020", "\n".join(review.history_lines(path)))
            link = Path(root) / "link"; link.symlink_to(path)
            fifo = Path(root) / "fifo"; os.mkfifo(fifo)
            for item in (link, fifo, Path(root) / "missing"):
                self.assertEqual(review.history_lines(item), ["Current APT history: Unavailable"])

    def test_config_parser_reports_unknown_and_config_only(self):
        self.assertEqual(review.parse_config("LISTS='1'\nAUTO='0'"),
                         ["Package index refresh: Configured every 1 day(s)", "Unattended upgrades: Configured off"])
        self.assertEqual(review.parse_config("AUTO='1'\nAUTO='2'\nLISTS='private'"),
                         ["Package index refresh: Unknown", "Unattended upgrades: Unknown"])

    def test_effective_config_fixed_command_and_failed_probe(self):
        with patch.object(review.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "AUTO='1'", "")) as run:
            self.assertIn("Configured every 1", review.config_lines()[1])
            self.assertEqual(run.call_args.args[0], ["apt-config", "shell", "LISTS",
                "APT::Periodic::Update-Package-Lists", "AUTO", "APT::Periodic::Unattended-Upgrade"])
        with patch.object(review.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "AUTO='1'", "config permission denied")):
            self.assertIn("Unknown", review.config_lines()[1])
        with patch.object(review.subprocess, "run", side_effect=OSError):
            self.assertIn("Unknown", review.config_lines()[1])

    def test_restart_marker_missing_and_permission_error(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "reboot"
            self.assertIn("Not present", review.restart_line(path))
            path.touch()
            self.assertIn("Present", review.restart_line(path))
        with patch.object(review.os, "stat", side_effect=PermissionError):
            self.assertIn("Unknown", review.restart_line())

    def test_routes_are_fixed_and_live_mutation_controls_disabled(self):
        for _, _, action, installed in review.ACTIONS:
            self.assertEqual(review.available_action(action, installed, False, lambda _: True), action)
            self.assertEqual(review.available_action(action, installed, True, lambda _: True),
                             None if installed else action)
        self.assertIsNone(review.available_action(("bash",), False, False, lambda _: True))
        self.assertIsNone(review.available_action(("plasma-discover", "--mode", "update"), True, False, lambda _: False))

    def test_report_does_not_claim_update_or_installation_success(self):
        with patch.object(review, "restart_line", return_value="marker"), patch.object(review, "config_lines", return_value=["config"]), patch.object(review, "history_lines", return_value=["history"]):
            result = review.local_report()
        self.assertEqual(result.splitlines(), ["marker", "config", "history",
            "Update availability, security coverage and installation success: Not verified"])
