"""Read-only printer and Bluetooth diagnostics with explicit, narrow repairs."""
import os
import shutil
import subprocess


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


def _printers():
    service = _service("cups.service")
    scheduler = _run(["lpstat", "-r"], timeout=5)
    queues = _run(["lpstat", "-p", "-d"], timeout=6)
    queue_detail = _run(["lpstat", "-p", "-l"], timeout=6)
    jobs = _run(["lpstat", "-o"], timeout=6)
    devices = _run(["lpinfo", "-v"], timeout=8)
    models = _run(["lpinfo", "-m"], timeout=8)
    queue_lines = [line.strip()[:240] for line in queues["stdout"].splitlines() if line.strip()][:40]
    job_lines = [line.strip()[:240] for line in jobs["stdout"].splitlines() if line.strip()][:30]
    device_lines = [line.strip()[:240] for line in devices["stdout"].splitlines() if line.strip()][:30]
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
    scheduler_ready = scheduler["returncode"] == 0 and "running" in scheduler["stdout"].lower()
    return {"service": service, "scheduler_ready": scheduler_ready, "scheduler_detail":
            (scheduler["stdout"] or scheduler["stderr"] or "CUPS scheduler status unavailable.")[:300],
            "queues": queue_lines, "disabled_queues": sorted(set(disabled_queues))[:20],
            "driverless_supported": driverless_supported,
            "driverless_scan_available": models["returncode"] == 0,
            "pending_jobs": job_lines, "devices": device_lines,
            "device_scan_available": devices["returncode"] == 0,
            "setup_available": bool(shutil.which("system-config-printer")),
            "repair": "device-doctor-cups-start" if service in ("inactive", "failed") else None}


def _bluetooth():
    service = _service("bluetooth.service")
    show = _run(["bluetoothctl", "show"], timeout=5)
    listed = _run(["bluetoothctl", "list"], timeout=5)
    rfkill = _run(["rfkill", "list", "bluetooth"], timeout=4)
    details = show["stdout"]
    controller = any(line.strip().startswith("Controller ") for line in listed["stdout"].splitlines())
    powered = next((line.split(":", 1)[1].strip().lower() for line in details.splitlines()
                    if line.strip().startswith("Powered:") and ":" in line), "unknown")
    soft_state = next((line.split(":", 1)[1].strip().lower() for line in rfkill["stdout"].splitlines()
                       if line.strip().lower().startswith("soft blocked:") and ":" in line), "unknown")
    soft_blocked = soft_state == "yes"
    paired = _run(["bluetoothctl", "devices", "Paired"], timeout=5)
    connected = _run(["bluetoothctl", "devices", "Connected"], timeout=5)
    paired_lines = [line.strip()[:200] for line in paired["stdout"].splitlines() if line.strip()][:30]
    connected_ids = {line.split()[1].upper() for line in connected["stdout"].splitlines()
                     if len(line.split()) >= 2 and len(line.split()[1]) == 17}
    paired_ids = {line.split()[1].upper() for line in paired_lines if len(line.split()) >= 2 and len(line.split()[1]) == 17}
    return {"service": service, "controller_detected": controller, "powered": powered,
            "soft_blocked": soft_state == "yes" if soft_state in ("yes", "no") and rfkill["returncode"] == 0 else None,
            "rfkill_available": rfkill["returncode"] == 0,
            "adapter_detail": (details or listed["stdout"] or show["stderr"] or "No Bluetooth controller information returned.")[:500],
            "paired_devices": paired_lines, "connected_devices": sorted(paired_ids & connected_ids),
            "service_repair": "device-doctor-bluetooth-start" if service in ("inactive", "failed") else None,
            "repair": "device-doctor-bluetooth-start" if service in ("inactive", "failed") else None,
            "radio_repair": ("device-doctor-bluetooth-unblock" if soft_state == "yes" else
                             "device-doctor-bluetooth-power" if controller and powered == "no" and soft_state == "no" else None)}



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

def diagnose_devices():
    """Collect bounded, local device status. Does not pair, scan, restart or alter devices."""
    return {"printers": _printers(), "bluetooth": _bluetooth()}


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
    lines.append("  Driverless IPP support: " + ("available" if printers.get("driverless_supported") else "not confirmed"))
    if not printers.get("driverless_supported"):
        lines.append("    For network printers, check whether the printer supports IPP Everywhere/AirPrint and is on the same network.")
    if printers.get("disabled_queues"):
        lines.append("  Disabled queues: " + ", ".join(printers["disabled_queues"]))
        lines.append("    Paksa can offer to re-enable a selected queue; this does not clear pending jobs.")
    lines.append("  Pending print jobs: " + str(len(printers.get("pending_jobs", []))))
    lines.extend("    " + item for item in printers.get("pending_jobs", [])[:8])
    if printers.get("repair"): lines.append("  Suggested safe repair: start the CUPS service (does not clear print jobs).")
    elif printers.get("pending_jobs"): lines.append("  Some jobs are queued. Review them in Print Manager; Paksa will not delete jobs automatically.")
    lines += ["", "BLUETOOTH", "  Service: " + str(bluetooth.get("service", "unknown")).upper(),
              "  Adapter detected: " + ("yes" if bluetooth.get("controller_detected") else "no / unavailable"),
              "  Radio powered: " + str(bluetooth.get("powered", "unknown")),
              "  Software blocked: " + ("yes" if bluetooth.get("soft_blocked") else "no / unknown"),
              "  " + str(bluetooth.get("adapter_detail", ""))]
    lines.append("  Paired devices: " + str(len(bluetooth.get("paired_devices", []))))
    lines.extend("    " + item for item in bluetooth.get("paired_devices", []))
    if bluetooth.get("service_repair"): lines.append("  Suggested safe repair: start the Bluetooth service.")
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
