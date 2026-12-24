"""Tests for read-only Paksa battery and power diagnostics."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/power_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_power_diagnostics", SOURCE)
POWER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POWER)

class PowerDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "power"
        self.root.mkdir()
        self.cpu = Path(self.temp.name) / "cpu"
        (self.cpu / "cpu0/cpufreq").mkdir(parents=True)

    def write(self, device, key, value):
        folder = self.root / device
        folder.mkdir(exist_ok=True)
        (folder / key).write_text(str(value))

    def test_reads_battery_health_charge_and_cycles(self):
        values = {"type": "Battery", "capacity": "75", "status": "Discharging",
                  "energy_full": "75000000", "energy_full_design": "100000000",
                  "cycle_count": "420", "temp": "315"}
        for key, value in values.items():
            self.write("BAT0", key, value)
        battery = POWER._battery(str(self.root), "BAT0")
        self.assertEqual(battery["capacity_percent"], 75)
        self.assertEqual(battery["health_percent"], 75.0)
        self.assertEqual(battery["cycle_count"], 420)
        self.assertEqual(battery["temperature_c"], 31.5)

    def test_falls_back_to_charge_capacity(self):
        for key, value in {"type": "Battery", "charge_full": "8000000",
                           "charge_full_design": "10000000"}.items():
            self.write("BAT0", key, value)
        self.assertEqual(POWER._battery(str(self.root), "BAT0")["health_percent"], 80.0)

    def test_invalid_capacity_and_status_are_ignored(self):
        for key, value in {"type": "Battery", "capacity": "250", "status": "mystery"}.items():
            self.write("BAT0", key, value)
        battery = POWER._battery(str(self.root), "BAT0")
        self.assertIsNone(battery["capacity_percent"])
        self.assertIsNone(battery["status"])

    def test_detects_ac_online_and_battery(self):
        for key, value in {"type": "Battery", "capacity": "60", "status": "Charging"}.items():
            self.write("BAT0", key, value)
        for key, value in {"type": "Mains", "online": "1"}.items():
            self.write("AC", key, value)
        with patch.object(POWER, "_power_profile", return_value="balanced"), \
             patch.object(POWER, "_cpu_governor", return_value="schedutil"):
            result = POWER.collect_power(str(self.root), str(self.cpu))
        self.assertTrue(result["ac_detected"])
        self.assertTrue(result["ac_online"])
        self.assertEqual(len(result["batteries"]), 1)

    def test_detects_adapter_but_offline(self):
        for key, value in {"type": "USB_C", "online": "0"}.items():
            self.write("ucsi-source-psy-USBC000:001", key, value)
        with patch.object(POWER, "_power_profile", return_value=None), \
             patch.object(POWER, "_cpu_governor", return_value=None):
            result = POWER.collect_power(str(self.root), str(self.cpu))
        self.assertTrue(result["ac_detected"])
        self.assertFalse(result["ac_online"])

    def test_battery_of_a_mouse_is_not_the_computer_s(self):
        for key, value in {"type": "Battery", "scope": "Device", "capacity": "5", "status": "Discharging"}.items():
            self.write("hidpp_battery_0", key, value)
        self.assertEqual(POWER.collect_power(self.root, self.cpu)["batteries"], [])

    def test_no_battery_is_normal_not_a_failure(self):
        finding = POWER.diagnose_power({"batteries": []})[0]
        self.assertEqual(finding["level"], "info")
        self.assertIn("No battery", finding["title"])

    def test_low_health_warns_without_claiming_certain_replacement(self):
        findings = POWER.diagnose_power({"batteries": [{"health_percent": 55.0,
                                                        "capacity_percent": 50,
                                                        "status": "Discharging"}]})
        self.assertEqual(findings[0]["level"], "warning")
        self.assertIn("may be appropriate", findings[0]["detail"])

    def test_ac_discharge_and_charge_limit_are_distinguished(self):
        findings = POWER.diagnose_power({"ac_online": True, "batteries": [
            {"health_percent": 90, "capacity_percent": 80, "status": "Discharging"},
            {"status": "Not charging"}]})
        titles = [item["title"] for item in findings]
        self.assertIn("Adapter detected while battery reports discharging", titles)
        self.assertIn("Battery is not charging while external power is present", titles)

    def test_power_saver_recommendation_only_when_performance_profile_on_battery(self):
        findings = POWER.diagnose_power({"power_profile": "performance",
                                         "batteries": [{"status": "Discharging"}]})
        self.assertIn("Performance power profile is active on battery",
                      [item["title"] for item in findings])

    def test_report_excludes_device_identifiers_and_paths(self):
        report = POWER.format_power({"batteries": [{"serial": "secret-serial-123",
                                                     "capacity_percent": 50,
                                                     "status": "Discharging"}],
                                     "raw_path": "/sys/private"})
        self.assertNotIn("secret-serial-123", report)
        self.assertNotIn("/sys/private", report)
        self.assertIn("Read-only", report)

if __name__ == "__main__":
    unittest.main()
