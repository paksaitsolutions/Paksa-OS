"""Evidence-based, read-only diagnosis mapping for Device Doctor.

This module turns existing observations into stable diagnosis records. It never
executes repairs or infers success from a proposed action.
"""


def _check(check_id, status, evidence):
    return {"id": check_id, "status": status, "evidence": evidence}


def diagnose_device_status(result):
    """Return bounded structured checks and ranked diagnoses from Device Doctor data."""
    if not isinstance(result, dict):
        result = {}
    checks, diagnoses = [], []

    printers = result.get("printers")
    printers = printers if isinstance(printers, dict) else {}
    service = printers.get("service")
    scheduler = printers.get("scheduler_ready")
    if service in ("active", "inactive", "failed"):
        checks.append(_check("printer_service", "pass" if service == "active" else "fail",
                             "CUPS service state: " + service))
    else:
        checks.append(_check("printer_service", "unavailable", "CUPS service state unavailable"))
    if scheduler is True:
        checks.append(_check("printer_scheduler", "pass", "CUPS scheduler reports ready"))
    elif scheduler is False:
        checks.append(_check("printer_scheduler", "fail", "CUPS scheduler did not report ready"))
    else:
        checks.append(_check("printer_scheduler", "unavailable", "Scheduler state unavailable"))

    if service in ("inactive", "failed") or scheduler is False:
        evidence = ["printer_service"] if service in ("inactive", "failed") else []
        if scheduler is False:
            evidence.append("printer_scheduler")
        diagnoses.append({"id": "printer_service_unavailable", "device": "printer",
                          "confidence": "high" if service in ("inactive", "failed") else "medium",
                          "evidence": evidence,
                          "explanation": "The print service or scheduler is not ready. Existing print jobs are not changed."})

    disabled = printers.get("disabled_queues")
    if isinstance(disabled, list) and disabled:
        safe_names = [name for name in disabled if isinstance(name, str) and
                      name and len(name) <= 127 and all(c.isalnum() or c in "_.-" for c in name)]
        if safe_names:
            checks.append(_check("printer_queue_state", "fail",
                                 "Disabled queues: " + ", ".join(safe_names[:10])))
            diagnoses.append({"id": "printer_queue_disabled", "device": "printer",
                              "confidence": "high", "evidence": ["printer_queue_state"],
                              "explanation": "One or more printer queues are disabled. Review the printer condition before re-enabling a selected queue."})
    elif isinstance(disabled, list):
        checks.append(_check("printer_queue_state", "pass", "No disabled printer queues were reported"))
    else:
        checks.append(_check("printer_queue_state", "unavailable", "Queue state unavailable"))

    rejecting = printers.get("rejecting_queues")
    if isinstance(rejecting, list) and rejecting:
        names = [name for name in rejecting if isinstance(name, str) and name and
                 len(name) <= 127 and all(c.isalnum() or c in "_.-" for c in name)]
        if names:
            checks.append(_check("printer_acceptance", "fail",
                                 "Queues refusing new jobs: " + ", ".join(names[:10])))
            diagnoses.append({"id": "printer_rejecting_jobs", "device": "printer",
                              "confidence": "high", "evidence": ["printer_acceptance"],
                              "explanation": "The listed queues are refusing new print jobs. Review queue policy and printer status before changing it."})
    elif printers.get("acceptance_scan_available") is True:
        checks.append(_check("printer_acceptance", "pass", "No queue refusing new jobs was reported"))
    else:
        checks.append(_check("printer_acceptance", "unavailable", "Print-job acceptance state unavailable"))

    bluetooth = result.get("bluetooth")
    bluetooth = bluetooth if isinstance(bluetooth, dict) else {}
    bt_service = bluetooth.get("service")
    if bt_service in ("active", "inactive", "failed"):
        checks.append(_check("bluetooth_service", "pass" if bt_service == "active" else "fail",
                             "Bluetooth service state: " + bt_service))
        if bt_service in ("inactive", "failed") and bluetooth.get("controller_detected") is True:
            diagnoses.append({"id": "bluetooth_service_unavailable", "device": "bluetooth",
                              "confidence": "high", "evidence": ["bluetooth_service"],
                              "explanation": "A Bluetooth adapter is detected, but the Bluetooth service is not running."})
    else:
        checks.append(_check("bluetooth_service", "unavailable", "Bluetooth service state unavailable"))

    if bluetooth.get("rfkill_available") is True and bluetooth.get("soft_blocked") is True:
        checks.append(_check("bluetooth_radio", "fail", "Bluetooth radio is software-blocked"))
        diagnoses.append({"id": "bluetooth_radio_blocked", "device": "bluetooth",
                          "confidence": "high", "evidence": ["bluetooth_radio"],
                          "explanation": "The Bluetooth radio is blocked by a software switch."})
    elif bluetooth.get("rfkill_available") is True and bluetooth.get("soft_blocked") is False:
        checks.append(_check("bluetooth_radio", "pass", "Bluetooth radio is not software-blocked"))
    else:
        checks.append(_check("bluetooth_radio", "unavailable", "Radio block state unavailable"))

    if bluetooth.get("controller_detected") is True and bluetooth.get("powered") == "no":
        checks.append(_check("bluetooth_power", "fail", "Bluetooth controller is powered off"))
        diagnoses.append({"id": "bluetooth_adapter_powered_off", "device": "bluetooth",
                          "confidence": "high", "evidence": ["bluetooth_power"],
                          "explanation": "A Bluetooth controller is present but powered off."})
    elif bluetooth.get("controller_detected") is True and bluetooth.get("powered") == "yes":
        checks.append(_check("bluetooth_power", "pass", "Bluetooth controller reports powered on"))
    else:
        checks.append(_check("bluetooth_power", "unavailable", "Controller power state unavailable"))

    scanners = result.get("scanners")
    scanners = scanners if isinstance(scanners, dict) else {}
    usb_devices = scanners.get("usb_devices")
    sane_devices = scanners.get("devices")
    if isinstance(usb_devices, list) and isinstance(sane_devices, list):
        if usb_devices and not sane_devices:
            checks.append(_check("scanner_backend", "warn", "USB scanner hardware is visible, but SANE exposes no usable device"))
            diagnoses.append({"id": "scanner_backend_unavailable", "device": "scanner",
                              "confidence": "medium", "evidence": ["scanner_backend"],
                              "explanation": "USB scanner hardware is visible, but no usable SANE scanner is listed. A compatible backend or permission may be missing."})
        elif sane_devices:
            checks.append(_check("scanner_backend", "pass", "SANE reports one or more scanner devices"))
        else:
            checks.append(_check("scanner_backend", "unavailable", "No scanner was discovered; compatibility is not established"))
    else:
        checks.append(_check("scanner_backend", "unavailable", "Scanner discovery data unavailable"))

    return {"checks": checks, "diagnoses": diagnoses}
