"""Conservative read-only interpretation and fixed privacy-review routes."""
import json
import re

OS_ID = "@OS_ID@"
ROUTES = (
    ("Security checks", "Review current protections and supported changes with existing approval controls.", "security"),
    ("Guard events", "A recorded event is a signal to investigate, not proof of malware. Missing events do not prove safety.", "attacks"),
    ("Application permissions", "Review Flatpak access to files, camera and other resources. This is not a universal permission manager.", ("systemsettings", "kcm_app-permissions")),
    ("Camera and microphone", "Review input devices and application recording controls. A USB driver restriction does not cover every camera.", ("systemsettings", "kcm_pulseaudio")),
    ("Screen locking", "Review when the screen locks and choose appropriate access controls.", ("systemsettings", "kcm_screenlocker")),
    ("Phone sharing", "Review local network pairing and clipboard, files and notification permissions.", "phone"),
    ("Paksa AI privacy", "Open Paksa AI and review Settings, memory and provider choices. Cloud requests may send text and approved attachments to the selected provider.", ("/usr/bin/python3", "/usr/lib/paksa-ai/paksa_ai.py")),
    ("Safe banking", "Review the existing isolated banking tool; isolation does not guarantee that a site or transaction is legitimate.", (OS_ID + "-safe-banking",)),
)


def service_state(raw):
    value = raw.strip() if isinstance(raw, str) else ""
    if value == "active":
        return "active"
    if value in ("inactive", "failed"):
        return "inactive"
    return "unknown"


def firewall_state(config, service):
    """Require an explicit unique config value and interpretable service output."""
    if not isinstance(config, str):
        return "unknown"
    enabled = re.findall(r"^[ \t]*ENABLED[ \t]*=[ \t]*(yes|no)[ \t]*(?:#.*)?$", config, re.M)
    state = service_state(service)
    if len(enabled) != 1 or state == "unknown":
        return "unknown"
    return "active" if enabled[0] == "yes" and state == "active" else "inactive"


def secure_boot_state(efi_present, data):
    """efivarfs has four attribute bytes and exactly one SecureBoot value byte."""
    if not efi_present:
        return "not-uefi"
    if not isinstance(data, bytes) or len(data) != 5 or data[-1] not in (0, 1):
        return "unknown"
    return "active" if data[-1] == 1 else "inactive"


def parse_guard_events(raw):
    """Preserve valid visible records but distinguish unavailable/partial feeds."""
    if not isinstance(raw, str) or not raw or len(raw) > 4 * 1024 * 1024:
        return [], "unavailable"
    try:
        values = json.loads(raw)
    except (ValueError, RecursionError):
        return [], "unavailable"
    if not isinstance(values, list):
        return [], "unavailable"
    valid = []
    for e in values:
        if (isinstance(e, dict) and all(k in e for k in ("id", "time", "level", "title", "text", "frozen", "decided"))
                and type(e["id"]) is int and e["id"] >= 0
                and type(e["time"]) is int and 0 <= e["time"] <= 4102444800
                and isinstance(e["title"], str) and isinstance(e["text"], str) and isinstance(e["frozen"], list)
                and e["level"] in ("critical", "warning", "notice") and e["decided"] in (None, "stop", "continue")):
            valid.append(e)
    return list(reversed(valid)), "complete" if len(valid) == len(values) else "partial"
