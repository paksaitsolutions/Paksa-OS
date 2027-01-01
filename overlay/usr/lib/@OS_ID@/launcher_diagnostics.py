"""Read-only validation of visible desktop application launchers."""
import configparser
import os
import re
import shlex
import shutil


_DEFAULT_DIRS = (  # as the menu does it: an entry hides those of the same name in the folders after it
    os.path.expanduser("~/.local/share/applications"),
    "/usr/local/share/applications",
    "/usr/share/applications",
)


def _executable_available(command):
    if not command:
        return None
    candidate = command.strip()
    if not candidate:
        return None
    if os.path.isabs(candidate):
        return os.path.isfile(candidate) and os.access(candidate, os.X_OK)
    return shutil.which(candidate) is not None


def collect_launcher_health(directories=None):
    """Inspect desktop metadata only; never execute launcher commands."""
    directories = _DEFAULT_DIRS if directories is None else directories
    entries = []
    seen = set()
    checked = 0
    scanned = False
    for directory in directories:
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        scanned = True
        for filename in names:
            if checked >= 500:
                break
            if not re.fullmatch(r"[A-Za-z0-9_.+-]{1,180}\.desktop", filename):
                continue
            path = os.path.join(directory, filename)
            if filename in seen:
                continue
            seen.add(filename)
            try:
                if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > 32768:
                    continue
                parser = configparser.ConfigParser(interpolation=None, strict=False)
                parser.optionxform = str
                with open(path, encoding="utf-8", errors="replace") as stream:
                    parser.read_file(stream)
                data = parser["Desktop Entry"]
            except (OSError, ValueError, KeyError, configparser.Error):
                continue
            checked += 1
            if data.get("Type", "Application").strip() != "Application":
                continue
            if data.get("Hidden", "false").strip().lower() == "true":
                continue
            if data.get("NoDisplay", "false").strip().lower() == "true":
                continue
            name = (data.get("Name") or filename[:-8]).replace("\n", " ").strip()[:100]
            try_exec = (data.get("TryExec") or "").strip()
            exec_line = (data.get("Exec") or "").strip()
            command = ""
            try:
                tokens = shlex.split(exec_line, posix=True)
                command = tokens[0] if tokens else ""
            except ValueError:
                command = ""
            missing_try = bool(try_exec and _executable_available(try_exec) is False)
            missing_exec = bool(command and _executable_available(command) is False)
            if missing_try or not command or missing_exec:
                entries.append({"name": name or filename[:-8],
                                "filename": filename,
                                "reason": "try_exec_missing" if missing_try else
                                          "exec_missing" if missing_exec else "exec_invalid"})
            if len(entries) >= 60:
                break
        if checked >= 500 or len(entries) >= 60:
            break
    return {"available": scanned, "checked": checked, "issues": entries}


def diagnose_launcher_health(result):
    result = result if isinstance(result, dict) else {}
    if not result.get("available"):
        return {"cause": "inventory_unavailable", "issues": [],
                "detail": "Desktop application launcher metadata could not be inspected."}
    issues = [item for item in result.get("issues", [])
              if isinstance(item, dict) and isinstance(item.get("name"), str)][:60]
    if issues:
        return {"cause": "missing_launcher_target", "issues": issues,
                "detail": "One or more visible application launchers reference an executable that could not be found."}
    return {"cause": "no_missing_launcher_target", "issues": [],
            "detail": "No missing executable target was identified in the inspected desktop launchers."}
