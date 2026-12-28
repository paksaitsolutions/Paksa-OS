"""Tests for desktop launcher diagnostics."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/launcher_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_launcher_diagnostics", SOURCE)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class LauncherDiagnosticsTests(unittest.TestCase):
    def test_detects_missing_exec_without_running_it(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "broken.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Broken App\nExec=paksa-no-such-binary %U\n")
            result = MOD.collect_launcher_health([root])
        self.assertEqual(result["issues"][0]["reason"], "exec_missing")
        self.assertEqual(result["issues"][0]["name"], "Broken App")

    def test_ignores_hidden_and_non_application_entries(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "hidden.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Hidden\nHidden=true\nExec=missing-hidden\n")
            Path(root, "link.desktop").write_text(
                "[Desktop Entry]\nType=Link\nName=Link\nExec=missing-link\n")
            result = MOD.collect_launcher_health([root])
        self.assertEqual(result["issues"], [])

    def test_tryexec_missing_is_reported(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "missing.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Missing\nTryExec=paksa-missing\nExec=/bin/true\n")
            result = MOD.collect_launcher_health([root])
        self.assertEqual(result["issues"][0]["reason"], "try_exec_missing")

    def test_empty_inventory_is_not_called_healthy(self):
        diagnosis = MOD.diagnose_launcher_health({"available": False, "issues": []})
        self.assertEqual(diagnosis["cause"], "inventory_unavailable")

    def test_no_missing_target_is_distinct_from_unavailable(self):
        diagnosis = MOD.diagnose_launcher_health({"available": True, "issues": []})
        self.assertEqual(diagnosis["cause"], "no_missing_launcher_target")


if __name__ == "__main__":
    unittest.main()
