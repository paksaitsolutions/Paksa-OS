"""Read-only recovery readiness. Existing tools remain responsible for repairs."""
import json
import math
import os
import shutil
import stat
import time

import package_diagnostics
import startup_diagnostics

OS_ID = "@OS_ID@"
MAX_METADATA = 64 * 1024
DAY = 86400


def read_metadata(path):
    """Distinguish absent metadata from invalid/unreadable metadata; read no secrets."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return "unavailable", {}
            raw = stream.read(MAX_METADATA + 1)
        if len(raw) > MAX_METADATA:
            return "unavailable", {}
        value = json.loads(raw)
        return ("read", value) if isinstance(value, dict) else ("unavailable", {})
    except FileNotFoundError:
        return "absent", {}
    except (OSError, ValueError, RecursionError):
        return "unavailable", {}


def backup_status(config, state, now):
    access, settings = config
    if access == "absent":
        return "Review", "No local backup configuration found. Open Backup to set up encrypted copies."
    if access != "read":
        return "Unknown", "Backup configuration could not be read."
    if not all(isinstance(settings.get(k), str) and settings[k] for k in ("uuid", "folder", "name")):
        return "Review", "Backup configuration is incomplete. Open Backup to check it."
    access, saved = state
    if access == "unavailable":
        return "Unknown", "Local backup history could not be read."
    if saved.get("error"):
        return "Review", "The backup app recorded an error. Open Backup for details."
    last = saved.get("last")
    if last is None or (type(last) in (int, float) and last == 0):
        return "Review", "No completed backup is recorded. Open Backup and review the destination."
    if (type(last) not in (int, float) or last <= 0 or last > now
            or not math.isfinite(last)):
        return "Unknown", "The recorded backup time is invalid. Review it in Backup."
    days = int((now - last) / DAY)
    if saved.get("unread"):
        return "Review", "The backup app recorded unreadable files. Review them before relying on the backup."
    if now - last > 14 * DAY:
        return "Review", f"The last recorded backup is {days} days old. Update it before recovery."
    return "Recorded", f"A backup was recorded {days} day(s) ago. Verify the external copy and test a restore."


def snapshot_status(metadata):
    access, saved = metadata
    if access != "read":
        return "Unknown", "Timeshift settings are unavailable. Open Timeshift to check for existing snapshots."
    keys = ("monthly", "weekly", "daily", "hourly", "boot")
    if any(saved.get("schedule_" + key) is True or saved.get("schedule_" + key) == "true" for key in keys):
        return "Configured", "A snapshot schedule is configured. Snapshot existence and restorability are not verified."
    return "Review", "No enabled schedule was found. Manual snapshots may exist; review them in Timeshift."


def package_status(value):
    if not isinstance(value, dict):
        return "Unknown", "Package diagnostics did not complete."
    proposals = value.get("simulation_proposals")
    if isinstance(proposals, dict) and proposals.get("remove", 0):
        return "Review", "The simulated package repair proposes removals. Review the full proposal before approving anything."
    if value.get("dpkg_audit_findings") or value.get("apt_check_returncode") not in (0, None):
        return "Review", "Package diagnostics reported a potential problem. Open Software Diagnostics."
    if (value.get("dpkg_available") is not True or value.get("apt_check_returncode") != 0
            or value.get("simulation_returncode") != 0 or not isinstance(proposals, dict)):
        return "Unknown", "One or more local package checks did not complete."
    if proposals.get("install", 0) or proposals.get("configure", 0):
        return "Review", "A simulated repair proposes package changes. Open Software Diagnostics."
    return "Checked", "Local APT dependency check passed; no dpkg audit output or simulated repair changes were reported."


def startup_status(value):
    if not isinstance(value, dict):
        return "Unknown", "Startup diagnostics did not complete."
    system, user = value.get("system_failed_units"), value.get("user_failed_units")
    if system or user or value.get("fstab_check") == "issues":
        return "Review", "Startup diagnostics reported failed units or mount validation issues. Open Startup Diagnostics."
    if not isinstance(system, list) or not isinstance(user, list) or value.get("fstab_check") != "passed":
        return "Unknown", "Failed-unit or mount information is incomplete. Open Startup Diagnostics."
    return "Checked", "No failed system/user units or mount validation issues were reported. Boot integrity is not verified."


def _collect(collector, formatter):
    try:
        return formatter(collector())
    except Exception:
        # Do not expose diagnostic output, paths or exception messages here.
        return "Unknown", "The local inspection could not complete. Open the relevant diagnostic tool."


def personal_backup_status():
    home = os.path.expanduser("~")
    config = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), OS_ID, "backup.json")
    state = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local/state"), OS_ID, "backup.json")
    return backup_status(read_metadata(config), read_metadata(state), time.time())


def timeshift_status():
    return snapshot_status(read_metadata("/etc/timeshift/timeshift.json"))


def collect_recovery(live=False):
    """A deliberately bounded, local summary. Never runs in the installed system from a live session."""
    if live:
        return [("Live session", "Not checked",
                 "These checks describe the running system, not an installation on disk. Boot the installed system to inspect its readiness.")]
    rows = [("Personal file backup", *personal_backup_status()),
            ("System restore points", *timeshift_status()),
            ("Package health", *_collect(package_diagnostics.collect_package_health, package_status)),
            ("Startup and services", *_collect(startup_diagnostics.collect_startup, startup_status))]
    try:
        free = shutil.disk_usage("/").free / (1024 ** 3)
        rows.append(("System disk space", "Review" if free < 5 else "Checked",
                     f"{free:.1f} GiB free on the root filesystem. This is not a disk health or recovery-space guarantee."))
    except OSError:
        rows.append(("System disk space", "Unknown", "Free space could not be checked."))
    try:
        os.stat("/run/reboot-required")
    except FileNotFoundError:
        rows.append(("Pending restart", "Checked", "No system restart marker was found."))
    except OSError:
        rows.append(("Pending restart", "Unknown", "The restart marker could not be checked."))
    else:
        rows.append(("Pending restart", "Review", "The system reports a pending restart. Save your work before restarting."))
    return rows
