"""Read-only hardware health and inventory checks for Paksa OS."""
import json
import os
import re
import subprocess
import shutil
import stat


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
        # On Intel and AMD, "model : 6" stands above "model name : ..."
        if line.lower().startswith(("model name", "hardware", "model")) and ":" in line:
            value = line.split(":", 1)[1].strip()
            if value.isdigit(): continue
            if value and result["model"] == "Not available": result["model"] = value[:160]
        if line.lower().startswith("processor") and ":" in line: result["logical_cores"] += 1
    return result


def memory_info(root="/proc/meminfo", pressure_root="/proc/pressure/memory",
               vmstat_root="/proc/vmstat"):
    values = {}
    for line in read_text(root, 16384).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try: values[parts[0][:-1]] = int(parts[1]) * 1024
            except ValueError: pass
    total, available = values.get("MemTotal"), values.get("MemAvailable")
    swap_total, swap_free = values.get("SwapTotal"), values.get("SwapFree")
    pressure = {}
    for line in read_text(pressure_root, 2048).splitlines():
        parts = line.split()
        if parts and parts[0] in ("some", "full"):
            metrics = {}
            for item in parts[1:]:
                key, sep, value = item.partition("=")
                if sep and key in ("avg10", "avg60", "avg300", "total"):
                    try: metrics[key] = float(value) if key.startswith("avg") else int(value)
                    except ValueError: pass
            pressure[parts[0]] = metrics
    vmstat = {}
    for line in read_text(vmstat_root, 8192).splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == "oom_kill":
            try: vmstat["oom_kill"] = max(0, int(parts[1]))
            except ValueError: pass
    return {"total_bytes": total, "available_bytes": available,
            "used_percent": round(100 * (total - available) / total, 1) if total and available is not None else None,
            "swap_total_bytes": swap_total, "swap_free_bytes": swap_free,
            "swap_used_percent": round(100 * (swap_total - swap_free) / swap_total, 1)
            if swap_total and swap_free is not None and swap_free <= swap_total else None,
            "pressure": pressure, "oom_kill_count": vmstat.get("oom_kill")}


def battery_info(root="/sys/class/power_supply"):
    batteries = []
    try: names = sorted(os.listdir(root))
    except OSError: names = []
    for name in names[:64]:
        base = os.path.join(root, name)
        if read_text(os.path.join(base, "type")) != "Battery": continue
        if read_text(os.path.join(base, "scope")) == "Device": continue
        capacity = read_int(os.path.join(base, "capacity"))
        if capacity is not None and not 0 <= capacity <= 100: capacity = None
        status = read_text(os.path.join(base, "status")) or "Unknown"
        full = read_int(os.path.join(base, "energy_full")) or read_int(os.path.join(base, "charge_full"))
        design = read_int(os.path.join(base, "energy_full_design")) or read_int(os.path.join(base, "charge_full_design"))
        wear = round(100 * (1 - full / design), 1) if full and design and design > 0 and full <= design * 1.5 else None
        cycles = read_int(os.path.join(base, "cycle_count"))
        voltage = read_int(os.path.join(base, "voltage_now"))
        power = read_int(os.path.join(base, "power_now"))
        energy_now = read_int(os.path.join(base, "energy_now"))
        charge_now = read_int(os.path.join(base, "charge_now"))
        current = read_int(os.path.join(base, "current_now"))
        remaining_hours = None
        if status == "Discharging" and power and 0 < power < 100000000 and energy_now is not None and energy_now >= 0:
            remaining_hours = round(energy_now / power, 1)
        elif status == "Charging" and power and 0 < power < 100000000 and full and energy_now is not None and 0 <= energy_now <= full:
            remaining_hours = round((full - energy_now) / power, 1)
        elif status == "Discharging" and current and 0 < current < 100000000 and charge_now is not None and charge_now >= 0:
            remaining_hours = round(charge_now / current, 1)
        start_threshold = read_int(os.path.join(base, "charge_control_start_threshold"))
        end_threshold = read_int(os.path.join(base, "charge_control_end_threshold"))
        if start_threshold is not None and not 0 <= start_threshold <= 100: start_threshold = None
        if end_threshold is not None and not 0 <= end_threshold <= 100: end_threshold = None
        raw_temp = read_int(os.path.join(base, "temp"))
        battery_temp = round(raw_temp / 10, 1) if raw_temp is not None and -400 <= raw_temp <= 1000 else None
        batteries.append({"name": name, "capacity_percent": capacity, "status": status,
                          "wear_percent": wear, "cycle_count": cycles if cycles is not None and cycles >= 0 else None,
                          "voltage_volts": round(voltage / 1000000, 2) if voltage is not None and 0 < voltage < 100000000 else None,
                          "power_watts": round(power / 1000000, 2) if power is not None and 0 < power < 100000000 else None,
                          "estimated_hours": remaining_hours,
                          "charge_start_threshold": start_threshold, "charge_end_threshold": end_threshold,
                          "temperature_celsius": battery_temp,
                          "health": "warning" if wear is not None and wear >= 30 else "info"})
    return batteries


def power_source_inventory(root="/sys/class/power_supply"):
    sources = []
    try: names = sorted(os.listdir(root))
    except OSError: return {"available": False, "sources": []}
    for name in names[:64]:
        base = os.path.join(root, name)
        kind = read_text(os.path.join(base, "type"))
        if kind not in ("Mains", "USB", "USB_C"): continue
        online = read_int(os.path.join(base, "online"))
        if online not in (0, 1): online = None
        sources.append({"name": name, "type": kind, "online": online})
    return {"available": True, "sources": sources}


def format_power_source_inventory(result):
    result = result if isinstance(result, dict) else {}
    lines = ["POWER ADAPTER AND EXTERNAL POWER"]
    if not result.get("available"):
        return "\\n".join(lines + ["  Power-source telemetry is unavailable."])
    sources = result.get("sources", [])
    if not sources:
        lines.append("  No external power-source telemetry reported; this is normal on some systems.")
    for item in sources[:64]:
        state = "connected" if item.get("online") == 1 else "not detected" if item.get("online") == 0 else "state unavailable"
        lines.append("  {} · {} · {}".format(item.get("name", "Power source"), item.get("type", "unknown"), state))
    lines += ["  If charging is not working, check the adapter wattage, cable, charging port and manufacturer firmware.",
              "  Paksa reports firmware telemetry only; it does not control charging or modify power limits."]
    return "\\n".join(lines)



def cpu_performance_inventory(root="/sys/devices/system/cpu", thermal_root="/sys/class/thermal"):
    """Read CPU frequency policy and thermal-zone telemetry without changing performance settings."""
    policies = []
    policy_root = os.path.join(root, "cpufreq")
    try: names = sorted(os.listdir(policy_root))
    except OSError: names = []
    for name in names:
        if not re.fullmatch(r"policy[0-9]+", name): continue
        base = os.path.join(policy_root, name)
        current = read_int(os.path.join(base, "scaling_cur_freq"))
        minimum = read_int(os.path.join(base, "scaling_min_freq"))
        maximum = read_int(os.path.join(base, "scaling_max_freq"))
        governor = read_text(os.path.join(base, "scaling_governor"), 80)
        policies.append({"policy": name.rsplit("/", 1)[-1],
                         "current_mhz": round(current / 1000, 1) if current and current > 0 else None,
                         "minimum_mhz": round(minimum / 1000, 1) if minimum and minimum > 0 else None,
                         "maximum_mhz": round(maximum / 1000, 1) if maximum and maximum > 0 else None,
                         "governor": governor[:80] or None})
        if len(policies) >= 32: break
    zones = []
    try: zone_names = sorted(os.listdir(thermal_root))
    except OSError: zone_names = []
    for name in zone_names:
        if not re.fullmatch(r"thermal_zone[0-9]+", name): continue
        base = os.path.join(thermal_root, name)
        raw = read_int(os.path.join(base, "temp"))
        if raw is None or raw < -40000 or raw > 200000: continue
        kind = read_text(os.path.join(base, "type"), 80) or "unknown"
        zones.append({"zone": name, "type": kind[:80], "celsius": round(raw / 1000, 1)})
        if len(zones) >= 32: break
    return {"available": bool(policies or zones), "policies": policies, "thermal_zones": zones}


def format_cpu_performance_inventory(result):
    result = result if isinstance(result, dict) else {}
    lines = ["CPU PERFORMANCE AND THERMAL TELEMETRY"]
    if not result.get("available"):
        return "\\n".join(lines + ["  CPU frequency and thermal telemetry are unavailable."])
    policies = result.get("policies", [])
    if not policies: lines.append("  CPU frequency policies are not exposed by this kernel or platform.")
    for item in policies:
        current = "{} MHz".format(item["current_mhz"]) if item.get("current_mhz") is not None else "current frequency unavailable"
        limits = "{}–{} MHz".format(item["minimum_mhz"], item["maximum_mhz"]) if item.get("minimum_mhz") is not None and item.get("maximum_mhz") is not None else "frequency limits unavailable"
        lines.append("  {} · {} · {} · governor: {}".format(item.get("policy", "CPU policy"), current, limits, item.get("governor") or "unknown"))
    zones = result.get("thermal_zones", [])
    if not zones: lines.append("  No readable thermal zones; this does not prove a cooling fault.")
    for item in zones:
        lines.append("  {} ({}) · {} °C".format(item.get("zone", "thermal zone"), item.get("type", "unknown"), item.get("celsius", "unknown")))
    lines += ["  Low frequency can be normal at idle or under a power-saving governor.",
              "  Paksa reports current kernel telemetry only; it does not change governors, clock limits or thermal policy."]
    return "\\n".join(lines)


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


def _udisks_health(answer):
    """The health of each disk from the answer of the system's disk service, which needs no password."""
    try: objects = json.loads(answer)["data"][0]
    except (ValueError, KeyError, IndexError, TypeError): return []
    if not isinstance(objects, dict): return []
    prefix, value = "org.freedesktop.UDisks2.", lambda part, key: (part.get(key) or {}).get("data")
    names = {}
    for parts in objects.values():
        block = parts.get(prefix + "Block")
        if block and prefix + "Partition" not in parts:
            names.setdefault(value(block, "Drive"), bytes(value(block, "Device") or []).rstrip(b"\0").decode("utf-8", "replace"))
    disks = []
    for path, parts in sorted(objects.items()):
        drive, ata, nvme = (parts.get(prefix + name) or {} for name in ("Drive", "Drive.Ata", "NVMe.Controller"))
        if not drive or value(drive, "Optical") or not value(drive, "Size"): continue
        failing = None  # not reported, or not read yet
        if value(ata, "SmartUpdated"): failing = value(ata, "SmartFailing")
        elif value(nvme, "SmartUpdated"): failing = bool(value(nvme, "SmartCriticalWarning"))
        details = [str(value(drive, "Model") or "Unknown model").strip()[:80],
                   {True: "FAILING: copy your files to another disk now", False: "health check passed", None: "health not read yet, look again in ten minutes" if value(ata, "SmartSupported") or nvme else "reports no health information"}[failing]]
        hours = (value(ata, "SmartPowerOnSeconds") or 0) // 3600 or value(nvme, "SmartPowerOnHours") or 0
        if hours: details.append("{} hours in use".format(hours))
        kelvin = value(ata, "SmartTemperature") or value(nvme, "SmartTemperature") or 0
        if kelvin: details.append("{:.0f} °C".format(kelvin - 273.15))
        disks.append({"device": names.get(path) or path.rsplit("/", 1)[-1], "detail": " · ".join(details),
                      "status": {True: "warning", False: "healthy", None: "unknown"}[failing]})
    return disks[:32]


def disk_health():
    try:
        answer = subprocess.run(["busctl", "--json=short", "call", "org.freedesktop.UDisks2", "/org/freedesktop/UDisks2",
                                 "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"],
                                capture_output=True, text=True, timeout=10, check=False)
        devices = _udisks_health(answer.stdout)
    except (OSError, subprocess.TimeoutExpired): devices = []
    if devices: return {"status": "ok", "devices": devices, "detail": "Read from the system's disk service."}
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




def removable_storage_inventory():
    """Read block-device and mount metadata to diagnose removable storage visibility."""
    executable = shutil.which("lsblk")
    if not executable:
        return {"available": False, "devices": [], "detail": "lsblk is unavailable."}
    if not os.path.isabs(executable):
        return {"available": False, "devices": [], "detail": "lsblk executable path is not trusted."}
    columns = "NAME,PATH,TYPE,TRAN,RM,RO,SIZE,FSTYPE,LABEL,MOUNTPOINTS,MODEL"
    try:
        result = subprocess.run([executable, "--json", "--bytes", "--output", columns],
                                capture_output=True, text=True, timeout=8, check=False,
                                env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "devices": [], "detail": "Block-device inventory failed or timed out."}
    if result.returncode != 0:
        return {"available": False, "devices": [], "detail": "Block-device inventory returned an error."}
    try:
        roots = json.loads(result.stdout).get("blockdevices", [])
    except (ValueError, TypeError, AttributeError):
        return {"available": False, "devices": [], "detail": "Block-device inventory returned invalid data."}
    devices = []
    def visit(items, depth=0):
        if depth > 8 or not isinstance(items, list): return
        for item in items[:128]:
            if not isinstance(item, dict): continue
            name = str(item.get("name") or "")[:80]
            path = str(item.get("path") or "")[:160]
            transport = str(item.get("tran") or "").lower()[:24]
            kind = str(item.get("type") or "")[:24]
            removable = item.get("rm") in (True, 1, "1") or transport == "usb"
            if removable and kind in ("disk", "part", "loop", "rom"):
                mounts = item.get("mountpoints") or []
                if isinstance(mounts, str): mounts = [mounts]
                mounts = [str(value)[:240] for value in mounts if value][:8] if isinstance(mounts, list) else []
                size = item.get("size")
                devices.append({"name": name, "path": path, "type": kind, "transport": transport or None,
                                "read_only": item.get("ro") in (True, 1, "1"),
                                "size_bytes": size if isinstance(size, int) and 0 <= size <= 10**16 else None,
                                "filesystem": str(item.get("fstype") or "")[:40] or None,
                                "label": str(item.get("label") or "")[:100] or None,
                                "mountpoints": mounts, "model": str(item.get("model") or "")[:100] or None})
            visit(item.get("children", []), depth + 1)
            if len(devices) >= 64: return
    visit(roots)
    return {"available": True, "devices": devices[:64],
            "detail": "Read-only block-device metadata. Paksa does not mount, format, repair or eject storage."}


def format_removable_storage_inventory(result):
    result = result if isinstance(result, dict) else {}
    lines = ["REMOVABLE STORAGE AND USB DRIVE DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  Block-device inventory is unavailable; storage visibility could not be determined."])
    devices = result.get("devices", [])
    if not devices:
        lines.append("  No removable block devices were reported. Check the USB port, cable, drive power and device compatibility.")
    for item in devices[:64]:
        label = item.get("label") or item.get("model") or "Unnamed removable device"
        size = "{:.1f} GiB".format(item["size_bytes"] / 1073741824) if item.get("size_bytes") is not None else "size unavailable"
        lines.append("  {} · {} · {} · {}".format(item.get("path") or item.get("name") or "device",
                     label, size, "read-only" if item.get("read_only") else "read-write"))
        lines.append("    Filesystem: {} · Mount: {}".format(item.get("filesystem") or "not detected",
                     ", ".join(item.get("mountpoints", [])) or "not mounted"))
        if item.get("read_only"):
            lines.append("    Device reports read-only state; check its physical lock switch and hardware policy.")
        if not item.get("filesystem"):
            lines.append("    No filesystem reported. Do not format unless you have verified the device and backed up its data.")
    lines += ["  If a drive is absent, test another port and cable, then check USB diagnostics and Disk Management/partition tools.",
              "  Paksa does not mount, format, repair, eject or modify removable storage."]
    return "\n".join(lines)


def usb_inventory(root="/sys/bus/usb/devices", resolve_alias=True):
    """Read USB device/interface identity and bound drivers; never loads a module."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return {"available": False, "devices": [], "detail": "USB sysfs inventory is unavailable."}
    devices = []
    for name in names:
        base = os.path.join(root, name)
        vendor = read_text(os.path.join(base, "idVendor"), 16).lower()
        product_id = read_text(os.path.join(base, "idProduct"), 16).lower()
        if not re.fullmatch(r"[0-9a-f]{4}", vendor) or not re.fullmatch(r"[0-9a-f]{4}", product_id):
            continue
        interfaces = []
        for interface_name in names:
            # The parts of the computer's own controller usb1 are called 1-0:1.0
            if not interface_name.startswith((name[3:] + "-0:") if name.startswith("usb") else name + ":"):
                continue
            interface = os.path.join(root, interface_name)
            class_code = read_text(os.path.join(interface, "bInterfaceClass"), 16).lower()
            modalias = read_text(os.path.join(interface, "modalias"), 512)
            driver_link = os.path.join(interface, "driver")
            driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else ""
            candidates = []
            if not driver and resolve_alias and modalias and shutil.which("modprobe"):
                try:
                    resolved = subprocess.run(["modprobe", "--resolve-alias", modalias],
                                              capture_output=True, text=True, timeout=3, check=False)
                    if resolved.returncode == 0:
                        candidates = [item.strip() for item in resolved.stdout.splitlines()
                                      if re.fullmatch(r"[A-Za-z0-9_-]{1,80}", item.strip())][:6]
                except (OSError, subprocess.TimeoutExpired):
                    pass
            class_names = {"03": "HID", "07": "printer", "08": "mass storage",
                           "06": "still image", "0e": "video", "01": "audio",
                           "02": "communications", "09": "hub"}
            interfaces.append({"name": interface_name, "class_code": class_code,
                               "class_name": class_names.get(class_code, "other"),
                               "driver": driver or None, "candidate_modules": candidates,
                               "status": "bound" if driver else "unbound"})
        authorized = read_text(os.path.join(base, "authorized"), 16)
        configuration = read_text(os.path.join(base, "bConfigurationValue"), 16)
        speed = read_text(os.path.join(base, "speed"), 16)
        issues = []
        if authorized == "0":
            issues.append({"severity": "warning", "code": "usb_not_authorized",
                           "detail": "The kernel reports this USB device as not authorized.",
                           "action": "Review the system USB authorization policy before allowing this device."})
        if configuration == "0":
            issues.append({"severity": "notice", "code": "usb_not_configured",
                           "detail": "The device currently reports no active USB configuration.",
                           "action": "Reconnect it directly to another USB port and check whether the device initializes."})
        if not interfaces:
            issues.append({"severity": "notice", "code": "usb_no_interfaces",
                           "detail": "No USB interfaces are currently exposed for this device.",
                           "action": "Check the cable, port and device power; compare after reconnecting."})
        devices.append({"name": name, "vendor_id": vendor, "product_id": product_id,
                        "manufacturer": read_text(os.path.join(base, "manufacturer"), 160),
                        "product": read_text(os.path.join(base, "product"), 160),
                        "authorized": authorized or None, "configuration": configuration or None,
                        "speed_mbps": speed or None, "issues": issues, "interfaces": interfaces})
        if len(devices) >= 40:
            break
    return {"available": True, "devices": devices,
            "detail": "USB sysfs inventory is read-only. Candidate modules are suggestions only; no driver was loaded."}


def format_usb_inventory(result):
    """Present USB device and interface driver state without overstating missing drivers."""
    result = result if isinstance(result, dict) else {}
    lines = ["USB DEVICES AND DRIVER STATUS"]
    if not result.get("available"):
        return "\n".join(lines + ["  USB inventory is unavailable on this system."])
    devices = result.get("devices", [])
    if not devices:
        lines.append("  No USB devices reported by sysfs. This is not by itself a hardware fault.")
    for device in devices:
        label = " ".join(item for item in (device.get("manufacturer"), device.get("product")) if item)
        lines.append("  {} [{}:{}] {}".format(device.get("name", "USB device"),
                     device.get("vendor_id", "????"), device.get("product_id", "????"),
                     label or "Unnamed device"))
        details = []
        if device.get("speed_mbps"): details.append(device["speed_mbps"] + " Mbit/s")
        if device.get("authorized") is not None: details.append("authorized: " + device["authorized"])
        if device.get("configuration") is not None: details.append("configuration: " + device["configuration"])
        if details: lines.append("    " + " · ".join(details))
        for issue in device.get("issues", []):
            lines.append("    [{} · {}] {}".format(issue.get("severity", "notice").upper(),
                           issue.get("code", "usb_diagnostic").upper(), issue.get("detail", "")))
            lines.append("      Suggested check: " + issue.get("action", "Review the device documentation."))
        for interface in device.get("interfaces", []):
            driver = interface.get("driver")
            description = "{} interface {}".format(interface.get("class_name", "other"),
                                                    interface.get("name", ""))
            if driver:
                lines.append("    {} · driver: {}".format(description, driver))
            elif interface.get("candidate_modules"):
                lines.append("    {} · no driver currently bound; possible modules: {}".format(
                    description, ", ".join(interface["candidate_modules"])))
            else:
                lines.append("    {} · no driver currently bound; compatible driver not confirmed".format(description))
    lines += ["", "A USB interface without a bound kernel driver is not automatically faulty: some devices use user-space drivers.",
              "If a device does not work, check its exact model against Ubuntu's signed driver packages and manufacturer support.",
              "Paksa only reports module candidates. It does not load/unload drivers, change permissions or install firmware."]
    return "\n".join(lines)

def camera_inventory(root="/sys/class/video4linux", dev_root="/dev"):
    """Inventory V4L2 camera nodes and driver/permission visibility without opening a stream."""
    try:
        names = sorted(name for name in os.listdir(root) if re.fullmatch(r"video[0-9]+", name))
    except FileNotFoundError: names = []  # the folder is only there with a camera
    except OSError:
        return {"available": False, "devices": [],
                "detail": "Video4Linux sysfs inventory is unavailable."}
    devices = []
    for name in names[:16]:
        sysfs_path = os.path.join(root, name)
        node = os.path.join(dev_root, name)
        label = read_text(os.path.join(sysfs_path, "name"), 160) or name
        device_link = os.path.join(sysfs_path, "device")
        device_path = os.path.realpath(device_link) if os.path.islink(device_link) else ""
        driver_link = os.path.join(device_path, "driver") if device_path else ""
        driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else None
        try:
            info = os.stat(node, follow_symlinks=False)
            node_present = stat.S_ISCHR(info.st_mode)
            readable = os.access(node, os.R_OK)
            writable = os.access(node, os.W_OK)
        except OSError:
            node_present = readable = writable = False
        devices.append({"node": "/dev/" + name, "name": label[:160],
                        "node_present": node_present, "readable": readable,
                        "writable": writable, "driver": driver})
    return {"available": True, "devices": devices,
            "detail": "Enumeration only. Paksa does not open the camera, capture images or record video."}


def format_camera_inventory(result):
    """Explain camera visibility and access without activating any camera."""
    result = result if isinstance(result, dict) else {}
    lines = ["CAMERA AND WEBCAM DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  Camera inventory is unavailable; hardware presence could not be determined."])
    devices = result.get("devices", [])
    if not devices:
        lines.append("  No Video4Linux camera nodes were reported. This does not prove the computer has no camera.")
        lines.append("  Check the physical privacy shutter, keyboard camera switch, BIOS/UEFI setting and device connection.")
    for item in devices[:16]:
        lines.append("  {} · {}".format(item.get("node", "video device"), item.get("name", "Unknown camera")))
        lines.append("    Device node: {}".format("present" if item.get("node_present") else "missing or not a character device"))
        lines.append("    Driver: {}".format(item.get("driver") or "not identified"))
        lines.append("    Current-user access: {}".format(
            "read/write" if item.get("readable") and item.get("writable") else
            "read-only" if item.get("readable") else "not readable (permissions or policy may restrict access)"))
    lines += ["", "If an application cannot use the camera, close other video-call apps, check its camera permission and review the desktop privacy controls.",
              "A missing driver name or denied access is not proof of hardware failure. Use only signed distribution drivers.",
              "Privacy: this check only reads device metadata and permissions. It never opens the camera, activates its indicator, captures images or records video."]
    return "\n".join(lines)




def audio_inventory(cards_root="/proc/asound", sys_root="/sys/class/sound", dev_root="/dev/snd"):
    """Inventory ALSA cards and endpoint permissions without playing or capturing audio."""
    cards_text = read_text(os.path.join(cards_root, "cards"), 8192)
    card_names = {}
    for line in cards_text.splitlines():
        match = re.match(r"^\s*(\d+)\s+\[([^\]]+)\s*\]:\s*([^ ]+)\s+-\s*(.*)$", line)
        if match:
            card_names[int(match.group(1))] = {
                "id": match.group(2).strip()[:64],
                "driver_name": match.group(3)[:80],
                "name": match.group(4).strip()[:160]}

    try:
        sys_names = sorted(name for name in os.listdir(sys_root)
                           if re.fullmatch(r"card[0-9]+", name))
        sys_available = True
    except OSError:
        sys_names = []
        sys_available = False

    cards = []
    for name in sys_names[:16]:
        index = int(name[4:])
        base = os.path.join(sys_root, name)
        details = card_names.get(index, {})
        card_id = read_text(os.path.join(base, "id"), 128)
        device_link = os.path.join(base, "device")
        device_path = os.path.realpath(device_link) if os.path.islink(device_link) else ""
        driver_link = os.path.join(device_path, "driver") if device_path else ""
        driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else None
        cards.append({"index": index, "id": card_id or details.get("id"),
                      "name": details.get("name") or card_id or name,
                      "driver_name": details.get("driver_name"), "driver": driver})

    endpoints = []
    try:
        node_names = sorted(os.listdir(dev_root))
        dev_available = True
    except OSError:
        node_names = []
        dev_available = False
    for name in node_names:
        match = re.fullmatch(r"pcmC([0-9]+)D([0-9]+)([cp])", name)
        if not match:
            continue
        try:
            info = os.stat(os.path.join(dev_root, name), follow_symlinks=False)
            present = stat.S_ISCHR(info.st_mode)
            readable = os.access(os.path.join(dev_root, name), os.R_OK)
            writable = os.access(os.path.join(dev_root, name), os.W_OK)
        except OSError:
            present = readable = writable = False
        endpoints.append({"node": "/dev/snd/" + name, "card": int(match.group(1)),
                          "device": int(match.group(2)),
                          "direction": "playback" if match.group(3) == "p" else "capture",
                          "node_present": present, "readable": readable, "writable": writable})
        if len(endpoints) >= 32:
            break

    available = bool(cards_text) or sys_available or dev_available
    return {"available": available, "cards": cards, "endpoints": endpoints,
            "detail": "Metadata and permissions only. Paksa never plays, records or transmits audio."}


def format_audio_inventory(result):
    """Present sound-card and endpoint visibility without activating audio devices."""
    result = result if isinstance(result, dict) else {}
    lines = ["AUDIO DEVICES AND MICROPHONE DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  Audio inventory is unavailable; hardware presence could not be determined."])
    cards = result.get("cards", [])
    if not cards:
        lines.append("  No ALSA sound cards were reported. Check firmware audio settings and hardware connection.")
    for card in cards[:16]:
        lines.append("  Card {} · {}{}".format(
            card.get("index", "?"), card.get("name", "Unknown audio device"),
            " · driver: " + card["driver"] if card.get("driver") else " · driver not identified"))
    endpoints = result.get("endpoints", [])
    if not endpoints:
        lines.append("  No PCM playback or capture endpoints were reported.")
    for endpoint in endpoints[:32]:
        access = ("read/write" if endpoint.get("readable") and endpoint.get("writable") else
                  "read-only" if endpoint.get("readable") else
                  "not readable (permissions or policy may restrict access)")
        lines.append("  {} · {} · {}".format(
            endpoint.get("node", "PCM endpoint"),
            endpoint.get("direction", "unknown").upper(),
            "device node present" if endpoint.get("node_present") else "device node missing or not a character device"))
        lines.append("    Current-user access: " + access)
    lines += ["", "If sound is unavailable, check the selected output/input device, hardware mute switch, application permissions and desktop sound settings.",
              "A missing endpoint or denied access is not proof of hardware failure. Use signed distribution drivers and official device support.",
              "Privacy: this check reads only ALSA metadata, device-node types and permissions. It never plays, records, monitors or transmits audio."]
    return "\n".join(lines)



def input_device_inventory(root="/sys/class/input", dev_root="/dev/input"):
    """Inventory keyboard, pointer and touch input nodes without reading input events."""
    try:
        names = sorted(name for name in os.listdir(root) if re.fullmatch(r"event[0-9]+", name))
    except OSError:
        return {"available": False, "devices": [],
                "detail": "Linux input sysfs inventory is unavailable."}
    devices = []
    for name in names[:64]:
        base = os.path.join(root, name)
        device_link = os.path.join(base, "device")
        device_path = os.path.realpath(device_link) if os.path.islink(device_link) else base
        label = read_text(os.path.join(device_path, "name"), 160) or name
        phys = read_text(os.path.join(device_path, "phys"), 160)
        driver_link = os.path.join(device_path, "driver")
        driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else None
        key_caps = read_text(os.path.join(device_path, "capabilities", "key"), 1024)
        rel_caps = read_text(os.path.join(device_path, "capabilities", "rel"), 256)
        abs_caps = read_text(os.path.join(device_path, "capabilities", "abs"), 256)
        lowered = label.lower()
        if "touchpad" in lowered or "trackpad" in lowered:
            kind = "touchpad"
        elif "touchscreen" in lowered or "touch screen" in lowered:
            kind = "touchscreen"
        elif "keyboard" in lowered or "keypad" in lowered:
            kind = "keyboard"
        elif "mouse" in lowered or "trackball" in lowered:
            kind = "mouse"
        elif key_caps and not rel_caps and not abs_caps:
            kind = "keyboard-like"
        elif rel_caps:
            kind = "pointer-like"
        elif abs_caps:
            kind = "absolute-input"
        else:
            kind = "other input"
        node = os.path.join(dev_root, name)
        try:
            info = os.stat(node, follow_symlinks=False)
            present = stat.S_ISCHR(info.st_mode)
            readable = os.access(node, os.R_OK)
            writable = os.access(node, os.W_OK)
        except OSError:
            present = readable = writable = False
        devices.append({"node": "/dev/input/" + name, "name": label[:160],
                        "kind": kind, "phys": phys[:160], "driver": driver,
                        "node_present": present, "readable": readable,
                        "writable": writable})
    return {"available": True, "devices": devices,
            "detail": "Sysfs metadata and node permissions only. Paksa never reads keystrokes, pointer movement or touch events."}


def format_input_device_inventory(result):
    """Explain input-device visibility without collecting user input."""
    result = result if isinstance(result, dict) else {}
    lines = ["KEYBOARD, MOUSE AND TOUCH INPUT DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  Input-device inventory is unavailable; hardware presence could not be determined."])
    devices = result.get("devices", [])
    if not devices:
        lines.append("  No Linux input event nodes were reported. Check USB/Bluetooth connection, firmware settings and device power.")
    for item in devices[:64]:
        lines.append("  {} · {} · {}".format(item.get("name", "Unknown input device"),
                                               item.get("kind", "other input"), item.get("node", "event node")))
        lines.append("    Driver: {}".format(item.get("driver") or "not identified"))
        lines.append("    Device node: {}".format("present" if item.get("node_present") else "missing or not a character device"))
        access = ("read/write" if item.get("readable") and item.get("writable") else
                  "read-only" if item.get("readable") else "not readable (permissions or policy may restrict access)")
        lines.append("    Current-user access: " + access)
    lines += ["", "A missing event node or driver name is not proof of hardware failure. Some devices expose several event nodes or use userspace services.",
              "For an unresponsive keyboard or mouse, check batteries, cable/receiver, Bluetooth connection, USB port and desktop input settings. For touchpads, check the hardware function-key switch and desktop touchpad settings.",
              "Privacy: this diagnostic reads device names, driver links and access metadata only. It never opens input event nodes or records keystrokes, pointer movement or touch activity."]
    return "\n".join(lines)


def cooling_fan_inventory(root="/sys/class/hwmon"):
    """Read fan tachometer and fault metadata; never changes cooling controls."""
    try:
        devices = sorted(os.listdir(root))
    except OSError:
        return {"available": False, "fans": [],
                "detail": "Hardware-monitor sysfs inventory is unavailable."}
    fans = []
    for device in devices[:64]:
        base = os.path.join(root, device)
        chip = read_text(os.path.join(base, "name"), 80) or device
        try:
            names = sorted(os.listdir(base))
        except OSError:
            continue
        for filename in names:
            match = re.fullmatch(r"fan([0-9]+)_input", filename)
            if not match:
                continue
            index = match.group(1)
            rpm = read_int(os.path.join(base, filename))
            if rpm is None or rpm > 100000:
                continue
            label = read_text(os.path.join(base, "fan" + index + "_label"), 80)
            fault = read_int(os.path.join(base, "fan" + index + "_fault"))
            fans.append({"chip": chip[:80], "label": (label or "Fan " + index)[:80],
                         "rpm": rpm, "fault": fault == 1 if fault in (0, 1) else None,
                         "status": "fault" if fault == 1 else "zero_rpm" if rpm == 0 else "reported"})
            if len(fans) >= 64:
                break
        if len(fans) >= 64:
            break
    return {"available": True, "fans": fans,
            "detail": "Read-only fan tachometer and fault metadata. No fan or thermal controls are changed."}


def format_cooling_fan_inventory(result):
    """Present cooling telemetry conservatively; zero RPM may be a normal fan-stop mode."""
    result = result if isinstance(result, dict) else {}
    lines = ["COOLING AND FAN DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  Fan telemetry is unavailable; this does not establish a cooling fault."])
    fans = result.get("fans", [])
    if not fans:
        lines.append("  No readable fan tachometers were exposed by hardware-monitor drivers.")
        lines.append("  Some laptops and desktops do not expose fan RPM to Linux; check firmware or vendor diagnostics.")
    for fan in fans[:64]:
        rpm = fan.get("rpm")
        lines.append("  {} / {} · {} RPM".format(fan.get("chip", "Hardware monitor"),
                     fan.get("label", "Fan"), rpm if isinstance(rpm, int) else "unavailable"))
        if fan.get("fault") is True:
            lines.append("    [WARNING] Hardware reports a fan fault. Check the fan and manufacturer service guidance.")
        elif rpm == 0:
            lines.append("    [NOTICE] Zero RPM reported. Fan-stop modes can be normal at low temperatures; compare temperature and firmware status.")
    lines += ["", "If temperatures remain high, check unobstructed vents, dust buildup and fan operation; power down before physical cleaning.",
              "Do not open the power supply. Stop demanding workloads and seek service if the system overheats, shuts down or reports a fan fault.",
              "Safety: telemetry only. Paksa does not set PWM values, change firmware fan curves or run stress tests."]
    return "\n".join(lines)



def pci_device_inventory():
    """Inventory PCI devices and bound kernel drivers using lspci; read-only."""
    executable = shutil.which("lspci")
    if not executable:
        return {"available": False, "devices": [],
                "detail": "lspci is not installed; PCI driver inventory is unavailable."}
    try:
        result = subprocess.run([executable, "-nnk"], capture_output=True, text=True,
                                timeout=8, check=False, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "devices": [],
                "detail": "PCI inventory query failed or timed out."}
    if result.returncode != 0:
        return {"available": False, "devices": [],
                "detail": "lspci could not read PCI device information."}
    devices = []
    current = None
    for raw in result.stdout.splitlines():
        if raw and not raw[0].isspace():
            if current:
                devices.append(current)
            match = re.match(r"^([0-9a-fA-F:.]{7,16})\s+(.+)$", raw)
            if not match:
                current = None
                continue
            description = match.group(2).strip()[:200]
            category = ("network" if re.search(r"Ethernet controller|Network controller", description, re.I)
                        else "audio" if re.search(r"Audio device|Multimedia audio", description, re.I)
                        else "storage" if re.search(r"SATA controller|Non-Volatile memory|RAID bus controller", description, re.I)
                        else "USB controller" if re.search(r"USB controller", description, re.I)
                        else "other")
            current = {"address": match.group(1), "description": description,
                       "category": category, "driver": None, "modules": None}
        elif current:
            line = raw.strip()
            if line.startswith("Kernel driver in use:"):
                current["driver"] = line.split(":", 1)[1].strip()[:100]
            elif line.startswith("Kernel modules:"):
                current["modules"] = line.split(":", 1)[1].strip()[:180]
        if len(devices) >= 128:
            break
    if current and len(devices) < 128:
        devices.append(current)
    return {"available": True, "devices": devices[:128],
            "detail": "PCI identity and driver metadata only; no modules are loaded or changed."}


def format_pci_device_inventory(result):
    """Report PCI driver binding without assuming unbound means broken."""
    result = result if isinstance(result, dict) else {}
    lines = ["PCI DEVICES AND DRIVER DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  " + str(result.get("detail") or "PCI inventory unavailable.")])
    devices = result.get("devices", [])
    if not devices:
        lines.append("  No PCI devices were reported.")
    for item in devices[:128]:
        lines.append("  [{}] {} · {}".format(item.get("category", "other").upper(),
                     item.get("address", "PCI address unavailable"),
                     item.get("description", "Unknown PCI device")))
        lines.append("    Active kernel driver: " + str(item.get("driver") or "not reported"))
        if not item.get("driver") and item.get("modules"):
            lines.append("    Candidate modules: " + item["modules"])
    lines += ["", "A device without a bound kernel driver is not automatically faulty; some devices use userspace drivers or are intentionally unused.",
              "For a non-working device, identify its exact model and use supported signed distribution drivers or the manufacturer's official support channel.",
              "Safety: read-only PCI inventory. Paksa does not load/unload modules or install drivers."]
    return "\n".join(lines)



def thunderbolt_inventory(root="/sys/bus/thunderbolt/devices"):
    """Read Thunderbolt/USB4 authorization and link metadata without changing trust."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return {"available": False, "controllers": [], "devices": [],
                "detail": "Thunderbolt sysfs inventory is unavailable."}
    controllers, devices = [], []
    for name in names[:128]:
        base = os.path.join(root, name)
        if not os.path.isdir(base):
            continue
        security = read_text(os.path.join(base, "security"), 80)
        if name.startswith("domain"):
            controllers.append({"name": name, "security": security or "not reported",
                                "iommu_dma_protection": read_text(os.path.join(base, "iommu_dma_protection"), 20) or "not reported",
                                "generation": read_text(os.path.join(base, "generation"), 20) or "not reported"})
            continue
        authorized = read_int(os.path.join(base, "authorized"))
        if authorized not in (0, 1):
            authorized = None
        devices.append({"name": name,
                        "vendor": read_text(os.path.join(base, "vendor_name"), 100) or "Unknown vendor",
                        "device": read_text(os.path.join(base, "device_name"), 100) or "Unknown device",
                        "authorized": authorized,
                        "generation": read_text(os.path.join(base, "generation"), 20) or "not reported",
                        "rx_speed": read_text(os.path.join(base, "rx_speed"), 40) or "not reported",
                        "tx_speed": read_text(os.path.join(base, "tx_speed"), 40) or "not reported"})
    return {"available": True, "controllers": controllers[:32], "devices": devices[:96],
            "detail": "Read-only Thunderbolt/USB4 sysfs metadata. Authorization and security settings are never changed."}


def format_thunderbolt_inventory(result):
    """Explain dock/device visibility without silently authorizing hardware."""
    result = result if isinstance(result, dict) else {}
    lines = ["THUNDERBOLT AND USB-C DOCK DIAGNOSTICS"]
    if not result.get("available"):
        return "\n".join(lines + ["  " + str(result.get("detail") or "Thunderbolt inventory unavailable.")])
    controllers = result.get("controllers", [])
    devices = result.get("devices", [])
    if not controllers and not devices:
        lines.append("  No Thunderbolt devices or controllers were exposed by sysfs. This does not rule out USB-C ports or USB-only docks.")
    for item in controllers[:32]:
        lines.append("  Controller {} · security: {} · IOMMU DMA protection: {} · generation: {}".format(
            item.get("name", "unknown"), item.get("security", "not reported"),
            item.get("iommu_dma_protection", "not reported"), item.get("generation", "not reported")))
    for item in devices[:96]:
        state = "authorized" if item.get("authorized") == 1 else "not authorized" if item.get("authorized") == 0 else "not reported"
        lines.append("  {} · {} · {} · {}".format(item.get("name", "device"),
                     item.get("vendor", "Unknown vendor"), item.get("device", "Unknown device"), state))
        lines.append("    Link: RX {} · TX {} · generation {}".format(
            item.get("rx_speed", "not reported"), item.get("tx_speed", "not reported"),
            item.get("generation", "not reported")))
        if item.get("authorized") == 0:
            lines.append("    Access may be restricted by the current Thunderbolt security policy; authorize only a device you recognize.")
    lines += ["", "For a dock that is not detected, check that the USB-C port supports the required display/data mode, reconnect the dock, inspect its power supply and try a known-good certified cable.",
              "A USB-C connector does not guarantee Thunderbolt, USB4, DisplayPort Alt Mode or laptop charging support. Check the computer and dock specifications.",
              "Security: Paksa never authorizes devices, changes Thunderbolt security levels or bypasses DMA protection."]
    return "\n".join(lines)


def filesystem_inventory(mountinfo_path="/proc/self/mountinfo"):
    """Report capacity, inode pressure and read-only state for mounted filesystems."""
    try:
        with open(mountinfo_path, encoding="utf-8") as stream:
            lines = stream.read(256 * 1024).splitlines()
    except OSError:
        return {"available": False, "mounts": []}
    ignored = {"proc", "sysfs", "devtmpfs", "devpts", "cgroup", "cgroup2", "securityfs",
               "debugfs", "tracefs", "configfs", "pstore", "mqueue", "hugetlbfs"}
    mounts = []
    for line in lines[:512]:
        left, sep, right = line.partition(" - ")
        fields, fs = left.split(), right.split()
        if not sep or len(fields) < 6 or len(fs) < 2 or fs[0] in ignored:
            continue
        mountpoint = fields[4].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
        try:
            stats = os.statvfs(mountpoint)
            total = stats.f_blocks * stats.f_frsize
            available = stats.f_bavail * stats.f_frsize
            inode_total, inode_free = stats.f_files, stats.f_favail
        except (OSError, ValueError):
            continue
        if total <= 0:
            continue
        used = max(0, total - stats.f_bfree * stats.f_frsize)
        mounts.append({"mountpoint": mountpoint[:256], "filesystem": fs[0][:32],
                       "total_bytes": total, "available_bytes": available,
                       "used_percent": round(100 * used / total, 1),
                       "inode_used_percent": round(100 * (inode_total - inode_free) / inode_total, 1)
                       if inode_total > 0 and 0 <= inode_free <= inode_total else None,
                       "read_only": "ro" in fields[5].split(",")})
    mounts.sort(key=lambda item: item["mountpoint"])
    return {"available": True, "mounts": mounts[:64]}


def format_filesystem_inventory(result):
    result = result if isinstance(result, dict) else {}
    lines = ["FILESYSTEM CAPACITY AND MOUNT DIAGNOSTICS"]
    if not result.get("available"):
        lines.append("  Mount information unavailable.")
        return "\n".join(lines)
    mounts = result.get("mounts", [])
    if not mounts:
        lines.append("  No readable mounted filesystems found.")
    for item in mounts[:64]:
        lines.append("  {0} · {1} · {2:.1f}% used · {3:.1f} GiB available{4}".format(
            item.get("mountpoint", "?"), item.get("filesystem", "unknown"),
            item.get("used_percent", 0), item.get("available_bytes", 0) / 1073741824,
            " · READ-ONLY" if item.get("read_only") else ""))
        if isinstance(item.get("inode_used_percent"), (int, float)) and item["inode_used_percent"] >= 90:
            lines.append("    High inode usage: {:.1f}%; creating files may fail even with free space.".format(item["inode_used_percent"]))
        if item.get("used_percent", 0) >= 95:
            lines.append("    Critical capacity pressure: review large files and backups before deleting anything.")
        elif item.get("used_percent", 0) >= 85:
            lines.append("    Storage is becoming full; review usage and preserve important data.")
    lines.append("  Read-only inspection; Paksa does not unmount, repair or delete files.")
    return "\n".join(lines)

def collect_hardware():
    return {"cpu": cpu_info(), "memory": memory_info(), "batteries": battery_info(),
            "power_sources": power_source_inventory(), "cpu_performance": cpu_performance_inventory(),
            "temperatures": temperatures(), "disks": disk_health(), "usb": usb_inventory(), "cameras": camera_inventory(), "audio": audio_inventory(), "input_devices": input_device_inventory(), "cooling": cooling_fan_inventory(), "pci": pci_device_inventory(), "thunderbolt": thunderbolt_inventory(), "filesystems": filesystem_inventory(), "removable_storage": removable_storage_inventory()}


def format_hardware(result):
    lines = ["PAKSA OS — HARDWARE DIAGNOSTICS", "", "PROCESSOR"]
    cpu = result.get("cpu", {})
    lines.append("  " + cpu.get("model", "Not available"))
    lines.append("  Logical cores: " + str(cpu.get("logical_cores", "Not available")))
    mem = result.get("memory", {})
    lines += ["", "MEMORY"]
    if mem.get("total_bytes") is None: lines.append("  Memory information unavailable.")
    else: lines.append("  Installed: {:.1f} GiB · Available: {:.1f} GiB · Used: {}%".format(mem["total_bytes"] / 1073741824, (mem.get("available_bytes") or 0) / 1073741824, mem.get("used_percent", "unknown")))
    if mem.get("swap_total_bytes"):
        lines.append("  Swap used: {:.1f} GiB / {:.1f} GiB".format(
            (mem["swap_total_bytes"] - (mem.get("swap_free_bytes") or 0)) / 1073741824,
            mem["swap_total_bytes"] / 1073741824))
    pressure = mem.get("pressure", {})
    if isinstance(pressure, dict) and isinstance(pressure.get("some"), dict) and "avg10" in pressure["some"]:
        lines.append("  Memory stall pressure (10s): {:.2f}%".format(pressure["some"]["avg10"]))
    if isinstance(mem.get("oom_kill_count"), int):
        lines.append("  Kernel OOM kill counter: {}".format(mem["oom_kill_count"]))
    lines += ["", "BATTERY"]
    if not result.get("batteries"): lines.append("  No battery detected (normal on desktops).")
    for item in result.get("batteries", []):
        lines.append("  {} · {}% · {}".format(item["name"], item.get("capacity_percent", "unknown"), item["status"]))
        lines.append("    Estimated capacity wear: {}{}".format(str(item["wear_percent"]) + "%" if item["wear_percent"] is not None else "not reported by firmware", " · review battery replacement" if item["health"] == "warning" else ""))
        if item.get("estimated_hours") is not None:
            lines.append("    Approximate {} time: {} hours (firmware rate estimate; actual runtime varies).".format("time remaining" if item.get("status") == "Discharging" else "time to full", item["estimated_hours"]))
        if item.get("charge_start_threshold") is not None or item.get("charge_end_threshold") is not None:
            lines.append("    Charge limit thresholds: start {}% · stop {}%.".format(item.get("charge_start_threshold", "not reported"), item.get("charge_end_threshold", "not reported")))
        if item.get("temperature_celsius") is not None:
            lines.append("    Battery temperature: {} °C.".format(item["temperature_celsius"]))
    lines += ["", format_power_source_inventory(result.get("power_sources", {})), "", format_cpu_performance_inventory(result.get("cpu_performance", {})), "", "TEMPERATURE SENSORS"]
    if not result.get("temperatures"): lines.append("  No readable temperature sensors found; this does not prove a cooling fault.")
    for item in result.get("temperatures", []):
        lines.append("  {} / {}: {} °C{}".format(item["device"], item["sensor"], item["celsius"], " · HIGH TEMPERATURE" if item["health"] == "warning" else " · elevated" if item["health"] == "notice" else ""))
    lines += ["", "DISK SMART HEALTH"]
    disks = result.get("disks", {}).get("devices", [])
    if not disks: lines.append("  SMART data unavailable. No disk reported its health; disks in virtual machines and many USB sticks do not.")
    for item in disks: lines.append("  {} · {} · {}".format(item["device"], item["status"].upper(), item["detail"]))
    lines += ["", format_usb_inventory(result.get("usb", {})), "", format_camera_inventory(result.get("cameras", {})), "", format_audio_inventory(result.get("audio", {})), "", format_input_device_inventory(result.get("input_devices", {})), "", format_cooling_fan_inventory(result.get("cooling", {})), "", format_pci_device_inventory(result.get("pci", {})), "", format_thunderbolt_inventory(result.get("thunderbolt", {})), "", format_filesystem_inventory(result.get("filesystems", {})), "", format_removable_storage_inventory(result.get("removable_storage", {})), "", "INTERPRETATION", "  SMART status is an overall device self-assessment, not a guarantee against failure.",
              "  Temperature thresholds are generic warnings; consult the hardware manufacturer for model-specific limits.",
              "  Missing sensor or battery data is reported as unavailable, not as a hardware fault.",
              "  No tests write to disks, change firmware settings or stress-test hardware."]
    return "\n".join(lines)
