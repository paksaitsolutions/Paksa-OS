"""Read-only Linux performance telemetry for Paksa Maintenance."""
import os
import subprocess
import time


def _read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            return stream.read()
    except OSError:
        return default


def cpu_times(proc_root="/proc"):
    lines = _read(os.path.join(proc_root, "stat")).splitlines()
    if not lines or not lines[0].startswith("cpu "):
        return 0, 0
    values = [int(value) for value in lines[0].split()[1:]]
    return sum(values), values[3] + (values[4] if len(values) > 4 else 0)


def memory_info(proc_root="/proc"):
    values = {}
    for line in _read(os.path.join(proc_root, "meminfo")).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try:
                values[parts[0][:-1]] = int(parts[1]) * 1024
            except ValueError:
                continue
    total = values.get("MemTotal", 0)
    available = min(total, values.get("MemAvailable", values.get("MemFree", 0)))
    swap_total, swap_free = values.get("SwapTotal", 0), values.get("SwapFree", 0)
    return {
        "total": total, "available": available, "used": max(0, total - available),
        "percent": round(100 * max(0, total - available) / total, 1) if total else 0.0,
        "swap_total": swap_total, "swap_used": max(0, swap_total - swap_free),
        "swap_percent": round(100 * max(0, swap_total - swap_free) / swap_total, 1) if swap_total else 0.0,
    }


def process_snapshot(proc_root="/proc"):
    processes = []
    try:
        entries = list(os.scandir(proc_root))
    except OSError:
        return processes
    for entry in entries:
        if not entry.name.isdecimal():
            continue
        base = os.path.join(proc_root, entry.name)
        stat_line = _read(os.path.join(base, "stat"))
        close = stat_line.rfind(")")
        if close < 0:
            continue
        fields = stat_line[close + 1:].split()
        if len(fields) < 22:
            continue
        try:
            pid = int(entry.name)
            cpu_ticks = int(fields[11]) + int(fields[12])
            start_ticks = int(fields[19])
            rss_pages = max(0, int(fields[21]))
        except (ValueError, IndexError):
            continue
        command = _read(os.path.join(base, "cmdline")).replace("\0", " ").strip()
        name = command[:100] if command else stat_line[stat_line.find("(") + 1:close][:100]
        processes.append({"pid": pid, "name": name or f"PID {pid}", "cpu_ticks": cpu_ticks,
                          "start_ticks": start_ticks, "rss": rss_pages * os.sysconf("SC_PAGE_SIZE")})
    return processes


def disk_io_bytes(proc_root="/proc"):
    total_read = total_written = 0
    for line in _read(os.path.join(proc_root, "diskstats")).splitlines():
        fields = line.split()
        if len(fields) < 10 or fields[2].startswith(("loop", "ram", "zram")):
            continue
        try:
            total_read += int(fields[5]) * 512
            total_written += int(fields[9]) * 512
        except ValueError:
            continue
    return total_read, total_written


def snapshot(proc_root="/proc", home=None, now=None):
    home = os.path.expanduser("~") if home is None else home
    try:
        disk = os.statvfs(home)
        total = disk.f_blocks * disk.f_frsize
        free = disk.f_bavail * disk.f_frsize
    except OSError:
        total = free = 0
    return {
        "time": time.monotonic() if now is None else now,
        "cpu": cpu_times(proc_root), "memory": memory_info(proc_root),
        "processes": process_snapshot(proc_root), "io": disk_io_bytes(proc_root),
        "disk": {"total": total, "free": free, "used": max(0, total - free),
                 "percent": round(100 * (total - free) / total, 1) if total else 0.0},
    }


def cpu_percent(previous, current):
    old_total, old_idle = previous
    new_total, new_idle = current
    elapsed = new_total - old_total
    return round(100 * (elapsed - (new_idle - old_idle)) / elapsed, 1) if elapsed > 0 else 0.0


def process_usage(previous, current, cpu_count=None):
    elapsed = current["time"] - previous["time"]
    if elapsed <= 0:
        return []
    cpu_count = max(1, cpu_count or os.cpu_count() or 1)
    old = {item["pid"]: item for item in previous["processes"]}
    ticks = os.sysconf("SC_CLK_TCK")
    out = []
    for item in current["processes"]:
        before = old.get(item["pid"])
        delta = item["cpu_ticks"] - before["cpu_ticks"] if before and item["start_ticks"] == before["start_ticks"] else 0
        out.append({**item, "cpu_percent": round(max(0.0, 100.0 * delta / ticks / elapsed / cpu_count), 1)})
    return sorted(out, key=lambda item: (item["cpu_percent"], item["rss"]), reverse=True)


def io_rates(previous, current):
    elapsed = current["time"] - previous["time"]
    if elapsed <= 0:
        return 0.0, 0.0
    return tuple(max(0, new - old) / elapsed for old, new in zip(previous["io"], current["io"]))


def startup_entries(home=None, system_dir="/etc/xdg/autostart"):
    """Describe desktop autostart entries; never launch or modify them."""
    home = os.path.expanduser("~") if home is None else home
    user_dir = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config")), "autostart")
    entries = {}
    for directory, scope in ((system_dir, "System"), (user_dir, "User")):
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        for filename in names:
            if not filename.endswith(".desktop") or filename.startswith("."):
                continue
            path = os.path.join(directory, filename)
            try:
                if not os.path.isfile(path) or os.path.islink(path) or os.stat(path).st_size > 65536:
                    continue
                data = _read(path)
            except OSError:
                continue
            values, active = {}, False
            for line in data.splitlines():
                if line.strip() == "[Desktop Entry]":
                    active = True
                    continue
                if line.startswith("[") and line.endswith("]"):
                    active = False
                if active and "=" in line:
                    key, value = line.split("=", 1)
                    values[key] = value.strip()
            if values.get("Type", "Application") != "Application":
                continue
            entries[filename] = None if values.get("Hidden", "").lower() == "true" or values.get("X-GNOME-Autostart-enabled", "true").lower() == "false" else {"name": values.get("Name", filename[:-8])[:100], "scope": scope}
    return sorted((item for item in entries.values() if item), key=lambda item: (item["scope"], item["name"].casefold()))


def running_services(user=False):
    """List running systemd service unit names. Read-only and time-bounded."""
    command = ["systemctl"]
    if user:
        command.append("--user")
    command += ["list-units", "--type=service", "--state=running", "--no-legend", "--no-pager"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return sorted({fields[0][:160] for line in result.stdout.splitlines()
                   if (fields := line.split()) and fields[0].endswith(".service")})
