"""Bounded, local software-update observations and fixed maintenance destinations."""
from datetime import datetime
import os
import re
import shutil
import stat
import subprocess

OS_ID = "@OS_ID@"
HISTORY_LIMIT = 256 * 1024
ACTIONS = (
    ("Check and install updates", "Discover checks repositories and shows available updates and transaction progress. Review the proposed changes before approving them.", ("plasma-discover", "--mode", "update"), True),
    ("Review automatic security updates", "Review the existing Center security controls. Configured intervals do not prove that timers ran or that a security update succeeded.", "security", True),
    ("Investigate failed installations", "Software Diagnostics checks local dpkg and APT state and simulates dependency repair without downloads or installation. Review any proposed removals before approving a repair.", (f"{OS_ID}-jobs", "--page", "Software Diagnostics"), False),
    ("Make space for updates", "Review free space and backup options. Do not remove package-manager locks, caches or system files blindly.", "storage-review", False),
    ("Schedule a restart", "Save all work. Use Paksa's existing confirmed scheduling and cancellation controls; this guide never restarts the computer.", "restart-schedule", True),
    ("Set a restart reminder", "Choose a convenient reminder rather than restarting automatically.", (f"{OS_ID}-jobs", "--page", "Reminders"), True),
    ("Review recovery options", "If an update caused a problem, review existing backup and restore options before making changes. Do not disable repository signature checks.", "recovery-center", False),
)


def available_action(action, installed_only, live, which=shutil.which):
    if (action, installed_only) not in [(route, flag) for _, _, route, flag in ACTIONS]:
        return None
    if live and installed_only:
        return None
    return action if isinstance(action, str) or which(action[0]) else None


def _date(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} +[0-9]{2}:[0-9]{2}:[0-9]{2}", text):
        return None
    try:
        return datetime.strptime(" ".join(text.split()), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def parse_history(text):
    """Read record boundaries only; never expose package names, users or commands."""
    latest = latest_upgrade = current = None
    for line in text.splitlines():
        field, sep, value = line.partition(":")
        if not sep:
            continue
        if field == "Start-Date":
            latest = current = {"start": _date(value.strip()), "end": None,
                                "upgrade": False, "error": False}
        elif current is not None:
            if field == "Upgrade":
                current["upgrade"] = True
            elif field == "Error":
                current["error"] = True
            elif field == "End-Date":
                end = _date(value.strip())
                if current["start"] and end and end >= current["start"]:
                    current["end"] = end
                    if current["upgrade"]:
                        latest_upgrade = current
                current = None
    return latest, latest_upgrade


def history_lines(path="/var/log/apt/history.log"):
    """Inspect only the current log's bounded tail; no rotated archives or raw output."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise OSError("not a regular log")
            truncated = info.st_size > HISTORY_LIMIT
            if truncated:
                stream.seek(info.st_size - HISTORY_LIMIT)
            raw = stream.read(HISTORY_LIMIT)
        if truncated:
            raw = raw.partition(b"\n")[2]
        latest, upgrade = parse_history(raw.decode("utf-8", errors="replace"))
    except OSError:
        return ["Current APT history: Unavailable"]
    lines = ["Current APT history: Read (recent portion)" if truncated else "Current APT history: Read"]
    if latest and latest["start"]:
        lines.append("Latest transaction started: " + latest["start"].isoformat(sep=" "))
        lines.append("Latest transaction: " + ("End recorded" if latest["end"] else "End not recorded"))
        if latest["error"]:
            lines.append("Latest transaction: Error recorded; review Software Diagnostics")
    else:
        lines.append("Latest transaction: No dated record in the inspected log")
    if upgrade:
        lines.append("Latest upgrade with end recorded: " + upgrade["end"].isoformat(sep=" ") +
                     (" — Error recorded" if upgrade["error"] else ""))
    else:
        lines.append("Latest upgrade with end recorded: Not found in the inspected log")
    return lines


def parse_config(text):
    values = {}
    for line in text.splitlines():
        match = re.fullmatch(r"(LISTS|AUTO)='([0-9]{1,5})'", line)
        if match:
            key, value = match.groups()
            values[key] = int(value) if key not in values else None
    def describe(key):
        value = values.get(key)
        if value is None:
            return "Unknown"
        return "Configured off" if value == 0 else f"Configured every {value} day(s)"
    return ["Package index refresh: " + describe("LISTS"),
            "Unattended upgrades: " + describe("AUTO")]


def config_lines():
    try:
        result = subprocess.run(
            ["apt-config", "shell", "LISTS", "APT::Periodic::Update-Package-Lists",
             "AUTO", "APT::Periodic::Unattended-Upgrade"],
            capture_output=True, text=True, check=False, timeout=5,
            stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"})
        if result.returncode == 0 and not result.stderr.strip() and len(result.stdout) <= 4096:
            return parse_config(result.stdout)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return parse_config("")


def restart_line(path="/run/reboot-required"):
    try:
        os.stat(path)
    except FileNotFoundError:
        return "Restart marker: Not present"
    except OSError:
        return "Restart marker: Unknown"
    return "Restart marker: Present — save your work and plan a restart"


def local_report():
    """Only local files and effective APT configuration; no refresh or package mutation."""
    return "\n".join([restart_line(), *config_lines(), *history_lines(),
        "Update availability, security coverage and installation success: Not verified"])
