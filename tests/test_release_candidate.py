"""Release candidate identity, evidence completeness and offline VM orchestration."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rc_validation as rc
import rc_vm as vm

COMMIT = "af" * 32


class CandidateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.iso = self.root / "paksa-1.0-amd64.iso"
        self.iso.write_bytes(b"fixture only, not a bootable ISO")
        self.checksum = self.iso.with_suffix(".iso.sha256")
        self.digest = hashlib.sha256(self.iso.read_bytes()).hexdigest()
        self.checksum.write_text(self.digest + "  " + self.iso.name + "\n")
        self.manifest = rc.candidate(self.iso, COMMIT)

    def test_candidate_binds_exact_digest_size_and_source(self):
        self.assertEqual(self.manifest["commit_sha"], COMMIT)
        self.assertEqual(self.manifest["iso_sha256"], self.digest)
        self.assertEqual(self.manifest["iso_size_bytes"], self.iso.stat().st_size)
        self.assertIs(self.manifest["manual_review_required"], True)
        self.assertNotIn("hardware_passed", self.manifest)

    def test_tampered_iso_rejected(self):
        self.iso.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            rc.verify_iso(self.iso)

    def test_checksum_for_different_file_or_multiple_lines_rejected(self):
        for contents in (self.digest + "  other.iso\n",
                         self.checksum.read_text() * 2, self.digest + "  ../../" + self.iso.name):
            self.checksum.write_text(contents)
            with self.assertRaisesRegex(ValueError, "one SHA-256"):
                rc.verify_iso(self.iso)

    def test_missing_checksum_empty_image_and_bad_commit_rejected(self):
        with self.assertRaises(ValueError):
            rc.candidate(self.iso, "main")
        self.checksum.unlink()
        with self.assertRaises(ValueError):
            rc.verify_iso(self.iso)
        self.iso.write_bytes(b"")
        self.checksum.write_text(hashlib.sha256(b"").hexdigest() + "  " + self.iso.name + "\n")
        with self.assertRaisesRegex(ValueError, "nonempty"):
            rc.verify_iso(self.iso)

    def test_new_reports_start_not_run_and_hold_review(self):
        report = rc.template(self.manifest)
        result = rc.validate_human(self.manifest, report)
        self.assertEqual(result["reported_counts"]["not_run"], len(rc.CASES))
        self.assertFalse(result["reported_evidence_complete"])
        self.assertTrue(result["manual_review_required"])

    def test_report_from_different_candidate_rejected(self):
        report = rc.template(self.manifest)
        for key, value in (("commit_sha", "b" * 40), ("iso_sha256", "c" * 64), ("iso_size_bytes", 999)):
            altered = copy.deepcopy(report)
            altered[key] = value
            with self.assertRaisesRegex(ValueError, "different candidate"):
                rc.validate_human(self.manifest, altered)

    def test_no_removing_required_cases_or_changing_definitions(self):
        report = rc.template(self.manifest)
        del report["cases"]["physical_live"]
        with self.assertRaisesRegex(ValueError, "exact validation"):
            rc.validate_human(self.manifest, report)
        report = rc.template(self.manifest)
        report["cases"]["physical_live"]["required"] = False
        with self.assertRaisesRegex(ValueError, "definition"):
            rc.validate_human(self.manifest, report)

    def fill(self, case, state):
        case.update(status=state, environment="Fixture VM / spare test model",
                    tested_at_utc="2026-12-30T12:00:00+00:00",
                    observed="Unit-test fixture only; not a hardware observation.")

    def test_pass_requires_observation_environment_and_utc_time(self):
        report = rc.template(self.manifest)
        case = report["cases"]["vm_bios_live"]
        case["status"] = "pass"
        with self.assertRaisesRegex(ValueError, "observation"):
            rc.validate_human(self.manifest, report)
        self.fill(case, "pass")
        case["tested_at_utc"] = "2026-12-30"
        with self.assertRaisesRegex(ValueError, "UTC"):
            rc.validate_human(self.manifest, report)

    def test_required_not_applicable_is_rejected(self):
        report = rc.template(self.manifest)
        self.fill(report["cases"]["physical_secure_boot"], "not_applicable")
        with self.assertRaisesRegex(ValueError, "Invalid status"):
            rc.validate_human(self.manifest, report)

    def test_optional_absence_not_counted_as_a_pass_failed_optional_blocks(self):
        report = rc.template(self.manifest)
        for case in report["cases"].values():
            self.fill(case, "pass" if case["required"] else "not_applicable")
        result = rc.validate_human(self.manifest, report)
        self.assertTrue(result["reported_evidence_complete"])
        self.assertEqual(result["reported_counts"]["pass"], sum(required for _, _, required in rc.CASES))
        self.assertTrue(result["manual_review_required"])
        self.fill(report["cases"]["bluetooth"], "fail")
        self.assertFalse(rc.validate_human(self.manifest, report)["reported_evidence_complete"])

    def test_strict_evidence_json_and_exclusive_private_output(self):
        report = self.root / "test.json"
        rc.write_json(report, self.manifest)
        self.assertEqual(report.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            rc.write_json(report, {})
        report.write_text('{"schema_version": 1, "schema_version": 2}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            rc.load_json(report)

    def test_changed_iso_rejected_against_manifest(self):
        candidate_path = self.root / "candidate.json"
        rc.write_json(candidate_path, self.manifest)
        self.iso.write_bytes(b"a different ISO")
        self.checksum.write_text(hashlib.sha256(self.iso.read_bytes()).hexdigest() + "  " + self.iso.name + "\n")
        with self.assertRaisesRegex(ValueError, "candidate manifest"):
            rc.read_candidate(candidate_path, self.iso)


class VMTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_bios_and_iso_only_capture_command(self):
        args = vm.machine_args("bios", "tcg") + vm.iso_args(self.root / "candidate.iso")
        self.assertIn("tcg,thread=multi", args)
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertEqual(args.count("-drive"), 1)
        self.assertTrue(args[args.index("-drive") + 1].endswith("format=raw,media=cdrom,readonly=on"))
        self.assertNotIn("-kernel", args)
        self.assertNotIn("-initrd", args)
        self.assertNotIn("-bios", args)
        self.assertNotIn("-device", args[:args.index("-usb")])
        self.assertIn("order=d,strict=on", args)

    def test_uefi_uses_readonly_code_and_private_variables(self):
        code, template, copied = (self.root / name for name in ("code.fd", "template.fd", "private.fd"))
        code.write_bytes(b"firmware")
        template.write_bytes(b"variable template")
        args = vm.machine_args("uefi", "tcg", copied, firmware_files=(code, template))
        self.assertEqual(copied.read_bytes(), template.read_bytes())
        drives = [args[i+1] for i, value in enumerate(args) if value == "-drive"]
        self.assertIn("readonly=on", drives[0])
        self.assertIn(str(copied), drives[1])
        self.assertNotIn(str(template), drives[1])
        copied.write_bytes(b"changed VAriablEs")
        vm.create_vars(template, copied)
        self.assertNotEqual(copied.read_bytes(), template.read_bytes())

    def test_uefi_rejects_bad_variable_store_and_link(self):
        template = self.root / "vars.fd"
        template.write_bytes(b"vars")
        link = self.root / "link"
        link.symlink_to(template)
        with self.assertRaisesRegex(ValueError, "symlink"):
            vm.create_vars(template, link)
        invalid = self.root / "bad.fd"
        invalid.write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "match"):
            vm.create_vars(template, invalid)

    def test_strict_capture_timing_and_drive_filename_escaping(self):
        self.assertEqual(vm.capture_times("5,30,90"), (5, 30, 90))
        self.assertEqual(vm.capture_times("30,120,360,600,900"), (30, 120, 360, 600, 900))
        for item in ("0", "5,5", "30,5", "901", "1,x", "5,6,7,8,9,10,11"):
            with self.assertRaises(argparse.ArgumentTypeError):
                vm.capture_times(item)
        self.assertIn("a,,b.iso", vm.drive_path(self.root / "a,b.iso"))

    def test_png_converter_dimensions_and_invalid_payload(self):
        src, dest = self.root / "frame.ppm", self.root / "frame.png"
        src.write_bytes(b"P6\n2 1\n255\n" + bytes([255, 0, 0, 0, 0, 255]))
        self.assertEqual(vm.ppm_to_png(src, dest), (2, 1))
        data = dest.read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (2, 1))
        src.write_bytes(b"P6\n2 1\n255\n" + b"x")
        with self.assertRaisesRegex(ValueError, "Truncated"):
            vm.ppm_to_png(src, self.root / "bad.png")

    def test_disk_check_rejects_backing_files_and_nonregular_or_hardlinks(self):
        disk = self.root / "test.qcow2"
        disk.write_bytes(b"fixture")
        def reply(data):
            return subprocess.CompletedProcess([], 0, json.dumps(data).encode())
        with patch.object(vm.subprocess, "run", return_value=reply({"format": "qcow2"})):
            vm.check_disk(disk)
        for data in ({"format": "raw"}, {"format": "qcow2", "backing-filename": "/dev/sda"},
                     {"format": "qcow2", "format-specific": {"data": {"data-file": "external"}}}):
            with patch.object(vm.subprocess, "run", return_value=reply(data)):
                with self.assertRaisesRegex(ValueError, "standalone"):
                    vm.check_disk(disk)
        link = self.root / "other"
        os.link(disk, link)
        with self.assertRaisesRegex(ValueError, "regular"):
            vm.check_disk(disk)

    def stub_qemu(self, failing=False):
        exe = self.root / ("failed-qemu" if failing else "fixture-qemu")
        exe.write_text("#!" + sys.executable + "\n" + """
import json, sys
from pathlib import Path
print(json.dumps({"QMP": {"version": {}, "capabilities": []}}), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    name = request["execute"]
    answer = {}
    if name == "query-status":
        answer = {"running": not FAILING, "status": "paused" if FAILING else "running"}
    if name == "screendump":
        Path(request["arguments"]["filename"]).write_bytes(b"P6" + bytes([10]) + b"2 1" + bytes([10]) + b"255" + bytes([10]) + bytes([255, 0, 0, 0, 0, 255]))
    if name == "qmp_capabilities":
        print(json.dumps({"event": "RESUME"}), flush=True)
    print(json.dumps({"return": answer, "id": request["id"]}), flush=True)
    if name == "quit":
        break
""".replace("FAILING", str(failing)))
        exe.chmod(0o700)
        return exe

    def fixture_candidate(self):
        iso = self.root / "image.iso"
        iso.write_bytes(b"fixture ISO bytes")
        iso.with_suffix(".iso.sha256").write_text(rc.hash_file(iso) + "  " + iso.name + "\n")
        manifest = self.root / "candidate.json"
        rc.write_json(manifest, rc.candidate(iso, COMMIT))
        return iso, manifest

    def test_capture_protocol_with_fixture_emulator_never_claims_boot(self):
        iso, candidate = self.fixture_candidate()
        evidence = self.root / "evidence"
        result = vm.collect_boot(candidate, iso, "bios", "tcg", (0,), evidence, str(self.stub_qemu()))
        self.assertEqual(result["status"], "captured")
        self.assertEqual(result["desktop_boot_result"], "requires_visual_review")
        self.assertFalse(result["secure_boot_verified"])
        self.assertEqual(result["qmp_events"], ["RESUME"])
        self.assertEqual(len(result["frames"]), 1)
        self.assertEqual(result["capture_schedule_seconds"], [0])
        self.assertEqual(result["memory_mib"], 4096)
        self.assertEqual(result["vcpus"], 2)
        frame = result["frames"][0]
        self.assertEqual(frame["sha256"], rc.hash_file(evidence / frame["file"]))
        self.assertEqual(rc.load_json(evidence / "capture.json"), result)

    def test_capture_reports_nonrunning_vm_and_no_automatic_pass(self):
        iso, candidate = self.fixture_candidate()
        evidence = self.root / "evidence"
        result = vm.collect_boot(candidate, iso, "bios", "tcg", (0,), evidence, str(self.stub_qemu(True)))
        self.assertEqual(result["status"], "capture_failed")
        self.assertIn("running state", result["error"])
        self.assertEqual(result["frames"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
