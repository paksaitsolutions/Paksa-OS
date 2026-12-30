"""Prepare a system reset or rollback by handing off to existing native tools.

No snapshot, partition, file, policy or boot state is changed by this module.
The native tool, not a checklist or a typed confirmation, authorizes any operation.
"""
import os
import shutil

from recovery_readiness import OS_ID, personal_backup_status, timeshift_status

MARKERS = (
    f"/etc/{OS_ID}/policy.conf",
    f"/var/lib/{OS_ID}/policy/status.json",
    f"/var/lib/{OS_ID}/company-login.json",
    f"/var/lib/{OS_ID}/console.json",
)
TOOLS = {
    "backup": (f"/usr/bin/{OS_ID}-backup",),
    "rollback": ("/usr/bin/timeshift-launcher",),
    # Same native installation route as the trusted live desktop.
    "reinstall": ("/usr/bin/sudo", "-E", "/usr/bin/calamares"),
}
CONFIRM_WORD = {"rollback": "ROLLBACK", "reinstall": "REINSTALL"}
CHECKLIST = {
    "rollback": (
        "I have a separate, current backup and have tested restoring a sample file.",
        "I have the required recovery credentials and administrator approval.",
        "I will verify the snapshot, target and exclusions before approving a restore.",
    ),
    "reinstall": (
        "I have a separate, current backup of all data I need and have tested a sample restore.",
        "This is my own computer or I have explicit authorization; managed computers require an administrator's recovery plan.",
        "I have verified the recovery media and have the recovery credentials for my files and encrypted volumes.",
        "I will independently verify the target disk and installation summary; reinstalling can erase all data and other operating systems.",
    ),
}


def session_kind():
    try:
        with open("/proc/cmdline", encoding="utf-8", errors="replace") as stream:
            data = stream.read(8193)
        if not data.strip() or len(data) > 8192:
            return "unknown"
        return "live" if "boot=casper" in data.split() else "installed"
    except OSError:
        return "unknown"


def management_status(paths=None):
    """Return evidence of configured management, never a guarantee of personal ownership."""
    uncertain = False
    for path in MARKERS if paths is None else paths:
        try:
            # A symlink/special file is still a marker; do not read or follow it.
            os.lstat(path)
            return "managed"
        except FileNotFoundError:
            continue
        except OSError:
            uncertain = True
    return "unknown" if uncertain else "no_markers"


def _available(action):
    command = TOOLS[action]
    programs = command[:1] if action != "reinstall" else (command[0], command[-1])
    return all(shutil.which(program) == program for program in programs)


def gate(live=False):
    """Fresh, fail-closed, read-only preflight; do not inspect an offline installation."""
    session = session_kind()
    if session != ("live" if live else "installed"):
        return {"session": "unknown", "management": "unknown", "available": ()}
    management = management_status()
    if live:
        # Even if no live-session markers exist, the offline target is unknown.
        if management != "no_markers":
            return {"session": "live", "management": management, "available": ("offline",)}
        return {"session": "live", "management": "offline_unknown",
                "available": ("offline",) + (("reinstall",) if _available("reinstall") else ())}
    actions = ("backup",) if _available("backup") else ()
    if management == "no_markers":
        actions += ("media",)
        if _available("rollback"):
            actions += ("rollback",)
    return {"session": "installed", "management": management, "available": actions}


def collect_reset(live=False):
    status = gate(live)
    if status["session"] == "installed":
        # Use existing bounded readiness readers, not a new snapshot or backup engine.
        status["backup"] = personal_backup_status()
        status["snapshot"] = timeshift_status()
    return status


def route_for(status, action, checked=(), confirmation=""):
    """Return a fixed UI/native route only; this never launches the route."""
    if (not isinstance(status, dict) or not isinstance(status.get("available"), (tuple, list))
            or not isinstance(action, str) or action not in status["available"]):
        return None
    session = status.get("session")
    if action in ("backup", "media", "rollback") and session != "installed":
        return None
    if action in ("reinstall", "offline") and session != "live":
        return None
    if action in ("media", "rollback") and status.get("management") != "no_markers":
        return None
    if action == "reinstall" and status.get("management") != "offline_unknown":
        return None
    if action in CONFIRM_WORD:
        if (not isinstance(checked, (tuple, list)) or len(checked) != len(CHECKLIST[action])
                or not all(value is True for value in checked)
                or confirmation != CONFIRM_WORD[action]):
            return None
    if action in TOOLS:
        return list(TOOLS[action])
    return {"media": "recovery-media", "offline": "offline-recovery"}.get(action)


def describe_reset(status):
    session = status.get("session")
    if session == "unknown":
        return "The session could not be verified. No reset or rollback handoff is available."
    if session == "live":
        if status.get("management") != "offline_unknown":
            return "Live-session management evidence is present or unavailable. The reinstall handoff is blocked; contact your administrator."
        return ("Live session: no installed system, backup, snapshot or management policy is verified. "
                "For an organization-managed computer, stop and coordinate recovery with its administrator. "
                "Review offline disks and use the installer only after a separate tested backup and "
                "independent verification of the correct target. Reinstalling is not a keep-my-files reset.")
    backup = status.get("backup", ("Unknown", "Backup history unavailable."))
    snapshot = status.get("snapshot", ("Unknown", "Snapshot schedule unavailable."))
    management = status.get("management")
    control = {"managed": "Management evidence found: rollback and reinstall planning are blocked here; contact your administrator.",
               "unknown": "Management state unavailable: rollback and reinstall planning are blocked here.",
               "no_markers": "No checked management marker was found. This is not proof of ownership or lack of external policy."}
    return "\n\n".join((
        f"Personal backup — {backup[0]}\n{backup[1]}",
        f"System restore points — {snapshot[0]}\n{snapshot[1]}",
        control.get(management, "Management state unknown."),
        "Timeshift may restore older system files and settings, including older security configuration. "
        "It is not a substitute for a separate personal backup. The native tool must verify and select the snapshot.",
    ))


POST_RECOVERY = ("After recovery: verify normal startup, personal files and a sample backup restore. "
                 "Check Secure Boot and disk encryption, then use Paksa Center → Security to review Guard, "
                 "firewall, app protection and updates. Install security updates through Discover. "
                 "For managed computers, have the administrator verify enrollment and policy before use.")
