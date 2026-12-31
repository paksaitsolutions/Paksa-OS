#!/usr/bin/env python3
"""Run an isolated Paksa VM or capture boot evidence from the exact candidate ISO."""
import argparse
import json
import os
from pathlib import Path
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

from rc_validation import hash_file, identity, now, read_candidate, verify_iso, write_json

ROOT = Path(__file__).resolve().parents[1]
MAX_QMP = 1024 * 1024
MAX_SCREEN = 4096
OVMF_PAIRS = (
    ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
    ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd"),
    ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd"),
)


def firmware_pair():
    for code, template in OVMF_PAIRS:
        code, template = Path(code), Path(template)
        if code.is_file() and template.is_file() and code.stat().st_size and template.stat().st_size:
            return code, template
    raise ValueError("Matching OVMF CODE and VARS files are missing; install ovmf.")


def drive_path(path):
    # QEMU's legacy -drive grammar escapes literal commas with a doubled comma.
    return str(Path(path).absolute()).replace(",", ",,")


def create_vars(template, dest):
    if dest.is_symlink():
        raise ValueError("Refusing a symlink for VM firmware variables.")
    if dest.exists():
        if not dest.is_file() or dest.stat().st_nlink != 1 or dest.stat().st_size != template.stat().st_size:
            raise ValueError("VM firmware variables do not match this OVMF template.")
    else:
        with template.open("rb") as src, dest.open("xb") as out:
            shutil.copyfileobj(src, out)


def machine_args(firmware, acceleration, var_path=None, network=False, firmware_files=None, cpus=2):
    if firmware not in ("bios", "uefi") or acceleration not in ("kvm", "tcg"):
        raise ValueError("Unsupported QEMU firmware or accelerator.")
    args = ["-machine", "pc", "-m", "4096", "-smp", str(cpus),
            "-accel", "kvm" if acceleration == "kvm" else "tcg,thread=multi",
            "-cpu", "host" if acceleration == "kvm" else "max",
            "-vga", "virtio", "-usb", "-device", "usb-tablet",
            "-nic", "user,model=virtio" if network else "none"]
    if firmware == "uefi":
        if var_path is None:
            raise ValueError("A private OVMF variable store is required.")
        code, template = firmware_files or firmware_pair()
        create_vars(template, var_path)
        args += ["-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={drive_path(code)}",
                 "-drive", f"if=pflash,format=raw,unit=1,file={drive_path(var_path)}"]
    return args


def iso_args(iso):
    return ["-drive", f"file={drive_path(iso)},format=raw,media=cdrom,readonly=on",
            "-boot", "order=d,strict=on"]


def choose_acceleration(requested):
    if requested == "auto":
        return "kvm" if os.access("/dev/kvm", os.R_OK | os.W_OK) else "tcg"
    if requested == "kvm" and not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise ValueError("KVM is not accessible; use auto or tcg.")
    return requested


def capture_times(value):
    try:
        times = tuple(int(part) for part in value.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("Use comma-separated capture seconds.") from None
    if not 1 <= len(times) <= 6 or not 5 <= times[0] <= times[-1] <= 900 or any(b <= a for a, b in zip(times, times[1:])):
        raise argparse.ArgumentTypeError("Choose 1–6 strictly increasing seconds between 5 and 900.")
    return times


class QMP:
    """Bounded QEMU monitor protocol over private stdio pipes, never a network listener."""
    def __init__(self, process):
        self.process = process
        self.buffer = bytearray()
        self.counter = 0
        self.events = []
        greeting = self.receive(time.monotonic() + 30)
        if not isinstance(greeting.get("QMP"), dict):
            raise ValueError("QEMU monitor did not send a valid greeting.")
        self.request("qmp_capabilities")

    def receive(self, deadline):
        while True:
            index = self.buffer.find(b"\n")
            if index >= 0:
                raw = bytes(self.buffer[:index])
                del self.buffer[:index + 1]
                if not raw.strip():
                    continue
                try:
                    data = json.loads(raw)
                except (UnicodeError, json.JSONDecodeError) as error:
                    raise ValueError("Invalid QEMU monitor response.") from error
                if not isinstance(data, dict):
                    raise ValueError("Invalid QEMU monitor object.")
                return data
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise TimeoutError("QEMU monitor response timed out.")
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise ValueError("QEMU exited or its monitor closed unexpectedly.")
            self.buffer.extend(chunk)
            if len(self.buffer) > MAX_QMP:
                raise ValueError("QEMU monitor response is too large.")

    def request(self, command, arguments=None, timeout=30):
        self.counter += 1
        ident = self.counter
        request = {"execute": command, "id": ident}
        if arguments is not None:
            request["arguments"] = arguments
        self.process.stdin.write(json.dumps(request).encode("ascii") + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        while True:
            response = self.receive(deadline)
            if "event" in response:
                # Events can arrive between request and reply. Retain labels only.
                if len(self.events) < 100 and isinstance(response["event"], str):
                    self.events.append(response["event"][:80])
                continue
            if response.get("id") != ident or "return" not in response or "error" in response:
                raise ValueError("QEMU monitor rejected or mismatched " + command + ".")
            return response["return"]

    def running(self):
        status = self.request("query-status")
        if not isinstance(status, dict) or status.get("running") is not True or status.get("status") != "running":
            raise ValueError("VM is not in QEMU's running state.")


def png_chunk(name, data):
    payload = name + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xffffffff)


def ppm_to_png(src, dest):
    """Convert QEMU's bounded P6 screendump into portable reviewable evidence."""
    with src.open("rb") as stream:
        header = stream.readline(16)
        dims = stream.readline(64)
        maximum = stream.readline(16)
        match = re.fullmatch(rb"([0-9]{1,5})\s+([0-9]{1,5})\s+", dims)
        if header.strip() != b"P6" or maximum.strip() != b"255" or not match:
            raise ValueError("Unsupported QEMU screenshot format.")
        width, height = map(int, match.groups())
        if not 1 <= width <= MAX_SCREEN or not 1 <= height <= MAX_SCREEN:
            raise ValueError("Invalid QEMU screenshot dimensions.")
        stride = width * 3
        rgb = stream.read(stride * height + 1)
        if len(rgb) != stride * height:
            raise ValueError("Truncated or oversized QEMU screenshot.")
    scanlines = b"".join(b"\0" + rgb[i:i + stride] for i in range(0, len(rgb), stride))
    with dest.open("xb") as stream:
        stream.write(b"\x89PNG\r\n\x1a\n")
        stream.write(png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        stream.write(png_chunk(b"IDAT", zlib.compress(scanlines, 6)))
        stream.write(png_chunk(b"IEND", b""))
    return width, height


def wait_until(process, target):
    while True:
        if process.poll() is not None:
            raise ValueError("QEMU exited before the scheduled screen capture.")
        remaining = target - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 1))


def collect_boot(candidate_path, iso, firmware, acceleration, times, evidence, qemu="qemu-system-x86_64", firmware_files=None):
    """Capture actual boot screens; never infer desktop success from running QEMU."""
    data = read_candidate(candidate_path, iso)
    evidence = Path(evidence).absolute()
    evidence.mkdir(mode=0o700)
    report = {"schema_version": 1, "kind": "paksa-vm-boot-capture",
              **identity(data), "firmware": firmware, "accelerator": acceleration,
              "secure_boot_verified": False, "started_at_utc": now(),
              "network": "disabled", "virtual_disks": 0,
              "capture_schedule_seconds": list(times), "memory_mib": 4096, "vcpus": 2,
              "machine": "pc", "display_adapter": "virtio",
              "status": "capture_failed", "desktop_boot_result": "requires_visual_review",
              "frames": [], "qmp_events": [], "note": "Screenshots are evidence for a human reviewer; QEMU running is not proof of a successful live desktop."}
    process = monitor = None
    try:
        with tempfile.TemporaryDirectory(prefix="paksa-boot-") as temp, (evidence / "qemu.log").open("xb") as log:
            args = machine_args(firmware, acceleration, Path(temp) / "vars.fd",
                                network=False, firmware_files=firmware_files)
            args += iso_args(iso) + ["-display", "none", "-monitor", "none", "-qmp", "stdio",
                                    "-serial", "file:" + str(evidence / "serial.log"),
                                    "-no-reboot", "-no-shutdown"]
            started = time.monotonic()
            process = subprocess.Popen([qemu, *args], stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=log)
            try:
                monitor = QMP(process)
                for seconds in times:
                    wait_until(process, started + seconds)
                    monitor.running()
                    raw = Path(temp) / "screen.ppm"
                    raw.unlink(missing_ok=True)
                    monitor.request("screendump", {"filename": str(raw)})
                    png = evidence / f"screen-{seconds:03d}s.png"
                    width, height = ppm_to_png(raw, png)
                    report["frames"].append({"scheduled_seconds": seconds,
                                             "elapsed_seconds": round(time.monotonic() - started, 1),
                                             "file": png.name, "width": width, "height": height,
                                             "sha256": hash_file(png)})
                monitor.running()
                monitor.request("quit")
                if process.wait(timeout=15) != 0:
                    raise ValueError("QEMU returned a failing exit status.")
                report["status"] = "captured"
            finally:
                if monitor is not None:
                    report["qmp_events"] = monitor.events
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=10)
                process.stdin.close()
                process.stdout.close()
    except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
        report["error"] = str(error)[:300]
    report["finished_at_utc"] = now()
    write_json(evidence / "capture.json", report)
    return report


def check_disk(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a regular disposable qcow2 disk, not a device or link.")
    info = subprocess.run(["qemu-img", "info", "-f", "qcow2", "--output=json", str(path)],
                          capture_output=True, check=True, timeout=30)
    if len(info.stdout) > MAX_QMP:
        raise ValueError("Disk metadata exceeds limit.")
    data = json.loads(info.stdout)
    options = data.get("format-specific", {}).get("data", {})
    if data.get("format") != "qcow2" or data.get("backing-filename") or data.get("full-backing-filename") or data.get("data-file") or options.get("data-file") or options.get("data-file-raw"):
        raise ValueError("Only a standalone qcow2 test disk is supported.")


def interactive(iso, firmware, acceleration, fresh, offline, installed):
    """Preserve the existing persistent UEFI test disk; allow safer new tests."""
    if installed and fresh:
        raise ValueError("Installed boot requires an existing persistent test disk.")
    if not installed:
        verify_iso(iso)
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    if out.is_symlink():
        raise ValueError("Refusing a symlinked VM output directory.")
    with tempfile.TemporaryDirectory(prefix="paksa-vm-") as temp:
        base = Path(temp) if fresh else out
        disk = base / ("test-disk.qcow2" if firmware == "uefi" else "test-disk-bios.qcow2")
        vars_path = base / "test-vars-uefi.fd"
        if disk.is_symlink():
            raise ValueError("Refusing a symlinked test disk.")
        if not disk.exists():
            if installed:
                raise ValueError("The selected firmware's persistent test disk does not exist.")
            subprocess.run(["qemu-img", "create", "-f", "qcow2", str(disk), "40G"], check=True, timeout=30)
        check_disk(disk)
        args = machine_args(firmware, acceleration, vars_path, network=not offline, cpus=4)
        args += ["-drive", f"file={drive_path(disk)},if=virtio,format=qcow2"]
        args += ["-boot", "order=c,strict=on"] if installed else iso_args(iso)
        print("VM disk:", "temporary (deleted on exit)" if fresh else disk.name, "| Network:", "off" if offline else "user-mode NAT", flush=True)
        return subprocess.run(["qemu-system-x86_64", *args], check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("capture", "interactive"):
        p = sub.add_parser(name)
        p.add_argument("--iso", required=True, type=Path)
        group = p.add_mutually_exclusive_group()
        group.add_argument("--bios", action="store_const", dest="firmware", const="bios")
        group.add_argument("--uefi", action="store_const", dest="firmware", const="uefi")
        group.add_argument("--firmware", choices=("bios", "uefi"), dest="firmware")
        p.set_defaults(firmware="uefi")
        p.add_argument("--acceleration", choices=("auto", "kvm", "tcg"), default="auto")
        if name == "capture":
            p.add_argument("--candidate", required=True, type=Path)
            p.add_argument("--evidence", required=True, type=Path)
            p.add_argument("--seconds", type=capture_times, default=(30, 120, 240))
        else:
            p.add_argument("--fresh", action="store_true", help="Discard the temporary test disk on exit.")
            p.add_argument("--offline", action="store_true", help="Disable VM networking.")
            p.add_argument("--installed", action="store_true", help="Boot the existing disposable disk without the ISO.")
    args = parser.parse_args()
    try:
        acceleration = choose_acceleration(args.acceleration)
        if args.command == "capture":
            report = collect_boot(args.candidate, args.iso, args.firmware, acceleration, args.seconds, args.evidence)
            print(json.dumps(report, indent=2))
            return 0 if report["status"] == "captured" else 1
        return interactive(args.iso, args.firmware, acceleration, args.fresh, args.offline, args.installed)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("VM validation error:", error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
