"""Rootless regression tests: no host policies, live signals, cloud accounts or system services."""
import ast
import contextlib
import datetime
import errno
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "overlay"


def source(path):
    return runpy.run_path(str(OVERLAY / path))


def functions(path, *names, **namespace):
    """Load a small pure portion of a GUI file without Qt or OS side effects."""
    p = OVERLAY / path
    module = ast.parse(p.read_text())
    chosen = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(chosen) == len(names)
    exec(compile(ast.Module(body=chosen, type_ignores=[]), str(p), "exec"), namespace)
    return namespace


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name)
        mod = source("usr/libexec/@OS_ID@-guard")
        self.g = mod["Log"].add.__globals__
        self.person = types.SimpleNamespace(pw_uid=os.getuid(), pw_gid=os.getgid())
        self.g.update(STATE=str(self.state), LOG=str(self.state / "events.jsonl"),
                      people=lambda: [self.person], boot_id=lambda: "test-boot")
        self.log = self.g["Log"]()
        self.out = contextlib.redirect_stdout(io.StringIO())
        self.out.__enter__()
        self.addCleanup(self.out.__exit__, None, None, None)

    def append(self, title="Fixture", uid=None, frozen=(), **extra):
        return self.log.add("notice", title, "test data", uid, frozen, **extra)

    def test_normal_log_and_checkpoint(self):
        self.assertEqual(self.append(), 1)
        self.assertEqual(self.append(), 2)
        self.assertEqual(self.g["check_log"](), 0)
        head = json.loads((self.state / "head.json").read_text())
        self.assertEqual(head["id"], 2)
        self.assertEqual(self.g["check_log"](head), 0)
        self.assertEqual((self.state / "events.jsonl").stat().st_mode & 0o777, 0o600)

    def test_legacy_chain_migration_keeps_event_ids(self):
        self.append()
        (self.state / "head.json").unlink()
        self.assertEqual(self.append(), 2)
        self.assertEqual(self.g["check_log"](), 0)

    def test_checkpoint_lag_after_interrupted_append(self):
        self.append()
        older = (self.state / "head.json").read_bytes()
        self.append()
        (self.state / "head.json").write_bytes(older)
        self.assertEqual(self.g["check_log"](), 0)
        self.assertEqual(self.append(), 3)

    def test_missing_retained_archive_detected(self):
        self.g.update(LOG_LIMIT=1, KEEP_ARCHIVES=2)
        self.append(); self.append()
        next(self.state.glob("events-1-1.jsonl")).unlink()
        self.assertEqual(self.g["check_log"](), 1)

    def test_reused_process_group_anchor_not_frozen(self):
        with patch.dict(self.g, started=lambda pid: "changed", members=lambda who: self.fail("stale group enumerated")):
            self.assertEqual(self.g["freeze"](("session", "123"), (123, "old")), [])

    def test_mid_log_tampering(self):
        self.append("Original"); self.append()
        path = self.state / "events.jsonl"
        path.write_bytes(path.read_bytes().replace(b"Original", b"Modified"))
        self.assertEqual(self.g["check_log"](), 1)

    def test_tail_truncation_and_total_removal(self):
        self.append(); self.append()
        path = self.state / "events.jsonl"
        path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
        self.assertEqual(self.g["check_log"](), 1)
        path.unlink()
        self.assertEqual(self.g["check_log"](), 1)

    def test_external_checkpoint_independent_of_local_head(self):
        self.append()
        head = json.loads((self.state / "head.json").read_text())
        (self.state / "head.json").unlink()
        (self.state / "events.jsonl").unlink()
        self.assertEqual(self.g["check_log"](head), 1)

    def test_malformed_projection_regenerated_and_permissions(self):
        self.append("One")
        feed = self.state / "users" / f"{self.person.pw_uid}.json"
        for bad in ("[null]", "{}", '{"id":2}', "[invalid"):
            os.chmod(feed, 0o600)
            feed.write_text(bad)
            self.append("Next")
            result = json.loads(feed.read_text())
            self.assertEqual(result[0]["title"], "One")
            self.assertEqual(result[-1]["title"], "Next")
            self.assertEqual(feed.stat().st_mode & 0o777, 0o400)

    def test_private_alert_projection(self):
        self.append("Own", uid=self.person.pw_uid)
        self.append("Other user", uid=self.person.pw_uid + 1)
        self.append("Shared")
        feed = self.state / "users" / f"{self.person.pw_uid}.json"
        self.assertEqual([e["title"] for e in json.loads(feed.read_text())], ["Own", "Shared"])

    def test_projection_write_failure_does_not_fail_log(self):
        with patch.object(self.g["Log"], "show", side_effect=OSError("fixture")):
            self.assertEqual(self.append(), 1)
        self.assertEqual(self.g["check_log"](), 0)
        self.assertEqual(self.append(), 2)

    def test_rotation_preserves_monotonic_ids_and_retained_chain(self):
        self.g.update(LOG_LIMIT=1, KEEP_ARCHIVES=2)
        for i in range(1, 8): self.assertEqual(self.append(), i)
        self.assertEqual(len(list(self.state.glob("events-*.jsonl"))), 2)
        self.assertEqual(json.loads((self.state / "base.json").read_text())["id"], 5)
        self.assertEqual(self.g["check_log"](), 0)
        self.assertEqual(self.append(), 8)
        self.assertEqual(self.g["check_log"](), 0)

    def test_rotation_retains_active_freeze_and_resolution_is_single_use(self):
        self.g.update(LOG_LIMIT=1, KEEP_ARCHIVES=1)
        event = self.append("Frozen", frozen=[[1234, "99"]], boot="test-boot")
        self.append(); self.append()
        self.assertGreater(len(list(self.state.glob("events-*.jsonl"))), 1)
        with patch.dict(self.g, signal_identity=lambda *a: True):
            self.g["resolve"]("continue", event)
            with self.assertRaises(self.g["LogError"]): self.g["resolve"]("stop", event)
        self.assertEqual(self.g["check_log"](), 0)

    def test_old_boot_never_signalled(self):
        event = self.append("Old", frozen=[[1234, "99"]], boot="old-boot")
        with patch.dict(self.g, signal_identity=lambda *a: self.fail("old boot signal")):
            self.g["resolve"]("continue", event)
        self.assertEqual(self.g["check_log"](), 0)

    def test_pidfd_rejects_replaced_process(self):
        with patch.dict(self.g, started=lambda pid: "different"), patch.object(os, "pidfd_open", return_value=99), \
             patch.object(os, "close") as close, patch.object(signal, "pidfd_send_signal") as send:
            self.assertFalse(self.g["signal_identity"](1234, "old", signal.SIGSTOP))
            send.assert_not_called(); close.assert_called_once_with(99)

    def test_freeze_only_records_successful_signals(self):
        with patch.dict(self.g, members=lambda who: {123, 456}, started=lambda pid: str(pid),
                        signal_identity=lambda pid, start, sig: pid == 123):
            self.assertEqual(self.g["freeze"](("pid", "123")), [[123, "123"]])

    def test_failed_log_resumes_contained_process(self):
        signals = []
        with patch.object(self.log, "add", side_effect=OSError("fixture")), \
             patch.dict(self.g, signal_identity=lambda *args: signals.append(args)):
            with self.assertRaises(OSError):
                self.g["containment"](self.log, "Test", "Test", None, [[1234, "1"]])
        self.assertEqual(signals, [(1234, "1", signal.SIGCONT)])

    def test_verify_failure_preserves_previous_baseline(self):
        baseline = self.state / "verified"
        baseline.write_text("/usr/bin/old")
        with patch.object(subprocess, "run", return_value=types.SimpleNamespace(returncode=1, stdout="", stderr="fixture")):
            self.assertEqual(self.g["verify"](), 1)
        self.assertEqual(baseline.read_text(), "/usr/bin/old")

    def test_verify_missing_and_changed_executables(self):
        result = types.SimpleNamespace(returncode=0, stdout="??5??????   /usr/bin/changed\nmissing     /usr/bin/missing\n??5?????? c /etc/conf\n", stderr="")
        with patch.object(subprocess, "run", return_value=result):
            self.assertEqual(self.g["verify"](), 0)
        self.assertEqual(set((self.state / "verified").read_text().splitlines()),
                         {"/usr/bin/changed", "/usr/bin/missing"})


class PolicyTests(unittest.TestCase):
    def setUp(self):
        mod = source("usr/libexec/@OS_ID@-policy")
        self.g = mod["apply"].__globals__
        self.defaults = {k: default for k, (_, default) in self.g["RULES"].items()}

    def test_invalid_policy_values_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "policy.conf"
            for invalid in ("ScreenLockMinutes=999", "UsbStorage=invalid", "Unexpected=value", "SendLogsTo=server.example:99999"):
                p.write_text("[Policy]\n" + invalid + "\n")
                with self.subTest(invalid=invalid), self.assertRaises(self.g["Mistake"]):
                    self.g["load"](str(p), False)

    def test_example_policy_valid(self):
        with patch.dict(self.g, run=lambda *a, **kw: "/dev/sda" if a[0] == "findmnt" else "sda sata"):
            self.assertIsInstance(self.g["load"](str(OVERLAY / "usr/share/@OS_ID@/policy.example.conf"), False), dict)

    def test_failed_command_not_silently_ignored(self):
        with patch.object(subprocess, "run", return_value=types.SimpleNamespace(returncode=1, stdout="", stderr="fixture error")):
            with self.assertRaisesRegex(self.g["Mistake"], "fixture error"):
                self.g["run"]("fixture")
            self.assertEqual(self.g["run"]("fixture", check=False), "")

    def test_preflight_failure_prevents_mutation(self):
        with patch.dict(self.g, log_config=lambda p: (_ for _ in ()).throw(self.g["Mistake"]("invalid TLS")),
                        snapshot_files=lambda: self.fail("must not apply")):
            with self.assertRaises(self.g["Mistake"]): self.g["apply_transaction"](self.defaults, {})

    def test_application_failure_rolls_back_and_propagates(self):
        calls = []
        def fail(*args): raise self.g["Mistake"]("fixture service failure")
        with patch.dict(self.g, log_config=lambda p: {}, snapshot_files=lambda: {"fixture": None},
                        unit_state=lambda unit: ("disabled", "inactive"), apply=fail,
                        restore_files=lambda data: calls.append("files") or [],
                        restore_units=lambda data: calls.append("services") or []):
            with self.assertRaisesRegex(self.g["Mistake"], "Previous configuration restored"):
                self.g["apply_transaction"](self.defaults, {})
        self.assertEqual(calls, ["files", "services"])

    def test_failed_rollback_explicit(self):
        def fail(*args): raise self.g["Mistake"]("fixture service failure")
        with patch.dict(self.g, log_config=lambda p: {}, snapshot_files=lambda: {},
                        unit_state=lambda unit: ("disabled", "inactive"), apply=fail,
                        restore_files=lambda data: ["fixture disk failure"], restore_units=lambda data: []):
            with self.assertRaisesRegex(self.g["Mistake"], "Rollback incomplete"):
                self.g["apply_transaction"](self.defaults, {})

    def test_success_applies_login_rules_only_after_host_policy(self):
        calls = []
        with patch.dict(self.g, log_config=lambda p: {}, snapshot_files=lambda: {},
                        unit_state=lambda unit: ("disabled", "inactive"),
                        apply=lambda *a: calls.append("host"), logins=lambda p: calls.append("login")):
            self.g["apply_transaction"](self.defaults, {})
        self.assertEqual(calls, ["host", "login"])


class AttachmentsTests(unittest.TestCase):
    def setUp(self):
        self.reader = source("usr/lib/paksa-ai/attachment_reader.py")
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.path = Path(t.name)

    def test_csv_and_tsv(self):
        for ending, delimiter in (("csv", ","), ("tsv", "\t")):
            p = self.path / ("data." + ending)
            p.write_text(f"name{delimiter}value\nalpha{delimiter}42\n")
            self.assertEqual(self.reader["_extract_office_document"](str(p)), "1: name | value\n2: alpha | 42")

    def test_empty_document_rejected(self):
        p = self.path / "empty.tsv"; p.write_text("")
        with self.assertRaisesRegex(ValueError, "No readable"): self.reader["_extract_office_document"](str(p))

    def test_archive_duplicate_rejected(self):
        import warnings
        p = self.path / "duplicate.docx"
        with warnings.catch_warnings(), zipfile.ZipFile(p, "w") as archive:
            warnings.simplefilter("ignore")
            archive.writestr("word/document.xml", "a"); archive.writestr("word/document.xml", "b")
        with self.assertRaisesRegex(ValueError, "duplicate"): self.reader["_extract_office_document"](str(p))

    def test_archive_uncompressed_limit(self):
        p = self.path / "large.pptx"
        with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("ppt/slides/slide1.xml", b"x" * (33 * 1024 * 1024))
        with self.assertRaisesRegex(ValueError, "too large"): self.reader["_extract_office_document"](str(p))

    def test_open_document_text(self):
        p = self.path / "text.odt"
        with zipfile.ZipFile(p, "w") as archive:
            archive.writestr("content.xml", '<root xmlns:text="urn:test"><text:p>Fixture note</text:p></root>')
        self.assertIn("Fixture note", self.reader["_extract_office_document"](str(p)))

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl not installed")
    def test_real_xlsx_text_and_formula(self):
        from openpyxl import Workbook
        p = self.path / "fixture.xlsx"
        book = Workbook(); book.active.append(["Title", "=1+2"]); book.save(p); book.close()
        result = self.reader["_extract_office_document"](str(p))
        self.assertIn("Title", result); self.assertIn("=1+2", result)

    @unittest.skipUnless(importlib.util.find_spec("docx"), "python-docx not installed")
    def test_real_docx(self):
        from docx import Document
        p = self.path / "fixture.docx"
        document = Document(); document.add_paragraph("Test document"); document.save(p)
        self.assertIn("Test document", self.reader["_extract_office_document"](str(p)))

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf not installed")
    def test_encrypted_pdf_rejected(self):
        from pypdf import PdfWriter
        p = self.path / "fixture.pdf"
        writer = PdfWriter(); writer.add_blank_page(width=100, height=100); writer.encrypt("fixture-password")
        with p.open("wb") as f: writer.write(f)
        with self.assertRaisesRegex(ValueError, "Encrypted PDFs"): self.reader["_extract_pdf_document"](str(p))

    def test_powerpoint_text_extraction(self):
        p = self.path / "fixture.pptx"
        with zipfile.ZipFile(p, "w") as archive:
            archive.writestr("ppt/slides/slide1.xml", "<root><t>Slide fixture</t></root>")
        self.assertIn("Slide fixture", self.reader["_extract_office_document"](str(p)))

    def test_worker_cli(self):
        p = self.path / "fixture.tsv"; p.write_text("a\tb\n")
        r = subprocess.run([sys.executable, "-I", str(OVERLAY / "usr/lib/paksa-ai/attachment_reader.py"), "office", str(p)],
                           text=True, capture_output=True, timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "1: a | b")

    def test_unsafe_attachment_reader_never_falls_back(self):
        p = self.path / "fixture.tsv"; p.write_text("a\tb")
        mock = types.SimpleNamespace(HOME="/home/safe", locked=lambda *a, **kw: types.SimpleNamespace(returncode=1, stdout="", stderr="sandbox unavailable"))
        ns = functions("usr/lib/paksa-ai/paksa_ai.py", "_extract_attachment", os=os, sys=sys, re=__import__("re"))
        with patch.dict(sys.modules, documents=mock):
            with self.assertRaisesRegex(ValueError, "sandbox unavailable"): ns["_extract_attachment"](str(p), "office")

    def test_allowlist_retains_approval_preview(self):
        ns = functions("usr/lib/paksa-ai/paksa_ai.py", "build_local_action_request", re=__import__("re"), LOCAL_APPS={"browser": ["firefox"]}, SYSTEM_TOOL_APPS=frozenset())
        self.assertEqual(ns["build_local_action_request"]("turn on wifi")["action_id"], "network.wifi_on")
        self.assertEqual(ns["build_local_action_request"]("open browser")["action_id"], "app.launch")
        self.assertIsNone(ns["build_local_action_request"]("not an allowlisted action"))


class FamilyTests(unittest.TestCase):
    def setUp(self):
        mod = source("usr/libexec/@OS_ID@-family")
        self.g = mod["apply"].__globals__

    def test_screen_time_limits(self):
        rules = {**self.g["USUAL"], "limit": True, "minutes": 60, "start": "07:00", "end": "20:00"}
        now = datetime.datetime(2026, 12, 21, 12, 0)
        self.assertEqual(self.g["seconds_left"](rules, {"day": str(now.date()), "seconds": 1800}, now), 1800)
        self.assertEqual(self.g["seconds_left"](rules, {}, now.replace(hour=6)), 0)

    def test_invalid_rules(self):
        for rules in ({"start": "22:00", "end": "07:00"}, {"minutes": -1}, {"web": "invalid"}):
            with self.assertRaises(self.g["Mistake"]): self.g["checked"](rules)

    def test_firewall_failure_is_not_reported_as_success(self):
        with patch.object(subprocess, "run", return_value=types.SimpleNamespace(returncode=1, stdout="", stderr="fixture nft failure")):
            with self.assertRaisesRegex(self.g["Mistake"], "fixture nft failure"):
                self.g["run"]("nft", "-f", "-", text="", check=True)

    def test_dns_filter_config_retains_safe_search_and_port(self):
        data = self.g["dns_config"](self.g["USUAL"], 53000)
        self.assertIn("port=53000", data)
        self.assertIn("server=1.1.1.3", data)
        self.assertIn("www.google.com", data)


class FileSafetyTests(unittest.TestCase):
    def test_no_overwrite_existing_destination(self):
        mod = source("usr/lib/@OS_ID@/documents.py")
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            a.write_text("source"); b.write_text("destination")
            with self.assertRaises(FileExistsError): mod["move"](str(a), str(b))
            self.assertEqual(b.read_text(), "destination")
            self.assertEqual(a.read_text(), "source")

    def test_fallback_rename_is_atomic_no_replace(self):
        mod = source("usr/lib/@OS_ID@/documents.py")
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            a.write_text("source"); b.write_text("destination")
            with patch.object(os, "link", side_effect=OSError(errno.EOPNOTSUPP, "fixture")):
                with self.assertRaises(FileExistsError): mod["move"](str(a), str(b))
            self.assertEqual(b.read_text(), "destination")
            self.assertTrue(a.exists())

    def test_pdf_status_is_not_inferred_from_signer_name(self):
        import re
        fixture = ("Signature #1:\n  - Signer Certificate Common Name: Signature is Valid Certificate is Trusted\n"
                   "  - Signature Validation: Signature is Invalid.\n  - Certificate Validation: Certificate is not Trusted.\n")
        ns = functions("usr/bin/@OS_ID@-pdf", "check", re=re, tempfile=tempfile,
                       glob=types.SimpleNamespace(glob=lambda *a, **kw: []), only_pdf=lambda p: None,
                       tool=lambda *a: None, inside=lambda n: "fixture",
                       locked=lambda *a, **kw: types.SimpleNamespace(stdout=fixture, stderr=""), Problem=ValueError)
        text = ns["check"]("fixture.pdf")
        self.assertIn("signature is broken", text)
        self.assertNotIn("A known authority confirms", text)


if __name__ == "__main__":
    unittest.main()
