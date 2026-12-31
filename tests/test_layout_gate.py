"""The installed layout gate must fail even when a scanner omits its result."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LayoutGateTests(unittest.TestCase):
    def test_layout_worker_requires_success_and_nonempty_clean_scan(self):
        source = (ROOT / "scripts/try-apps.sh").read_text()
        worker = re.search(r"^layout\(\) \{.*?^\}", source, re.M | re.S).group()
        cases = (
            (0, "ai: 66 layouts looked at, 0 problems", True),
            (1, "LAYOUT: ai / Settings: text cut off\nai: 66 layouts looked at, 1 problems", False),
            (124, "ai: 66 layouts looked at, 0 problems", False),
            (0, "", False),
            (0, "ai: 0 layouts looked at, 0 problems", False),
            (0, "ai: 66 layouts looked at, 1 problems", False),
            (0, "LAYOUT: ai / Settings: text cut off\nai: 66 layouts looked at, 0 problems", False),
        )
        for code, report, expected in cases:
            with self.subTest(code=code, report=report), tempfile.TemporaryDirectory() as temp:
                # Run only the actual shell worker. Replace timeout with a
                # deterministic fixture; never launch installed applications.
                env = dict(os.environ, FIXTURE_REPORT=report, FIXTURE_CODE=str(code), logs=temp, home=temp)
                script = 'timeout() { printf "%s" "$FIXTURE_REPORT"; echo; return "$FIXTURE_CODE"; }\n'
                result = subprocess.run(["bash", "-c", script + worker + '\nlayout ai /fixture'],
                                        env=env, capture_output=True, text=True, check=True)
                self.assertEqual(not (Path(temp) / "layout-failed").exists(), expected)
                self.assertEqual("::error::Layout verification failed" not in result.stdout, expected)
                if report.startswith("LAYOUT:"):
                    self.assertIn("::warning::Layout:", result.stdout)


if __name__ == "__main__":
    unittest.main()
