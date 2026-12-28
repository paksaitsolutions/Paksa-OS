"""Read-only audit of broad Flatpak application permissions."""
import configparser
import re
import shutil
import subprocess

_APP = re.compile(r"[A-Za-z0-9_.-]{3,180}")

def _run(args, timeout=5):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           check=False, env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
        return {"returncode": r.returncode, "stdout": r.stdout[:12000]}
    except (OSError, subprocess.TimeoutExpired):
        return {"returncode": None, "stdout": ""}

def parse_permissions(text):
    """Return broad access categories, never raw filesystem paths or permission text."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(text or "")
    except configparser.Error:
        return None
    if not parser.has_section("Context"):
        return None
    context = parser["Context"]
    findings = []
    filesystems = [x.strip().lower() for x in context.get("filesystems", "").split(";") if x.strip()]
    broad = [x for x in filesystems if x in {"host", "host-os", "host-etc", "home", "home:ro", "host:ro"}]
    if broad:
        findings.append("broad_filesystem")
    devices = [x.strip().lower() for x in context.get("devices", "").split(";") if x.strip()]
    if "all" in devices:
        findings.append("all_devices")
    sockets = [x.strip().lower() for x in context.get("sockets", "").split(";") if x.strip()]
    if "system-bus" in sockets:
        findings.append("system_bus")
    if "session-bus" in sockets:
        findings.append("session_bus")
    return findings

def collect_flatpak_permissions():
    if not shutil.which("flatpak"):
        return {"available": False, "apps": []}
    listed = _run(["flatpak", "list", "--app", "--columns=application"])
    if listed["returncode"] != 0:
        return {"available": False, "apps": []}
    apps = []
    for app_id in dict.fromkeys(line.strip() for line in listed["stdout"].splitlines()):
        if not _APP.fullmatch(app_id):
            continue
        if len(apps) >= 40:
            break
        result = _run(["flatpak", "info", "--show-permissions", app_id])
        if result["returncode"] != 0:
            apps.append({"id": app_id, "status": "unavailable", "findings": []})
            continue
        findings = parse_permissions(result["stdout"])
        apps.append({"id": app_id, "status": "available" if findings is not None else "unavailable",
                     "findings": findings or []})
    return {"available": True, "apps": apps}

def diagnose_flatpak_permissions(result):
    if not isinstance(result, dict) or result.get("available") is not True:
        return {"cause": "unavailable", "apps": []}
    apps = [x for x in result.get("apps", []) if isinstance(x, dict)]
    broad = [x for x in apps if x.get("findings")]
    return {"cause": "broad_permissions" if broad else "no_broad_permissions",
            "apps": broad[:12], "checked": len(apps),
            "unavailable": sum(x.get("status") != "available" for x in apps)}
