"""Tests for read-only Paksa Performance Monitor telemetry."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/performance.py"
SPEC = importlib.util.spec_from_file_location("paksa_performance", SOURCE)
PERFORMANCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PERFORMANCE)


def make_proc(root):
    root = Path(root)
    (root / "stat").write_text("cpu 100 20 30 400 10 0 0 0 0 0\n")
    (root / "meminfo").write_text(
        "MemTotal:       1000 kB\nMemAvailable:    400 kB\nMemFree:         200 kB\n"
        "SwapTotal:       500 kB\nSwapFree:         100 kB\n"
    )
    (root / "diskstats").write_text(
        "   8 0 sda 10 0 100 0 20 0 200 0 0 0 0\n"
        "   7 0 loop0 10 0 900 0 20 0 800 0 0 0 0\n"
    )
    proc = root / "123"
    proc.mkdir(exist_ok=True)
    fields = ["0"] * 22
    fields[0] = "S"
    fields[11], fields[12], fields[19], fields[21] = "10", "5", "12345", "2"
    (proc / "stat").write_text("123 (test process) " + " ".join(fields))
    (proc / "cmdline").write_bytes(b"/usr/bin/test-app\0--safe\0")


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "proc"
        self.root.mkdir()
        make_proc(self.root)

    def test_cpu_memory_and_disk_counters(self):
        self.assertEqual(PERFORMANCE.cpu_times(str(self.root)), (560, 410))
        memory = PERFORMANCE.memory_info(str(self.root))
        self.assertEqual(memory["total"], 1000 * 1024)
        self.assertEqual(memory["available"], 400 * 1024)
        self.assertEqual(memory["used"], 600 * 1024)
        self.assertEqual(memory["swap_used"], 400 * 1024)
        self.assertEqual(PERFORMANCE.disk_io_bytes(str(self.root)), (100 * 512, 200 * 512))

    def test_process_snapshot_handles_parenthesized_process_names(self):
        rows = PERFORMANCE.process_snapshot(str(self.root))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["pid"], 123)
        self.assertEqual(rows[0]["name"], "/usr/bin/test-app --safe")
        self.assertEqual(rows[0]["cpu_ticks"], 15)
        self.assertEqual(rows[0]["start_ticks"], 12345)
        self.assertEqual(rows[0]["rss"], 2 * os.sysconf("SC_PAGE_SIZE"))

    def test_cpu_and_process_interval_calculations(self):
        self.assertEqual(PERFORMANCE.cpu_percent((100, 80), (200, 130)), 50.0)
        previous = {"time": 10.0, "processes": [{"pid": 123, "cpu_ticks": 10, "start_ticks": 99, "rss": 100}]}
        current = {"time": 12.0, "processes": [{"pid": 123, "cpu_ticks": 30, "start_ticks": 99, "rss": 200}]}
        rows = PERFORMANCE.process_usage(previous, current, cpu_count=1)
        self.assertEqual(rows[0]["cpu_percent"], 10.0)
        current["processes"][0]["start_ticks"] = 100
        self.assertEqual(PERFORMANCE.process_usage(previous, current, cpu_count=1)[0]["cpu_percent"], 0.0)

    def test_startup_entries_honor_user_hidden_override(self):
        system = Path(self.temp.name) / "system"
        user = Path(self.temp.name) / "user" / "autostart"
        system.mkdir()
        user.mkdir(parents=True)
        (system / "same.desktop").write_text("[Desktop Entry]\nType=Application\nName=System App\n")
        (system / "other.desktop").write_text("[Desktop Entry]\nType=Application\nName=Other App\n")
        (user / "same.desktop").write_text("[Desktop Entry]\nType=Application\nHidden=true\n")
        (user / "user.desktop").write_text("[Desktop Entry]\nType=Application\nName=User App\n")
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(user.parent)}):
            result = PERFORMANCE.startup_entries(home=str(Path(self.temp.name) / "home"), system_dir=str(system))
        self.assertEqual([item["name"] for item in result], ["Other App", "User App"])

    def test_running_services_uses_fixed_read_only_systemctl_arguments(self):
        completed = type("Result", (), {"returncode": 0, "stdout": "dbus.service loaded active running D-Bus\n"})()
        with patch.object(PERFORMANCE.subprocess, "run", return_value=completed) as run:
            self.assertEqual(PERFORMANCE.running_services(), ["dbus.service"])
        self.assertEqual(run.call_args.args[0], ["systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--no-pager"])
        self.assertEqual(run.call_args.kwargs["timeout"], 3)


    def test_performance_advice_flags_low_memory_swap_and_disk(self):
        current = {"memory": {"total": 1000, "available": 40, "swap_total": 1000, "swap_used": 800},
                   "disk": {"total": 1000, "free": 30}}
        advice = PERFORMANCE.performance_advice(current)
        titles = [item["title"] for item in advice]
        self.assertIn("Very low available RAM", titles)
        self.assertIn("Swap is heavily occupied", titles)
        self.assertIn("Home storage is nearly full", titles)
        self.assertTrue(all(item["level"] in {"warning", "notice", "good"} for item in advice))

    def test_performance_advice_identifies_heavy_process_without_action(self):
        current = {"memory": {"total": 1000, "available": 500, "swap_total": 0, "swap_used": 0},
                   "disk": {"total": 1000, "free": 500}}
        processes = [{"pid": 77, "name": "render-job", "cpu_percent": 65.0, "rss": 250}]
        advice = PERFORMANCE.performance_advice(current, processes)
        titles = [item["title"] for item in advice]
        self.assertIn("High CPU activity: render-job", titles)
        self.assertIn("Large memory footprint: render-job", titles)

    def test_performance_advice_reports_clear_snapshot_without_false_alarm(self):
        current = {"memory": {"total": 1000, "available": 700, "swap_total": 1000, "swap_used": 0},
                   "disk": {"total": 1000, "free": 700}}
        advice = PERFORMANCE.performance_advice(current)
        self.assertEqual(len(advice), 1)
        self.assertEqual(advice[0]["level"], "good")

    def test_invalid_proc_data_is_handled(self):
        (self.root / "stat").write_text("not proc data\n")
        self.assertEqual(PERFORMANCE.cpu_times(str(self.root)), (0, 0))
        self.assertEqual(PERFORMANCE.process_snapshot(str(Path(self.temp.name) / "missing")), [])


if __name__ == "__main__":
    unittest.main()
