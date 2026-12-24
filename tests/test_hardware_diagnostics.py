"""Tests for read-only Paksa hardware diagnostics."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/hardware_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_hardware_diagnostics", SOURCE)
HARDWARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HARDWARE)

class HardwareDiagnosticsTests(unittest.TestCase):
    def test_cpu_and_memory_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            cpu = Path(directory) / "cpuinfo"
            cpu.write_text("processor : 0\nmodel name : Test CPU\nprocessor : 1\n")
            mem = Path(directory) / "meminfo"
            mem.write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
            self.assertEqual(HARDWARE.cpu_info(str(cpu)), {"model": "Test CPU", "logical_cores": 2})
            result = HARDWARE.memory_info(str(mem))
            self.assertEqual(result["total_bytes"], 1024000)
            self.assertEqual(result["used_percent"], 75.0)

    def test_battery_wear_is_estimated_from_full_and_design_capacity(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "BAT0"; base.mkdir()
            (base / "type").write_text("Battery")
            (base / "capacity").write_text("70")
            (base / "status").write_text("Discharging")
            (base / "energy_full").write_text("700")
            (base / "energy_full_design").write_text("1000")
            result = HARDWARE.battery_info(directory)
            self.assertEqual(result[0]["wear_percent"], 30.0)
            self.assertEqual(result[0]["health"], "warning")

    def test_temperature_sensor_thresholds(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "hwmon0"; base.mkdir()
            (base / "name").write_text("testchip")
            (base / "temp1_input").write_text("91000")
            (base / "temp1_label").write_text("CPU")
            result = HARDWARE.temperatures(directory)
            self.assertEqual(result[0]["celsius"], 91.0)
            self.assertEqual(result[0]["health"], "warning")

    def test_no_battery_is_not_a_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(HARDWARE.battery_info(directory), [])

    def test_smart_scan_unavailable_is_handled(self):
        with patch.object(HARDWARE.subprocess, "run", side_effect=FileNotFoundError()):
            result = HARDWARE.disk_health()
        self.assertEqual(result["status"], "unavailable")

    def test_smart_health_status_is_parsed(self):
        scan = type("Result", (), {"stdout": "/dev/sda -d sat # drive\n", "returncode": 0})()
        check = type("Result", (), {"stdout": '{ "smart_status": {"passed": true} }', "returncode": 0})()
        with patch.object(HARDWARE.subprocess, "run", side_effect=[scan, check]):
            result = HARDWARE.disk_health()
        self.assertEqual(result["devices"][0]["status"], "healthy")



    def test_usb_inventory_reads_device_and_bound_interface_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "1-2"; device.mkdir()
            (device / "idVendor").write_text("1234")
            (device / "idProduct").write_text("abcd")
            (device / "manufacturer").write_text("Example")
            (device / "product").write_text("USB Device")
            interface = root / "1-2:1.0"; interface.mkdir()
            (interface / "bInterfaceClass").write_text("03")
            driver = root / "drivers" / "usbhid"; driver.mkdir(parents=True)
            (interface / "driver").symlink_to(driver, target_is_directory=True)
            result = HARDWARE.usb_inventory(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"][0]["vendor_id"], "1234")
        self.assertEqual(result["devices"][0]["interfaces"][0]["driver"], "usbhid")
        self.assertEqual(result["devices"][0]["interfaces"][0]["status"], "bound")

    def test_usb_inventory_reports_unbound_interface_without_claiming_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "2-1"; device.mkdir()
            (device / "idVendor").write_text("abcd")
            (device / "idProduct").write_text("1234")
            interface = root / "2-1:1.0"; interface.mkdir()
            (interface / "bInterfaceClass").write_text("07")
            (interface / "modalias").write_text("usb:vABCDp1234d0001")
            with patch.object(HARDWARE.shutil, "which", return_value=None):
                result = HARDWARE.usb_inventory(directory)
        formatted = HARDWARE.format_usb_inventory(result)
        self.assertIn("no driver currently bound", formatted)
        self.assertIn("not automatically faulty", formatted)
        self.assertIn("does not load/unload drivers", formatted)

    def test_usb_inventory_flags_device_initialization_states_with_safe_guidance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "3-1"; device.mkdir()
            (device / "idVendor").write_text("1234")
            (device / "idProduct").write_text("5678")
            (device / "authorized").write_text("0")
            (device / "bConfigurationValue").write_text("0")
            (device / "speed").write_text("480")
            result = HARDWARE.usb_inventory(directory)
        item = result["devices"][0]
        codes = {issue["code"] for issue in item["issues"]}
        self.assertEqual(codes, {"usb_not_authorized", "usb_not_configured", "usb_no_interfaces"})
        report = HARDWARE.format_usb_inventory(result)
        self.assertIn("USB_NOT_AUTHORIZED", report)
        self.assertIn("USB_NOT_CONFIGURED", report)
        self.assertIn("480 Mbit/s", report)
        self.assertIn("Review the system USB authorization policy", report)

    def test_usb_inventory_does_not_flag_normal_configured_device(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "4-2"; device.mkdir()
            (device / "idVendor").write_text("abcd")
            (device / "idProduct").write_text("1234")
            (device / "authorized").write_text("1")
            (device / "bConfigurationValue").write_text("1")
            interface = root / "4-2:1.0"; interface.mkdir()
            (interface / "bInterfaceClass").write_text("03")
            result = HARDWARE.usb_inventory(directory)
        self.assertEqual(result["devices"][0]["issues"], [])

    def test_usb_inventory_handles_unavailable_sysfs(self):
        result = HARDWARE.usb_inventory("/path/that/does/not/exist")
        self.assertFalse(result["available"])

    def test_report_marks_missing_sensors_as_unavailable(self):
        report = HARDWARE.format_hardware({"cpu": {"model": "Test CPU", "logical_cores": 4},
            "memory": {"total_bytes": 1073741824, "available_bytes": 536870912, "used_percent": 50.0},
            "batteries": [], "temperatures": [], "disks": []})
        self.assertIn("No battery detected", report)
        self.assertIn("No readable temperature sensors", report)
        self.assertIn("SMART data unavailable", report)


    def test_camera_inventory_reports_video_node_driver_and_user_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "video4linux"
            dev = Path(directory) / "dev"
            device = root / "video0"
            device.mkdir(parents=True)
            dev.mkdir()
            (device / "name").write_text("Integrated Webcam")
            hardware = Path(directory) / "pci"
            hardware.mkdir()
            driver = hardware / "drivers" / "uvcvideo"
            driver.mkdir(parents=True)
            (device / "device").symlink_to(hardware, target_is_directory=True)
            (hardware / "driver").symlink_to(driver, target_is_directory=True)
            with patch.object(HARDWARE.os, "stat", return_value=type("Info", (), {"st_mode": 0o020000})()):
                with patch.object(HARDWARE.os, "access", side_effect=[True, True]):
                    result = HARDWARE.camera_inventory(str(root), str(dev))
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"][0]["name"], "Integrated Webcam")
        self.assertEqual(result["devices"][0]["driver"], "uvcvideo")
        self.assertTrue(result["devices"][0]["node_present"])
        self.assertTrue(result["devices"][0]["readable"])
        self.assertTrue(result["devices"][0]["writable"])

    def test_camera_inventory_reports_restricted_permissions_without_claiming_hardware_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "video4linux"
            root.mkdir()
            (root / "video2").mkdir()
            with patch.object(HARDWARE.os, "stat", side_effect=FileNotFoundError()):
                with patch.object(HARDWARE.os, "access", return_value=False):
                    result = HARDWARE.camera_inventory(str(root), directory)
        report = HARDWARE.format_camera_inventory(result)
        self.assertIn("not readable", report)
        self.assertIn("permissions or policy may restrict access", report)
        self.assertIn("not proof of hardware failure", report)
        self.assertIn("never opens the camera", report)

    def test_camera_inventory_handles_empty_and_unavailable_sysfs(self):
        with tempfile.TemporaryDirectory() as directory:
            result = HARDWARE.camera_inventory(directory, directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"], [])
        self.assertIn("does not prove", HARDWARE.format_camera_inventory(result))
        unavailable = HARDWARE.camera_inventory("/path/that/does/not/exist")
        self.assertFalse(unavailable["available"])
        self.assertIn("could not be determined", HARDWARE.format_camera_inventory(unavailable))

if __name__ == "__main__": unittest.main()
