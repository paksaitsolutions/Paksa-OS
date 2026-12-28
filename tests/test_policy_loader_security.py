"""Security tests for safe loading of company policy files."""
import importlib.util
import importlib.machinery
import os
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/libexec/@OS_ID@-policy"
SPEC = importlib.util.spec_from_loader("paksa_policy_loader_security", importlib.machinery.SourceFileLoader("paksa_policy_loader_security", str(SOURCE)))
POLICY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POLICY)

class PolicyLoaderSecurityTests(unittest.TestCase):
    def test_reads_valid_policy_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.conf"
            path.write_text("[Policy]\nCompany = Example\n", encoding="utf-8")
            self.assertEqual(POLICY.load(str(path), trusted=False)["Company"], "Example")

    def test_rejects_symlink_without_following_it(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.conf"
            link = Path(directory) / "policy.conf"
            target.write_text("[Policy]\nCompany = Example\n", encoding="utf-8")
            link.symlink_to(target)
            with self.assertRaises(POLICY.Mistake):
                POLICY.load(str(link), trusted=False)

    def test_rejects_directory_and_special_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(POLICY.Mistake):
                POLICY.load(directory, trusted=False)
            if hasattr(os, "mkfifo"):
                fifo = Path(directory) / "policy.fifo"
                os.mkfifo(fifo)
                with self.assertRaises(POLICY.Mistake):
                    POLICY.load(str(fifo), trusted=False)

    def test_rejects_oversized_policy_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.conf"
            path.write_text("[Policy]\nCompany = " + "x" * 270000, encoding="utf-8")
            with self.assertRaisesRegex(POLICY.Mistake, "too large"):
                POLICY.load(str(path), trusted=False)

    def test_rejects_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.conf"
            path.write_bytes(b"[Policy]\nCompany = \xff")
            with self.assertRaisesRegex(POLICY.Mistake, "UTF-8"):
                POLICY.load(str(path), trusted=False)

if __name__ == "__main__":
    unittest.main()
