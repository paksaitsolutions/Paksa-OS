"""Read-only storage capacity and fixed routes to existing data protection tools."""
import os
import shutil

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Find large files and duplicates", "Choose a folder in Storage Analyzer. Review the results before removing anything; an exact duplicate may still be needed in its original location.", (f"{OS_ID}-jobs", "--page", "Storage Analyzer"), False),
    ("Review deleted files", "Look in the Trash before emptying it. Restore files you need and verify that they open.", ("dolphin", "trash:/"), False),
    ("Open personal folders", "Find your documents and downloads using File Explorer Quick Access.", "file-quick-access", False),
    ("Back up personal files", "Use the existing encrypted Backup app with an independent trusted drive. Keep it disconnected when not needed and test that a saved file can be restored.", (f"{OS_ID}-backup",), True),
    ("System restore points", "Review Timeshift snapshots for system changes. Snapshots are not a substitute for a separate verified personal-file backup.", ("timeshift-launcher",), True),
    ("Recovery options", "Review existing backup, snapshot and startup recovery tools before making system changes.", "recovery-center", False),
)


def available_action(action, installed_only, live, which=shutil.which):
    if (action, installed_only) not in [(route, flag) for _, _, route, flag in ACTIONS]:
        return None
    if live and installed_only:
        return None
    return action if isinstance(action, str) or which(action[0]) else None


def capacity_line(label, path, probe):
    try:
        disk = probe(path)
        total, free = disk.total, disk.free
        if type(total) is not int or type(free) is not int or total <= 0 or not 0 <= free <= total:
            raise ValueError("unavailable capacity")
    except (OSError, ValueError, TypeError, AttributeError):
        return label + ": Unavailable"
    ratio = free / total
    warning = " — Low free space" if ratio < 0.1 else ""
    return f"{label}: {free / 2**30:.1f} GiB free of {total / 2**30:.1f} GiB ({ratio:.0%} free){warning}"


def capacity_report(probe=None, home=None):
    """Query the filesystem containing root and home; no directory or device scan."""
    probe = probe or shutil.disk_usage
    home = os.path.expanduser("~") if home is None else home
    return "\n".join((capacity_line("System filesystem", "/", probe),
                      capacity_line("Personal files filesystem", home, probe),
                      "These locations may share one filesystem. Do not add their capacities together."))
