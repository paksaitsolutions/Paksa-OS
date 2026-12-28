"""Privacy-conscious inventory of recent user-space application crashes."""
import json
import os
import re
import shutil
import subprocess


def collect_application_crashes():
    """Read recent coredump metadata only; never retrieve or inspect core contents."""
    if not shutil.which("coredumpctl"):
        return {"available": False, "applications": [], "records_examined": 0}
    try:
        result = subprocess.run(
            ["coredumpctl", "--no-pager", "--json=short", "--since=7days", "list"],
            capture_output=True, text=True, timeout=10, check=False,
            env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "applications": [], "records_examined": 0}
    if result.returncode != 0:
        return {"available": False, "applications": [], "records_examined": 0}
    try:
        records = json.loads(result.stdout or "[]")
    except (ValueError, TypeError):
        return {"available": False, "applications": [], "records_examined": 0}
    if not isinstance(records, list):
        return {"available": False, "applications": [], "records_examined": 0}
    counts = {}
    for item in records[:200]:
        if not isinstance(item, dict):
            continue
        raw = item.get("COREDUMP_COMM") or item.get("COREDUMP_EXE") or ""
        if not isinstance(raw, str):
            continue
        name = os.path.basename(raw.strip())[:80]
        if not re.fullmatch(r"[A-Za-z0-9_.+-]{1,80}", name):
            continue
        counts[name] = counts.get(name, 0) + 1
    apps = [{"application": name, "crashes": count}
            for name, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:20]]
    return {"available": True, "applications": apps, "records_examined": min(len(records), 200)}


def diagnose_application_crashes(result):
    result = result if isinstance(result, dict) else {}
    if not result.get("available"):
        return {"cause": "history_unavailable", "applications": [],
                "detail": "Recent application crash metadata is unavailable. The system coredump service may be absent, disabled or inaccessible."}
    apps = [item for item in result.get("applications", [])
            if isinstance(item, dict) and isinstance(item.get("application"), str)
            and isinstance(item.get("crashes"), int) and item["crashes"] > 0][:20]
    if apps:
        return {"cause": "application_crashes", "applications": apps,
                "detail": "Recent application crash records were found in the last seven days."}
    return {"cause": "no_recorded_crashes", "applications": [],
            "detail": "No recent application core-dump records were found. Applications that exit without producing a core dump are not covered."}
