"""Read-only classification of common previous-boot kernel failure signatures."""
import os
import re
import shutil
import subprocess

_PATTERNS = (
    ("out_of_memory", re.compile(r"out of memory|oom-kill|killed process \d+", re.I),
     "The previous boot recorded a memory-exhaustion event. Review memory use and the affected workload; this does not identify malware."),
    ("watchdog", re.compile(r"watchdog.*(hard lockup|soft lockup)|hard lockup|soft lockup", re.I),
     "The previous boot recorded a CPU watchdog lockup. Check firmware, kernel and hardware support."),
    ("thermal_shutdown", re.compile(r"critical temperature|thermal shutdown|temperature above threshold", re.I),
     "The previous boot recorded a critical thermal event. Check cooling, vents and manufacturer hardware diagnostics."),
    ("gpu_fault", re.compile(r"gpu.*(hang|reset|timeout)|amdgpu.*timeout|i915.*(hang|reset)|nvrm:.*xid", re.I),
     "The previous boot recorded a graphics-driver or GPU fault signature. Check supported graphics drivers and firmware."),
    ("filesystem_fault", re.compile(r"i/o error.*(filesystem|block)|filesystem.*error|ext4-fs error|btrfs.*(error|corrupt)", re.I),
     "The previous boot recorded a filesystem or storage I/O error signature. Back up important data and run trusted offline disk/filesystem diagnostics."),
)


def collect_previous_boot():
    if not shutil.which("journalctl"):
        return {"available": False, "categories": [], "records_examined": 0}
    try:
        result = subprocess.run(
            ["journalctl", "-k", "-b", "-1", "-p", "warning..alert",
             "--no-pager", "-o", "cat"],
            capture_output=True, text=True, timeout=8, check=False,
            env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "categories": [], "records_examined": 0}
    if result.returncode != 0:
        return {"available": False, "categories": [], "records_examined": 0}
    lines = result.stdout.splitlines()[:3000]
    found = []
    for code, pattern, detail in _PATTERNS:
        if any(pattern.search(line[:2000]) for line in lines):
            found.append({"code": code, "detail": detail})
    return {"available": True, "categories": found, "records_examined": len(lines)}


def diagnose_previous_boot(result):
    result = result if isinstance(result, dict) else {}
    if not result.get("available"):
        return {"cause": "history_unavailable",
                "detail": "Previous-boot kernel journal data is unavailable. Persistent journal storage may be disabled, or there may be no previous boot to inspect."}
    categories = [item for item in result.get("categories", []) if isinstance(item, dict)]
    if categories:
        return {"cause": "kernel_fault_signatures", "categories": categories[:8],
                "detail": "Recognised failure signatures were found in the previous boot's kernel journal."}
    return {"cause": "no_known_signature",
            "detail": "No recognised memory, watchdog, thermal, graphics or filesystem failure signature was found in the previous boot's kernel journal. This does not prove that the system shut down normally."}
