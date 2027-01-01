"""Regression contract for the single ISO version sequence and consumers."""
from pathlib import Path
import os
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from iso_version import version_for_run


class IsoVersionTests(unittest.TestCase):
    def test_requested_rollovers_and_later_majors(self):
        expected = {1: "2.0.1", 9: "2.0.9", 10: "3.0.0", 11: "3.0.1",
                    19: "3.0.9", 20: "4.0.0", 80: "10.0.0"}
        for number, version in expected.items():
            self.assertEqual(version_for_run(number), version)
        self.assertEqual(len({version_for_run(n) for n in range(1, 101)}), 100)

    def test_invalid_numbers_fail_closed(self):
        for number in (None, True, False, "1", -1, 0, 1.5, 1000000000):
            with self.assertRaises(ValueError):
                version_for_run(number)
        for number in ("0", "01", "-1", "1; echo bad", "1.0"):
            result = subprocess.run([sys.executable, str(ROOT / "scripts/iso_version.py"), number], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)

    def test_config_default_and_version_propagation(self):
        def source(version):
            env = dict(os.environ); env.pop("PAKSA_BUILD_VERSION", None)
            if version is not None:
                env["PAKSA_BUILD_VERSION"] = version
            return subprocess.run(["bash", "-ec", 'source config/os.conf; printf "%s" "$OS_VERSION"'],
                                  cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(source(None).stdout, "2.0.1")
        self.assertEqual(source("3.0.9").stdout, "3.0.9")
        self.assertEqual(source("10.0.0").stdout, "10.0.0")
        for value in ("1.0", "foo", "2.0.10", "2.0.1; echo bad"):
            self.assertNotEqual(source(value).returncode, 0)

    def test_workflows_have_one_counter_and_share_version(self):
        import yaml
        build = yaml.safe_load((ROOT / ".github/workflows/build.yml").read_text())
        def triggers(document):
            return document.get("on", document.get(True))
        self.assertIn("push", triggers(build))
        self.assertNotIn("workflow_call", triggers(build))
        self.assertFalse(triggers(build)["workflow_dispatch"]["inputs"]["release"]["default"])
        self.assertIn("workflow_dispatch", build["jobs"]["release"]["if"])
        self.assertEqual(build["jobs"]["release"]["needs"], ["iso", "boot-capture"])
        self.assertEqual(build["jobs"]["boot-capture"]["needs"], "iso")
        self.assertEqual(build["jobs"]["iso"]["outputs"]["version"], "${{ steps.version.outputs.version }}")
        steps = "\n".join(str(step) for step in build["jobs"]["iso"]["steps"])
        self.assertIn('sudo env PAKSA_BUILD_VERSION="$PAKSA_BUILD_VERSION" ./build.sh', steps)
        self.assertIn("GITHUB_RUN_NUMBER - 27", steps)
        self.assertIn("scripts/verify-iso.sh", steps)
        self.assertIn("actions/attest-build-provenance", steps)
        self.assertFalse((ROOT / ".github/workflows/release-candidate.yml").exists())
        self.assertFalse((ROOT / ".github/workflows/versioned-iso.yml").exists())
