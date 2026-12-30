"""Secure system reset/rollback guide: no real installer, restore, or device writes."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import mock_open, patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import reset_recovery as r
import catalogue
import desktop_experience
import recovery_readiness


INSTALLED = {"session": "installed", "management": "no_markers", "available": ("backup", "media", "rollback"),
             "backup": ("Recorded", "Recent backup recorded; restore not verified."),
             "snapshot": ("Configured", "Schedule configured; snapshot not verified.")}
LIVE = {"session": "live", "management": "offline_unknown", "available": ("offline", "reinstall")}
MANAGED = {"session": "installed", "management": "managed", "available": ("backup",)}


def check_all(action):
    return [True] * len(r.CHECKLIST[action])


class ResetRecoveryTests(unittest.TestCase):
    def test_session_exact_and_unknown_fail_closed(self):
        for text, expected in (("quiet boot=casper splash", "live"), ("root=/dev/sda1", "installed"),
                               ("quiet boot=casper-other", "installed"), ("", "unknown"), ("x" * 8193, "unknown")):
            with patch("builtins.open", mock_open(read_data=text)):
                self.assertEqual(r.session_kind(), expected)
        with patch("builtins.open", side_effect=PermissionError):
            self.assertEqual(r.session_kind(), "unknown")
        for live in (False, True):
            with patch.object(r, "session_kind", return_value="unknown"), patch.object(r, "management_status") as managed:
                self.assertEqual(r.gate(live)["available"], ())
                managed.assert_not_called()

    def test_management_markers_fail_closed_without_reading_contents(self):
        with tempfile.TemporaryDirectory() as d:
            absent = Path(d, "absent")
            marker = Path(d, "marker")
            self.assertEqual(r.management_status([absent]), "no_markers")
            marker.symlink_to(absent)  # even a dangling symlink is evidence
            self.assertEqual(r.management_status([absent, marker]), "managed")
            marker.unlink()
            marker.write_text("private-management-secret")
            self.assertEqual(r.management_status([marker]), "managed")
        with patch.object(r.os, "lstat", side_effect=PermissionError):
            self.assertEqual(r.management_status(["/no/access"]), "unknown")

    def test_installed_preflight_checks_fixed_tools_and_management(self):
        with patch.object(r, "session_kind", return_value="installed"), patch.object(r, "management_status", return_value="no_markers"), \
             patch.object(r.shutil, "which", side_effect=lambda x: x) as which:
            self.assertEqual(r.gate()["available"], INSTALLED["available"])
            self.assertEqual([x.args[0] for x in which.call_args_list], [r.TOOLS["backup"][0], r.TOOLS["rollback"][0]])
        for state in ("managed", "unknown"):
            with patch.object(r, "session_kind", return_value="installed"), patch.object(r, "management_status", return_value=state), \
                 patch.object(r.shutil, "which", side_effect=lambda x: x):
                self.assertEqual(r.gate()["available"], ("backup",))
                self.assertIsNone(r.route_for(r.gate(), "rollback", check_all("rollback"), "ROLLBACK"))
                self.assertIsNone(r.route_for(r.gate(), "media"))

    def test_live_preflight_no_installed_backup_or_snapshot_inspection(self):
        with patch.object(r, "session_kind", return_value="live"), patch.object(r, "management_status", return_value="no_markers"), \
             patch.object(r.shutil, "which", side_effect=lambda x: x), patch.object(r, "personal_backup_status") as backup, \
             patch.object(r, "timeshift_status") as snapshots:
            self.assertEqual(r.collect_reset(True), LIVE)
            backup.assert_not_called()
            snapshots.assert_not_called()
            self.assertEqual(r.collect_reset(False)["available"], ())
        for state in ("managed", "unknown"):
            with patch.object(r, "session_kind", return_value="live"), patch.object(r, "management_status", return_value=state):
                self.assertEqual(r.gate(True)["available"], ("offline",))

    def test_unavailable_native_tools_never_offered(self):
        with patch.object(r, "session_kind", return_value="installed"), patch.object(r, "management_status", return_value="no_markers"), \
             patch.object(r.shutil, "which", return_value=None):
            self.assertEqual(r.gate()["available"], ("media",))
        with patch.object(r, "session_kind", return_value="live"), patch.object(r, "management_status", return_value="no_markers"), \
             patch.object(r.shutil, "which", side_effect=lambda p: None if p == "/usr/bin/calamares" else p):
            self.assertEqual(r.gate(True)["available"], ("offline",))

    def test_reuses_readiness_without_claiming_restore_verification(self):
        with patch.object(r, "gate", return_value={k: v for k, v in INSTALLED.items() if k not in ("backup", "snapshot")}), \
             patch.object(r, "personal_backup_status", return_value=INSTALLED["backup"]) as backup, \
             patch.object(r, "timeshift_status", return_value=INSTALLED["snapshot"]) as snapshot:
            result = r.collect_reset(False)
            self.assertEqual(result, INSTALLED)
            backup.assert_called_once_with()
            snapshot.assert_called_once_with()
            report = r.describe_reset(result)
            self.assertIn("snapshot not verified", report)
            self.assertIn("restore not verified", report)
            self.assertIn("older security configuration", report)
            self.assertIn("not proof", report)

    def test_confirmation_exact_checklist_and_action(self):
        for action, status in (("rollback", INSTALLED), ("reinstall", LIVE)):
            checks, word = check_all(action), r.CONFIRM_WORD[action]
            self.assertEqual(r.route_for(status, action, checks, word), list(r.TOOLS[action]))
            for missing in ([], checks[:-1], [False] + checks[1:], [1] + checks[1:], checks + [True]):
                self.assertIsNone(r.route_for(status, action, missing, word))
            for wrong in ("", word.lower(), " " + word, word + ";reboot", "RESET"):
                self.assertIsNone(r.route_for(status, action, checks, wrong))

    def test_installed_and_live_routes_cannot_cross(self):
        self.assertIsNone(r.route_for(INSTALLED, "reinstall", check_all("reinstall"), "REINSTALL"))
        self.assertIsNone(r.route_for(LIVE, "rollback", check_all("rollback"), "ROLLBACK"))
        self.assertIsNone(r.route_for(LIVE, "backup"))
        self.assertIsNone(r.route_for(LIVE, "media"))
        self.assertIsNone(r.route_for(INSTALLED, "offline"))
        self.assertEqual(r.route_for(INSTALLED, "backup"), list(r.TOOLS["backup"]))
        self.assertEqual(r.route_for(INSTALLED, "media"), "recovery-media")
        self.assertEqual(r.route_for(LIVE, "offline"), "offline-recovery")

    def test_forged_available_actions_respect_independent_session_and_policy(self):
        for wrong in ("managed", "unknown", "offline_unknown"):
            status = dict(INSTALLED, management=wrong)
            self.assertIsNone(r.route_for(status, "rollback", check_all("rollback"), "ROLLBACK"))
            self.assertIsNone(r.route_for(status, "media"))
        for wrong in ("managed", "unknown", "no_markers"):
            self.assertIsNone(r.route_for(dict(LIVE, management=wrong), "reinstall", check_all("reinstall"), "REINSTALL"))
        self.assertIsNone(r.route_for(dict(INSTALLED, session="unknown"), "rollback", check_all("rollback"), "ROLLBACK"))
        for invalid in (None, [], {}, {"available": "rollback"}):
            self.assertIsNone(r.route_for(invalid, "rollback", check_all("rollback"), "ROLLBACK"))
        for bad_action in ("rm", "reinstall;shutdown", "/dev/sda", None, ["rollback"]):
            self.assertIsNone(r.route_for(INSTALLED, bad_action, check_all("rollback"), "ROLLBACK"))

    def test_fixed_native_commands_no_snapshot_or_disk_target(self):
        self.assertEqual(r.TOOLS["rollback"], ("/usr/bin/timeshift-launcher",))
        self.assertEqual(r.TOOLS["reinstall"], ("/usr/bin/sudo", "-E", "/usr/bin/calamares"))
        self.assertIn("not a keep-my-files reset", r.describe_reset(LIVE))
        self.assertIn("stop and coordinate", r.describe_reset(LIVE))
        self.assertIn("blocked", r.describe_reset(MANAGED))
        self.assertIn("Guard", r.POST_RECOVERY)
        self.assertIn("Secure Boot", r.POST_RECOVERY)

    def test_navigation_and_reuse(self):
        for live in (True, False):
            rows = [row for _, _, rows in desktop_experience.section_rows("recovery", live=live) for row in rows]
            route = next(row for row in rows if row[1] == "Secure System Reset and Rollback")
            self.assertEqual(route[3], "secure-reset")
        self.assertEqual(catalogue.find("Secure System Reset and Rollback")[0][4], "secure-reset")
        center = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        self.assertIn('if command == "secure-reset":', center)
        self.assertIn("ResetRecovery(self, live=LIVE)", center)
        self.assertTrue(callable(recovery_readiness.personal_backup_status))
        self.assertTrue(callable(recovery_readiness.timeshift_status))


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtTest import QTest
    from reset_recovery_dialog import ResetRecovery
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class QtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def settle(self, dialog):
        for _ in range(200):
            if dialog.worker is None:
                return
            QTest.qWait(10)
        self.fail("preflight did not complete")

    def attest(self, dialog):
        for box in dialog.checks:
            box.setChecked(True)
        dialog.confirmation.setText(r.CONFIRM_WORD[dialog.action])

    def test_rollback_cancel_confirm_and_fresh_gate(self):
        with patch("reset_recovery_dialog.collect_reset", return_value=INSTALLED), patch("reset_recovery_dialog.gate", return_value=INSTALLED) as gate:
            window = ResetRecovery(None)
            self.settle(window)
            self.assertFalse(window.handoff.isEnabled())
            self.attest(window)
            self.assertTrue(window.handoff.isEnabled())
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel):
                window.confirm()
            self.assertIsNone(window.target)
            gate.assert_not_called()
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Open):
                window.confirm()
            self.assertEqual(window.target, list(r.TOOLS["rollback"]))
            gate.assert_called_once_with(False)

    def test_policy_change_after_confirmation_blocks_handoff(self):
        with patch("reset_recovery_dialog.collect_reset", side_effect=[INSTALLED, MANAGED]), \
             patch("reset_recovery_dialog.gate", return_value=MANAGED):
            window = ResetRecovery(None)
            self.settle(window)
            self.attest(window)
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Open):
                window.confirm()
            self.settle(window)
            self.assertIsNone(window.target)
            self.assertFalse(window.handoff.isEnabled())
            self.assertFalse(window.media.isEnabled())
            self.assertEqual(window.confirmation.text(), "")
            window.reject()

    def test_live_reinstall_requires_checklist_and_explicit_handoff(self):
        with patch("reset_recovery_dialog.collect_reset", return_value=LIVE), patch("reset_recovery_dialog.gate", return_value=LIVE):
            window = ResetRecovery(None, live=True)
            self.settle(window)
            self.assertFalse(window.handoff.isEnabled())
            self.assertFalse(window.media.isEnabled())
            self.assertTrue(window.prepare.isEnabled())
            self.attest(window)
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Open):
                window.confirm()
            self.assertEqual(window.target, list(r.TOOLS["reinstall"]))

    def test_refresh_invalidates_previous_acknowledgements(self):
        with patch("reset_recovery_dialog.collect_reset", return_value=INSTALLED):
            window = ResetRecovery(None)
            self.settle(window)
            self.attest(window)
            self.assertTrue(window.handoff.isEnabled())
            window.refresh()
            self.settle(window)
            self.assertFalse(window.handoff.isEnabled())
            self.assertTrue(all(not box.isChecked() for box in window.checks))
            window.reject()


if __name__ == "__main__":
    unittest.main()
