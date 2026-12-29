"""Allowlisted, unprivileged native settings operations. No shell or elevation."""
import json
import re
from pathlib import Path
import os
import platform
import shutil
from datetime import datetime

WIFI_STATUS = ("/usr/bin/nmcli", "radio", "wifi")
SINK = "@DEFAULT_AUDIO_SINK@"
AUDIO_STATUS = ("/usr/bin/wpctl", "get-volume", SINK)
RESTART_STATUS = ("/usr/bin/busctl", "--system", "--json=short", "get-property",
                  "org.freedesktop.login1", "/org/freedesktop/login1",
                  "org.freedesktop.login1.Manager", "ScheduledShutdown")
DELAYS = (15, 30, 60, 120)


def wifi_status(text):
    return {"enabled": True, "disabled": False}.get(text.strip()) if isinstance(text, str) else None


def audio_status(text):
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"Volume:\s+(\d{1,3}(?:\.\d{1,6})?)\s*(\[MUTED\])?", text.strip())
    if not match:
        return None
    return round(float(match.group(1)) * 100), bool(match.group(2))


def wifi_command(enabled):
    if type(enabled) is not bool:
        raise ValueError("Invalid radio state")
    return WIFI_STATUS + ("on" if enabled else "off",)


def volume_command(percent):
    if type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError("Volume must be 0–100")
    return ("/usr/bin/wpctl", "set-volume", SINK, f"{percent}%")


def mute_command(muted):
    if type(muted) is not bool:
        raise ValueError("Invalid mute state")
    return ("/usr/bin/wpctl", "set-mute", SINK, "1" if muted else "0")


def restart_status(text):
    """Return (action, epoch microseconds), or None for an unreadable status."""
    if not isinstance(text, str):
        return None
    try:
        item = json.loads(text)
        if not isinstance(item, dict) or item.get("type") != "(st)":
            return None
        data = item.get("data")
        if isinstance(data, list) and len(data) == 1:
            data = data[0]
        if not isinstance(data, list) or len(data) != 2:
            return None
        mode, stamp = data
        if not isinstance(mode, str) or type(stamp) is not int or not 0 <= stamp < 2**64:
            return None
        if not mode and stamp == 0:
            return ("", 0)
        if not mode or stamp == 0:
            return None
        return mode, stamp
    except (ValueError, TypeError, RecursionError):
        return None


def schedule_text(state):
    if state is None:
        return "Restart schedule unavailable. No changes can be made until status is readable."
    mode, stamp = state
    if not mode:
        return "No system restart or shutdown is currently scheduled."
    try:
        moment = datetime.fromtimestamp(stamp / 1_000_000).astimezone().strftime("%d %b %Y, %H:%M %Z")
    except (OverflowError, ValueError, OSError):
        moment = "a time reported by the system"
    label = {"reboot": "Restart", "poweroff": "Power off", "halt": "Halt"}.get(mode, "Another shutdown operation")
    return f"{label} scheduled for {moment} (system-wide)."


def schedule_command(minutes, actual, live=False):
    if live or actual != ("", 0):
        raise ValueError("Scheduling requires a confirmed empty installed-system schedule")
    if type(minutes) is not int or minutes not in DELAYS:
        raise ValueError("Choose an available delay")
    return ("/usr/sbin/shutdown", "-r", f"+{minutes}")


def cancel_command(expected, actual, live=False):
    # Don't cancel an external shutdown or a plan changed since the confirmation.
    if (live or not isinstance(actual, tuple) or len(actual) != 2 or actual != expected
            or actual[0] != "reboot" or type(actual[1]) is not int or actual[1] <= 0):
        raise ValueError("The confirmed reboot schedule is no longer present")
    return ("/usr/sbin/shutdown", "-c")


def device_details(root=Path("/")):
    """No machine identifiers, serial numbers, network addresses, or privileged probes."""
    def read(path):
        try:
            return (root / path).read_text(errors="replace")[:4096].strip()
        except OSError:
            return ""
    model = read("sys/devices/virtual/dmi/id/product_name") or "Not reported"
    memory = re.search(r"^MemTotal:\s+(\d+)\s+kB", read("proc/meminfo"), re.M)
    try:
        space = shutil.disk_usage(root)
        disk = f"{space.free / 2**30:.1f} GiB free of {space.total / 2**30:.1f} GiB"
    except OSError:
        disk = "Not reported"
    return (("Computer model", model.replace("\n", " ")[:160]),
            ("Processor architecture", platform.machine() or "Not reported"),
            ("Logical processors", str(os.cpu_count() or "Not reported")),
            ("Memory", f"{int(memory.group(1)) / 2**20:.1f} GiB" if memory else "Not reported"),
            ("System storage", disk),
            ("Kernel", platform.release()))
