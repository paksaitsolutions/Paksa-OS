"""Bounded, local-first intent helpers for everyday Paksa AI desktop assistance."""
import os
import re
import stat

FOLDER_ALIASES = {
    "home": "Home", "downloads": "Downloads", "download": "Downloads", "documents": "Documents",
    "document": "Documents", "desktop": "Desktop", "pictures": "Pictures",
    "photos": "Pictures", "music": "Music", "videos": "Videos",
}
COMMAND_ALIASES = {
    "turn on the wifi": "wifi on", "turn on the wi-fi": "wifi on", "enable wi-fi": "wifi on",
    "enable wifi": "wifi on", "enable wi fi": "wifi on",
    "switch wifi on": "wifi on", "turn off the wifi": "wifi off", "disable wifi": "wifi off",
    "switch wifi off": "wifi off", "enable bluetooth": "bluetooth on", "switch bluetooth on": "bluetooth on",
    "disable bluetooth": "bluetooth off", "switch bluetooth off": "bluetooth off",
    "make it louder": "volume up", "increase the sound": "volume up", "increase sound": "volume up",
    "make it quieter": "volume down", "decrease the sound": "volume down", "lower the volume": "volume down",
    "mute the sound": "mute", "mute audio": "mute", "turn sound back on": "unmute",
    "make screen brighter": "brightness up", "increase screen brightness": "brightness up",
    "make screen dimmer": "brightness down", "dim the screen": "brightness down",
    "lock my pc": "lock screen", "lock this computer": "lock screen", "lock computer": "lock screen",
    "show computer status": "system status", "show my computer status": "system status",
    "how is my pc": "system status", "computer information": "system status",
    "show network": "network status", "check my internet": "network status",
    "check internet connection": "network status", "check for updates please": "check for updates",
    "open update manager": "open software center", "open app store": "open software center",
    "open mail": "open email", "open my email": "open email", "open my calendar": "open calendar",
}
SUPPORTED = {
    "help", "what can you do", "what can paksa ai do", "show local commands",
    "system status", "show system status", "check system status", "system info", "computer status",
    "device status", "battery status", "what is my battery level", "how much disk space",
    "how much ram", "how is my computer", "wifi on", "turn wifi on", "turn on wifi",
    "wifi off", "turn wifi off", "turn off wifi", "bluetooth on", "turn on bluetooth",
    "bluetooth off", "turn off bluetooth", "wifi status", "check wifi", "bluetooth status",
    "check bluetooth", "network status", "show network status", "internet status", "connection status",
    "check for updates", "check system updates", "available updates", "open software center",
    "open updates", "manage updates", "volume up", "turn volume up", "increase volume",
    "volume down", "turn volume down", "decrease volume", "mute", "mute volume", "unmute",
    "unmute volume", "lock screen", "lock my computer", "lock my screen", "brightness up",
    "brightness down", "review security alerts", "show paksa guard alerts", "show security alerts",
    "check paksa guard", "incident report", "review security incident", "show security incident report",
    "review guard integrity", "check guard log integrity", "show guard verification status",
    "review remote guard anchoring",
}

def _clean(text):
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text.strip().casefold()).strip(" .!?")

def interpret_local_request(text):
    """Recognize clear local intents; leave ambiguous requests to ordinary chat."""
    command = _clean(text)
    if not command or len(command) > 300:
        return None
    command = re.sub(r"^(?:please|could you|can you)\s+", "", command)
    command = re.sub(r"\s+please$", "", command)
    command = re.sub(r"\bwi[- ]fi\b", "wifi", command)
    command = COMMAND_ALIASES.get(command, command)
    if command in SUPPORTED:
        return {"kind": "command", "command": command}
    folder = re.fullmatch(r"(?:open|show|go to|browse) (?:my )?(home|downloads|download|documents|document|desktop|pictures|photos|music|videos)(?: folder)?", command)
    if folder:
        return {"kind": "folder", "folder": FOLDER_ALIASES[folder.group(1)]}
    patterns = (
        r"(?:find|search for|locate) (?:the )?(?:file|files|folder|folders) (?:named |called )?(.+)",
        r"(?:find|search for|locate) (?:a )?(.+?) (?:file|document|folder)",
        r"where (?:is|are) (?:my |the file |the folder |file )(.+)",  # not "where is Paris"
        r"search my files for (.+)",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, command)
        if match:
            query = match.group(1).strip(" .!?")
            if 1 <= len(query) <= 100 and not any(ch in query for ch in ("/", "\\", "\x00")):
                return {"kind": "search", "query": query}
    # At most three words: "start a story about a cat" is a question for the AI, not an app
    app = re.fullmatch(r"(?:open|launch|start) (?:the )?([a-z0-9][a-z0-9+_-]*(?: [a-z0-9][a-z0-9+_-]*){0,2})", command)
    if app:
        return {"kind": "command", "command": "open " + app.group(1).strip()}
    return None

def search_home(query, home=None, max_results=30, max_directories=1500, max_entries=15000):
    """Search names only under home; never follow symlinks or read file contents."""
    if not isinstance(query, str):
        raise ValueError("Enter a file or folder name to search for.")
    query = query.strip()
    if not 1 <= len(query) <= 100 or any(ch in query for ch in ("/", "\\", "\x00")):
        raise ValueError("Search by a file or folder name, not a path.")
    if type(max_results) is not int or not 1 <= max_results <= 100:
        raise ValueError("The search result limit is invalid.")
    root = os.path.realpath(home or os.path.expanduser("~"))
    if not os.path.isdir(root):
        raise OSError("Your home folder is unavailable.")
    needle = query.casefold()
    terms = [part for part in re.split(r"\s+", needle) if part]
    found, directories, entries, truncated = [], 0, 0, False
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        directories += 1
        if directories > max_directories or entries >= max_entries:
            truncated = True
            break
        dirs[:] = sorted(name for name in dirs if not name.startswith(".") and not os.path.islink(os.path.join(current, name)))
        for name in sorted(dirs + files, key=str.casefold):
            entries += 1
            if entries > max_entries:
                truncated = True
                break
            if name.startswith(".") or not (needle in name.casefold() or all(term in name.casefold() for term in terms)):
                continue
            path = os.path.join(current, name)
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if stat.S_ISLNK(info.st_mode):
                continue
            kind = "Folder" if stat.S_ISDIR(info.st_mode) else "File" if stat.S_ISREG(info.st_mode) else None
            if kind:
                found.append((kind, path))
                if len(found) >= max_results:
                    truncated = True
                    break
        if truncated:
            break
    found.sort(key=lambda item: (item[0] != "File", item[1].casefold()))
    return found, truncated

def productivity_openers(path):
    """Return fixed application launch choices for supported document types."""
    extension = os.path.splitext(str(path))[1].casefold()
    choices = {
        ".doc": [("LibreOffice Writer", "libreoffice", ["--writer"])],
        ".docx": [("LibreOffice Writer", "libreoffice", ["--writer"])],
        ".odt": [("LibreOffice Writer", "libreoffice", ["--writer"])],
        ".rtf": [("LibreOffice Writer", "libreoffice", ["--writer"])],
        ".txt": [("LibreOffice Writer", "libreoffice", ["--writer"])],
        ".xls": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".xlsx": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".xlsm": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".ods": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".csv": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".tsv": [("LibreOffice Calc", "libreoffice", ["--calc"])],
        ".ppt": [("LibreOffice Impress", "libreoffice", ["--impress"])],
        ".pptx": [("LibreOffice Impress", "libreoffice", ["--impress"])],
        ".odp": [("LibreOffice Impress", "libreoffice", ["--impress"])],
        ".odg": [("LibreOffice Draw", "libreoffice", ["--draw"])],
        ".pdf": [("Paksa PDF tools", "paksa-pdf", [])],
        ".html": [("Firefox", "firefox", [])],
        ".htm": [("Firefox", "firefox", [])],
        ".xhtml": [("Firefox", "firefox", [])],
        ".eml": [("Evolution Mail", "evolution", [])],
        ".png": [("Gwenview", "gwenview", [])],
        ".jpg": [("Gwenview", "gwenview", [])],
        ".jpeg": [("Gwenview", "gwenview", [])],
        ".webp": [("Gwenview", "gwenview", [])],
        ".gif": [("Gwenview", "gwenview", [])],
        ".bmp": [("Gwenview", "gwenview", [])],
        ".tif": [("Gwenview", "gwenview", [])],
        ".tiff": [("Gwenview", "gwenview", [])],
    }
    return [(label, executable, list(arguments)) for label, executable, arguments in choices.get(extension, [])]


def explain_local_error(error):
    """Preserve the cause and add safe recovery guidance."""
    message = str(error).strip() or "The operation did not complete."
    lowered = message.casefold()
    if "not installed" in lowered or "not found" in lowered:
        return message + " Check whether the required application or desktop component is installed, then try again."
    if "permission denied" in lowered or "operation not permitted" in lowered:
        return message + " Check file or device permissions. Paksa AI will not bypass system permissions."
    if "timed out" in lowered or "timeout" in lowered:
        return message + " The system did not respond in time. Check that the device or service is available and retry."
    if "no such file" in lowered:
        return message + " The item may have moved or been renamed. Reopen the file picker and select its current location."
    if "already exists" in lowered:
        return message + " Choose a different name or destination; the existing item was not overwritten."
    if "not available" in lowered or "unavailable" in lowered:
        return message + " Check the related device or desktop service in Paksa OS Center, then retry."
    return message + " No additional changes were made by Paksa AI after this operation reported an error."

def local_help_text():
    return (
        "Free Paksa OS assistant — available without an API key:\n"
        "• Open approved apps: try “open browser”, “open files” or “open calculator”.\n"
        "• Find out what is wrong: “check my computer”, “why is my internet slow?”, “my printer doesn’t work”, “I have no sound”.\n"
        "• Questions about anything: “Choose an AI” at the top can install an AI that runs on this computer. No account, and nothing leaves it.\n"
        "• Computer and network: “show my computer status”, “network status”, “turn on Wi-Fi”.\n"
        "• Desktop controls: “make it louder”, “mute”, “make screen brighter”, “lock my PC”.\n"
        "• Folders: “open my Downloads”, “open Documents” or “open Desktop” opens your configured folder after approval. Say “open file quick access” for the folder hub.\n"
        "• File search: “find files named invoice” or “search my files for report”. Searches names only inside your home folder; hidden folders and symbolic links are skipped.\n"
        "• System assistant: say “system assistant” or “help with recovery” for local, approval-based navigation to existing system tools.\n"
        "• Maintenance: “check for updates” (read-only) or “open Software Center” to review them.\n"
        "• Automations: “every Friday at 17:00 back up my files” or “when a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices”. “Show my automations” lists them.\n"
        "• File tools: Tools → File tools for create, rename, move, Trash and undo.\n"
        "• Workflows: Tools → Workflows to save and run approved routines from allowlisted apps.\n"
        "• Security: “review security alerts” and “review guard integrity” show read-only Guard information.\n"
        "State-changing actions still require your approval. Paksa AI never runs arbitrary shell commands."
    )
