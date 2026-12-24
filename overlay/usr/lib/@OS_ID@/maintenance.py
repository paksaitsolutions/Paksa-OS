"""Conservative, user-scoped cache maintenance for Paksa OS."""
import os
import stat
import time

CACHE_DIRS = ("thumbnails", "fontconfig", "mesa_shader_cache", "vulkan")
CACHE_DAYS = (7, 14, 30, 60, 90)
EXCLUDED_SUFFIXES = (".lock", ".pid", ".socket", ".db-wal", ".db-shm")
MAX_FILES = 5000
MAX_BYTES = 2 * 1024 * 1024 * 1024


def cache_plan(days=30, now=None, cache_home=None):
    """Return old cache-file metadata for preview; never modifies files."""
    if type(days) is not int or days not in CACHE_DAYS:
        raise ValueError("Choose a supported cache age threshold.")
    now = time.time() if now is None else now
    if not isinstance(now, (int, float)):
        raise ValueError("Invalid maintenance time.")
    root = os.path.abspath(cache_home or os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"))
    try:
        root_stat = os.lstat(root)
    except FileNotFoundError:
        return []
    if not stat.S_ISDIR(root_stat.st_mode) or stat.S_ISLNK(root_stat.st_mode) or root_stat.st_uid != os.getuid():
        return []
    cutoff = now - days * 86400
    found, total = [], 0
    for name in CACHE_DIRS:
        base = os.path.join(root, name)
        try:
            info = os.lstat(base)
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
            continue
        pending = [base]
        while pending:
            current = pending.pop()
            try:
                entries = list(os.scandir(current))
            except OSError:
                continue
            for entry in entries:
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) and info.st_uid == os.getuid():
                    pending.append(entry.path)
                    continue
                if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
                    continue
                if entry.name in ("CACHEDIR.TAG", "README") or entry.name.endswith(EXCLUDED_SUFFIXES):
                    continue
                if info.st_mtime > cutoff:
                    continue
                total += info.st_size
                found.append({"path": entry.path, "size": info.st_size, "mtime_ns": info.st_mtime_ns,
                              "device": info.st_dev, "inode": info.st_ino})
                if len(found) > MAX_FILES or total > MAX_BYTES:
                    raise ValueError("Cache scan exceeded its safety limit; nothing was removed.")
    return sorted(found, key=lambda item: item["path"])


def clean_cache(plan, days=30, now=None, cache_home=None):
    """Delete only unchanged files from a freshly revalidated allowlisted plan."""
    if not isinstance(plan, list) or len(plan) > MAX_FILES:
        raise ValueError("Invalid maintenance preview.")
    current = {item["path"]: item for item in cache_plan(days, now, cache_home)}
    removed = removed_bytes = 0
    for item in plan:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            continue
        fresh = current.get(item["path"])
        if not fresh or any(fresh.get(key) != item.get(key) for key in ("device", "inode", "mtime_ns")):
            continue
        try:
            info = os.lstat(fresh["path"])
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                continue
            if (info.st_dev, info.st_ino, info.st_mtime_ns) != (fresh["device"], fresh["inode"], fresh["mtime_ns"]):
                continue
            os.unlink(fresh["path"])
            removed += 1
            removed_bytes += info.st_size
        except OSError:
            continue
    return removed, removed_bytes


def format_bytes(value):
    value = max(0, int(value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
