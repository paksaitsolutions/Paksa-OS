"""Preview-first, reversible bulk file renaming for Paksa OS.

Only regular files directly inside a user-selected directory are considered.
No recursion, overwrite, symlink following, or shell execution is permitted.
"""
import os
import stat

MAX_FILES = 500
MAX_TEXT = 160
_NAME_RE = re.compile(r"[^/\\x00]+")


def _valid_text(value, field):
    if not isinstance(value, str) or len(value) > MAX_TEXT or "\x00" in value or "/" in value or "\\" in value:
        raise ValueError(f"Invalid {field}.")
    return value


def build_plan(directory, find_text="", replace_text="", prefix="", suffix="", number_start=None,
               include_extensions=False):
    """Return a bounded preview with source identity snapshots; does not change files."""
    directory = os.path.abspath(os.fspath(directory))
    if os.path.islink(directory) or not os.path.isdir(directory):
        raise ValueError("Choose an existing, non-symlink folder.")
    find_text = _valid_text(find_text, "search text")
    replace_text = _valid_text(replace_text, "replacement text")
    prefix = _valid_text(prefix, "prefix")
    suffix = _valid_text(suffix, "suffix")
    if number_start is not None and (isinstance(number_start, bool) or not isinstance(number_start, int) or not 0 <= number_start <= 999999):
        raise ValueError("Numbering must start between 0 and 999999.")
    if not find_text and not prefix and not suffix and number_start is None:
        raise ValueError("Enter a replacement, prefix, suffix or numbering start.")
    entries = []
    with os.scandir(directory) as scan:
        for item in sorted(scan, key=lambda x: x.name.casefold()):
            if len(entries) >= MAX_FILES:
                raise ValueError(f"Folder contains more than {MAX_FILES} entries; choose a smaller folder.")
            try:
                info = item.stat(follow_symlinks=False)
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode) or item.is_symlink():
                continue
            name = item.name
            stem, extension = os.path.splitext(name) if not include_extensions else (name, "")
            updated = stem.replace(find_text, replace_text) if find_text else stem
            updated = prefix + updated + suffix
            if number_start is not None:
                updated = f"{number_start + len(entries):03d}_{updated}"
            target = updated + extension
            if target in ("", ".", "..") or "/" in target or "\\" in target or "\x00" in target:
                raise ValueError(f"Generated an invalid filename from {name!r}.")
            if target != name:
                entries.append({"source": os.path.join(directory, name), "target": os.path.join(directory, target),
                                "name": name, "new_name": target,
                                "identity": [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]})
    targets = [e["target"].casefold() for e in entries]
    if len(targets) != len(set(targets)):
        raise ValueError("Two files would receive the same name. Adjust the pattern.")
    sources = {e["source"].casefold() for e in entries}
    for entry in entries:
        if os.path.lexists(entry["target"]) and entry["target"].casefold() not in sources:
            raise FileExistsError(f"Destination already exists: {entry['new_name']}")
    return {"directory": directory, "entries": entries}


def _same_file(path, identity):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns] == identity


def _move_no_replace(source, destination):
    """Move one regular file without ever replacing a path created concurrently."""
    os.link(source, destination, follow_symlinks=False)
    try:
        os.unlink(source)
    except Exception:
        try:
            os.unlink(destination)
        except OSError:
            pass
        raise


def apply_plan(plan):
    """Apply a fresh preview using temporary names to support safe swaps; rollback on failure."""
    if not isinstance(plan, dict) or not isinstance(plan.get("entries"), list) or len(plan["entries"]) > MAX_FILES:
        raise ValueError("Invalid or oversized rename plan.")
    directory = os.path.abspath(plan.get("directory", ""))
    if os.path.islink(directory) or not os.path.isdir(directory):
        raise ValueError("The selected folder is no longer available.")
    entries = plan["entries"]
    for e in entries:
        if os.path.dirname(os.path.abspath(e["source"])) != directory or os.path.dirname(os.path.abspath(e["target"])) != directory:
            raise ValueError("Rename plan contains a path outside the selected folder.")
        if not _same_file(e["source"], e["identity"]):
            raise RuntimeError(f"File changed since preview: {e['name']}")
    srcs = {e["source"].casefold() for e in entries}
    targets = [e["target"].casefold() for e in entries]
    if len(targets) != len(set(targets)):
        raise ValueError("Rename plan contains duplicate destinations.")
    for e in entries:
        if os.path.lexists(e["target"]) and e["target"].casefold() not in srcs:
            raise FileExistsError(f"Destination already exists: {e['new_name']}")
    staged = []
    try:
        for i, e in enumerate(entries):
            temp = os.path.join(directory, f".paksa-rename-{os.getpid()}-{i}.tmp")
            if os.path.lexists(temp):
                raise FileExistsError("A temporary rename path already exists.")
            _move_no_replace(e["source"], temp)
            staged.append((temp, e))
        completed = []
        for temp, e in staged:
            _move_no_replace(temp, e["target"])
            completed.append(e)
    except Exception:
        for temp, e in reversed(staged):
            current = e["target"] if os.path.lexists(e["target"]) else temp
            if os.path.lexists(current) and not os.path.lexists(e["source"]):
                _move_no_replace(current, e["source"])
        raise
    return [{"source": e["source"], "target": e["target"], "identity": e["identity"],
             "name": e["name"], "new_name": e["new_name"]} for e in entries]


def undo_renames(history):
    """Undo a previous operation only if every renamed file is still the same regular file."""
    if not isinstance(history, list) or len(history) > MAX_FILES:
        raise ValueError("Invalid or oversized undo record.")
    for item in history:
        if not _same_file(item["target"], item["identity"]):
            raise RuntimeError(f"Cannot safely undo; file changed or is missing: {item['new_name']}")
        if os.path.lexists(item["source"]):
            raise FileExistsError(f"Original name is now occupied: {item['name']}")
    reverse = [{"source": e["target"], "target": e["source"], "name": e["new_name"],
                "new_name": e["name"], "identity": e["identity"]} for e in history]
    return apply_plan({"directory": os.path.dirname(history[0]["source"]) if history else os.getcwd(),
                       "entries": reverse})
