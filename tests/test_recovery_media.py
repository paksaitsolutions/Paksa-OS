"""Read-only recovery image verification and safe native handoff."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import recovery_media as m
import catalogue
import desktop_experience


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "paksa.iso"
        data = bytearray(18 * m.SECTOR)
        data[16*m.SECTOR:16*m.SECTOR+7] = b"\x01CD001\x01"
        data[17*m.SECTOR:17*m.SECTOR+7] = b"\xffCD001\x01"
        self.path.write_bytes(data)
        self.checksum = hashlib.sha256(data).hexdigest()

    def test_valid_image_and_progress(self):
        values = []
        checked = m.verify_image(str(self.path), self.checksum.upper(), progress=values.append)
        self.assertTrue(m.unchanged(str(self.path), checked))
        self.assertEqual(values[-1], 100)
        self.assertEqual(values, sorted(values))
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), self.checksum)

    def test_invalid_checksum_values(self):
        for bad in ("", "g" * 64, "0" * 63, "0" * 65, "hash file.iso", None):
            with self.subTest(bad=bad), self.assertRaises(m.MediaError):
                m.expected_digest(bad)
        with self.assertRaisesRegex(m.MediaError, "does not match"):
            m.verify_image(str(self.path), "0" * 64)

    def test_rejects_non_iso_and_nonregular_paths(self):
        bad = Path(self.tmp.name) / "bad.iso"
        bad.write_bytes(bytes(18*m.SECTOR))
        with self.assertRaisesRegex(m.MediaError, "descriptor"):
            m.verify_image(str(bad), hashlib.sha256(bad.read_bytes()).hexdigest())
        link = Path(self.tmp.name) / "link.iso"
        link.symlink_to(self.path)
        fifo = Path(self.tmp.name) / "pipe.iso"
        os.mkfifo(fifo)
        for path in (link, fifo, self.path.parent / "missing.iso", self.path.parent, Path("paksa.iso")):
            with self.subTest(path=path), self.assertRaises(m.MediaError):
                m.verify_image(str(path), self.checksum)

    def test_cancellation(self):
        with self.assertRaisesRegex(m.MediaError, "cancelled"):
            m.verify_image(str(self.path), self.checksum, cancelled=lambda: True)

    def test_modified_file_invalidates_identity(self):
        checked = m.verify_image(str(self.path), self.checksum)
        self.path.write_bytes(self.path.read_bytes() + b"modified")
        self.assertFalse(m.unchanged(str(self.path), checked))

    def test_replacement_during_hash_fails(self):
        replacement = self.path.with_name("other.iso")
        replacement.write_bytes(self.path.read_bytes())
        def swap(percent):
            replacement.replace(self.path)
        with self.assertRaisesRegex(m.MediaError, "changed"):
            m.verify_image(str(self.path), self.checksum, progress=swap)

    def test_release_bound(self):
        with patch.object(m, "MAX_ISO_BYTES", self.path.stat().st_size):
            with self.assertRaisesRegex(m.MediaError, "2 GB"):
                m.verify_image(str(self.path), self.checksum)

    def test_policy_flags_and_unreadable_policy(self):
        with patch.object(m, "POLICY_DIR", self.tmp.name):
            self.assertTrue(m.policy_allows_writer())
            for flag in ("usb-block", "usb-read-only"):
                marker = Path(self.tmp.name) / flag
                marker.touch()
                self.assertFalse(m.policy_allows_writer())
                marker.unlink()
        with patch.object(m.os, "stat", side_effect=PermissionError):
            self.assertFalse(m.policy_allows_writer())

    def test_settings_search_packaging_and_routes(self):
        rows = desktop_experience.section_rows("recovery")[0][2]
        self.assertIn("recovery-media", [x[3] for x in rows])
        self.assertEqual(catalogue.find("Create recovery USB")[0][4], "recovery-media")
        center = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        dialog = (LIB / "recovery_dialog.py").read_text()
        self.assertIn('if command == "recovery-media":', center)
        self.assertIn('("Create recovery USB", "recovery-media")', dialog)
        self.assertIn("isoimagewriter", (ROOT / "config/download.list").read_text().splitlines())


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtTest import QTest
except ImportError:
    QApplication = None
else:
    from recovery_media_dialog import RecoveryMedia


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class MediaDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def await_results(self, dialog):
        for _ in range(200):
            if dialog.worker is None:
                return
            QTest.qWait(10)
        self.fail("Verification did not finish")

    def setUp(self):
        self.installed = patch.object(m, "writer_available", return_value=True).start()
        self.policy = patch.object(m, "policy_allows_writer", return_value=True).start()
        self.addCleanup(patch.stopall)

    def verified_dialog(self, live=False):
        d = RecoveryMedia(None, live=live)
        d.path = "/example/paksa.iso"
        d.checksum.setText("a" * 64)
        with patch.object(m, "verify_image", return_value=(1, 2, 3, 4, 5)):
            d.start_check()
            self.await_results(d)
        return d

    def test_verification_enables_writer_only_in_installed_session(self):
        d = self.verified_dialog()
        self.assertTrue(d.open_writer.isEnabled())
        d.checksum.setText("b" * 64)
        self.assertFalse(d.open_writer.isEnabled())
        live = self.verified_dialog(live=True)
        self.assertFalse(live.open_writer.isEnabled())

    def test_cancel_and_policy_never_launch_writer(self):
        d = self.verified_dialog()
        with patch.object(m, "unchanged", return_value=True), \
             patch("recovery_media_dialog.QMessageBox.warning", return_value=QMessageBox.StandardButton.Cancel), \
             patch("recovery_media_dialog.QProcess.startDetached") as launch:
            d.launch_writer()
            launch.assert_not_called()
            self.policy.return_value = False
            d.launch_writer()
            launch.assert_not_called()
            self.assertFalse(d.open_writer.isEnabled())

    def test_explicit_confirmation_only_opens_fixed_writer(self):
        d = self.verified_dialog()
        with patch.object(m, "unchanged", return_value=True), \
             patch("recovery_media_dialog.QMessageBox.warning", return_value=QMessageBox.StandardButton.Yes), \
             patch("recovery_media_dialog.QProcess.startDetached", return_value=(True, 1)) as launch:
            d.launch_writer()
            launch.assert_called_once_with(m.WRITER, [])

    def test_changed_file_never_opens_writer(self):
        d = self.verified_dialog()
        with patch.object(m, "unchanged", return_value=False), \
             patch("recovery_media_dialog.QProcess.startDetached") as launch:
            d.launch_writer()
            launch.assert_not_called()
        self.assertFalse(d.open_writer.isEnabled())

    def test_policy_rechecked_after_confirmation(self):
        d = self.verified_dialog()
        self.policy.side_effect = [True, False, False]
        with patch.object(m, "unchanged", return_value=True), \
             patch("recovery_media_dialog.QMessageBox.warning", return_value=QMessageBox.StandardButton.Yes), \
             patch("recovery_media_dialog.QProcess.startDetached") as launch:
            d.launch_writer()
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
