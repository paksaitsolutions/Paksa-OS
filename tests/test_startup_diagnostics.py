"""Tests for read-only Paksa boot and startup diagnostics."""
import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
SOURCE=Path(__file__).resolve().parents[1]/"overlay/usr/lib/@OS_ID@/startup_diagnostics.py"
SPEC=importlib.util.spec_from_file_location("paksa_startup_diagnostics",SOURCE)
STARTUP=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(STARTUP)
class StartupDiagnosticsTests(unittest.TestCase):
    def test_failed_unit_parser_returns_only_unit_names(self):
        r={"returncode":0,"stdout":"foo.service loaded failed failed Service secret\nbar.mount loaded failed failed Disk\n"}
        self.assertEqual(STARTUP._failed_units(r),["bar.mount","foo.service"])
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
        with patch.object(STARTUP.shutil,"which",side_effect=lambda n:"/usr/bin/"+n), patch.object(STARTUP,"_run",side_effect=[{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"","stderr":""},{"returncode":0,"stdout":"Startup finished in 2.0s (kernel) + 9.0s (userspace) = 11.0s","stderr":""},{"returncode":0,"stdout":"1.0s test.service","stderr":""},{"returncode":0,"stdout":"","stderr":""}]), patch.object(STARTUP,"_bootloader_inventory",return_value={"grub_config_present":True,"systemd_boot_installed":False,"query_available":True}):
            r=STARTUP.collect_startup([{"name":"Example","scope":"User"}])
        self.assertEqual(r["system_failed_units"],[]); self.assertEqual(r["boot_duration_seconds"],11.0)
        self.assertEqual(r["fstab_check"],"passed"); self.assertEqual(r["autostart_entries"][0]["name"],"Example")
    def test_report_never_exposes_raw_mount_or_journal_content(self):
        r={"system_failed_units":[],"user_failed_units":[],"fstab_check":"issues","bootloader":{},"autostart_entries":[],"raw_journal":"password=secret","fstab_contents":"UUID=private"}
        out=STARTUP.format_startup(r)
        self.assertNotIn("password=secret",out); self.assertNotIn("UUID=private",out); self.assertIn("Read-only",out)
if __name__=="__main__": unittest.main()