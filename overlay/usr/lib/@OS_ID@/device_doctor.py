"""Read-only printer and Bluetooth diagnostics with explicit, narrow repairs."""
import glob
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor


def _run(args, timeout=6):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False,
                                env={**os.environ, "LC_ALL": "C"})
        return {"returncode": result.returncode, "stdout": result.stdout[:24000], "stderr": result.stderr[:2000]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": None, "stdout": "", "stderr": type(exc).__name__}


def _service(name):
    result = _run(["systemctl", "is-active", name], timeout=4)
    state = result["stdout"].strip() if result["returncode"] in (0, 3, 4) else "unknown"
    return state or "unknown"



def _printer_queue_issues(queue_detail):
    """Map CUPS queue state/reason text to a small safe set of troubleshooting hints."""
    if not isinstance(queue_detail, dict) or queue_detail.get("returncode") != 0:
        return []
    reports = []
    current = None
    for raw in queue_detail.get("stdout", "").splitlines():
        line = raw.strip()
        fields = line.split()
        if fields and fields[0] == "printer" and len(fields) >= 3:
            name = fields[1]
            if not name or len(name) > 127 or not all(c.isalnum() or c in "_.-" for c in name):
                current = None
                continue
            state = "disabled" if "disabled" in fields[2:5] else "enabled"
            current = {"queue": name, "state": state, "issue": None, "guidance": None}
            reports.append(current)
            continue
        # lpstat puts the printer's message on a line of its own, and codes like media-jam-error after "Alerts:"
        if current is None or current["issue"] or line.lower().startswith(("description:", "location:", "connection:", "interface:", "on fault:", "after fault:")):
            continue
        reason = line.lower().replace("-", " ")
        rules = (
            (("paper jam", "media jam", "jammed"), "paper_jam", "Clear the paper jam using the printer manufacturer's instructions, then retry the queued job."),
            (("out of paper", "paper empty", "no paper", "media empty", "media needed"), "paper_empty", "Load the correct paper size and type, then retry the queued job."),
            (("cover open", "cover is open", "door open", "door is open"), "cover_open", "Close the printer cover or access door, then check the printer panel."),
            (("toner low", "toner empty", "replace toner"), "toner", "Check the toner cartridge and replace it if the printer requires it."),
            (("ink low", "ink empty", "replace ink"), "ink", "Check the ink cartridges and replace/refill them as required by the printer."),
            (("offline", "not connected", "unreachable", "may not exist", "unable to connect", "not responding", "connection refused"), "printer_unreachable", "Check printer power, cable or same-network connectivity; verify the selected printer address."),
            (("filter failed", "cups missing filter", "filter error", "backend failed"), "print_pipeline", "Check the selected driver/backend and CUPS journal. Use a trusted distribution or manufacturer driver only."),
            (("paused", "stopped", "disabled"), "queue_paused", "Review the printer panel and queue. Re-enable the queue only after correcting the reported condition."),
        )
        for needles, issue, guidance in rules:
            if any(term in reason for term in needles):
                current["issue"] = issue
                current["guidance"] = guidance
                break
    return reports[:40]

def _printer_acceptance(acceptance):
    """Parse CUPS accepting/rejecting state without echoing untrusted status text."""
    if not isinstance(acceptance, dict) or acceptance.get("returncode") != 0:
        return {"available": False, "accepting": [], "rejecting": []}
    accepting, rejecting = [], []
    for raw in acceptance.get("stdout", "").splitlines():
        fields = raw.strip().split()
        if raw[:1].isspace() or len(fields) < 2:  # an indented line is the reason, free text
            continue
        if fields[0].lower() == "printer":
            if len(fields) < 3:
                continue
            name, status_fields = fields[1], fields[2:]
        else:
            name, status_fields = fields[0], fields[1:]
        if not name or len(name) > 127 or not all(char.isalnum() or char in "_.-" for char in name):
            continue
        status = " ".join(status_fields).lower()
        if "not accepting requests" in status:
            rejecting.append(name)
        elif "accepting requests" in status:
            accepting.append(name)
    return {"available": True, "accepting": sorted(set(accepting))[:40],
            "rejecting": sorted(set(rejecting))[:40]}


def _usb_printer_interfaces(root="/sys/bus/usb/devices"):
    """Find standard USB printer-class interfaces without changing device state."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return {"available": False, "interfaces": []}
    found = []
    for name in names:
        if ":" not in name:
            continue
        class_code = _read_sysfs(os.path.join(root, name, "bInterfaceClass"))
        if class_code.lower() != "07":
            continue
        driver_link = os.path.join(root, name, "driver")
        driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else None
        found.append({"interface": name, "driver": driver})
    return {"available": True, "interfaces": found[:20]}


def _read_sysfs(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            return stream.read(32).strip()
    except OSError:
        return ""


def print_service_state():
    """Local CUPS system service status only; never discover printers or print."""
    return _service("cups.service")


def _printers():
    service = print_service_state()
    scheduler = _run(["lpstat", "-r"], timeout=5)
    queues = _run(["lpstat", "-p", "-d"], timeout=6)
    queue_detail = _run(["lpstat", "-p", "-l"], timeout=6)
    jobs = _run(["lpstat", "-o"], timeout=6)
    devices = _run(["lpinfo", "-v"], timeout=8)
    models = _run(["lpinfo", "-m"], timeout=8)
    queue_lines = [line.strip()[:240] for line in queues["stdout"].splitlines()
                   if line.strip() and line.strip() != "no system default destination"][:40]
    job_lines = [line.strip()[:240] for line in jobs["stdout"].splitlines() if line.strip()][:30]
    # "network ipp" is only a way to connect, and serial and parallel ports are always listed: a printer has an address.
    device_lines = [line.strip()[:240] for line in devices["stdout"].splitlines()
                    if "://" in line and not line.split()[-1].startswith(("serial:", "parallel:"))][:30]
    queue_issues = _printer_queue_issues(queue_detail)
    disabled_queues = []
    for line in queue_detail["stdout"].splitlines():
        fields = line.split()
        if queue_detail["returncode"] == 0 and fields and fields[0] == "printer" and (
                (len(fields) >= 3 and fields[2] == "disabled") or
                (len(fields) >= 4 and fields[2] == "is" and fields[3] == "disabled")):
            name = fields[1]
            if len(name) <= 127 and name and all(char in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-" for char in name):
                disabled_queues.append(name)
    driverless_supported = any("everywhere" in line.lower() or "driverless" in line.lower()
                               for line in models["stdout"].splitlines())
    scheduler_ready = scheduler["returncode"] == 0 and "is running" in scheduler["stdout"].lower()  # not “scheduler is not running”
    accepting = _run(["lpstat", "-a"], timeout=6) if scheduler_ready else {"returncode": None, "stdout": ""}
    if "no destinations added" in accepting.get("stderr", "").lower():
        accepting = {"returncode": 0, "stdout": ""}  # no printer yet is no fault
    acceptance = _printer_acceptance(accepting)
    usb_printer = _usb_printer_interfaces()
    usb_uri_detected = any(line.strip().split()[-1].lower().startswith("usb://")
                           for line in device_lines if line.strip())
    return {"service": service, "scheduler_ready": scheduler_ready, "scheduler_detail":
            (scheduler["stdout"] or scheduler["stderr"] or "CUPS scheduler status unavailable.")[:300],
            "queues": queue_lines, "queue_issues": queue_issues, "disabled_queues": sorted(set(disabled_queues))[:20],
            "accepting_queues": acceptance["accepting"], "rejecting_queues": acceptance["rejecting"],
            "acceptance_scan_available": acceptance["available"],
            "usb_uri_detected": usb_uri_detected,
            "usb_printer_scan_available": usb_printer["available"],
            "usb_printer_interfaces": usb_printer["interfaces"],
            "driverless_supported": driverless_supported,
            "driverless_scan_available": models["returncode"] == 0,
            "pending_jobs": job_lines, "devices": device_lines,
            "device_scan_available": devices["returncode"] == 0,
            "setup_available": bool(shutil.which("system-config-printer")),
            "repair": "device-doctor-cups-start" if service in ("inactive", "failed") else None}


def _bluetooth_device_states(paired_output, connected_output):
    """Classify known paired devices using BlueZ's read-only connected-device listing."""
    connected_ids = set()
    if isinstance(connected_output, dict) and connected_output.get("returncode") == 0:
        for line in connected_output.get("stdout", "").splitlines():
            fields = line.strip().split()
            if len(fields) >= 2 and re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", fields[1]):
                connected_ids.add(fields[1].upper())
    if (not isinstance(paired_output, dict) or paired_output.get("returncode") != 0 or
            not isinstance(connected_output, dict) or connected_output.get("returncode") != 0):
        return {"available": False, "devices": [], "connected": [], "disconnected": []}
    devices, seen = [], set()
    for line in paired_output.get("stdout", "").splitlines():
        fields = line.strip().split()
        if len(fields) < 3 or fields[0].lower() != "device":
            continue
        address = fields[1].upper()
        if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address) or address in seen:
            continue
        seen.add(address)
        name = " ".join(fields[2:])[:100]
        devices.append({"address": address, "name": name,
                        "state": "connected" if address in connected_ids else "paired_not_connected"})
    devices.sort(key=lambda item: (item["state"], item["name"].casefold(), item["address"]))
    return {"available": True, "devices": devices[:30],
            "connected": [item["address"] for item in devices if item["state"] == "connected"],
            "disconnected": [item["address"] for item in devices if item["state"] == "paired_not_connected"]}


def _bluetooth_adapter_inventory(root="/sys/class/bluetooth"):
    """Read Bluetooth controller driver identity; firmware state remains unconfirmed."""
    try:
        names = sorted(name for name in os.listdir(root) if re.fullmatch(r"hci[0-9]+", name))
    except FileNotFoundError: names = []  # the folder is only there once an adapter was found
    except OSError:
        return {"available": False, "adapters": []}
    adapters = []
    for name in names[:16]:
        device_path = os.path.realpath(os.path.join(root, name, "device"))
        driver_path = os.path.join(device_path, "driver")
        driver = os.path.basename(os.path.realpath(driver_path)) if os.path.islink(driver_path) else None
        module_path = os.path.join(driver_path, "module")
        module = os.path.basename(os.path.realpath(module_path)) if os.path.islink(module_path) else None
        identity = {"vendor_id": None, "device_id": None, "manufacturer": None, "product": None}
        parent = device_path
        for _ in range(6):
            for key, filenames in (("vendor_id", ("idVendor", "vendor")), ("device_id", ("idProduct", "device")),
                                   ("manufacturer", ("manufacturer",)), ("product", ("product",))):
                identity[key] = next((value[:120] for value in (_read_sysfs(os.path.join(parent, name))
                                                                for name in filenames) if value), None)
            if identity["vendor_id"]:
                break  # further up is the USB controller, which is another device
            next_parent = os.path.dirname(parent)
            if next_parent == parent:
                break
            parent = next_parent
        adapters.append({"controller": name, "driver": driver, "module": module,
                         "module_loaded": bool(module and os.path.isdir("/sys/module/" + module)),
                         **identity, "firmware_status": "unknown"})
    return {"available": True, "adapters": adapters}


def _bluetooth():
    service = _service("bluetooth.service")
    # Without its service, bluetoothctl waits for it until the time is up, every time.
    ask = (lambda *words: _run(["bluetoothctl", *words], timeout=5)) if service == "active" else (
        lambda *words: {"returncode": None, "stdout": "", "stderr": "The Bluetooth service is not running."})
    show, listed = ask("show"), ask("list")
    inventory = _bluetooth_adapter_inventory()
    # The service only starts when there is an adapter
    startable = service in ("inactive", "failed") and inventory["available"]
    rfkill = _run(["rfkill", "list", "bluetooth"], timeout=4)
    details = show["stdout"]
    controller = any(line.strip().startswith("Controller ") for line in listed["stdout"].splitlines())
    powered = next((line.split(":", 1)[1].strip().lower() for line in details.splitlines()
                    if line.strip().startswith("Powered:") and ":" in line), "unknown")
    soft_state = next((line.split(":", 1)[1].strip().lower() for line in rfkill["stdout"].splitlines()
                       if line.strip().lower().startswith("soft blocked:") and ":" in line), "unknown")
    hard_state = next((line.split(":", 1)[1].strip().lower() for line in rfkill["stdout"].splitlines()
                       if line.strip().lower().startswith("hard blocked:") and ":" in line), "unknown")
    discoverable = next((line.split(":", 1)[1].strip().lower() for line in details.splitlines()
                         if line.strip().startswith("Discoverable:") and ":" in line), "unknown")
    pairable = next((line.split(":", 1)[1].strip().lower() for line in details.splitlines()
                     if line.strip().startswith("Pairable:") and ":" in line), "unknown")
    paired, connected = ask("devices", "Paired"), ask("devices", "Connected")
    paired_lines = [line.strip()[:200] for line in paired["stdout"].splitlines() if line.strip()][:30]
    connection_health = _bluetooth_device_states(paired, connected)
    return {"service": service, "controller_detected": controller, "powered": powered, "discoverable": discoverable, "pairable": pairable,
            "hard_blocked": hard_state == "yes" if hard_state in ("yes", "no") and rfkill["returncode"] == 0 else None,
            "settings_available": bool(shutil.which("kcmshell6") or shutil.which("systemsettings")),
            "soft_blocked": soft_state == "yes" if soft_state in ("yes", "no") and rfkill["returncode"] == 0 else None,
            "rfkill_available": rfkill["returncode"] == 0,
            "adapter_detail": (details or listed["stdout"] or show["stderr"] or "No Bluetooth controller information returned.")[:500],
            "paired_devices": paired_lines, "connected_devices": connection_health["connected"],
            "paired_device_states": connection_health["devices"],
            "connection_scan_available": connection_health["available"],
            "paired_not_connected": connection_health["disconnected"],
            "adapter_inventory_available": inventory["available"], "adapters": inventory["adapters"],
            "service_repair": "device-doctor-bluetooth-start" if startable else None,
            "repair": "device-doctor-bluetooth-start" if startable else None,
            "radio_repair": ("device-doctor-bluetooth-unblock" if soft_state == "yes" else
                             "device-doctor-bluetooth-power" if controller and powered == "no" and soft_state == "no" else None)}




def bluetooth_pairing_guidance(bluetooth_status):
    """Explain pairing and connection recovery; pairing itself stays in KDE settings."""
    status = bluetooth_status if isinstance(bluetooth_status, dict) else {}
    lines = ["BLUETOOTH CONNECTION ASSISTANT", ""]
    if status.get("service") != "active" and status.get("adapter_inventory_available") is False:
        lines.append("1. This computer reports no Bluetooth adapter. If it has one, check the wireless switch or key, airplane mode and the BIOS/UEFI setting; otherwise a USB Bluetooth adapter adds it.")
    elif status.get("service") != "active":
        lines.append("1. The Bluetooth service is not active. Choose “Start Bluetooth” in Device Doctor, then check again.")
    elif not status.get("controller_detected"):
        lines.append("1. No Bluetooth controller was detected. Check the adapter connection, USB port, airplane-mode switch and firmware support.")
    elif status.get("hard_blocked"):
        lines.append("1. The adapter is blocked by a physical switch or firmware setting. Paksa cannot override a hardware block; check the laptop switch, function key or firmware settings.")
    elif status.get("soft_blocked"):
        lines.append("1. Bluetooth is software-blocked. Choose “Turn on Bluetooth” in Device Doctor, then check again.")
    elif status.get("powered") == "no":
        lines.append("1. The adapter is powered off. Choose “Turn on Bluetooth” in Device Doctor, then check again.")
    else:
        lines.append("1. The Bluetooth service and adapter appear available.")
    adapters = status.get("adapters", []) if isinstance(status.get("adapters", []), list) else []
    if status.get("adapter_inventory_available"):
        lines += ["", "ADAPTER / DRIVER TROUBLESHOOTING"]
        if not adapters:
            lines.append("  No HCI adapter was exposed in Bluetooth sysfs. This can indicate a disabled adapter, missing driver, firmware initialization failure or unsupported hardware; it is not enough to identify which.")
            lines.append("  Check the physical switch/function key, USB connection, BIOS/UEFI wireless setting and the exact adapter model.")
            lines.append("  Firmware: not verified because no controller is exposed; this alone does not prove firmware is missing.")
        for adapter in adapters[:8]:
            controller_name = adapter.get("controller", "Bluetooth controller")
            driver = adapter.get("driver")
            module = adapter.get("module")
            if not driver:
                lines.append("  {} has no kernel driver bound.".format(controller_name))
                lines.append("  Record its hardware IDs and check the distribution's signed driver packages and hardware support list. Do not install a random driver or download firmware from an untrusted site.")
            else:
                lines.append("  {} is bound to driver {}.".format(controller_name, driver))
                if module and adapter.get("module_loaded") is False:
                    lines.append("  Its module {} is not confirmed loaded; re-run diagnostics and review kernel messages for the exact adapter.".format(module))
                elif module:
                    lines.append("  Kernel module {} is reported loaded.".format(module))
            if adapter.get("vendor_id") or adapter.get("device_id"):
                lines.append("  Hardware IDs: {}:{}".format(adapter.get("vendor_id") or "unknown", adapter.get("device_id") or "unknown"))
            lines.append("  Firmware: not verified by this check. Review kernel logs for a specific firmware filename/error before installing any firmware package.")
    elif status.get("controller_detected"):
        lines += ["", "ADAPTER / DRIVER TROUBLESHOOTING",
                  "  BlueZ sees a controller, but the kernel adapter inventory is unavailable. Driver and firmware status cannot be confirmed; check system diagnostics and kernel messages."]
    lines.append("  Use only signed packages from the configured distribution repositories or the adapter manufacturer's official support channel.")
    lines.append("  Paksa does not unload/load drivers, change kernel settings, install firmware or override hardware blocks.")
    lines += ["", "2. Put the accessory into its manufacturer-defined pairing mode. Keep it close to the computer and disconnect it from other hosts if it refuses a new pairing.",
              "3. Open Bluetooth Settings, select the exact device name, and review any displayed PIN/passkey on both devices. Accept only a pairing request you initiated for a device you recognize.",
              "4. After pairing, select Connect in Bluetooth Settings. If it was already paired, remove the stale pairing only after confirming the device identity, then retry pairing.",
              "5. If it appears but will not connect, charge it, move it closer, turn Bluetooth off and on on the accessory, and retry. Re-run Device Doctor to compare service, radio and connection status.",
              "", "Privacy and safety: Paksa does not scan continuously, pair devices, accept PINs, trust devices, connect/disconnect devices or remove existing pairings. Pairing and trust decisions remain in KDE Bluetooth Settings."]
    if status.get("pairable") == "no":
        lines.append("   The adapter currently reports Pairable: no. Check its Bluetooth settings before starting a new pairing.")
    if status.get("discoverable") == "no":
        lines.append("   The computer is not currently discoverable. This is normal for many setups; enable discoverability temporarily in Bluetooth Settings only if the accessory requires it.")
    return "\n".join(lines)


def launch_bluetooth_settings():
    """Open the fixed KDE Bluetooth settings module; never run user-provided commands."""
    candidates = (("kcmshell6", ["kcm_bluetooth"]), ("systemsettings", ["kcm_bluetooth"]))
    for program, arguments in candidates:
        executable = shutil.which(program)
        if not executable or not os.path.isabs(executable) or not os.access(executable, os.X_OK):
            continue
        try:
            subprocess.Popen([executable, *arguments], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, start_new_session=True)
        except OSError:
            continue
        return {"started": True, "reason": "KDE Bluetooth Settings opened."}
    return {"started": False, "reason": "KDE Bluetooth Settings is not installed or available."}

def printer_setup_guidance(printer_status):
    """Return user-facing, non-destructive setup guidance from the current printer report."""
    if not isinstance(printer_status, dict):
        printer_status = {}
    lines = ["PRINTER SETUP ASSISTANT", "",
             "1. Power on the printer and connect USB, or connect it to the same trusted local network as this computer."]
    if printer_status.get("service") != "active" or not printer_status.get("scheduler_ready"):
        lines += ["", "2. The CUPS print service is not ready. Return to Device Doctor and start the print service with administrator approval before adding a printer."]
    else:
        lines += ["", "2. Choose Add Printer in the printer setup window. Select the discovered USB printer or network printer."]
    devices = printer_status.get("devices", [])
    transports = set()
    for line in devices if isinstance(devices, list) else []:
        if isinstance(line, str) and ":" in line:
            uri = line.strip().split()[-1]
            scheme = uri.split(":", 1)[0].strip().lower()
            if scheme in ("usb", "ipp", "ipps", "dnssd", "socket", "lpd", "hp"):
                transports.add(scheme)
    if transports:
        labels = {"usb": "USB", "ipp": "IPP", "ipps": "secure IPP", "dnssd": "Bonjour/mDNS discovery",
                  "socket": "JetDirect/port 9100", "lpd": "LPD", "hp": "HP"}
        lines.append("   Discovered connection types: " + ", ".join(labels[item] for item in sorted(transports)) + ".")
    else:
        lines.append("   No printer connection was discovered yet. Check the USB cable, printer power, Wi-Fi/Ethernet and local network.")
    lines += ["", "3. For a compatible network printer, prefer driverless IPP Everywhere or AirPrint. This avoids downloading a separate vendor driver."]
    if not printer_status.get("driverless_supported"):
        lines.append("   Driverless support was not confirmed on this computer. If needed, choose the exact printer model and use a driver from Ubuntu's signed repositories or the manufacturer's official support site.")
    lines += ["", "4. Finish setup, then print a test page from the printer's properties. Keep the printer and computer on the same network for network printing.",
              "", "Safety: Paksa does not download or execute third-party drivers, change firewall rules, or add a printer silently. The desktop printer setup application performs the interactive setup."]
    return "\n".join(lines)


def launch_printer_setup():
    """Open the packaged printer setup GUI with fixed arguments and no shell."""
    executable = shutil.which("system-config-printer")
    if not executable or not os.path.isabs(executable) or not os.access(executable, os.X_OK):
        return {"started": False, "reason": "Printer Setup is not installed or is not executable."}
    try:
        subprocess.Popen([executable], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
    except OSError as exc:
        return {"started": False, "reason": type(exc).__name__}
    return {"started": True, "reason": "Printer Setup opened."}


def _usb_scanner_interfaces(root="/sys/bus/usb/devices"):
    """Find standard USB imaging-class interfaces without changing device state."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return {"available": False, "interfaces": []}
    found = []
    for name in names:
        if ":" not in name:
            continue
        class_code = _read_sysfs(os.path.join(root, name, "bInterfaceClass"))
        if class_code.lower() != "06":
            continue
        subclass = _read_sysfs(os.path.join(root, name, "bInterfaceSubClass"))
        protocol = _read_sysfs(os.path.join(root, name, "bInterfaceProtocol"))
        driver_link = os.path.join(root, name, "driver")
        driver = os.path.basename(os.path.realpath(driver_link)) if os.path.islink(driver_link) else None
        found.append({"interface": name, "subclass": subclass or None,
                      "protocol": protocol or None, "driver": driver})
    return {"available": True, "interfaces": found[:20]}


def _sane_backend_inventory(config_path="/etc/sane.d/dll.conf", config_folder="/etc/sane.d/dll.d"):
    """Report installed SANE backend libraries and configured backend names, read-only."""
    patterns = ("/usr/lib/sane/libsane-*.so*", "/usr/lib/*/sane/libsane-*.so*",
                "/usr/local/lib/sane/libsane-*.so*", "/usr/local/lib/*/sane/libsane-*.so*")
    installed = set()
    for pattern in patterns:
        for path in glob.glob(pattern)[:200]:
            match = re.search(r"libsane-([A-Za-z0-9_-]+)\.so(?:\..*)?$", os.path.basename(path))
            if match:
                installed.add(match.group(1))
    enabled = []
    config_available = False
    # Packages such as sane-airscan (network scanners) have a file of their own in dll.d
    for path in [config_path, *sorted(glob.glob(os.path.join(config_folder, "*")))[:50]]:
        try:
            with open(path, encoding="utf-8", errors="replace") as stream:
                config_available = True
                for raw in stream:
                    name = raw.split("#", 1)[0].strip()
                    if name and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) and name not in enabled:
                        enabled.append(name)
        except OSError:
            continue
    return {"config_available": config_available,
            "enabled_backends": enabled[:100],
            "installed_backends": sorted(installed)[:100]}


def _scanners():
    """Bounded SANE discovery; never opens, modifies or transmits scanner documents."""
    scanimage = shutil.which("scanimage")
    finder = shutil.which("sane-find-scanner")
    listed = _run([scanimage, "-L"], timeout=12) if scanimage else {
        "returncode": None, "stdout": "", "stderr": "scanimage is not installed"}
    usb = _run([finder, "-q"], timeout=8) if finder else {
        "returncode": None, "stdout": "", "stderr": "sane-find-scanner is not installed"}
    devices = [line.strip()[:300] for line in listed["stdout"].splitlines()
               if line.strip().lower().startswith("device ")][:20]
    usb_devices = [line.strip()[:300] for line in usb["stdout"].splitlines()
                   if line.strip().lower().startswith("found ")][:20]
    usb_interfaces = _usb_scanner_interfaces()
    backends = _sane_backend_inventory()
    return {"backend_inventory": backends,
            "scanimage_available": bool(scanimage), "usb_probe_available": bool(finder),
            "scanimage_checked": listed["returncode"] == 0,
            "usb_probe_checked": usb["returncode"] == 0,
            "devices": devices, "usb_devices": usb_devices,
            "usb_interface_scan_available": usb_interfaces["available"],
            "usb_scanner_interfaces": usb_interfaces["interfaces"],
            "scan_app_available": bool(shutil.which("skanlite")),
            "network_backend_available": "airscan" in backends["installed_backends"]}


def scanner_setup_guidance(scanner_status):
    """Explain safe USB/network scanner setup and verification."""
    if not isinstance(scanner_status, dict):
        scanner_status = {}
    lines = ["SCANNER SETUP ASSISTANT", "",
             "1. Power on the scanner or multifunction printer."]
    if scanner_status.get("devices"):
        lines.append("   SANE has discovered scanner device entries on this computer.")
    elif scanner_status.get("usb_devices"):
        lines.append("   A USB scanner was seen by the hardware probe, but no usable scanner backend is listed yet.")
    else:
        lines.append("   No usable scanner was discovered. Check the USB cable, power, Wi-Fi/Ethernet and that the scanner is on the same trusted local network.")
    backend_inventory = scanner_status.get("backend_inventory", {})
    if isinstance(backend_inventory, dict):
        installed = backend_inventory.get("installed_backends", [])
        enabled = backend_inventory.get("enabled_backends", [])
        if installed:
            lines.append("   Installed SANE backends: " + ", ".join(installed[:20]) + ".")
        else:
            lines.append("   No SANE backend libraries were found in standard library locations, or the inventory is unavailable.")
        if backend_inventory.get("config_available"):
            lines.append("   Enabled backends in dll.conf: " + (", ".join(enabled[:20]) if enabled else "none listed") + ".")
        else:
            lines.append("   SANE backend configuration (dll.conf) could not be read; enabled state is unknown.")
    interfaces = scanner_status.get("usb_scanner_interfaces", [])
    if scanner_status.get("usb_interface_scan_available") and interfaces:
        lines.append("   USB imaging-class interface(s) detected: " + ", ".join(
            "{} (driver: {})".format(item.get("interface", "unknown"), item.get("driver") or "not bound")
            for item in interfaces[:8] if isinstance(item, dict)) + ".")
        if not scanner_status.get("usb_devices") and not scanner_status.get("devices"):
            lines.append("   USB hardware is visible, but SANE has not exposed a usable scanner. Check backend support and device permissions; a USB interface alone does not prove scanner compatibility.")
    elif scanner_status.get("usb_interface_scan_available") and not scanner_status.get("usb_devices"):
        lines.append("   No standard USB imaging-class interface was found. This does not rule out vendor-specific USB protocols or network-only scanners.")
    lines += ["", "2. For USB, connect the scanner directly and retry detection. For network scanners, keep the scanner and computer on the same trusted local network and enable the scanner's network scanning feature.",
              "3. Prefer a driverless eSCL/AirScan or supported SANE backend when available. Otherwise install only a backend from Ubuntu's signed repositories or the scanner manufacturer's official support site.",
              "4. Open the scanning application, select the detected device, preview one page, then save a test scan.",
              "", "Safety: diagnostics only list scanner discovery information. Paksa does not access documents, start scans, upload images, install vendor drivers or change firewall rules."]
    if not scanner_status.get("scan_app_available"):
        lines.append("   Skanlite is not available in this installation. Use the desktop application catalogue or System Settings to install it.")
    return "\n".join(lines)


def launch_scanner_app():
    """Open the packaged Skanlite UI without shell execution or document arguments."""
    executable = shutil.which("skanlite")
    if not executable or not os.path.isabs(executable) or not os.access(executable, os.X_OK):
        return {"started": False, "reason": "Skanlite is not installed or is not executable."}
    try:
        subprocess.Popen([executable], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
    except OSError as exc:
        return {"started": False, "reason": type(exc).__name__}
    return {"started": True, "reason": "Skanlite opened."}

def diagnose_devices():
    """Collect bounded, local device status. Does not pair, scan, restart or alter devices."""
    # At the same time: looking for network printers and scanners takes many seconds each
    with ThreadPoolExecutor(3) as pool:
        parts = {name: pool.submit(check) for name, check in (("printers", _printers), ("bluetooth", _bluetooth), ("scanners", _scanners))}
        return {name: part.result() for name, part in parts.items()}



def verify_repair(kind, result, action=None, queue_name=None):
    """Verify a device repair from fresh read-only observations, never command exit status alone."""
    if not isinstance(result, dict):
        return False
    printers = result.get("printers", {})
    bluetooth = result.get("bluetooth", {})
    if not isinstance(printers, dict) or not isinstance(bluetooth, dict):
        return False
    if kind == "cups":
        return printers.get("service") == "active" and printers.get("scheduler_ready") is True
    if kind == "bluetooth":
        return bluetooth.get("service") == "active"
    if kind == "bluetooth_radio":
        if action == "device-doctor-bluetooth-unblock":
            return bluetooth.get("rfkill_available") is True and bluetooth.get("soft_blocked") is False
        if action == "device-doctor-bluetooth-power":
            return (bluetooth.get("rfkill_available") is True and
                    bluetooth.get("controller_detected") is True and
                    bluetooth.get("powered") == "yes")
        return False
    if kind == "queue":
        disabled = printers.get("disabled_queues")
        # A print system that does not answer lists no disabled queue either: the queue must be seen.
        return (isinstance(queue_name, str) and bool(queue_name) and printers.get("scheduler_ready") is True and
                any(line.split()[:2] == ["printer", queue_name] for line in printers.get("queues") or []) and
                isinstance(disabled, list) and queue_name not in disabled)
    return False

def format_device_diagnostics(result):
    printers, bluetooth = result.get("printers", {}), result.get("bluetooth", {})
    lines = ["PAKSA OS — DEVICE DOCTOR", "", "PRINTERS"]
    lines.append("  CUPS service: " + str(printers.get("service", "unknown")).upper())
    lines.append("  Scheduler: " + ("READY" if printers.get("scheduler_ready") else "NOT READY / UNKNOWN"))
    lines.append("  " + str(printers.get("scheduler_detail", "")))
    lines.append("  Printer Setup application: " + ("available" if printers.get("setup_available") else "not installed / unavailable"))
    lines.append("  Configured printers:")
    lines.extend("    " + item for item in printers.get("queues", []) if item)
    if not printers.get("queues"): lines.append("    No printer queue details returned. Add or check printers in System Settings → Printers.")
    lines.append("  Discovered printer connections:")
    lines.extend("    " + item for item in printers.get("devices", []) if item)
    if not printers.get("devices"): lines.append("    No discovery results. Check printer power, USB cable, Wi-Fi and local network.")
    if printers.get("usb_uri_detected"):
        if printers.get("usb_printer_scan_available") and printers.get("usb_printer_interfaces"):
            lines.append("  USB printer-class interfaces: " + str(len(printers["usb_printer_interfaces"])) + " detected")
            for item in printers["usb_printer_interfaces"][:8]:
                lines.append("    {} · driver: {}".format(item["interface"], item.get("driver") or "not bound"))
        elif printers.get("usb_printer_scan_available"):
            lines.append("  USB printer connection advertised by CUPS, but no standard USB printer-class interface was found.")
            lines.append("    This is not conclusive: some vendor printers use a proprietary USB interface or user-space backend.")
        else:
            lines.append("  USB printer interface scan unavailable; physical USB presence could not be checked.")
    lines.append("  Driverless IPP support: " + ("available" if printers.get("driverless_supported") else "not confirmed"))
    if not printers.get("driverless_supported"):
        lines.append("    For network printers, check whether the printer supports IPP Everywhere/AirPrint and is on the same network.")
    queue_issues = printers.get("queue_issues", [])
    actionable_issues = [item for item in queue_issues if item.get("issue")]
    if actionable_issues:
        lines.append("  Printer queue health:")
        for item in actionable_issues[:12]:
            lines.append("    {} · {} · {}".format(item.get("queue", "queue"), item.get("issue", "issue"), item.get("guidance", "Review printer status.")))
    if printers.get("disabled_queues"):
        lines.append("  Disabled queues: " + ", ".join(printers["disabled_queues"]))
        lines.append("    Paksa can offer to re-enable a selected queue; this does not clear pending jobs.")
    if printers.get("acceptance_scan_available"):
        lines.append("  Accepting print jobs: " + (", ".join(printers.get("accepting_queues", [])) or "none reported"))
        if printers.get("rejecting_queues"):
            lines.append("  Rejecting print jobs: " + ", ".join(printers["rejecting_queues"]))
            lines.append("    These queues will refuse new jobs. Check printer state and queue policy before resuming them.")
    else:
        lines.append("  Print-job acceptance state: unavailable; CUPS did not return a complete acceptance report.")
    lines.append("  Pending print jobs: " + str(len(printers.get("pending_jobs", []))))
    lines.extend("    " + item for item in printers.get("pending_jobs", [])[:8])
    if printers.get("repair"): lines.append("  Suggested safe repair: start the CUPS service (does not clear print jobs).")
    elif printers.get("pending_jobs"): lines.append("  Some jobs are queued. Review them in Print Manager; Paksa will not delete jobs automatically.")
    scanners = result.get("scanners", {})
    lines += ["", "SCANNERS",
              "  SANE discovery: " + ("available" if scanners.get("scanimage_available") else "scanimage utility unavailable"),
              "  Scanner application: " + ("Skanlite available" if scanners.get("scan_app_available") else "Skanlite unavailable"),
              "  Detected SANE devices: " + str(len(scanners.get("devices", [])))]
    lines.extend("    " + item for item in scanners.get("devices", []))
    lines.append("  USB scanner hardware matches: " + str(len(scanners.get("usb_devices", []))))
    lines.extend("    " + item for item in scanners.get("usb_devices", []))
    if not scanners.get("devices") and scanners.get("usb_devices"):
        lines.append("  USB hardware is visible but no usable SANE device is listed. Check backend/permissions.")
    elif not scanners.get("devices"):
        lines.append("  No scanner found. Check power, USB cable, network connection and scanner compatibility.")
    lines += ["", "BLUETOOTH", "  Service: " + str(bluetooth.get("service", "unknown")).upper(),
              "  Adapter detected: " + ("yes" if bluetooth.get("controller_detected") else "no / unavailable"),
              "  Radio powered: " + str(bluetooth.get("powered", "unknown")),
              "  Software blocked: " + ("yes" if bluetooth.get("soft_blocked") else "no / unknown"),
              "  " + str(bluetooth.get("adapter_detail", ""))]
    lines.append("  Kernel adapter and driver inventory:")
    if not bluetooth.get("adapter_inventory_available"):
        lines.append("    This computer reports no Bluetooth adapter.")
    elif not bluetooth.get("adapters"):
        lines.append("    No HCI controller entries found in sysfs.")
    for adapter in bluetooth.get("adapters", [])[:8]:
        identity = " ".join(str(adapter[key]) for key in ("manufacturer", "product") if adapter.get(key))
        lines.append("    {} · {} · {}".format(adapter.get("controller", "hci"), identity or "identity unavailable",
                     "driver: " + (adapter.get("driver") or "not bound")))
        if adapter.get("module"):
            lines.append("      Kernel module {} loaded: {}".format(adapter["module"], "yes" if adapter.get("module_loaded") else "no / unknown"))
        if adapter.get("vendor_id") or adapter.get("device_id"):
            lines.append("      Hardware IDs: {}:{}".format(adapter.get("vendor_id") or "?", adapter.get("device_id") or "?"))
        lines.append("      Firmware status: unknown; missing sysfs clues do not prove firmware is absent.")
    lines.append("  Paired devices: " + str(len(bluetooth.get("paired_devices", []))))
    lines.extend("    " + item for item in bluetooth.get("paired_devices", []))
    if bluetooth.get("connection_scan_available"):
        states = bluetooth.get("paired_device_states", [])
        lines.append("  Paired-device connection health:")
        if states:
            for item in states[:12]:
                state = "CONNECTED" if item.get("state") == "connected" else "PAIRED · NOT CONNECTED"
                lines.append("    {} · {} · {}".format(item.get("name", "Unknown device"), item.get("address", ""), state))
            if bluetooth.get("paired_not_connected"):
                lines.append("    A paired device that is not connected is not necessarily faulty; it may be powered off or out of range.")
        else:
            lines.append("    No paired devices were reported.")
    else:
        lines.append("  Paired-device connection health: unavailable (BlueZ did not return a complete paired-device list).")
    if bluetooth.get("service_repair"): lines.append("  Suggested safe repair: start the Bluetooth service.")
    lines.append("  Discoverable: " + str(bluetooth.get("discoverable", "unknown")))
    lines.append("  Pairable: " + str(bluetooth.get("pairable", "unknown")))
    if bluetooth.get("hard_blocked"):
        lines.append("  Hardware/firmware radio block detected; use the physical switch or firmware controls.")
    if bluetooth.get("connected_devices"):
        lines.append("  Connected paired devices: " + str(len(bluetooth.get("connected_devices", []))))
    if bluetooth.get("powered") == "yes" and bluetooth.get("controller_detected"):
        lines.append("  Pairing and connection actions are available in KDE Bluetooth Settings; Paksa never pairs devices automatically.")
    if bluetooth.get("radio_repair") == "device-doctor-bluetooth-unblock":
        lines.append("  Bluetooth is software-blocked. An approved repair can remove the software block; hardware switches remain untouched.")
    elif bluetooth.get("radio_repair") == "device-doctor-bluetooth-power":
        lines.append("  The adapter is powered off. An approved repair can power on the Bluetooth adapter.")
    if bluetooth.get("paired_devices"):
        lines.append("  Paired devices currently connected: " + str(len(bluetooth.get("connected_devices", []))))
    elif not bluetooth.get("controller_detected"): lines.append("  Check the physical Bluetooth adapter, USB connection, airplane mode and hardware switch.")
    elif bluetooth.get("soft_blocked"): lines.append("  Bluetooth is blocked by a radio setting. Review the Bluetooth/airplane-mode controls.")
    elif bluetooth.get("powered") == "no": lines.append("  Turn on Bluetooth in the desktop quick settings, then retry pairing.")
    lines += ["", "SAFETY", "  Checks are read-only. Paksa never clears print queues, removes pairings, installs unverified drivers or changes radio state automatically.",
              "  Starting an inactive service requires administrator approval. Re-run diagnostics after a repair to verify the result."]
    return "\n".join(lines)
