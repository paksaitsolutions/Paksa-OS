"""Read-only hardware health and inventory checks for Paksa OS."""
import json
import os
import re
import subprocess


def read_text(path, limit=4096):
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            return stream.read(limit).strip()
    except OSError:
        return ""


def read_int(path):
    value = read_text(path, 128)
    try:
        return int(value) if value else None
    except ValueError:
        return None


def cpu_info(root="/proc/cpuinfo"):
    text = read_text(root, 65536)
    result = {"model": "Not available", "logical_cores": 0}
    for line in text.splitlines():
        if line.lower().startswith(("model name", "hardware", "processor")) and ":" in line:
            value = line.split(":", 1)[1].strip()
            if value and result["model"] == "Not available": result["model"] = value[:160]
        if line.lower().startswith("processor") and ":" in line: result["logical_cores"] += 1
    return result


def memory_info(root="/proc/meminfo"):
    values = {}
    for line in read_text(root, 16384).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try: values[parts[0][:-1]] = int(parts[1]) * 1024
            except ValueError: pass
    total, available = values.get("MemTotal"), values.get("MemAvailable")
    return {"total_bytes": total, "available_bytes": available,
            "used_percent": round(100 * (total - available) / total, 1) if total and available is not None else None}


def battery_info(root="/sys/class/power_supply"):
    batteries = []
    try: names = sorted(os.listdir(root))
    except OSError: names = []
    for name in names:
        base = os.path.join(root, name)
        if read_text(os.path.join(base, "type")) != "Battery": continue
        capacity = read_int(os.path.join(base, "capacity"))
        status = read_text(os.path.join(base, "status")) or "Unknown"
        full = read_int(os.path.join(base, "energy_full")) or read_int(os.path.join(base, "charge_full"))
        design = read_int(os.path.join(base, "energy_full_design")) or read_int(os.path.join(base, "charge_full_design"))
        wear = round(100 * (1 - full / design), 1) if full and design and design > 0 and full <= design * 1.5 else None
        batteries.append({"name": name, "capacity_percent": capacity, "status": status,
                          "wear_percent": wear, "health": "warning" if wear is not None and wear >= 30 else "info"})
    return batteries


def temperatures(root="/sys/class/hwmon"):
    readings = []
    try: devices = sorted(os.listdir(root))
    except OSError: devices = []
    for device in devices:
        base = os.path.join(root, device)
        label = read_text(os.path.join(base, "name")) or device
        try: names = sorted(os.listdir(base))
        except OSError: continue
        for filename in names:
            if not re.fullmatch(r"temp[0-9]+_input", filename): continue
            raw = read_int(os.path.join(base, filename))
            if raw is None or raw < -40000 or raw > 150000: continue
            index = filename[len("temp"):-len("_input")]
            sensor = read_text(os.path.join(base, "temp" + index + "_label")) or "Sensor " + index
            celsius = round(raw / 1000, 1)
            readings.append({"device": label[:50], "sensor": sensor[:60], "celsius": celsius,
                             "health": "warning" if celsius >= 90 else "notice" if celsius >= 80 else "info"})
    return readings[:40]


def disk_health():
    try:
        result = subprocess.run(["smartctl", "--scan-open"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unavailable", "devices": [], "detail": "smartctl is not installed or the scan timed out."}
    devices = []
    for line in result.stdout.splitlines()[:32]:
        fields = line.split()
        if not fields or not re.fullmatch(r"/dev/[A-Za-z0-9._+-]+", fields[0]): continue
        device = fields[0]
        try:
            check = subprocess.run(["smartctl", "-H", "-j", device], capture_output=True, text=True, timeout=8, check=False)
            data = json.loads(check.stdout) if check.stdout else {}
            smart = data.get("smart_status", {})
            passed = smart.get("passed") if isinstance(smart, dict) else None
            devices.append({"device": device, "status": "healthy" if passed is True else "warning" if passed is False else "unknown",
                            "detail": "SMART overall-health passed." if passed is True else "SMART reports a health failure." if passed is False else "SMART health result unavailable; permissions or device support may be limiting."})
        except (OSError, subprocess.TimeoutExpired, ValueError):
            devices.append({"device": device, "status": "unknown", "detail": "SMART query unavailable."})
    return {"status": "ok" if devices else "unavailable", "devices": devices,
            "detail": "SMART checks are read-only and may require elevated permissions."}


def collect_hardware():
    return {"cpu": cpu_info(), "memory": memory_info(), "batteries": battery_info(),
            "temperatures": temperatures(), "disks": disk_health()}


def format_hardware(result):
    lines = ["PAKSA OS — HARDWARE DIAGNOSTICS", "", "PROCESSOR"]
    cpu = result.get("cpu", {})
    lines.append("  " + cpu.get("model", "Not available"))
    lines.append("  Logical cores: " + str(cpu.get("logical_cores", "Not available")))
    mem = result.get("memory", {})
    lines += ["", "MEMORY"]
    if mem.get("total_bytes") is None: lines.append("  Memory information unavailable.")
    else: lines.append("  Installed: {:.1f} GiB · Available: {:.1f} GiB · Used: {}%".format(mem["total_bytes"] / 1073741824, (mem.get("available_bytes") or 0) / 1073741824, mem.get("used_percent", "unknown")))
    lines += ["", "BATTERY"]
    if not result.get("batteries"): lines.append("  No battery detected (normal on desktops).")
    for item in result.get("batteries", []):
        lines.append("  {} · {}% · {}".format(item["name"], item.get("capacity_percent", "unknown"), item["status"]))
        lines.append("    Estimated capacity wear: {}{}".format(str(item["wear_percent"]) + "%" if item["wear_percent"] is not None else "not reported by firmware", " · review battery replacement" if item["health"] == "warning" else ""))
    lines += ["", "TEMPERATURE SENSORS"]
    if not result.get("temperatures"): lines.append("  No readable temperature sensors found; this does not prove a cooling fault.")
    for item in result.get("temperatures", []):
        lines.append("  {} / {}: {} °C{}".format(item["device"], item["sensor"], item["celsius"], " · HIGH TEMPERATURE" if item["health"] == "warning" else " · elevated" if item["health"] == "notice" else ""))
    lines += ["", "DISK SMART HEALTH"]
    disks = result.get("disks", [])
    if not disks: lines.append("  SMART data unavailable. Install smartmontools or check device permissions and support.")
    for item in disks: lines.append("  {} · {} · {}".format(item["device"], item["status"].upper(), item["detail"]))
    lines += ["", "INTERPRETATION", "  SMART status is an overall device self-assessment, not a guarantee against failure.",
              "  Temperature thresholds are generic warnings; consult the hardware manufacturer for model-specific limits.",
              "  Missing sensor or battery data is reported as unavailable, not as a hardware fault.",
              "  No tests write to disks, change firmware settings or stress-test hardware."]
    return "\n".join(lines)
