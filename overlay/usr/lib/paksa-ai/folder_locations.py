"""Configured personal folders shared by Paksa Center and Paksa AI.

Use Qt's native standard-directory resolver (which respects XDG user
directories). Never source user config as a shell script or enumerate files.
"""
import os
import re
import unicodedata
from urllib.parse import quote


# key, display name, theme icon, Qt StandardLocation member
FOLDERS = (
    ("home", "Home", "user-home", "HomeLocation"),
    ("desktop", "Desktop", "user-desktop", "DesktopLocation"),
    ("documents", "Documents", "folder-documents", "DocumentsLocation"),
    ("downloads", "Downloads", "folder-download", "DownloadLocation"),
    ("pictures", "Pictures", "folder-pictures", "PicturesLocation"),
    ("music", "Music", "folder-music", "MusicLocation"),
    ("videos", "Videos", "folder-videos", "MoviesLocation"),
)
_BY_KEY = {key: (label, icon, location) for key, label, icon, location in FOLDERS}


def _qt_location(location):
    from PyQt6.QtCore import QStandardPaths
    return QStandardPaths.writableLocation(getattr(QStandardPaths.StandardLocation, location))


def _valid_path(path):
    return (isinstance(path, str) and path.startswith("/") and not path.startswith("//")
            and os.path.isabs(path) and len(path) <= 4096
            and not any(unicodedata.category(char) in ("Cc", "Cs") for char in path))


def resolve_folder(key, lookup=None):
    """Return the configured local absolute path or None, without touching the folder."""
    if not isinstance(key, str) or key not in _BY_KEY:
        return None
    try:
        path = (lookup or _qt_location)(_BY_KEY[key][2])
    except (ImportError, AttributeError, OSError, RuntimeError, TypeError, ValueError):
        return None
    return path if _valid_path(path) else None


def folder_rows(lookup=None):
    """A fixed seven-row snapshot; availability means a location was reported."""
    return tuple((key, label, icon, resolve_folder(key, lookup))
                 for key, label, icon, _ in FOLDERS)


def folder_uri(path):
    """Encode a local absolute filename as a file URL, preserving spaces and punctuation."""
    if not _valid_path(path):
        return None
    return "file://" + quote(path, safe="/")


def folder_command(key, lookup=None):
    """The only command generated from a folder key; never accepts a path as a key."""
    uri = folder_uri(resolve_folder(key, lookup))
    return ("dolphin", uri) if uri else None


def folder_approval(label):
    """Fixed, non-sensitive action preview for an explicit AI folder request."""
    if not isinstance(label, str) or label.casefold() not in _BY_KEY:
        return None
    name = _BY_KEY[label.casefold()][0]
    return {"version": 1, "action_id": "folder.open", "title": "Open " + name,
            "impact": "Opens your configured " + name + " folder in File Explorer. No files are created, moved or deleted."}


def folder_search_result(text):
    """Offer a configured-folder shortcut for an exact Center search, not a path."""
    if not isinstance(text, str) or len(text) > 100:
        return None
    words = re.sub(r"\s+", " ", text.casefold().strip())
    match = re.fullmatch(r"(?:(?:open|show|browse|go to) )?(?:my )?(home|desktop|documents|downloads|pictures|music|videos)(?: folder)?", words)
    if not match or words in ("home", "desktop"):
        return None  # bare desktop/home can mean settings or Center's own Home
    key = match.group(1)
    label, icon, _ = _BY_KEY[key]
    return (icon, label + " folder", "Open your configured " + label + " location in Dolphin.",
            "Open", "folder:" + key)
