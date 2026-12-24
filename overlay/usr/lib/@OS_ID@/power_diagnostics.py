"""Read-only battery and power diagnostics using Linux power-supply sysfs."""
import os, shutil, subprocess

def _read(root, device, name):
    try:
        with open(os.path.join(root, device, name), encoding="ascii") as stream:
            value = stream.read(128).strip()
        return value if len(value) <= 120 else None
    except (OSError, UnicodeError, ValueError):
        return None

def _integer(value):
    try:
        number = int(value)
        return number if 0 <= number <= 10**12 else None
    except (TypeError, ValueError):
        return None

def _battery(root, name):
    capacity = _integer(_read(root, name, "capacity"))
    if capacity is not None and capacity > 100:
        capacity = None
    full = _integer(_read(root, name, "energy_full"))
    design = _integer(_read(root, name, "energy_full_design"))
    if not full or not design:
        full = _integer(_read(root, name, "charge_full"))
        design = _integer(_read(root, name, "charge_full_design"))
    health = round(full * 100 / design, 1) if full and design and design > 0 else None
    status = _read(root, name, "status")
    if status not in ("Charging", "Discharging", "Full", "Not charging", "Unknown"):
        status = None
    cycles = _integer(_read(root, name, "cycle_count"))
    temp = _integer(_read(root, name, "temp"))
    temperature = round(temp / 10, 1) if temp is not None and -2000 <= temp <= 10000 else None
    return {"capacity_percent": capacity, "status": status, "health_percent": health,
            "cycle_count": cycles, "temperature_c": temperature}

def _power_profile():
    if not shutil.which("powerprofilesctl"):
        return None
    try:
        result = subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True,
                                timeout=3, check=False, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    profile = result.stdout.strip().lower() if result.returncode == 0 else ""
    return profile if profile in ("power-saver", "balanced", "performance") else None

def _cpu_governor(cpu_root):
    try:
        with open(os.path.join(cpu_root, "cpu0/cpufreq/scaling_governor"), encoding="ascii") as stream:
            value = stream.read(80).strip()
        return value if value and len(value) <= 80 else None
    except (OSError, UnicodeError):
        return None

def collect_power(power_supply_root="/sys/class/power_supply",
                  cpu_root="/sys/devices/system/cpu"):
    batteries = []
    ac_online = False
    ac_detected = False
    try:
        names = sorted(os.listdir(power_supply_root))[:64]
    except OSError:
        names = []
    for name in names:
        kind = _read(power_supply_root, name, "type")
        if _read(power_supply_root, name, "scope") == "Device":
            continue  # the battery of a mouse, keyboard or headset
        if kind == "Battery":
            batteries.append(_battery(power_supply_root, name))
        elif kind in ("Mains", "USB", "USB_C", "Wireless"):
            ac_detected = True
            ac_online = ac_online or _read(power_supply_root, name, "online") == "1"
    return {"batteries": batteries[:8], "ac_detected": ac_detected,
            "ac_online": ac_online if ac_detected else None,
            "power_profile": _power_profile(), "cpu_governor": _cpu_governor(cpu_root)}

def diagnose_power(result):
    result = result if isinstance(result, dict) else {}
    batteries = result.get("batteries") if isinstance(result.get("batteries"), list) else []
    findings = []
    if not batteries:
        findings.append({"level": "info", "title": "No battery detected",
                         "detail": "This is normal for a desktop computer or a system whose battery is not exposed by its hardware driver."})
    for index, battery in enumerate(batteries[:8], 1):
        if not isinstance(battery, dict):
            continue
        health = battery.get("health_percent")
        charge = battery.get("capacity_percent")
        status = battery.get("status")
        if isinstance(health, (int, float)) and health < 60:
            findings.append({"level": "warning", "title": "Battery {0} has substantially reduced reported capacity".format(index),
                             "detail": "Estimated full-charge capacity is {0:.1f}% of design capacity. Back up work and arrange a battery health assessment; replacement may be appropriate.".format(health)})
        elif isinstance(health, (int, float)) and health < 80:
            findings.append({"level": "notice", "title": "Battery {0} capacity has degraded".format(index),
                             "detail": "Estimated full-charge capacity is {0:.1f}% of design capacity. Runtime may be shorter than when new.".format(health)})
        if isinstance(charge, int) and charge < 20 and result.get("ac_online") is not True:
            findings.append({"level": "notice", "title": "Battery {0} charge is low".format(index),
                             "detail": "Current charge is {0}%. Connect a compatible power adapter when practical.".format(charge)})
        if result.get("ac_online") is True and status == "Discharging":
            findings.append({"level": "notice", "title": "Adapter detected while battery reports discharging",
                             "detail": "Check adapter rating, cable, USB-C port and any vendor charging limit. Some systems intentionally pause charging; this reading alone does not prove a fault."})
        if result.get("ac_online") is True and status == "Not charging":
            findings.append({"level": "info", "title": "Battery is not charging while external power is present",
                             "detail": "A configured charge threshold or smart-charging feature may be responsible. Check the manufacturer's power settings before treating this as a fault."})
    if result.get("ac_detected") and result.get("ac_online") is False:
        findings.append({"level": "notice", "title": "External power source is detected but reports offline",
                         "detail": "Check the wall outlet, adapter, cable and charging port. Re-run diagnostics after reconnecting power."})
    if result.get("power_profile") == "performance" and any(
            isinstance(b, dict) and b.get("status") == "Discharging" for b in batteries):
        findings.append({"level": "info", "title": "Performance power profile is active on battery",
                         "detail": "Balanced or Power Saver may extend runtime. Change it manually in KDE or Power Profiles; Paksa does not change it automatically."})
    if not findings:
        findings.append({"level": "success", "title": "No common battery or power issue detected",
                         "detail": "Available battery and power readings did not match common warning conditions. Hardware-specific charging behavior may not be exposed."})
    return findings[:16]

def format_power(result):
    result = result if isinstance(result, dict) else {}
    lines = ["PAKSA OS — BATTERY AND POWER DIAGNOSTICS", "", "EXTERNAL POWER"]
    if result.get("ac_detected"):
        lines.append("  Adapter online: " + ("yes" if result.get("ac_online") else "no"))
    else:
        lines.append("  Adapter status unavailable.")
    lines += ["", "BATTERY"]
    batteries = result.get("batteries", [])
    if not batteries:
        lines.append("  No battery detected (normal on many desktop computers).")
    for index, battery in enumerate(batteries[:8], 1):
        if not isinstance(battery, dict):
            continue
        lines.append("  Battery {0}: {1}".format(index, battery.get("status") or "status unavailable"))
        if isinstance(battery.get("capacity_percent"), int):
            lines.append("    Current charge: {}%".format(battery["capacity_percent"]))
        if isinstance(battery.get("health_percent"), (int, float)):
            lines.append("    Estimated full-charge health: {:.1f}% of design capacity".format(battery["health_percent"]))
        if isinstance(battery.get("cycle_count"), int):
            lines.append("    Charge cycles reported: {}".format(battery["cycle_count"]))
        if isinstance(battery.get("temperature_c"), (int, float)):
            lines.append("    Battery temperature: {:.1f} °C".format(battery["temperature_c"]))
    lines += ["", "POWER MANAGEMENT",
              "  Active profile: " + str(result.get("power_profile") or "unavailable"),
              "  CPU frequency governor: " + str(result.get("cpu_governor") or "unavailable"),
              "", "FINDINGS"]
    for item in diagnose_power(result):
        lines.append("  [{0}] {1} — {2}".format(item["level"].upper(), item["title"], item["detail"]))
    lines += ["", "SAFETY",
              "  Read-only hardware and power-policy inspection. Paksa does not change firmware, charging limits, power profiles, CPU governors or thermal controls.",
              "  Battery health is an estimate from kernel-reported full/design capacity and may be unavailable or uncalibrated on some devices."]
    return "\n".join(lines)
