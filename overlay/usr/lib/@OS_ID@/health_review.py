"""Privacy-preserving summary of existing Center checks; no diagnostic is run here."""
OS_ID = "@OS_ID@"
CHECKS = (
    ("Memory", "check_memory", "Resource pressure; review running applications."),
    ("System storage", "check_space", "Free space; review storage before deleting anything."),
    ("Power profile", "check_power", "Current performance and battery preferences."),
    ("Startup time", "check_boot", "Reported startup timing, not a hardware benchmark."),
    ("Updates", "check_updates", "Review update history and use Discover for current updates."),
    ("Firewall", "check_firewall", "Review configured network protection."),
    ("App protection", "check_isolation", "Review active system isolation."),
    ("Guard", "check_guard", "Review detected events; no alerts do not prove safety."),
    ("Secure Boot", "check_secure_boot", "Firmware-reported status, not a full boot-chain test."),
    ("Personal backup", "check_backup", "Review backup records and test a disposable restore."),
)
ACTIONS = (
    ("Check a computer problem", "Open the existing Check and Repair workflow. Review proposed repairs before approving changes.", "repair"),
    ("Hardware and storage health", "Review disk, memory, temperature and device evidence. An unavailable probe is not a hardware failure.", (f"{OS_ID}-jobs", "--page", "Hardware Diagnostics")),
    ("Startup diagnostics", "Review failed services and startup timing. Choose supported repair actions explicitly.", (f"{OS_ID}-jobs", "--page", "Startup Diagnostics")),
    ("Software and updates", "Review APT history, restart status, package diagnostics and existing maintenance options.", "maintenance-review"),
    ("Network and connectivity", "Start with local connection status. Full Network Diagnostics may contact an external endpoint.", "connectivity-guide"),
    ("Audio and display", "Use existing audio and display diagnostics for devices and graphics.", "presentation-review"),
    ("Protection and privacy", "Review the existing security controls and Guard status.", "privacy-review"),
    ("Backups and recovery", "Review backup, restore and recovery readiness before making changes.", "recovery-center"),
)
STATES = {"security-high": "No warning reported", "security-medium": "Needs review",
          "security-low": "Needs review", "dialog-information": "Information / review",
          }


def report(results, *, refreshing=False, age_seconds=None, live=False):
    """Use only fixed labels/statuses—not raw diagnosis text, identifiers or commands."""
    if not isinstance(results, dict):
        results = {}
    lines = ["PAKSA OS — SYSTEM HEALTH REVIEW",
             "Scope: Live session only" if live else "Scope: Current desktop session"]
    if refreshing:
        lines.append("Center checks are refreshing; displayed readings may be from an earlier pass.")
    elif type(age_seconds) in (int, float) and 0 <= age_seconds < 365 * 86400:
        lines.append(f"Last completed Center check: {int(age_seconds // 60)} minute(s) ago")
    else:
        lines.append("Last completed Center check: Unknown")
    states = []
    for label, key, hint in CHECKS:
        result = results.get(key)
        icon = result[0] if isinstance(result, (list, tuple)) and result and isinstance(result[0], str) else None
        state = STATES.get(icon, "Not checked / unavailable")
        states.append(state)
        lines.append(f"{label}: {state} — {hint}")
    lines.append(f"Selected checks: {states.count('Needs review')} need review; "
                 f"{states.count('Information / review')} informational; "
                 f"{states.count('Not checked / unavailable')} not checked or unavailable.")
    lines.append("This is not a complete diagnostic or proof that this computer is healthy or secure.")
    return "\n".join(lines)
