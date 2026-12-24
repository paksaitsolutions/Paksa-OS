"""Tests for Paksa user-session audio diagnostics."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/audio_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_audio_diagnostics", SOURCE)
AUDIO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIO)


class AudioDiagnosticsTests(unittest.TestCase):
    def healthy(self):
        return {"services": {"pipewire.service": "active", "pipewire-pulse.service": "active",
                             "wireplumber.service": "active"},
                "server_available": True, "server_name": "PulseAudio (on PipeWire 1.2)",
                "sinks": {"available": True, "devices": [{"name": "alsa_output.pci-1.analog-stereo", "state": "RUNNING"}]},
                "sources": {"available": True, "devices": [{"name": "alsa_input.pci-1.analog-stereo", "state": "RUNNING"}]},
                "default_sink": "alsa_output.pci-1.analog-stereo",
                "default_source": "alsa_input.pci-1.analog-stereo",
                "sink_volume": {"available": True, "level_percent": 65, "muted": False},
                "source_volume": {"available": True, "level_percent": 80, "muted": False}}

    def test_collect_audio_uses_only_fixed_read_only_commands(self):
        with patch.object(AUDIO, "_user_service", return_value="active"), \
             patch.object(AUDIO, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Server Name: PulseAudio (on PipeWire)\n", "stderr": ""},
                {"returncode": 0, "stdout": "1\talsa_output.test\tdriver\tfloat32le 2ch 48000Hz\tRUNNING\n", "stderr": ""},
                {"returncode": 0, "stdout": "2\talsa_input.test\tdriver\tfloat32le 2ch 48000Hz\tRUNNING\n", "stderr": ""},
                {"returncode": 0, "stdout": "alsa_output.test\n", "stderr": ""},
                {"returncode": 0, "stdout": "alsa_input.test\n", "stderr": ""},
                {"returncode": 0, "stdout": "Volume: 0.65\n", "stderr": ""},
                {"returncode": 0, "stdout": "Volume: 0.80\n", "stderr": ""}]
            result = AUDIO.collect_audio()
        self.assertTrue(result["server_available"])
        self.assertEqual(result["default_sink"], "alsa_output.test")
        self.assertEqual(result["sink_volume"]["level_percent"], 65)
        self.assertEqual(run.call_args_list[0].args[0], ["pactl", "info"])

    def test_volume_parser_detects_muted_and_rejects_invalid_values(self):
        with patch.object(AUDIO, "_run", return_value={"returncode": 0, "stdout": "Volume: 0.00 [MUTED]\n", "stderr": ""}):
            self.assertEqual(AUDIO._volume("@DEFAULT_AUDIO_SINK@")["muted"], True)
        with patch.object(AUDIO, "_run", return_value={"returncode": 0, "stdout": "Volume: nan\n", "stderr": ""}):
            self.assertFalse(AUDIO._volume("@DEFAULT_AUDIO_SINK@")["available"])
        with patch.object(AUDIO, "_run", return_value={"returncode": 0, "stdout": "Volume: 99.0\n", "stderr": ""}):
            self.assertFalse(AUDIO._volume("@DEFAULT_AUDIO_SINK@")["available"])

    def test_diagnosis_identifies_inactive_audio_services(self):
        result = self.healthy()
        result["server_available"] = False
        result["services"]["wireplumber.service"] = "inactive"
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "audio_services_unavailable")

    def test_diagnosis_identifies_missing_output_and_input(self):
        result = self.healthy()
        result["sinks"]["devices"] = []
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "no_output_device")
        result = self.healthy()
        result["sources"]["devices"] = []
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "no_input_device")

    def test_diagnosis_identifies_missing_default_routes(self):
        result = self.healthy()
        result["default_sink"] = "missing"
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "default_output_missing")
        result = self.healthy()
        result["default_source"] = None
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "default_input_missing")

    def test_diagnosis_identifies_muted_output_and_bluetooth_profiles(self):
        result = self.healthy()
        result["sink_volume"]["muted"] = True
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "output_muted")
        result = self.healthy()
        result["sinks"]["devices"].append({"name": "bluez_output.headset", "state": "RUNNING"})
        result["default_sink"] = "bluez_output.headset"
        result["sinks"]["devices"].append({"name": "bluez_output.headset", "state": "RUNNING"})
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "bluetooth_audio_output")
        result = self.healthy()
        result["sources"]["devices"].append({"name": "bluez_input.headset", "state": "RUNNING"})
        result["default_source"] = "bluez_input.headset"
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "bluetooth_audio_input")

    def test_bluetooth_audio_classification_requires_present_endpoint(self):
        result = self.healthy()
        result["sinks"]["devices"].append({"name": "bluez_output.headset", "state": "RUNNING"})
        result["default_sink"] = "bluez_output.headset"
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "bluetooth_audio_output")
        result = self.healthy()
        result["sources"]["devices"].append({"name": "bluez_input.headset", "state": "RUNNING"})
        result["default_source"] = "bluez_input.headset"
        result["sources"]["devices"].append({"name": "bluez_input.headset", "state": "RUNNING"})
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "bluetooth_audio_input")

    def test_speaker_monitor_is_not_a_microphone(self):
        listing = {"returncode": 0, "stdout": "2\talsa_output.test.monitor\tPipeWire\ts16le\tIDLE\n", "stderr": ""}
        with patch.object(AUDIO, "_run", return_value=listing):
            self.assertEqual(AUDIO._device_list("sources")["devices"], [])

    def test_muted_speaker_is_reported_also_without_a_microphone(self):
        result = self.healthy()
        result["sources"]["devices"] = []
        result["sink_volume"]["muted"] = True
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "output_muted")

    def test_healthy_audio_reports_application_specific_next_step(self):
        result = self.healthy()
        self.assertEqual(AUDIO.diagnose_audio(result)["cause"], "audio_devices_available")
        report = AUDIO.format_audio(result)
        self.assertIn("never records", report)
        self.assertIn("application volume", report)

    def test_sound_settings_launcher_uses_fixed_module(self):
        with patch.object(AUDIO.shutil, "which", side_effect=lambda name: "/usr/bin/kcmshell6" if name == "kcmshell6" else None), \
             patch.object(AUDIO.os, "access", return_value=True), \
             patch.object(AUDIO.subprocess, "Popen") as launch:
            result = AUDIO.open_sound_settings()
        self.assertTrue(result["started"])
        self.assertEqual(launch.call_args.args[0], ["/usr/bin/kcmshell6", "kcm_pulseaudio"])
        self.assertNotIn("shell", launch.call_args.kwargs)

    def test_restart_audio_services_is_user_scoped_and_fixed(self):
        with patch.object(AUDIO, "_run", return_value={"returncode": 0, "stdout": "", "stderr": ""}) as run:
            result = AUDIO.restart_audio_services()
        self.assertTrue(result["success"])
        self.assertEqual(run.call_args.args[0], ["systemctl", "--user", "restart", "wireplumber.service",
                                                 "pipewire-pulse.service", "pipewire.service"])
        self.assertNotIn("pkexec", run.call_args.args[0])
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_missing_tools_fail_closed(self):
        with patch.object(AUDIO.subprocess, "run", side_effect=FileNotFoundError()):
            result = AUDIO._run(["pactl", "info"])
        self.assertIsNone(result["returncode"])
        self.assertFalse(AUDIO.diagnose_audio({"server_available": False})["cause"] == "audio_devices_available")


if __name__ == "__main__":
    unittest.main()
