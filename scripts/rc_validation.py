#!/usr/bin/env python3
"""Bind release-candidate evidence to an ISO; never certify hardware or publish."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
import sys

SCHEMA = 1
MAX_ISO = 2_000_000_000
MAX_JSON = 256 * 1024
SHA256 = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
ISO_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}\.iso")
STATES = ("not_run", "pass", "fail", "blocked", "not_applicable")

# Optional does not mean supported: a not-applicable peripheral is never a pass.
# All required cases must be exercised; a failed or blocked optional case remains open.
CASES = (
    ("vm_bios_live", "BIOS VM: boot actual ISO to usable live desktop", True),
    ("vm_uefi_live", "UEFI VM: boot actual ISO to usable live desktop", True),
    ("vm_bios_install", "BIOS VM: install to disposable disk and boot without ISO", True),
    ("vm_uefi_install", "UEFI VM: install to disposable disk and boot without ISO", True),
    ("vm_recovery", "Disposable VM: cancellation, backup restoration and supported recovery", True),
    ("physical_live", "Spare physical machine: live USB, desktop, input and storage safety", True),
    ("physical_secure_boot", "Supported physical UEFI machine: Secure Boot remains enabled", True),
    ("physical_install", "Authorized spare disk: encrypted installation, restart, login", True),
    ("physical_display", "Physical display: resolution, scale, brightness where supported", True),
    ("physical_network", "Physical network: Wi-Fi or supported wired connection, reconnect", True),
    ("physical_audio", "Physical audio: playback, volume and microphone if fitted", True),
    ("physical_suspend", "Physical system: sleep, resume and reconnect", True),
    ("desktop_files", "Desktop and Dolphin: launcher, search, folders, Trash restore", True),
    ("apps_updates", "Installed system: app store, updates, reminder and restart consent", True),
    ("device_inventory", "Physical devices: driver/firmware inventory without mutation", True),
    ("accessibility", "Keyboard, focus, enlarged text, screen-reader speech and both themes", True),
    ("backup_restore", "Independent backup: restore and verify a disposable test file", True),
    ("security", "Guard, firewall, authorization, update policy and post-recovery review", True),
    ("managed_policy", "Authorized managed test VM: restrictions remain effective", True),
    ("ai_local", "Local AI without account: guidance, consent, cancel and privacy", True),
    ("performance", "Representative idle/boot/responsiveness baseline; record conditions", True),
    ("bluetooth", "Bluetooth pairing and reconnection on hardware with Bluetooth", False),
    ("camera", "Camera and microphone on equipped hardware", False),
    ("print_scan", "Printer and scanner on equipped hardware", False),
    ("external_display", "External display/hotplug on equipped hardware", False),
    ("battery", "Battery and power behavior on a portable computer", False),
)
BY_ID = {name: (label, required) for name, label, required in CASES}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def verify_iso(iso):
    """Verify the exact local artifact against its single strict checksum line."""
    iso = Path(iso)
    checksum = iso.with_name(iso.name + ".sha256")
    if (not ISO_NAME.fullmatch(iso.name) or iso.is_symlink() or not iso.is_file()
            or checksum.is_symlink() or not checksum.is_file()):
        raise ValueError("Expected a local regular ISO and its checksum file.")
    size = iso.stat().st_size
    if not 0 < size < MAX_ISO:
        raise ValueError("ISO must be nonempty and under 2 GB.")
    with checksum.open("rb") as stream:
        manifest = stream.read(512)
    line = re.fullmatch(rb"([0-9a-fA-F]{64}) [ *]([^\r\n]+)\n?", manifest)
    if not line or line.group(2) != iso.name.encode("ascii"):
        raise ValueError("Checksum must contain one SHA-256 line for this ISO.")
    digest = hash_file(iso)
    if line.group(1).decode("ascii").lower() != digest:
        raise ValueError("ISO SHA-256 mismatch.")
    return {"iso_name": iso.name, "iso_sha256": digest, "iso_size_bytes": size}


def load_json(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular JSON file.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise ValueError("JSON evidence exceeds the size limit.")
    def pairs(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise ValueError("Duplicate JSON field.")
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=pairs)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid JSON evidence.") from error


def write_json(path, value):
    """Exclusive, private output. Never overwrite a prior evidence record."""
    path = Path(path)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def commit_sha(value):
    if not isinstance(value, str) or not COMMIT.fullmatch(value):
        raise ValueError("Use an exact lowercase 40- or 64-character Git commit SHA.")
    return value


def candidate(iso, commit, run_url=""):
    commit_sha(commit)
    if run_url and not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/actions/runs/[0-9]+", run_url):
        raise ValueError("Use the exact GitHub Actions run URL, or leave it empty.")
    return {"schema_version": SCHEMA, "kind": "paksa-release-candidate",
            "commit_sha": commit, **verify_iso(iso), "created_at_utc": now(),
            "workflow_run": run_url, "manual_review_required": True}


def identity(data):
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA:
        raise ValueError("Unsupported release evidence schema.")
    commit = commit_sha(data.get("commit_sha"))
    digest, name, size = data.get("iso_sha256"), data.get("iso_name"), data.get("iso_size_bytes")
    if (not isinstance(digest, str) or not SHA256.fullmatch(digest)
            or not isinstance(name, str) or not ISO_NAME.fullmatch(name)
            or type(size) is not int or not 0 < size < MAX_ISO):
        raise ValueError("Invalid candidate artifact identity.")
    return {"commit_sha": commit, "iso_sha256": digest, "iso_name": name, "iso_size_bytes": size}


def read_candidate(path, iso=None):
    data = load_json(path)
    key = identity(data)
    if data.get("kind") != "paksa-release-candidate" or data.get("manual_review_required") is not True:
        raise ValueError("Not a release-candidate manifest.")
    if iso is not None and verify_iso(iso) != {k: key[k] for k in ("iso_name", "iso_sha256", "iso_size_bytes")}:
        raise ValueError("ISO does not match the candidate manifest.")
    return data


def template(data):
    return {"schema_version": SCHEMA, "kind": "paksa-human-validation",
            **identity(data),
            "instructions": "Record only actual observations from authorized disposable test systems. No personal data, device serials, credentials, private paths or raw logs.",
            "cases": {name: {"description": label, "required": required, "status": "not_run",
                             "environment": "", "tested_at_utc": "", "observed": ""}
                      for name, label, required in CASES}}


def safe_text(value, limit):
    return isinstance(value, str) and len(value) <= limit and not any(ord(c) < 32 or ord(c) == 127 for c in value)


def validate_human(data, report):
    """Validate completeness and identity, never the truth of a human claim."""
    if identity(data) != identity(report) or report.get("kind") != "paksa-human-validation":
        raise ValueError("Report belongs to a different candidate or schema.")
    cases = report.get("cases")
    if not isinstance(cases, dict) or set(cases) != set(BY_ID):
        raise ValueError("Report must contain the exact validation case IDs.")
    counts = dict.fromkeys(STATES, 0)
    outstanding = []
    for name, (label, required) in BY_ID.items():
        item = cases[name]
        if not isinstance(item, dict) or item.get("description") != label or item.get("required") is not required:
            raise ValueError("Case definition has changed: " + name)
        state = item.get("status")
        if not isinstance(state, str) or state not in STATES or (required and state == "not_applicable"):
            raise ValueError("Invalid status for case: " + name)
        for field, limit in (("environment", 160), ("tested_at_utc", 40), ("observed", 1200)):
            if not safe_text(item.get(field), limit):
                raise ValueError("Invalid evidence field: " + name + "/" + field)
        if state != "not_run":
            if not item["environment"].strip() or not item["observed"].strip():
                raise ValueError("Actual observation and environment required: " + name)
            try:
                stamp = dt.datetime.fromisoformat(item["tested_at_utc"].replace("Z", "+00:00"))
                if stamp.utcoffset() != dt.timedelta(0):
                    raise ValueError
            except (ValueError, TypeError):
                raise ValueError("Use a UTC ISO-8601 timestamp: " + name) from None
        counts[state] += 1
        if state not in ("pass", "not_applicable"):
            outstanding.append({"id": name, "status": state})
    return {"reported_counts": counts, "outstanding": outstanding,
            "reported_evidence_complete": not outstanding,
            "manual_review_required": True,
            "note": "Completeness only; these human-reported results are not independently verified and do not authorize publication."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify-iso")
    verify.add_argument("iso", type=Path)
    create = sub.add_parser("create")
    create.add_argument("--iso", type=Path, required=True)
    create.add_argument("--commit", required=True)
    create.add_argument("--run-url", default="")
    create.add_argument("--output", type=Path, required=True)
    report = sub.add_parser("template")
    report.add_argument("--candidate", type=Path, required=True)
    report.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("review")
    check.add_argument("--candidate", type=Path, required=True)
    check.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "verify-iso":
            print(json.dumps(verify_iso(args.iso), indent=2))
        elif args.command == "create":
            write_json(args.output, candidate(args.iso, args.commit, args.run_url))
        elif args.command == "template":
            write_json(args.output, template(read_candidate(args.candidate)))
        else:
            result = validate_human(read_candidate(args.candidate), load_json(args.report))
            print(json.dumps(result, indent=2))
            return 0 if result["reported_evidence_complete"] else 1
    except (OSError, ValueError) as error:
        print("Validation evidence error:", error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
