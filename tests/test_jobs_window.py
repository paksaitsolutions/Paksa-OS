"""The window of Daily jobs: every page and button leads somewhere, checks judge what they read, and reports are shown whole."""
import ast, datetime, os, re, sys, types, unittest
from pathlib import Path
from unittest import mock
LIB = Path(__file__).resolve().parents[1] / "overlay/usr/lib"; OWN = LIB / "@OS_ID@"
WINDOW, CHECKS, JOBS = (p.read_text() for p in (OWN / "jobs_window.py", OWN / "checks_window.py", LIB.parent / "bin/@OS_ID@-jobs"))
sys.path[:0] = [str(OWN), str(LIB / "paksa-ai")]
import catalogue, check_up


def functions(text, *names, **scope):
    exec("\n".join(ast.get_source_segment(text, n) for n in ast.parse(text).body if getattr(n, "name", "") in names), scope); return [scope[n] for n in names]


class Window(unittest.TestCase):
    def test_everything_it_asks_of_the_jobs_exists(self):
        there = {n.id for n in ast.walk(ast.parse(JOBS)) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {n.name for n in ast.parse(JOBS).body if isinstance(n, ast.FunctionDef)} | {a.asname or a.name for n in ast.parse(JOBS).body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        self.assertEqual(set(re.findall(r"\bj\.(\w+)", WINDOW)) - there, set())

    def test_every_job_has_a_switch(self):
        for job in ("sort", "old", "cache", "pdf", "report"): self.assertRegex(WINDOW, rf'\n +(?:for row in \()?\(?"{job}", ')

    def test_everything_it_opens_exists(self):
        names = [t[1] for t in catalogue.THINGS]; asked = re.findall(r'open_from_catalogue\((?:self|window), "([^"]+)"\)', WINDOW + CHECKS) + re.findall(r'place\("([^"]+)"\)', CHECKS) + re.findall(r'guided\([^)]*, "([^"]+)"\)', CHECKS)
        self.assertGreater(len(asked), 8); self.assertEqual([n for n in asked if n not in names], [])
        pages = re.findall(r'addTab\([^\n]*?"([A-Z][\w &]+)"\)', WINDOW + CHECKS); self.assertEqual(len(pages), 17); self.assertEqual(pages.count("Intelligent Device Manager"), 1); self.assertEqual(len(set(pages)), len(pages)); self.assertEqual([n for n in re.findall(r'tabs\.open\("([^"]+)"\)', WINDOW) if n not in pages], [])
        for told in re.findall(r"Daily jobs → ([A-Z][a-z]+(?: [A-Z][a-z]+)*)", (LIB / "paksa-ai/check_up.py").read_text()): self.assertIn(told, pages)

    def test_diagnostic_report_export_is_private_and_never_overwrites(self):
        import tempfile, stat
        save, = functions(CHECKS, "save_diagnostic_report", os=os)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "report.txt")
            self.assertEqual(save(path, "Device report\n"), path)
            self.assertEqual(Path(path).read_text(), "Device report\n")
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                save(path, "replacement")
            self.assertEqual(Path(path).read_text(), "Device report\n")
        self.assertIn('looks.push("Save report", self.save_report', CHECKS)
        self.assertIn('os.O_EXCL', CHECKS)
        self.assertIn('FileExistsError', CHECKS)
        self.assertIn('self.save.setVisible(bool(result))', CHECKS)

    def test_storage_report_export_is_preview_based_and_never_overwrites(self):
        self.assertIn('looks.push("Export CSV report", self.export_storage_report)', WINDOW)
        self.assertIn('open(path, "x", encoding="utf-8", newline="")', WINDOW)
        self.assertIn('self.export_button.setEnabled(False)', WINDOW)
        self.assertIn('csv.writer(stream).writerows(rows)', WINDOW)

    def test_measures_only_while_it_is_seen(self): self.assertIn('if name == "Performance": self.measure(); self.show_startup(); self.timer.start()\n        else: self.timer.stop()', WINDOW); self.assertIn("if self.isMinimized(): return", WINDOW)

    def test_slow_work_is_not_done_in_the_window(self):
        for work in ("scan_storage(", "running_services("): self.assertEqual(WINDOW.count(work), 1); self.assertIn("Task(lambda: " + work, WINDOW)

    def test_next_reminder(self):
        when, words, often = functions(WINDOW, "next_time", "when_words", "how_often", datetime=datetime); now = datetime.datetime(2026, 12, 25, 12, 0)  # a Friday
        self.assertEqual(when({"time": "11:00", "days": list(range(7))}, now), datetime.datetime(2026, 12, 26, 11)); self.assertEqual(when({"time": "13:00", "days": [4]}, now), datetime.datetime(2026, 12, 25, 13)); self.assertEqual(when({"time": "11:00", "days": [4]}, now), datetime.datetime(2027, 1, 1, 11))
        self.assertIsNone(when({"time": "11:00", "date": "2026-12-25"}, now)); self.assertEqual(when({"time": "11:00", "date": "2027-02-01"}, now), datetime.datetime(2027, 2, 1, 11))
        self.assertEqual([words(datetime.datetime(2026, 12, d, 9), now) for d in (25, 26, 28)], ["today at 09:00", "tomorrow at 09:00", "Monday at 09:00"]); self.assertEqual(words(datetime.datetime(2027, 1, 1, 9), now), "01 January at 09:00")
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]; self.assertEqual([often({"days": d}, days) for d in (list(range(7)), [0, 1, 2, 3, 4], [2], [0, 1, 2, 3, 6])], ["every day", "Monday to Friday", "every Wednesday", "every Monday and Tuesday and Wednesday and Thursday and Sunday"])

    def test_names_of_programs(self):
        name, = functions(WINDOW, "short_name", os=os, re=re)
        for command, wanted in {"/usr/lib/firefox/firefox -contentproc": "firefox", "/usr/bin/python3 -I /usr/bin/paksa-center": "paksa-center", "[kworker/0:1]": "0:1]", "python3": "python3", "": "", "/bin/sh /": "sh", "sshd: user": "sshd"}.items(): self.assertEqual(name(command), wanted, command)


class Checks(unittest.TestCase):
    def test_a_report_is_shown_whole(self):
        sections, = functions(CHECKS, "sections"); self.assertEqual(sections("PAKSA\n\nONE\n  a\n    b\n\nEMPTY\n\nTWO\n  c"), [("ONE", ["a", "  b"]), ("TWO", ["c"])])
        import audio_diagnostics, device_doctor, display_diagnostics, driver_review, hardware_diagnostics, network_diagnostics, package_diagnostics, power_diagnostics, startup_diagnostics
        for report in (audio_diagnostics.format_audio, display_diagnostics.format_display, hardware_diagnostics.format_hardware, network_diagnostics.format_diagnostics, package_diagnostics.format_package_health, power_diagnostics.format_power, startup_diagnostics.format_startup, device_doctor.format_device_diagnostics, driver_review.format_driver_review):
            text = report({}); parts = sections(text); self.assertGreater(len(parts), 1, report.__name__); squeeze = lambda s: re.sub(r"\s+", " ", s)
            shown = squeeze(" ".join(t + " " + " ".join(lines) for t, lines in parts))
            for line in text.split("\n")[1:]:
                if line.startswith("  "): self.assertIn(squeeze(line.strip()), shown, report.__name__)

    def test_a_check_judges_the_result_it_is_given(self):
        never = mock.Mock(side_effect=AssertionError("it looked again")); import audio_diagnostics, device_doctor, hardware_diagnostics, network_diagnostics, power_diagnostics, startup_diagnostics
        with mock.patch.object(network_diagnostics, "run_diagnostics", never), mock.patch.object(audio_diagnostics, "collect_audio", never), mock.patch.object(power_diagnostics, "collect_power", never), mock.patch.object(startup_diagnostics, "collect_startup", never), \
             mock.patch.object(device_doctor, "_printers", never), mock.patch.object(device_doctor, "_bluetooth", never), mock.patch.object(hardware_diagnostics, "disk_health", never):
            self.assertEqual(check_up.check_printer({"service": "failed"})[0][3], "printing-start"); self.assertEqual(check_up.check_bluetooth({"service": "failed"})[0][3], "bluetooth-start"); self.assertEqual(check_up.check_sound({"services": {"pipewire": "failed"}})[0][0], "bad")
            self.assertIn("worn", check_up.check_battery({"batteries": [{"health_percent": 50}]})[0][1]); self.assertEqual(check_up.check_startup({"system_failed_units": ["a.service"]})[0][3], "open:Secure Startup Repair"); self.assertIn("ACME", check_up.check_disk({"devices": [{"status": "warning", "detail": "ACME · BAD"}]})[0][1])

    def test_networks_that_are_switched_off_can_be_turned_on(self):
        off = {"network_manager": {"status": "ok", "devices": []}}
        self.assertEqual(check_up.check_network({**off, "networking": {"repair": "network-on"}})[0][3], "network-on"); self.assertEqual(check_up.check_network({**off, "wifi_power": {"repair": "connectivity-wifi-on"}})[0][3], "wifi-on")
        self.assertNotEqual(check_up.check_network({**off, "wifi_power": {"repair": "connectivity-wifi-on"}, "wifi_radio": {"hard_blocked": True}})[0][1], check_up.NETWORK["software_radio_block"][0])

    def test_a_stopped_print_service_is_not_ready(self):
        import device_doctor
        for said, ready in (("scheduler is running", True), ("scheduler is not running", False)):
            with mock.patch.object(device_doctor, "_run", lambda command, said=said, **_: {"returncode": 0, "stdout": said, "stderr": ""}): self.assertIs(device_doctor._printers()["scheduler_ready"], ready)

    def test_heat(self):
        judge, = functions(CHECKS, "judge_hardware", check_up=types.SimpleNamespace(check_disk=lambda health: [("good", "", "")]))
        self.assertEqual(judge({"temperatures": [{"sensor": "CPU", "celsius": 104, "health": "warning"}]})[0][0], "bad"); self.assertEqual(judge({"temperatures": [{"sensor": "CPU", "celsius": 40, "health": "ok"}]})[0][0], "good")


if __name__ == "__main__": unittest.main()
