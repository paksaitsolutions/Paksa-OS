"""Read-only suspend capability and sleep-inhibitor diagnostics."""
import os
import shutil
import subprocess


def _read(path, limit=512):
    try:
        with open(path, encoding="ascii") as stream:
            return stream.read(limit).strip()
    except (OSError, UnicodeError):
        return None


def collect_sleep(power_root="/sys/power"):
    """Report kernel sleep states and the count of active systemd inhibitors."""
    states = _read(os.path.join(power_root, "state"))
    memory = _read(os.path.join(power_root, "mem_sleep"))
    inhibitors = None
    available = shutil.which("systemd-inhibit")
    if available:
        try:
            result = subprocess.run(
                ["systemd-inhibit", "--list", "--no-pager"],
                capture_output=True, text=True, timeout=4, check=False,
                env={**os.environ, "LC_ALL": "C"})
            if result.returncode == 0:
                lines = [line for line in result.stdout.splitlines() if line.strip()]
                # Header is present in the standard table output.
                inhibitors = max(0, len(lines) - 1)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return {
        "supported_states": [x for x in (states or "").split() if x in ("freeze", "standby", "mem", "disk")],
        "memory_modes": [x.strip("[]") for x in (memory or "").split() if x.strip("[]") in ("s2idle", "shallow", "deep")],
        "inhibitor_count": inhibitors,
        "inhibitor_query_available": bool(available),
    }


def diagnose_sleep(result):
    result = result if isinstance(result, dict) else {}
    states = result.get("supported_states") if isinstance(result.get("supported_states"), list) else []
    modes = result.get("memory_modes") if isinstance(result.get("memory_modes"), list) else []
    count = result.get("inhibitor_count")
    if not states:
        return {"cause": "sleep_states_unavailable",
                "detail": "The kernel did not expose supported system sleep states. Firmware, hardware or virtual-machine configuration may limit suspend support."}
    if isinstance(count, int) and count > 0:
        return {"cause": "sleep_inhibited",
                "detail": "{} active systemd sleep inhibitor(s) were reported. An application or service may be preventing automatic sleep.".format(count)}
    if "mem" in states and not modes:
        return {"cause": "memory_sleep_mode_unavailable",
                "detail": "Suspend-to-RAM is listed, but the kernel did not expose a memory sleep mode."}
    return {"cause": "sleep_available",
            "detail": "The kernel reports supported sleep states{}.".format(
                " and memory modes " + ", ".join(modes) if modes else "")}
