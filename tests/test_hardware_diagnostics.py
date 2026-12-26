"""Tests for read-only Paksa hardware diagnostics."""
import importlib.util
import json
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

    def test_battery_info_reports_cycles_voltage_and_power_safely(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "BAT0"; base.mkdir()
            for key, value in {"type": "Battery", "capacity": "82", "status": "Charging",
                               "energy_full": "800", "energy_full_design": "1000",
                               "cycle_count": "245", "voltage_now": "12000000",
                               "power_now": "18000000"}.items():
                (base / key).write_text(value)
            result = HARDWARE.battery_info(directory)[0]
        self.assertEqual(result["cycle_count"], 245)
        self.assertEqual(result["voltage_volts"], 12.0)
        self.assertEqual(result["power_watts"], 18.0)
        self.assertEqual(result["capacity_percent"], 82)

    def test_power_source_inventory_reports_adapter_connection_state(self):
        with tempfile.TemporaryDirectory() as directory:
            ac = Path(directory) / "AC"; ac.mkdir()
            (ac / "type").write_text("Mains")
            (ac / "online").write_text("1")
            usb = Path(directory) / "USB"; usb.mkdir()
            (usb / "type").write_text("USB")
            (usb / "online").write_text("0")
            result = HARDWARE.power_source_inventory(directory)
        self.assertEqual(result["sources"][0]["online"], 1)
        self.assertEqual(result["sources"][1]["online"], 0)
        report = HARDWARE.format_power_source_inventory(result)
        self.assertIn("connected", report)
        self.assertIn("does not control charging", report)

    def test_power_source_inventory_handles_unavailable_telemetry(self):
        result = HARDWARE.power_source_inventory("/path/missing")
        self.assertFalse(result["available"])


    def test_cpu_performance_inventory_reports_frequency_and_thermal_zones(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "cpu"
            policy = root / "cpufreq" / "policy0"; policy.mkdir(parents=True)
            for key, value in {"scaling_cur_freq": "2400000", "scaling_min_freq": "800000",
                               "scaling_max_freq": "4200000", "scaling_governor": "schedutil"}.items():
                (policy / key).write_text(value)
            thermal = Path(directory) / "thermal" / "thermal_zone0"; thermal.mkdir(parents=True)
            (thermal / "type").write_text("x86_pkg_temp")
            (thermal / "temp").write_text("72000")
            result = HARDWARE.cpu_performance_inventory(str(root), str(thermal.parent))
        self.assertEqual(result["policies"][0]["current_mhz"], 2400.0)
        self.assertEqual(result["policies"][0]["maximum_mhz"], 4200.0)
        self.assertEqual(result["thermal_zones"][0]["celsius"], 72.0)
        report = HARDWARE.format_cpu_performance_inventory(result)
        self.assertIn("schedutil", report)
        self.assertIn("does not change governors", report)

    def test_cpu_performance_inventory_handles_unavailable_telemetry(self):
        result = HARDWARE.cpu_performance_inventory("/missing/cpu", "/missing/thermal")
        self.assertFalse(result["available"])
        self.assertIn("telemetry are unavailable", HARDWARE.format_cpu_performance_inventory(result))

    def test_hardware_report_includes_cpu_performance_diagnostics(self):
        report = HARDWARE.format_hardware({"cpu_performance": {"available": True, "policies": [], "thermal_zones": []}})
        self.assertIn("CPU PERFORMANCE AND THERMAL TELEMETRY", report)

    def test_temperature_sensor_thresholds(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "hwmon0"; base.mkdir()
            (base / "name").write_text("testchip")
            (base / "temp1_input").write_text("91000")
            (base / "temp1_label").write_text("CPU")
            result = HARDWARE.temperatures(directory)
            self.assertEqual(result[0]["celsius"], 91.0)
            self.assertEqual(result[0]["health"], "warning")

    def test_processor_name_and_the_computer_s_own_usb_controllers(self):
        with tempfile.TemporaryDirectory() as directory:
            info = Path(directory) / "cpuinfo"; info.write_text("processor\t: 0\nmodel\t\t: 142\nmodel name\t: Intel(R) Core(TM) i5\n\nprocessor\t: 1\nmodel\t\t: 142\n")
            self.assertEqual(HARDWARE.cpu_info(str(info)), {"model": "Intel(R) Core(TM) i5", "logical_cores": 2})
            for name in ("usb1", "1-0:1.0", "1-1"): (Path(directory) / name).mkdir()
            for name in ("usb1", "1-1"):
                (Path(directory) / name / "idVendor").write_text("1d6b\n"); (Path(directory) / name / "idProduct").write_text("0002\n")
            found = {x["name"]: [y["code"] for y in x["issues"]] for x in HARDWARE.usb_inventory(directory, False)["devices"]}
        self.assertEqual(found, {"usb1": [], "1-1": ["usb_no_interfaces"]})

    def test_no_battery_is_not_a_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(HARDWARE.battery_info(directory), [])

    def test_disk_service_reports_health_without_a_password(self):
        import json
        p = "org.freedesktop.UDisks2."
        def b(path, drive): return {p + "Block": {"Device": {"type": "ay", "data": [*path.encode(), 0]}, "Drive": {"type": "o", "data": drive}}}
        def d(model, size=10**9, optical=False): return {p + "Drive": {"Model": {"type": "s", "data": model}, "Size": {"type": "t", "data": size}, "Optical": {"type": "b", "data": optical}}}
        answer = json.dumps({"type": "a{oa{sa{sv}}}", "data": [{
            "/b/sda1": {**b("/dev/sda1", "/d/A"), p + "Partition": {}}, "/b/sda": b("/dev/sda", "/d/A"), "/b/nvme0n1": b("/dev/nvme0n1", "/d/N"),
            "/b/sr0": b("/dev/sr0", "/d/O"), "/d/O": d("DVD", 10**9, True), "/d/U": d("Stick"),
            "/d/A": {**d("Old Disk"), p + "Drive.Ata": {"SmartUpdated": {"type": "t", "data": 5}, "SmartFailing": {"type": "b", "data": True}, "SmartPowerOnSeconds": {"type": "t", "data": 7200}}},
            "/d/N": {**d("Fast Disk"), p + "NVMe.Controller": {"SmartUpdated": {"type": "t", "data": 5}, "SmartCriticalWarning": {"type": "as", "data": []}, "SmartTemperature": {"type": "q", "data": 313}}}}]})
        disks = {x["device"]: x for x in HARDWARE._udisks_health(answer)}
        self.assertEqual({k: v["status"] for k, v in disks.items()}, {"/dev/sda": "warning", "/dev/nvme0n1": "healthy", "U": "unknown"})
        self.assertIn("2 hours in use", disks["/dev/sda"]["detail"]); self.assertIn("40 °C", disks["/dev/nvme0n1"]["detail"])
        for wrong in ("", "{}", "[]", '{"data": []}', '{"data": [3]}'): self.assertEqual(HARDWARE._udisks_health(wrong), [])
        report = HARDWARE.format_hardware({"disks": {"status": "ok", "devices": list(disks.values()), "detail": ""}})
        self.assertIn("/dev/sda · WARNING · Old Disk · FAILING", report)

    def test_report_shows_what_the_checks_really_return(self):
        with patch.object(HARDWARE.subprocess, "run", side_effect=FileNotFoundError()):
            self.assertIn("SMART data unavailable", HARDWARE.format_hardware(HARDWARE.collect_hardware()))

    def test_battery_of_a_mouse_is_left_out(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, scope in (("BAT0", "System"), ("hidpp_battery_0", "Device")):
                folder = Path(directory) / name; folder.mkdir()
                for key, value in (("type", "Battery"), ("scope", scope), ("capacity", "50")): (folder / key).write_text(value + "\n")
            self.assertEqual([x["name"] for x in HARDWARE.battery_info(directory)], ["BAT0"])

    def test_smart_scan_unavailable_is_handled(self):
        with patch.object(HARDWARE.subprocess, "run", side_effect=FileNotFoundError()):
            result = HARDWARE.disk_health()
        self.assertEqual(result["status"], "unavailable")

    def test_smart_health_status_is_parsed(self):
        scan = type("Result", (), {"stdout": "/dev/sda -d sat # drive\n", "returncode": 0})()
        check = type("Result", (), {"stdout": '{ "smart_status": {"passed": true} }', "returncode": 0})()
        with patch.object(HARDWARE.subprocess, "run", side_effect=[FileNotFoundError(), scan, check]):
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
            "batteries": [], "temperatures": [], "disks": {"status": "unavailable", "devices": [], "detail": ""}})
        self.assertIn("No battery detected", report)
        self.assertIn("No readable temperature sensors", report)
        self.assertIn("SMART data unavailable", report)


    def test_memory_info_reports_swap_pressure_and_oom_counter(self):
        with tempfile.TemporaryDirectory() as directory:
            mem = Path(directory) / "meminfo"
            pressure = Path(directory) / "pressure"
            vmstat = Path(directory) / "vmstat"
            mem.write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\nSwapTotal: 2000 kB\nSwapFree: 500 kB\n")
            pressure.write_text("some avg10=12.50 avg60=4.00 avg300=1.00 total=12345\nfull avg10=0.50 avg60=0.10 avg300=0.01 total=321\n")
            vmstat.write_text("pgfault 123\noom_kill 7\n")
            result = HARDWARE.memory_info(str(mem), str(pressure), str(vmstat))
        self.assertEqual(result["swap_used_percent"], 75.0)
        self.assertEqual(result["pressure"]["some"]["avg10"], 12.5)
        self.assertEqual(result["oom_kill_count"], 7)

    def test_memory_info_handles_missing_pressure_and_swap(self):
        with tempfile.TemporaryDirectory() as directory:
            mem = Path(directory) / "meminfo"
            mem.write_text("MemTotal: 1000 kB\nMemAvailable: 500 kB\n")
            result = HARDWARE.memory_info(str(mem), str(Path(directory) / "missing"),
                                          str(Path(directory) / "missing-vmstat"))
        self.assertEqual(result["used_percent"], 50.0)
        self.assertIsNone(result["swap_used_percent"])
        self.assertEqual(result["pressure"], {})
        self.assertIsNone(result["oom_kill_count"])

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
        self.assertEqual(HARDWARE.camera_inventory("/path/that/does/not/exist")["devices"], [])
        self.assertTrue(HARDWARE.camera_inventory("/path/that/does/not/exist")["available"])
        unavailable = HARDWARE.camera_inventory(__file__)  # cannot be listed
        self.assertFalse(unavailable["available"])
        self.assertIn("could not be determined", HARDWARE.format_camera_inventory(unavailable))


    def test_audio_inventory_reports_cards_and_playback_capture_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            cards = Path(directory) / "proc" / "asound"
            sys_root = Path(directory) / "sys" / "sound"
            dev_root = Path(directory) / "dev" / "snd"
            cards.mkdir(parents=True)
            (cards / "cards").write_text(" 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n")
            (sys_root / "card0").mkdir(parents=True)
            (sys_root / "card0" / "id").write_text("PCH")
            dev_root.mkdir(parents=True)
            (dev_root / "pcmC0D0p").touch()
            (dev_root / "pcmC0D0c").touch()
            with patch.object(HARDWARE.os, "stat", return_value=type("Info", (), {"st_mode": 0o020000})()):
                with patch.object(HARDWARE.os, "access", side_effect=[True, True, True, False]):
                    result = HARDWARE.audio_inventory(str(cards), str(sys_root), str(dev_root))
        self.assertTrue(result["available"])
        self.assertEqual(result["cards"][0]["name"], "HDA Intel PCH")
        self.assertEqual([item["direction"] for item in result["endpoints"]], ["capture", "playback"])
        report = HARDWARE.format_audio_inventory(result)
        self.assertIn("AUDIO DEVICES AND MICROPHONE DIAGNOSTICS", report)
        self.assertIn("never plays, records", report)

    def test_audio_inventory_handles_missing_cards_and_unavailable_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            result = HARDWARE.audio_inventory(directory, directory, directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["cards"], [])
        self.assertEqual(result["endpoints"], [])
        self.assertIn("No ALSA sound cards", HARDWARE.format_audio_inventory(result))
        unavailable = HARDWARE.audio_inventory("/path/missing", "/path/missing", "/path/missing")
        self.assertFalse(unavailable["available"])
        self.assertIn("could not be determined", HARDWARE.format_audio_inventory(unavailable))

    def test_hardware_report_includes_audio_diagnostics(self):
        report = HARDWARE.format_hardware({"audio": {"available": True, "cards": [], "endpoints": []}})
        self.assertIn("AUDIO DEVICES AND MICROPHONE DIAGNOSTICS", report)


    def test_input_inventory_reports_keyboard_mouse_and_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "sys" / "input"
            dev = Path(directory) / "dev" / "input"
            hardware = Path(directory) / "devices" / "platform"
            for event, label, caps in (("event0", "USB Keyboard", ("1", "", "")),
                                       ("event1", "USB Optical Mouse", ("1", "7", "")),
                                       ("event2", "I2C Touchpad", ("1", "0", "3"))):
                device = hardware / event
                (device / "capabilities").mkdir(parents=True)
                (device / "name").write_text(label)
                (device / "capabilities" / "key").write_text(caps[0])
                (device / "capabilities" / "rel").write_text(caps[1])
                (device / "capabilities" / "abs").write_text(caps[2])
                event_dir = root / event
                event_dir.mkdir(parents=True)
                (event_dir / "device").symlink_to(device, target_is_directory=True)
                dev.mkdir(parents=True, exist_ok=True)
                (dev / event).touch()
            with patch.object(HARDWARE.os, "stat", return_value=type("Info", (), {"st_mode": 0o020000})()):
                with patch.object(HARDWARE.os, "access", return_value=True):
                    result = HARDWARE.input_device_inventory(str(root), str(dev))
        self.assertTrue(result["available"])
        self.assertEqual([item["kind"] for item in result["devices"]],
                         ["keyboard", "mouse", "touchpad"])
        report = HARDWARE.format_input_device_inventory(result)
        self.assertIn("never opens input event nodes", report)
        self.assertIn("records keystrokes", report)

    def test_input_inventory_handles_empty_and_unavailable_sysfs(self):
        with tempfile.TemporaryDirectory() as directory:
            result = HARDWARE.input_device_inventory(directory, directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"], [])
        self.assertIn("No Linux input event nodes", HARDWARE.format_input_device_inventory(result))
        unavailable = HARDWARE.input_device_inventory("/path/missing", "/path/missing")
        self.assertFalse(unavailable["available"])
        self.assertIn("could not be determined", HARDWARE.format_input_device_inventory(unavailable))

    def test_hardware_report_includes_input_device_diagnostics(self):
        report = HARDWARE.format_hardware({"input_devices": {"available": True, "devices": []}})
        self.assertIn("KEYBOARD, MOUSE AND TOUCH INPUT DIAGNOSTICS", report)


    def test_cooling_fan_inventory_reports_rpm_and_hardware_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            chip = Path(directory) / "hwmon0"
            chip.mkdir()
            (chip / "name").write_text("thinkpad")
            (chip / "fan1_input").write_text("2400")
            (chip / "fan1_label").write_text("CPU fan")
            (chip / "fan1_fault").write_text("0")
            (chip / "fan2_input").write_text("0")
            (chip / "fan2_fault").write_text("1")
            result = HARDWARE.cooling_fan_inventory(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["fans"][0]["rpm"], 2400)
        self.assertEqual(result["fans"][0]["status"], "reported")
        self.assertEqual(result["fans"][1]["status"], "fault")
        report = HARDWARE.format_cooling_fan_inventory(result)
        self.assertIn("CPU fan", report)
        self.assertIn("Hardware reports a fan fault", report)
        self.assertIn("does not set PWM values", report)

    def test_cooling_fan_inventory_handles_missing_and_unavailable_telemetry(self):
        with tempfile.TemporaryDirectory() as directory:
            result = HARDWARE.cooling_fan_inventory(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["fans"], [])
        self.assertIn("No readable fan tachometers", HARDWARE.format_cooling_fan_inventory(result))
        unavailable = HARDWARE.cooling_fan_inventory("/path/missing")
        self.assertFalse(unavailable["available"])
        self.assertIn("does not establish a cooling fault",
                      HARDWARE.format_cooling_fan_inventory(unavailable))

    def test_hardware_report_includes_cooling_diagnostics(self):
        report = HARDWARE.format_hardware({"cooling": {"available": True, "fans": []}})
        self.assertIn("COOLING AND FAN DIAGNOSTICS", report)



    def test_pci_inventory_parses_bound_and_unbound_devices(self):
        output = ("00:1f.6 Ethernet controller [0200]: Intel Ethernet [8086:1234]\n"
                  "\tSubsystem: Example\n\tKernel driver in use: e1000e\n"
                  "03:00.0 Network controller [0280]: Example WiFi [1234:5678]\n"
                  "\tKernel modules: iwlwifi\n")
        completed = type("Result", (), {"returncode": 0, "stdout": output})()
        with patch.object(HARDWARE.shutil, "which", return_value="/usr/bin/lspci"):
            with patch.object(HARDWARE.subprocess, "run", return_value=completed):
                result = HARDWARE.pci_device_inventory()
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"][0]["category"], "network")
        self.assertEqual(result["devices"][0]["driver"], "e1000e")
        self.assertIsNone(result["devices"][1]["driver"])
        report = HARDWARE.format_pci_device_inventory(result)
        self.assertIn("Candidate modules: iwlwifi", report)
        self.assertIn("not automatically faulty", report)
        self.assertIn("does not load/unload modules", report)

    def test_pci_inventory_handles_missing_tool_and_query_failure(self):
        with patch.object(HARDWARE.shutil, "which", return_value=None):
            unavailable = HARDWARE.pci_device_inventory()
        self.assertFalse(unavailable["available"])
        with patch.object(HARDWARE.shutil, "which", return_value="/usr/bin/lspci"):
            with patch.object(HARDWARE.subprocess, "run", side_effect=HARDWARE.subprocess.TimeoutExpired("lspci", 8)):
                failed = HARDWARE.pci_device_inventory()
        self.assertFalse(failed["available"])

    def test_hardware_report_includes_pci_diagnostics(self):
        report = HARDWARE.format_hardware({"pci": {"available": True, "devices": []}})
        self.assertIn("PCI DEVICES AND DRIVER DIAGNOSTICS", report)

 
    def test_thunderbolt_inventory_reports_controller_and_authorization(self):
        with tempfile.TemporaryDirectory() as directory:
            domain = Path(directory) / "domain0"; domain.mkdir()
            (domain / "security").write_text("user")
            (domain / "iommu_dma_protection").write_text("1")
            device = Path(directory) / "0-1"; device.mkdir()
            (device / "authorized").write_text("0")
            (device / "vendor_name").write_text("Example")
            (device / "device_name").write_text("Dock")
            (device / "rx_speed").write_text("20.0 Gb/s")
            result = HARDWARE.thunderbolt_inventory(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["controllers"][0]["security"], "user")
        self.assertEqual(result["devices"][0]["authorized"], 0)
        report = HARDWARE.format_thunderbolt_inventory(result)
        self.assertIn("authorize only a device you recognize", report)
        self.assertIn("never authorizes devices", report)

    def test_thunderbolt_inventory_handles_missing_and_empty_sysfs(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = HARDWARE.thunderbolt_inventory(directory)
        self.assertTrue(empty["available"])
        self.assertEqual(empty["devices"], [])
        missing = HARDWARE.thunderbolt_inventory("/path/that/does/not/exist")
        self.assertFalse(missing["available"])
        self.assertIn("unavailable", HARDWARE.format_thunderbolt_inventory(missing).lower())

    def test_hardware_report_includes_thunderbolt_diagnostics(self):
        report = HARDWARE.format_hardware({"thunderbolt": {"available": True, "controllers": [], "devices": []}})
        self.assertIn("THUNDERBOLT AND USB-C DOCK DIAGNOSTICS", report)



    def test_filesystem_inventory_reports_capacity_inodes_and_read_only_mounts(self):
        with tempfile.TemporaryDirectory() as directory:
            mountinfo = Path(directory) / "mountinfo"
            mountinfo.write_text("36 25 8:1 / " + directory.replace(" ", "\\\\040") +
                                 " ro,relatime - ext4 /dev/sda1 rw\n")
            stats = type("Stats", (), {"f_blocks": 100, "f_frsize": 4096,
                "f_bavail": 5, "f_bfree": 5, "f_files": 1000, "f_favail": 50})()
            with patch.object(HARDWARE.os, "statvfs", return_value=stats):
                result = HARDWARE.filesystem_inventory(str(mountinfo))
        self.assertTrue(result["available"])
        self.assertEqual(result["mounts"][0]["filesystem"], "ext4")
        self.assertTrue(result["mounts"][0]["read_only"])
        self.assertEqual(result["mounts"][0]["inode_used_percent"], 95.0)
        report = HARDWARE.format_filesystem_inventory(result)
        self.assertIn("Critical capacity pressure", report)
        self.assertIn("High inode usage", report)


    def test_removable_storage_inventory_reports_usb_drive_and_mount_state(self):
        payload = {"blockdevices": [{"name": "sdb", "path": "/dev/sdb", "type": "disk",
            "tran": "usb", "rm": False, "ro": False, "size": 32000000000,
            "model": "USB Flash", "children": [{"name": "sdb1", "path": "/dev/sdb1",
            "type": "part", "tran": "usb", "rm": False, "ro": True, "size": 31900000000,
            "fstype": "vfat", "label": "BACKUP", "mountpoints": ["/media/user/BACKUP"]}]}]}
        completed = type("Result", (), {"returncode": 0, "stdout": json.dumps(payload)})()
        with patch.object(HARDWARE.shutil, "which", return_value="/usr/bin/lsblk"):
            with patch.object(HARDWARE.subprocess, "run", return_value=completed):
                result = HARDWARE.removable_storage_inventory()
        self.assertTrue(result["available"])
        self.assertEqual(len(result["devices"]), 2)
        partition = result["devices"][1]
        self.assertTrue(partition["read_only"])
        self.assertEqual(partition["mountpoints"], ["/media/user/BACKUP"])
        report = HARDWARE.format_removable_storage_inventory(result)
        self.assertIn("read-only", report)
        self.assertIn("does not mount, format", report)

    def test_removable_storage_inventory_handles_missing_tool_and_bad_json(self):
        with patch.object(HARDWARE.shutil, "which", return_value=None):
            self.assertFalse(HARDWARE.removable_storage_inventory()["available"])
        completed = type("Result", (), {"returncode": 0, "stdout": "not-json"})()
        with patch.object(HARDWARE.shutil, "which", return_value="/usr/bin/lsblk"):
            with patch.object(HARDWARE.subprocess, "run", return_value=completed):
                result = HARDWARE.removable_storage_inventory()
        self.assertFalse(result["available"])

    def test_hardware_report_includes_removable_storage_diagnostics(self):
        report = HARDWARE.format_hardware({"removable_storage": {"available": True, "devices": []}})
        self.assertIn("REMOVABLE STORAGE AND USB DRIVE DIAGNOSTICS", report)

    def test_filesystem_inventory_handles_unavailable_mountinfo(self):
        result = HARDWARE.filesystem_inventory("/missing/mountinfo")
        self.assertFalse(result["available"])
        self.assertIn("Mount information unavailable", HARDWARE.format_filesystem_inventory(result))



    def test_collect_hardware_includes_power_source_and_cpu_performance(self):
        with patch.object(HARDWARE, "cpu_info", return_value={}), \
             patch.object(HARDWARE, "memory_info", return_value={}), \
             patch.object(HARDWARE, "battery_info", return_value=[]), \
             patch.object(HARDWARE, "power_source_inventory", return_value={"available": True, "sources": []}), \
             patch.object(HARDWARE, "cpu_performance_inventory", return_value={"available": True, "policies": [], "thermal_zones": []}), \
             patch.object(HARDWARE, "temperatures", return_value=[]), \
             patch.object(HARDWARE, "disk_health", return_value={}), \
             patch.object(HARDWARE, "usb_inventory", return_value={}), \
             patch.object(HARDWARE, "camera_inventory", return_value={}), \
             patch.object(HARDWARE, "audio_inventory", return_value={}), \
             patch.object(HARDWARE, "input_device_inventory", return_value={}), \
             patch.object(HARDWARE, "cooling_fan_inventory", return_value={}), \
             patch.object(HARDWARE, "pci_device_inventory", return_value={}), \
             patch.object(HARDWARE, "thunderbolt_inventory", return_value={}), \
             patch.object(HARDWARE, "filesystem_inventory", return_value={}), \
             patch.object(HARDWARE, "removable_storage_inventory", return_value={}):
            result = HARDWARE.collect_hardware()
        self.assertIn("power_sources", result)
        self.assertIn("cpu_performance", result)
        report = HARDWARE.format_hardware(result)
        self.assertIn("POWER ADAPTER AND EXTERNAL POWER", report)
        self.assertIn("CPU PERFORMANCE AND THERMAL TELEMETRY", report)


    def test_battery_info_reports_runtime_charge_limits_and_temperature(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "BAT0"; base.mkdir()
            values = {"type": "Battery", "capacity": "60", "status": "Discharging",
                      "energy_full": "60000000", "energy_full_design": "70000000",
                      "energy_now": "30000000", "power_now": "10000000",
                      "charge_control_start_threshold": "40",
                      "charge_control_end_threshold": "80", "temp": "325"}
            for key, value in values.items():
                (base / key).write_text(value)
            result = HARDWARE.battery_info(directory)[0]
        self.assertEqual(result["estimated_hours"], 3.0)
        self.assertEqual(result["charge_start_threshold"], 40)
        self.assertEqual(result["charge_end_threshold"], 80)
        self.assertEqual(result["temperature_celsius"], 32.5)
        report = HARDWARE.format_hardware({"batteries": [result]})
        self.assertIn("Approximate time remaining: 3.0 hours", report)
        self.assertIn("Charge limit thresholds: start 40% · stop 80%", report)

    def test_battery_info_ignores_invalid_charge_thresholds_and_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "BAT0"; base.mkdir()
            for key, value in {"type": "Battery", "capacity": "50", "status": "Unknown",
                               "charge_control_start_threshold": "120",
                               "charge_control_end_threshold": "-1",
                               "temp": "999999"}.items():
                (base / key).write_text(value)
            result = HARDWARE.battery_info(directory)[0]
        self.assertIsNone(result["estimated_hours"])
        self.assertIsNone(result["charge_start_threshold"])
        self.assertIsNone(result["charge_end_threshold"])
        self.assertIsNone(result["temperature_celsius"])

if __name__ == "__main__": unittest.main()
