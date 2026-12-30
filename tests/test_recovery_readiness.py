"""Recovery Center: evidence boundaries, read-only collectors, safe routes and UI."""
import ast
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import recovery_readiness as r
import catalogue
import desktop_experience


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.config = ("read", {"uuid": "private-uuid", "folder": "private-folder", "name": "private-name"})
        self.now = 1700000000

    def test_metadata_missing_malformed_and_valid(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "metadata.json"
            self.assertEqual(r.read_metadata(path), ("absent", {}))
            for invalid in ("[1]", "{", "x" * (r.MAX_METADATA + 1)):
                path.write_text(invalid)
                self.assertEqual(r.read_metadata(path), ("unavailable", {}))
            path.write_text(json.dumps({"last": 123}))
            self.assertEqual(r.read_metadata(path), ("read", {"last": 123}))
            link = pathlib.Path(folder) / "link"
            link.symlink_to(path)
            self.assertEqual(r.read_metadata(link), ("unavailable", {}))
            fifo = pathlib.Path(folder) / "fifo"
            os.mkfifo(fifo)
            self.assertEqual(r.read_metadata(fifo), ("unavailable", {}))

    def test_backup_status_does_not_claim_restorability(self):
        state = ("read", {"last": self.now - r.DAY})
        status, message = r.backup_status(self.config, state, self.now)
        self.assertEqual(status, "Recorded")
        self.assertIn("test a restore", message)
        self.assertNotIn("private-", message)

    def test_backup_errors_staleness_and_unreadable_files(self):
        for saved in ({"error": "private-path"}, {"last": self.now - 15 * r.DAY},
                      {"last": self.now, "unread": ["private-file"]}, {}):
            status, message = r.backup_status(self.config, ("read", saved), self.now)
            self.assertEqual(status, "Review")
            self.assertNotIn("private-", message)
        self.assertEqual(r.backup_status(("absent", {}), ("read", {}), self.now)[0], "Review")
        self.assertEqual(r.backup_status(("unavailable", {}), ("read", {}), self.now)[0], "Unknown")
        self.assertEqual(r.backup_status(self.config, ("unavailable", {}), self.now)[0], "Unknown")

    def test_invalid_backup_dates(self):
        for last in (True, False, -5, float("nan"), float("inf"), self.now + 1, 10**400, "yesterday"):
            with self.subTest(last=last):
                self.assertEqual(r.backup_status(self.config, ("read", {"last": last}), self.now)[0], "Unknown")

    def test_snapshot_schedule_is_not_snapshot_evidence(self):
        for value in (True, "true"):
            status, message = r.snapshot_status(("read", {"schedule_daily": value}))
            self.assertEqual(status, "Configured")
            self.assertIn("not verified", message)
        for value in (False, "false", 1, None):
            self.assertEqual(r.snapshot_status(("read", {"schedule_daily": value}))[0], "Review")
        self.assertEqual(r.snapshot_status(("unavailable", {}))[0], "Unknown")

    def test_package_health_unknown_or_removals(self):
        healthy = {"dpkg_available": True, "dpkg_audit_findings": False,
                   "apt_check_returncode": 0, "simulation_returncode": 0,
                   "simulation_proposals": {"remove": 0, "install": 0, "configure": 0}}
        self.assertEqual(r.package_status(healthy)[0], "Checked")
        for key, value in (("dpkg_available", False), ("apt_check_returncode", None),
                           ("simulation_returncode", None), ("simulation_proposals", None)):
            self.assertEqual(r.package_status({**healthy, key: value})[0], "Unknown")
        for update in ({"dpkg_audit_findings": True}, {"apt_check_returncode": 100},
                       {"simulation_proposals": {"remove": 2}}, {"simulation_proposals": {"install": 1}}):
            self.assertEqual(r.package_status({**healthy, **update})[0], "Review")

    def test_startup_health_distinguishes_unknown(self):
        baseline = {"system_failed_units": [], "user_failed_units": [], "fstab_check": "passed"}
        self.assertEqual(r.startup_status(baseline)[0], "Checked")
        self.assertIn("Boot integrity is not verified", r.startup_status(baseline)[1])
        self.assertEqual(r.startup_status({**baseline, "system_failed_units": None})[0], "Unknown")
        self.assertEqual(r.startup_status({**baseline, "fstab_check": "issues"})[0], "Review")
        status, text = r.startup_status({**baseline, "user_failed_units": ["private.service"]})
        self.assertEqual(status, "Review")
        self.assertNotIn("private.service", text)

    def test_live_session_never_calls_installed_system_checks(self):
        with patch.object(r, "read_metadata", side_effect=AssertionError), \
             patch.object(r.package_diagnostics, "collect_package_health", side_effect=AssertionError), \
             patch.object(r.startup_diagnostics, "collect_startup", side_effect=AssertionError):
            self.assertEqual(r.collect_recovery(live=True)[0][:2], ("Live session", "Not checked"))

    def test_collection_reuses_existing_diagnostics(self):
        with patch.object(r, "read_metadata", return_value=("unavailable", {})), \
             patch.object(r.package_diagnostics, "collect_package_health", side_effect=OSError("private-path")) as pkg, \
             patch.object(r.startup_diagnostics, "collect_startup", return_value={}) as startup:
            rows = r.collect_recovery()
        pkg.assert_called_once_with()
        startup.assert_called_once_with()
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[2][1], "Unknown")
        self.assertNotIn("private-path", str(rows))

    def test_settings_search_and_center_dispatch(self):
        routes = [row for _, _, rows in desktop_experience.section_rows("recovery") for row in rows]
        self.assertEqual([row[3] for row in routes if row[1] == "Recovery Center"], ["recovery-center"])
        self.assertEqual(catalogue.find("Recovery Center")[0][4], "recovery-center")
        source = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        ast.parse(source)
        self.assertIn('command == "recovery-center"', source)
        self.assertIn("RecoveryCenter(self, live=LIVE)", source)
        self.assertIn("self.launch(dialog.target)", source)


try:
    # Match the repository's offscreen test convention.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
    from recovery_dialog import RecoveryCenter
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class RecoveryDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def await_results(self, widget):
        for _ in range(200):
            if widget.worker is None:
                return
            QTest.qWait(10)
        self.fail("Recovery check did not finish")

    def test_check_and_guided_route(self):
        with patch("recovery_dialog.collect_recovery", return_value=[("Backup", "Review", "Check copy")]):
            dialog = RecoveryCenter(None)
            self.await_results(dialog)
            self.assertIn("Backup — Review", dialog.report.toPlainText())
            self.assertTrue(dialog.refresh_button.isEnabled())
            dialog.refresh_button.click()
            self.await_results(dialog)
            dialog.actions[0].click()
            self.assertEqual(dialog.target, [f"{r.OS_ID}-backup"])

    def test_live_has_no_mutating_or_installed_routes(self):
        dialog = RecoveryCenter(None, live=True)
        self.await_results(dialog)
        self.assertIn("Not checked", dialog.report.toPlainText())
        self.assertEqual([button.text() for button in dialog.actions], ["Guided Offline Recovery", "Secure System Reset and Rollback"])
        dialog.choose(["timeshift-launcher"])
        self.assertIsNone(dialog.target)
        dialog.actions[0].click()
        self.assertEqual(dialog.target, "offline-recovery")

    def test_failed_check_allows_retry(self):
        with patch("recovery_dialog.collect_recovery", side_effect=OSError):
            dialog = RecoveryCenter(None)
            self.await_results(dialog)
            self.assertIn("could not be checked", dialog.report.toPlainText())
            self.assertTrue(dialog.refresh_button.isEnabled())
            dialog.reject()


if __name__ == "__main__":
    unittest.main()
