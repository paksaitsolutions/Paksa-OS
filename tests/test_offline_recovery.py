"""Offline recovery inventory and handoff safety; no access to real disks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch, mock_open

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/usr/lib/@OS_ID@"
sys.path.insert(0, str(LIB))
import offline_recovery as r
import catalogue
import desktop_experience


def row(name, kind="part", parent="sda", fs="ext4", mounts=(None,), **kwargs):
    return {"kname": name, "type": kind, "pkname": parent, "size": 32 * 1024**3,
            "fstype": fs, "mountpoints": list(mounts), "ro": False, "rm": False,
            "parttype": None, "pttype": "gpt", **kwargs}


def inventory(*rows):
    return r.parse_inventory(json.dumps({"blockdevices": list(rows)}))


def mapped(*rows):
    return {entry["name"]: entry for entry in inventory(*rows)}


def sample():
    return {"state": "available", "firmware": "UEFI", "devices": inventory(
        row("sda", "disk", None, None), row("sda1"))}


class Tests(unittest.TestCase):
    def test_live_mode_guard(self):
        with patch.object(r, "live_session", return_value=True) as live, patch.object(r.subprocess, "run") as run:
            self.assertEqual(r.collect_offline(False)["state"], "installed")
            live.assert_not_called()
            run.assert_not_called()
        with patch.object(r, "live_session", return_value=False), patch.object(r.subprocess, "run") as run:
            self.assertEqual(r.collect_offline(True)["state"], "installed")
            run.assert_not_called()

    def test_kernel_cmdline_match_is_exact(self):
        for cmdline, expected in (("quiet boot=casper splash", True), ("boot=casper-other", False), ("root=/dev/sda2", False)):
            with patch("builtins.open", mock_open(read_data=cmdline)):
                self.assertIs(r.live_session(), expected)
        with patch("builtins.open", side_effect=OSError):
            self.assertFalse(r.live_session())

    def test_native_command_is_fixed_and_read_only(self):
        with patch.object(r, "live_session", return_value=True), patch.object(r.os.path, "isdir", return_value=True), \
             patch.object(r.subprocess, "run", return_value=Mock(returncode=0, stdout='{"blockdevices":[]}')) as run:
            result = r.collect_offline(True)
            self.assertEqual(result, {"state": "available", "firmware": "UEFI", "devices": []})
            self.assertEqual(run.call_args.args[0], r.LSBLK)
            self.assertEqual(run.call_args.args[0][0], "/usr/bin/lsblk")
            self.assertEqual(run.call_args.kwargs["timeout"], 12)
            self.assertIn("No supported disk", r.overview(result))
        self.assertEqual(r.DISK_TOOL, ("/usr/bin/partitionmanager",))

    def test_unavailable_or_invalid_inventory_not_empty_success(self):
        for effect in (OSError, subprocess.TimeoutExpired("lsblk", 12)):
            with patch.object(r, "live_session", return_value=True), patch.object(r.subprocess, "run", side_effect=effect):
                result = r.collect_offline(True)
                self.assertEqual(result["state"], "unavailable")
                self.assertIn("could not be read", r.overview(result))
        for code, stdout in ((1, "{}"), (0, "{broken"), (0, '{"blockdevices":null}')):
            with patch.object(r, "live_session", return_value=True), patch.object(r.subprocess, "run", return_value=Mock(returncode=code, stdout=stdout)):
                self.assertEqual(r.collect_offline(True)["state"], "unavailable")

    def test_preserve_live_medium_including_sibling_partitions(self):
        result = mapped(row("sdb", "disk", None, None), row("sdb1", parent="sdb", fs="vfat", mounts=("/cdrom",)),
                        row("sdb2", parent="sdb"), row("sda", "disk", None, None), row("sda1"))
        for name in ("sdb", "sdb1", "sdb2"):
            self.assertTrue(result[name]["live"])
            self.assertIn("do not modify", result[name]["classification"])
        self.assertFalse(result["sda1"]["live"])
        self.assertIn("identity unverified", result["sda1"]["classification"])
        self.assertIn("not guaranteed", r.overview({"state": "available", "firmware": "UEFI", "devices": list(result.values())}))

    def test_mounted_children_protect_parent_disk(self):
        result = mapped(row("sda", "disk", None, None), row("sda1", mounts=("/home/private-user",)), row("sda2"))
        self.assertEqual(result["sda"]["mount"], "in use")
        self.assertIn("do not repair", result["sda1"]["classification"])
        self.assertNotIn("private-user", repr(result))

    def test_encrypted_layered_and_efi_storage_distinguished(self):
        result = mapped(row("sda", "disk", None, None),
                        row("sda1", fs="crypto_LUKS"), row("dm-0", "crypt", "sda1", "ext4"),
                        row("sda2", fs="vfat", parttype="C12A7328-F81F-11D2-BA4B-00A0C93EC93B"),
                        row("sda3", fs="LVM2_member"), row("sda4", fs="swap"), row("sda5", fs="ntfs"))
        for name in ("sda1", "dm-0", "sda3"):
            self.assertIn("specialist review", result[name]["classification"])
            self.assertIn("does not unlock", r.guidance(result[name]))
        self.assertIn("EFI system partition", result["sda2"]["classification"])
        self.assertIn("does not prove", r.guidance(result["sda2"]))
        self.assertIn("Swap", result["sda4"]["classification"])
        self.assertIn("Other", result["sda5"]["classification"])

    def test_unknown_mount_and_topology_fail_closed(self):
        missing = row("sda1")
        missing.pop("mountpoints")
        result = mapped(row("sda", "disk", None, None), missing, row("sda2", parent="missing"),
                        row("sda3", parent="sda4"), row("sda4", parent="sda3"), row("sda5", mounts=()))
        for name in ("sda", "sda1", "sda2", "sda3", "sda4", "sda5"):
            self.assertIn("Incomplete evidence", result[name]["classification"])
        self.assertIn("Do not assume", r.guidance(result["sda2"]))

    def test_private_fields_not_retained_and_special_devices_ignored(self):
        rows = [row("sda", "disk", None, None), row("sda1", mounts=("/private/name",), label="private-label",
                uuid="private-uuid", serial="private-serial", fstype_unused="private-id"), row("loop0", "loop", None, "squashfs"),
                row("sr0", "rom", None, "iso9660"), row("ram0", "disk", None, None)]
        output = inventory(*rows)
        self.assertEqual([x["name"] for x in output], ["sda", "sda1"])
        self.assertNotIn("private", repr(output))
        self.assertNotIn("/private/name", r.guidance(output[1]))

    def test_invalid_or_duplicate_records_rejected(self):
        for records in ((row("sda", "disk", None), row("sda", "disk", None)), (row("../bad"),),
                        (row("sda1", parent="/dev/sda"),), ("bad",)):
            with self.assertRaises(ValueError):
                inventory(*records)
        with self.assertRaises(ValueError):
            r.parse_inventory("x" * (r.MAX_BYTES + 1))
        with self.assertRaises(ValueError):
            inventory(*[row(f"sda{n}") for n in range(r.MAX_DEVICES + 1)])

    def test_unverified_linux_evidence_and_device_flags(self):
        result = mapped(row("nvme0n1", "disk", None, None), row("nvme0n1p1", parent="nvme0n1", fs="btrfs"))
        item = result["nvme0n1p1"]
        self.assertEqual(item["disk"], "nvme0n1")
        self.assertIn("identity is not verified", r.guidance(item))
        self.assertIn("32.0 GiB", r.describe_device(item))
        self.assertIn("Read-only flag: reported clear", r.guidance(item))
        self.assertIn("no installed operating system was identified", r.overview(sample()))

    def test_navigation_and_live_welcome(self):
        route = next(x for _, _, rows in desktop_experience.section_rows("recovery", live=True)
                     for x in rows if x[1] == "Guided Offline Recovery")
        self.assertEqual(route[3], "offline-recovery")
        self.assertEqual(catalogue.find("Guided Offline Recovery")[0][4], "offline-recovery")
        source = (ROOT / "overlay/usr/bin/@OS_ID@-center").read_text()
        self.assertIn('if command == "offline-recovery":', source)
        self.assertIn("OfflineRecovery(self, live=LIVE)", source)
        self.assertIn('"Repair an existing computer"', source)
        self.assertNotIn("Nothing changes on this computer until you install it", source)


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtTest import QTest
    from offline_recovery_dialog import OfflineRecovery
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class QtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def await_results(self, dialog):
        for _ in range(200):
            if dialog.worker is None:
                return
            QTest.qWait(10)
        self.fail("inventory did not complete")

    def test_select_refresh_and_explicit_cancel_or_open(self):
        with patch("offline_recovery_dialog.collect_offline", return_value=sample()) as collect:
            dialog = OfflineRecovery(None, live=True)
            self.await_results(dialog)
            self.assertIn("identity unverified", dialog.report.toPlainText())
            dialog.selection.setCurrentIndex(2)
            self.assertIn("separate backup", dialog.detail.toPlainText())
            dialog.refresh_button.click()
            self.await_results(dialog)
            self.assertEqual(collect.call_count, 2)
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel):
                dialog.open_disk_tool()
            self.assertIsNone(dialog.target)
            with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Open):
                dialog.open_disk_tool()
            self.assertEqual(dialog.target, list(r.DISK_TOOL))

    def test_unavailable_or_live_medium_only_disables_disk_handoff(self):
        for data in ({"state": "unavailable", "devices": []},
                     {"state": "available", "firmware": "UEFI", "devices": inventory(
                         row("sda", "disk", None, None), row("sda1", mounts=("/cdrom",))) }):
            with patch("offline_recovery_dialog.collect_offline", return_value=data):
                dialog = OfflineRecovery(None, live=True)
                self.await_results(dialog)
                self.assertFalse(dialog.disk_button.isEnabled())
                dialog.open_disk_tool()
                self.assertIsNone(dialog.target)
                dialog.reject()

    def test_installed_session_only_routes_to_recovery_media(self):
        dialog = OfflineRecovery(None, live=False)
        self.await_results(dialog)
        self.assertIn("trusted Paksa live USB", dialog.report.toPlainText())
        self.assertFalse(dialog.disk_button.isEnabled())
        dialog.media_button.click()
        self.assertEqual(dialog.target, "recovery-media")


if __name__ == "__main__":
    unittest.main()
