"""Safe, read-only storage analysis for Paksa Maintenance."""
import hashlib
import os
import stat
from collections import defaultdict

MAX_FILES = 10000
MAX_DEPTH = 12
MAX_HASH_BYTES = 64 * 1024 * 1024
MAX_TOTAL_HASH_BYTES = 256 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def _digest(path, expected):
    digest = hashlib.sha256()
    total = 0
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size != expected:
            return None
        while True:
            chunk = os.read(fd, CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_HASH_BYTES or total > expected:
                return None
            digest.update(chunk)
        if total != expected:
            return None
        return digest.hexdigest()
    finally:
        os.close(fd)


def scan_storage(root, max_files=MAX_FILES):
    """Return largest files and exact duplicate groups without changing data."""
    root = os.path.abspath(os.path.expanduser(root))
    if not os.path.isdir(root) or os.path.islink(root):
        raise ValueError("Choose a real directory, not a symbolic link.")
    max_files = max(1, min(int(max_files), MAX_FILES))
    largest, by_size = [], defaultdict(list)
    total_bytes = files_scanned = skipped = 0
    truncated = False
    root_depth = root.rstrip(os.sep).count(os.sep)
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        depth = current.rstrip(os.sep).count(os.sep) - root_depth
        if depth >= MAX_DEPTH:
            dirs[:] = []
        else:
            safe_dirs = []
            for name in dirs:
                path = os.path.join(current, name)
                try:
                    if not os.path.islink(path) and stat.S_ISDIR(os.stat(path, follow_symlinks=False).st_mode):
                        safe_dirs.append(name)
                    else:
                        skipped += 1
                except OSError:
                    skipped += 1
            dirs[:] = safe_dirs
        for name in files:
            if files_scanned >= max_files:
                truncated = True
                break
            path = os.path.join(current, name)
            try:
                info = os.stat(path, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    skipped += 1
                    continue
                files_scanned += 1
                total_bytes += info.st_size
                largest.append({"path": path, "size": info.st_size})
                if info.st_size <= MAX_HASH_BYTES:
                    by_size[info.st_size].append(path)
            except OSError:
                skipped += 1
        if truncated:
            break
    largest.sort(key=lambda item: (item["size"], item["path"]), reverse=True)
    duplicates = []
    hashed_bytes = 0
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        groups = defaultdict(list)
        for path in paths:
            if hashed_bytes + size > MAX_TOTAL_HASH_BYTES:
                skipped += 1
                continue
            hashed_bytes += size
            try:
                digest = _digest(path, size)
            except OSError:
                skipped += 1
                continue
            if digest:
                groups[digest].append(path)
        for same in groups.values():
            if len(same) > 1:
                duplicates.append({"size": size, "paths": sorted(same)})
    duplicates.sort(key=lambda item: (item["size"] * (len(item["paths"]) - 1), item["size"]), reverse=True)
    return {
        "root": root,
        "files_scanned": files_scanned,
        "total_bytes": total_bytes,
        "skipped": skipped,
        "truncated": truncated,
        "largest": largest[:20],
        "duplicates": duplicates[:100],
        "max_hash_bytes": MAX_HASH_BYTES,
        "hash_bytes_processed": hashed_bytes,
    }
