"""Tests for Paksa display and graphics diagnostics."""
import importlib.util
import json
import unittest
from unittest.mock import patch
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/display_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_display_diagnostics", SOURCE)
DISPLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DISPLAY)


class DisplayDiagnosticsTests(unittest.TestCase):
    def test_kscreen_parser_reads_connected_disabled_and_geometry(self):
        size = {"width": 1920, "height": 1080}   # as kscreen-doctor 6 answers, shortened
        modes = [{"id": "1", "name": "800x600@60", "refreshRate": 60.3, "size": {"width": 800, "height": 600}},
                 {"id": "2", "name": "1920x1080@60", "refreshRate": 59.999, "size": size}]
        output = json.dumps({"outputs": [
            {"id": 1, "name": "eDP-1", "connected": True, "enabled": True, "currentModeId": "2", "modes": modes, "pos": {"x": 0, "y": 0}, "size": size},
            {"id": 2, "name": "HDMI-A-1", "connected": True, "enabled": False, "currentModeId": "", "modes": modes, "pos": {"x": 0, "y": 0}}]})
        result = DISPLAY._parse_kscreen(output)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["resolution"], "1920x1080")
        self.assertEqual(result[0]["position"], [0, 0])
        self.assertTrue(result[0]["enabled"])
        self.assertFalse(result[1]["enabled"])

    def test_unreadable_kscreen_answer_is_not_a_missing_monitor(self):
        for text in ("", "[]", '{"outputs": [{}]}', "Output: 1 eDP-1"):
            self.assertEqual(DISPLAY._parse_kscreen(text), [])
        with patch.object(DISPLAY.shutil, "which", side_effect=lambda name: name if name == "kscreen-doctor" else None), \
             patch.object(DISPLAY, "_run", return_value={"returncode": 0, "stdout": "nonsense", "stderr": ""}):
            self.assertEqual(DISPLAY.diagnose_display(DISPLAY.collect_display())["cause"], "display_probe_unavailable")

    def test_xrandr_parser_reads_active_mode_and_refresh(self):
        output = ("Screen 0: minimum 8 x 8, current 1920 x 1080, maximum 32767 x 32767\n"
                  "HDMI-1 connected primary 1920x1080+0+0  (normal left inverted right x axis y axis)\n"
                  "   1920x1080  60.00*+ 59.94\n"
                  "DP-1 disconnected (normal left inverted right x axis y axis)\n")
        result = DISPLAY._parse_xrandr(output)
        self.assertEqual(result[0]["resolution"], "1920x1080")
        self.assertEqual(result[0]["refresh_hz"], 60.0)
        self.assertFalse(result[1]["connected"])

    def test_collect_prefers_kscreen_and_reads_gpu(self):
        with patch.object(DISPLAY.shutil, "which", side_effect=lambda name: "/usr/bin/" + name if name in ("kscreen-doctor", "lspci") else None), \
             patch.object(DISPLAY, "_run", side_effect=[
                 {"returncode": 0, "stdout": '{"outputs": [{"name": "eDP-1", "connected": true, "enabled": true}]}', "stderr": ""},
                 {"returncode": 0, "stdout": "00:02.0 VGA compatible controller: Intel Graphics\n\tKernel driver in use: i915\n", "stderr": ""}]):
            result = DISPLAY.collect_display()
        self.assertEqual(result["probe"], "kscreen-doctor")
        self.assertEqual(result["monitors"][0]["name"], "eDP-1")
        self.assertEqual(result["gpu"]["devices"][0]["driver"], "i915")

    def test_diagnosis_detects_no_display(self):
        result = {"probe_available": True, "monitors": [], "gpu": {"available": False, "devices": []}}
        self.assertEqual(DISPLAY.diagnose_display(result)["cause"], "no_display_detected")

    def test_diagnosis_detects_connected_but_disabled_monitor(self):
        result = {"probe_available": True, "monitors": [{"connected": True, "enabled": False}],
                  "gpu": {"available": False, "devices": []}}
        self.assertEqual(DISPLAY.diagnose_display(result)["cause"], "connected_display_disabled")

    def test_diagnosis_flags_unbound_gpu_only_when_all_controllers_lack_driver(self):
        result = {"probe_available": True, "monitors": [{"connected": True, "enabled": True}],
                  "gpu": {"available": True, "devices": [{"driver": None}]}}
        self.assertEqual(DISPLAY.diagnose_display(result)["cause"], "gpu_driver_unbound")
        result["gpu"]["devices"].append({"driver": "i915"})
        self.assertEqual(DISPLAY.diagnose_display(result)["cause"], "display_detected")

    def test_probe_unavailable_is_not_a_hardware_failure(self):
        result = {"probe_available": False, "monitors": [], "gpu": {"available": False, "devices": []}}
        self.assertEqual(DISPLAY.diagnose_display(result)["cause"], "display_probe_unavailable")
        self.assertIn("not proof", DISPLAY.format_display(result))

    def test_display_settings_launcher_uses_fixed_module(self):
        with patch.object(DISPLAY.shutil, "which", side_effect=lambda name: "/usr/bin/kcmshell6" if name == "kcmshell6" else None), \
             patch.object(DISPLAY.os, "access", return_value=True), \
             patch.object(DISPLAY.subprocess, "Popen") as launch:
            result = DISPLAY.open_display_settings()
        self.assertTrue(result["started"])
        self.assertEqual(launch.call_args.args[0], ["/usr/bin/kcmshell6", "kcm_kscreen"])
        self.assertNotIn("shell", launch.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
