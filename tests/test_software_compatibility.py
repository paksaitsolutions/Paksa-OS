"""Software migration routes are fixed and diagnostics never execute Windows files."""
import pathlib
import runpy
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
M = SimpleNamespace(**{k: v for k, v in runpy.run_path(str(ROOT / "overlay/usr/lib/@OS_ID@/software_compatibility.py")).items() if not k.startswith("__")})


class SoftwareCompatibilityTests(unittest.TestCase):
    def test_alternatives_only_use_manifest_packages_and_fixed_routes(self):
        packages = {line.split("#")[0].strip() for name in ("packages.list", "optional-applications.list")
                    for line in (ROOT / "config" / name).read_text().splitlines()}
        keys = set()
        for key, _, name, executable, package, detail in M.ALTERNATIVES:
            self.assertNotIn(key, keys)
            keys.add(key)
            self.assertIn(package, packages)
            self.assertTrue(detail)
            self.assertEqual(M.alternative_actions(key, lambda _: True), ((executable,), ("plasma-discover", "--search", name)))
            self.assertEqual(M.alternative_actions(key, lambda _: False), (None, None))
        for bad in (None, [], "", "wine", "documents; sh", "/tmp/setup.exe", "x" * 500):
            self.assertIsNone(M.alternative(bad))
            self.assertEqual(M.alternative_actions(bad), (None, None))
        self.assertEqual(M.BOTTLES_LISTING, ("xdg-open", "appstream://com.usebottles.bottles"))

    def test_inventory_never_launches_wine_and_matches_exact_flatpak_id(self):
        paths = {"wine": "/usr/bin/wine", "flatpak": "/usr/bin/flatpak"}
        run = Mock(return_value=SimpleNamespace(returncode=0, stdout="com.usebottles.bottles.fake\n"))
        result = M.runtime_inventory(paths.get, run)
        self.assertIn("Wine: Found on PATH", result)
        self.assertIn("Flatpak Bottles: Not listed locally", result)
        self.assertEqual(run.call_args.args[0], ["/usr/bin/flatpak", "list", "--app", "--columns=application"])
        self.assertEqual(run.call_args.kwargs["timeout"], 3)
        run.return_value.stdout = "com.usebottles.bottles\n"
        self.assertIn("Flatpak Bottles: Listed locally", M.runtime_inventory(paths.get, run))

    def test_missing_and_failed_inventory_is_not_a_compatibility_verdict(self):
        run = Mock()
        self.assertIn("Not checked (Flatpak not found)", M.runtime_inventory(lambda _: None, run))
        run.assert_not_called()
        run.return_value = SimpleNamespace(returncode=1, stdout=M.BOTTLES_ID)
        self.assertIn("Flatpak Bottles: Status unavailable", M.runtime_inventory(lambda _: "/usr/bin/flatpak", run))
        run.side_effect = subprocess.TimeoutExpired("flatpak", 3)
        self.assertIn("Flatpak Bottles: Status unavailable", M.runtime_inventory(lambda _: "/usr/bin/flatpak", run))


if __name__ == "__main__":
    unittest.main()
