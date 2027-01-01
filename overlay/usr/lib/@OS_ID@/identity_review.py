"""Read-only, redacted current-session identity observations and fixed native routes."""
import os
import shutil
import stat

OS_ID = "@OS_ID@"
GROUP_LIMIT = 256 * 1024
ACTIONS = (
    ("Manage local accounts", "Open Users to change your picture or password, add a person, or review account type. Native authentication and administrator approval still apply.", ("systemsettings", "kcm_users"), True),
    ("Set up screen locking", "Choose automatic locking and require your password when returning. Lock immediately with the existing desktop shortcut.", ("systemsettings", "kcm_screenlocker"), True),
    ("Use a work account", "Open Company login for supported domain joining or leaving. Confirm with your administrator and keep a working local administrator account before leaving.", (f"{OS_ID}-company-login",), True),
    ("Manage family accounts", "Use Family for a child's own account and existing parental controls. A parent or administrator must approve changes.", (f"{OS_ID}-family",), True),
    ("Review privacy and protection", "Review existing protection settings and privacy guidance; this does not grant or revoke permissions.", "privacy-review", False),
    ("Review account recovery guidance", "Keep a tested personal backup and consult the administrator for managed accounts. Recovery options do not reset or bypass passwords.", "recovery-center", False),
)


def available_action(action, installed_only, live, which=shutil.which):
    if (action, installed_only) not in [(route, flag) for _, _, route, flag in ACTIONS]:
        return None
    if live and installed_only:
        return None
    return action if isinstance(action, str) or which(action[0]) else None


def local_group_status(text, gids):
    """Only the local sudo group's numeric ID is used; no member names are returned."""
    entries = [line.split(":") for line in text.splitlines() if line.startswith("sudo:")]
    if len(entries) != 1 or len(entries[0]) != 4:
        return "Unavailable"
    raw = entries[0][2]
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 10:
        return "Unavailable"
    return "Reported in current process groups" if int(raw) in gids else "Not reported in current process groups"


def group_status(path="/etc/group", gids=None):
    try:
        if gids is None:
            gids = set(os.getgroups()) | {os.getgid(), os.getegid()}
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return "Unavailable"
            data = stream.read(GROUP_LIMIT + 1)
        if len(data) > GROUP_LIMIT:
            return "Unavailable"
        return local_group_status(data.decode("utf-8"), gids)
    except (OSError, UnicodeError, ValueError):
        return "Unavailable"


def marker_status(path):
    """Inspect metadata only, never read account or policy contents."""
    try:
        return "Present" if stat.S_ISREG(os.lstat(path).st_mode) else "Unavailable"
    except FileNotFoundError:
        return "Not found"
    except OSError:
        return "Unavailable"


def local_report():
    try:
        uid, euid = os.getuid(), os.geteuid()
        session = "Elevated or root process" if 0 in (uid, euid) else "Non-root process"
    except OSError:
        session = "Unavailable"
    return "\n".join((
        "Current process: " + session,
        "Local sudo group: " + group_status(),
        "Company login record: " + marker_status(f"/var/lib/{OS_ID}/company-login.json"),
        "Managed policy record: " + marker_status(f"/var/lib/{OS_ID}/policy/status.json"),
        "Family configuration record: " + marker_status(f"/etc/{OS_ID}/family.json"),
        "Administrator authorization, sign-in success and policy enforcement: Not verified",
    ))
