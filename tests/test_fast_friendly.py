"""Targeted performance, first-use and release validation regressions."""
import ast
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "overlay/usr/bin/@OS_ID@-center"


class Responsiveness(unittest.TestCase):
    def setUp(self):
        self.tree = ast.parse(CENTER.read_text())

    def test_no_synchronous_service_calls_on_startup(self):
        cls = next(n for n in self.tree.body if isinstance(n, ast.ClassDef) and n.name == "Center")
        methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}
        for name in ("__init__", "attacks_page", "show_attacks", "refresh", "_probe_status"):
            for node in ast.walk(methods[name]):
                if isinstance(node, ast.Call):
                    self.assertNotEqual(getattr(node.func, "id", ""), "run", name)
                    self.assertNotIn(getattr(node.func, "attr", ""), {"waitForFinished", "waitForStarted", "wait"}, name)
        self.assertIn("timer.start(3000)", ast.unparse(methods["_probe_status"]))
        self.assertIn("QTimer.singleShot(0, self.refresh)", ast.unparse(methods["__init__"]))

    def test_unknown_network_status_disables_toggle(self):
        cls = next(n for n in self.tree.body if isinstance(n, ast.ClassDef) and n.name == "Center")
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_network_status")
        namespace = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "", "exec"), namespace)
        class Button:
            def setEnabled(self, value): self.enabled = value
            def setText(self, value): self.text = value
        class Window: network = Button()
        window = Window()
        for state, expected in (("enabled", False), ("disabled", True), ("", None), ("unexpected", None)):
            namespace["_network_status"](window, state)
            self.assertIs(window.offline, expected)
            self.assertEqual(window.network.enabled, expected is not None)

    def test_catalogue_uses_one_read_only_package_query(self):
        method = next(n for n in self.tree.body if isinstance(n, ast.FunctionDef) and n.name == "application_package_statuses")
        namespace = {"subprocess": subprocess, "re": re, "os": os}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "", "exec"), namespace)
        query = namespace["application_package_statuses"]
        result = subprocess.CompletedProcess([], 1, "firefox\tinstalled\n", "dpkg-query: no packages found matching other\n")
        with patch.object(subprocess, "run", return_value=result) as run:
            self.assertEqual(query(["firefox", "other", "firefox", "--bad"]), {"firefox": "Installed", "other": "Not installed"})
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][-3:], ["--", "firefox", "other"])
        self.assertEqual(run.call_args.kwargs["timeout"], 5)
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("dpkg-query", 5)):
            self.assertEqual(query(["firefox"]), {"firefox": "Status unavailable"})
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 2, "", "db error")):
            self.assertEqual(query(["firefox"]), {"firefox": "Status unavailable"})

    def test_default_launchers_exist_in_both_themes(self):
        for theme in ("light", "dark"):
            layout = ROOT / f"overlay/usr/share/plasma/look-and-feel/org.@OS_ID@.{theme}/contents/layouts/org.kde.plasma.desktop-layout.js"
            for desktop in ("@OS_ID@-center.desktop", "org.kde.dolphin.desktop", "firefox.desktop", "systemsettings.desktop"):
                self.assertIn("applications:" + desktop, layout.read_text())
        action = ROOT / "overlay/usr/share/applications/@OS_ID@-center.desktop"
        self.assertIn("Exec=@OS_ID@-center --speed", action.read_text())


class BuildAndBenchmark(unittest.TestCase):
    def test_resolver_refresh_and_strict_apt(self):
        text = (ROOT / "scripts/lib.sh").read_text()
        self.assertIn("refresh_build_dns", text)
        self.assertIn("APT::Update::Error-Mode=any", text)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); (p / "etc").mkdir()
            host = p / "host"; upstream = p / "upstream"
            host.write_text("nameserver 127.0.0.53\n")
            upstream.write_text("nameserver 192.0.2.53\n")
            fn = text[text.index("refresh_build_dns() {"):text.index("in_fs() {")]
            fn = fn.replace("=/etc/resolv.conf", f"={host}").replace("=/run/systemd/resolve/resolv.conf", f"={upstream}")
            target = p / "etc/resolv.conf"
            link = p / "do-not-modify"; link.write_text("original")
            target.symlink_to(link)
            subprocess.run(["bash", "-eu", "-c", f"FS={p}\n{fn}\nrefresh_build_dns"], check=True)
            self.assertEqual(target.read_text(), upstream.read_text())
            self.assertEqual(link.read_text(), "original")
            self.assertFalse(target.is_symlink())
            host.write_text("nameserver 192.0.2.54\n")
            subprocess.run(["bash", "-eu", "-c", f"FS={p}\n{fn}\nrefresh_build_dns"], check=True)
            self.assertEqual(target.read_text(), host.read_text())

    def test_iso_checks_tamper_and_missing_boot_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for directory in ("scripts", "config", "output", "bin"): (p / directory).mkdir()
            shutil.copy(ROOT / "scripts/verify-iso.sh", p / "scripts")
            (p / "config/os.conf").write_text("OS_ID=paksa\nOS_VERSION=1.0\n")
            iso = p / "output/paksa-1.0-amd64.iso"; iso.write_bytes(b"fixture only, not a real ISO")
            manifest = iso.with_suffix(".iso.sha256")
            manifest.write_text(hashlib.sha256(iso.read_bytes()).hexdigest() + "  " + iso.name + "\n")
            stub = p / "bin/xorriso"
            stub.write_text("""#!/bin/sh
case "$*" in
  *report_el_torito*) printf 'El Torito boot img : 1 BIOS y none\n'; [ "$MISSING_UEFI" = 1 ] || printf 'El Torito boot img : 2 UEFI y none\n'; exit 0 ;;
  */casper*) printf "'filesystem.squashfs' 'vmlinuz' 'initrd' 'filesystem.manifest'\n" ;;
  */EFI/BOOT*) printf "'BOOTX64.EFI' 'grubx64.efi'\n" ;;
  */boot/grub*) printf "'grub.cfg' 'bios.img'\n" ;;
esac
""")
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{p}/bin:{os.environ['PATH']}", "MISSING_UEFI": "0"}
            def run(): return subprocess.run(["bash", str(p / "scripts/verify-iso.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(run().returncode, 0)
            env["MISSING_UEFI"] = "1"
            self.assertIn("Missing bootable UEFI image", run().stderr)
            env["MISSING_UEFI"] = "0"; iso.write_bytes(b"tampered")
            self.assertIn("SHA-256 mismatch", run().stderr)

    def test_benchmark_counters(self):
        spec = importlib.util.spec_from_file_location("paksa_benchmark", ROOT / "scripts/benchmark-desktop.py")
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp); (proc / "meminfo").write_text("MemTotal: 4096000 kB\nMemAvailable: 3072000 kB\n")
            (proc / "stat").write_text("cpu 100 0 10 400 0 0 0 0 99 0\n")
            self.assertEqual(module.cpu_times(proc), (510, 400))
            self.assertEqual(module.mem_available(proc), (1024000 * 1024, 4096000 * 1024))
            self.assertEqual(module.cpu_busy((100, 80), (200, 160)), 20.0)
            self.assertIsNone(module.cpu_busy((100, 80), (90, 75)))
            report = module.collect(2, 1, proc, sleep=lambda _: None)
            self.assertEqual(report["idle_used_memory_median_mib"], 1000)
            self.assertIsNone(report["idle_cpu_median_percent"])


if __name__ == "__main__":
    unittest.main()
