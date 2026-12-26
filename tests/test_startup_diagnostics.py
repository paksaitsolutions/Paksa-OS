"""Tests for read-only Paksa boot and startup diagnostics."""
import importlib.util, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
SOURCE=Path(__file__).resolve().parents[1]/"overlay/usr/lib/@OS_ID@/startup_diagnostics.py"
SPEC=importlib.util.spec_from_file_location("paksa_startup_diagnostics",SOURCE)
STARTUP=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(STARTUP)
class StartupDiagnosticsTests(unittest.TestCase):
    def test_failed_unit_parser_returns_only_unit_names(self):
        r={"returncode":0,"stdout":"foo.service loaded failed failed Service secret\nbar.mount loaded failed failed Disk\n"}
        self.assertEqual(STARTUP._failed_units(r),["bar.mount","foo.service"])
    def test_timer_parser_reports_names_and_activation_targets_only(self):
        result={"returncode":0,"stdout":"NEXT LEFT LAST PASSED UNIT ACTIVATES\nMon 2026-12-28 02:00:00 1h Sun 2026-12-27 01:00:00 2min apt-daily.timer apt-daily.service\n"}
        self.assertEqual(STARTUP._timer_units(result),[{"unit":"apt-daily.timer","activates":"apt-daily.service"}])
        self.assertIsNone(STARTUP._timer_units({"returncode":1,"stdout":""}))
    def test_boot_duration_parser(self):
        self.assertEqual(STARTUP._boot_duration("Startup finished in 2.1s (kernel) + 8.2s (userspace) = 10.3s"),10.3)
        self.assertEqual(STARTUP._boot_duration("Startup finished in 52.608s (kernel) + 39.555s (userspace) = 1min 32.164s \ngraphical.target reached after 39.549s in userspace."),92.164)
        self.assertIsNone(STARTUP._boot_duration("unavailable"))
    def test_slow_unit_parser(self):
        self.assertEqual([x["unit"] for x in STARTUP._slow_units("2.1s NetworkManager.service\n1.2s app.scope")],["NetworkManager.service","app.scope"])
    def test_system_failures_take_priority(self):
        self.assertEqual(STARTUP.diagnose_startup({"system_failed_units":["network.service"],"user_failed_units":[]})["cause"],"failed_system_units")
    def test_user_failures_are_separate(self):
        self.assertEqual(STARTUP.diagnose_startup({"system_failed_units":[],"user_failed_units":["app.service"]})["cause"],"failed_user_units")
    def test_mount_validation_issue_is_advisory(self):
        d=STARTUP.diagnose_startup({"system_failed_units":[],"user_failed_units":[],"fstab_check":"issues"})
        self.assertEqual(d["cause"],"fstab_validation_issues"); self.assertIn("recovery path",d["next_step"])
    def test_slow_boot_threshold(self):
        self.assertEqual(STARTUP.diagnose_startup({"system_failed_units":[],"user_failed_units":[],"fstab_check":"passed","boot_duration_seconds":75.0})["cause"],"slow_boot")
    def test_missing_bootloader_inventory_is_not_declared_broken(self):
        r={"system_failed_units":[],"user_failed_units":[],"fstab_check":"passed","bootloader":{"query_available":False}}
        self.assertEqual(STARTUP.diagnose_startup(r)["cause"],"startup_healthy_or_inconclusive")
    def test_collection_uses_read_only_queries(self):
        with patch.object(STARTUP.shutil,"which",side_effect=lambda n:"/usr/bin/"+n), patch.object(STARTUP,"_run",side_effect=[{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"Startup finished in 2.0s (kernel) + 9.0s (userspace) = 11.0s","stderr":""},{"returncode":0,"stdout":"1.0s test.service","stderr":""},{"returncode":0,"stdout":"","stderr":""}]), patch.object(STARTUP,"_bootloader_inventory",return_value={"grub_config_present":True,"systemd_boot_installed":False,"query_available":True}):
            r=STARTUP.collect_startup([{"name":"Example","scope":"User"}])
        self.assertEqual(r["system_failed_units"],[]); self.assertEqual(r["boot_duration_seconds"],11.0)
        self.assertEqual(r["fstab_check"],"passed"); self.assertEqual(r["autostart_entries"][0]["name"],"Example")
    def test_report_never_exposes_raw_mount_or_journal_content(self):
        r={"system_failed_units":[],"user_failed_units":[],"fstab_check":"issues","bootloader":{},"autostart_entries":[],"raw_journal":"password=secret","fstab_contents":"UUID=private"}
        out=STARTUP.format_startup(r)
        self.assertNotIn("password=secret",out); self.assertNotIn("UUID=private",out); self.assertIn("Read-only",out)
    def test_desktop_autostart_inventory_reads_entries_without_executing_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            user=Path(directory)/"user"; system=Path(directory)/"system"
            user.mkdir(); system.mkdir()
            (user/"enabled.desktop").write_text("[Desktop Entry]\nType=Application\nName=Clipboard Helper\nExec=do-not-run\n")
            (user/"disabled.desktop").write_text("[Desktop Entry]\nType=Application\nName=Old Agent\nHidden=true\n")
            (system/"enabled.desktop").write_text("[Desktop Entry]\nType=Application\nName=Lower Priority\n")
            (system/"system.desktop").write_text("[Desktop Entry]\nType=Application\nName=System Monitor\nX-GNOME-Autostart-enabled=false\n")
            entries=STARTUP.desktop_autostart_inventory([(str(user),"User"),(str(system),"System")])
        by_name={x["name"]:x for x in entries}
        self.assertTrue(by_name["Clipboard Helper"]["enabled"])
        self.assertFalse(by_name["Old Agent"]["enabled"])
        self.assertFalse(by_name["System Monitor"]["enabled"])
        self.assertNotIn("Lower Priority",by_name)
        self.assertEqual(by_name["Clipboard Helper"]["scope"],"User")

    def test_desktop_autostart_inventory_ignores_invalid_and_symlink_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"broken.desktop").write_text("not a desktop entry")
            target=root/"target"; target.write_text("[Desktop Entry]\nName=Target\n")
            (root/"linked.desktop").symlink_to(target)
            (root/"too-large.desktop").write_text("[Desktop Entry]\n"+"X"*33000)
            entries=STARTUP.desktop_autostart_inventory([(directory,"User")])
        self.assertEqual(entries,[])

    def test_startup_report_shows_enabled_and_disabled_autostart(self):
        report=STARTUP.format_startup({"system_failed_units":[],"user_failed_units":[],
            "bootloader":{},"autostart_entries":[{"name":"Agent","scope":"User","enabled":True},
            {"name":"Legacy","scope":"System","enabled":False}]})
        self.assertIn("1 enabled · 1 disabled",report)
        self.assertIn("Legacy (System) · disabled",report)

    def test_startup_report_includes_scheduled_timers(self):
        report=STARTUP.format_startup({"system_failed_units":[],"user_failed_units":[], "bootloader":{}, "autostart_entries":[], "system_timers":[{"unit":"backup.timer","activates":"backup.service"}], "user_timers":[]})
        self.assertIn("backup.timer → backup.service",report)
        self.assertIn("No timers reported.",report)

if __name__=="__main__": unittest.main()