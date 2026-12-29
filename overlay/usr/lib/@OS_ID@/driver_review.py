"""Read-only driver and firmware review, using existing hardware inventory."""
import concurrent.futures
import json
import os
import re
import subprocess

from hardware_diagnostics import pci_device_inventory, usb_inventory

PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]{0,127}(?::[a-z0-9-]{1,24})?")
DRIVER_QUERY = ("/usr/bin/ubuntu-drivers", "devices")
FIRMWARE_QUERY = ("/usr/bin/fwupdmgr", "get-devices", "--json")


def _run(args, timeout=25):
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, errors="replace", timeout=timeout,
                                env={**os.environ, "LC_ALL": "C"}, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    # Do not relay raw command output or stderr to UI/reports.
    return result.stdout if result.returncode == 0 and len(result.stdout) <= 2_000_000 else None


def _label(value, limit=120):
    return " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())[:limit] if isinstance(value, str) else ""


def parse_driver_choices(text):
    """Report the tool's recommendations, never infer a driver from a device name."""
    if not isinstance(text, str) or len(text) > 2_000_000:
        return None
    devices, block = [], None
    for line in text.splitlines():
        if re.fullmatch(r"==\s+/sys/[^\r\n]+\s+==", line.strip()):
            if block is not None and block["drivers"]:
                devices.append(block)
            block = {"vendor": "", "model": "", "drivers": []}
        elif block is not None:
            key, sep, value = line.strip().partition(":")
            if not sep:
                continue
            key = key.strip()
            if key in ("vendor", "model"):
                block[key] = _label(value)
            elif key == "driver":
                tokens = value.split()
                if tokens and PACKAGE.fullmatch(tokens[0]):
                    flags = tokens[1:]
                    if len(block["drivers"]) < 64 and not any(d["package"] == tokens[0] for d in block["drivers"]):
                        block["drivers"].append({"package": tokens[0], "recommended": "recommended" in flags,
                                                  "builtin": "builtin" in flags})
    if block is not None and block["drivers"]:
        devices.append(block)
    # Empty output is a legitimate no-candidates result. Unknown format is not.
    if text.strip() and not devices:
        return None
    return devices[:32]


def installed_status(packages):
    """Query only validated packages; a missing result remains unknown."""
    names = sorted({p for p in packages if isinstance(p, str) and PACKAGE.fullmatch(p)})[:64]
    if not names:
        return {}
    try:
        result = subprocess.run(("/usr/bin/dpkg-query", "-W", "-f=${binary:Package}\t${db:Status-Status}\n", "--", *names),
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                                timeout=8, check=False, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return {}
    statuses = {}
    if result.returncode not in (0, 1) or len(result.stdout) > 100000:
        return statuses
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) != 2 or not PACKAGE.fullmatch(fields[0]):
            continue
        name, state = fields
        if name in names or name.split(":")[0] in names:
            statuses[name] = state == "installed"
            if ":" in name and name.split(":")[0] in names and state == "installed":
                statuses[name.split(":")[0]] = True
    return statuses


def parse_firmware_devices(text):
    """Use only name/version/capability. Drop identifiers, GUIDs, serials and paths."""
    if not isinstance(text, str) or len(text) > 2_000_000:
        return None
    try:
        document = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(document, dict) or not isinstance(document.get("Devices"), list):
        return None
    found = []
    for item in document["Devices"][:64]:
        if not isinstance(item, dict) or not _label(item.get("Name")):
            continue
        flags = item.get("Flags")
        updatable = "updatable" in flags if isinstance(flags, list) else None
        found.append({"name": _label(item["Name"]), "version": _label(item.get("Version"), 80),
                      "updatable": updatable})
    return found


def collect_driver_review():
    """Reuse the PCI/USB collectors; no module loads, installs, firmware refresh or upload."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        pci = pool.submit(pci_device_inventory)
        usb = pool.submit(usb_inventory, resolve_alias=False)
        drivers = pool.submit(_run, DRIVER_QUERY)
        firmware = pool.submit(_run, FIRMWARE_QUERY)
        result = {"pci": pci.result(), "usb": usb.result(),
                  "choices": parse_driver_choices(drivers.result()), "firmware": parse_firmware_devices(firmware.result())}
    packages = [item["package"] for d in result["choices"] or [] for item in d["drivers"] if item["recommended"] and not item["builtin"]]
    result["installed"] = installed_status(packages)
    return result


def binding_summary(result):
    """Binding is evidence only, not a health verdict."""
    pci, usb = result.get("pci", {}), result.get("usb", {})
    pcis = pci.get("devices", []) if pci.get("available") else None
    interfaces = [i for d in usb.get("devices", []) for i in d.get("interfaces", [])] if usb.get("available") else None
    return {title: None if data is None else (len(data), sum(bool(item.get("driver")) for item in data))
            for title, data in (("PCI devices", pcis), ("USB interfaces", interfaces))}


def judge_driver_review(result):
    notes = []
    choices = result.get("choices")
    if choices is None:
        notes.append(("look", "Driver recommendations are unavailable.", "Review the native Additional Drivers tool; missing information does not mean a driver is missing.", "open:Hardware drivers"))
    elif any(item["recommended"] and not item["builtin"] and result["installed"].get(item["package"]) is not True
             for device in choices for item in device["drivers"]):
        notes.append(("look", "The distribution driver tool suggests packages to review.", "Review the exact device, installed driver, package source and Secure Boot compatibility in Additional Drivers.", "open:Hardware drivers"))
    else:
        notes.append(("good", "No additional unconfirmed recommended package was reported.", "This is not a guarantee that every device is fully supported."))
    if result.get("firmware") is None:
        notes.append(("look", "Firmware inventory is unavailable.", "Check manufacturer support or the native firmware tools. No firmware status is inferred."))
    return notes


def format_driver_review(result):
    lines = ["Paksa Intelligent Device Manager", "DEVICE AND DRIVER BINDING"]
    for title, count in binding_summary(result).items():
        lines.append("  " + title + ": " + ("unavailable" if count is None else f"{count[0]} reported; {count[1]} with a bound kernel driver"))
    lines += ["  Open Hardware Diagnostics for per-device and module details.", "", "DISTRIBUTION DRIVER RECOMMENDATIONS"]
    choices = result.get("choices")
    if choices is None:
        lines.append("  Ubuntu driver tool unavailable or output not understood.")
    elif not choices:
        lines.append("  No additional driver packages reported by the tool.")
    else:
        for device in choices:
            label = " ".join(x for x in (device["vendor"], device["model"]) if x) or "Detected device"
            lines.append("  " + label)
            for item in device["drivers"]:
                state = ("kernel built-in candidate" if item["builtin"] else
                         {True: "installed", False: "not installed", None: "installation not confirmed"}[result["installed"].get(item["package"])])
                lines.append(f"    {item['package']} — {'recommended by driver tool; ' if item['recommended'] else ''}{state}")
    lines += ["", "FIRMWARE INVENTORY (LOCAL)"]
    if result.get("firmware") is None:
        lines.append("  Firmware inventory unavailable; update status unknown.")
    elif not result["firmware"]:
        lines.append("  No firmware devices reported; this does not mean the computer has no firmware.")
    else:
        for item in result["firmware"]:
            support = {True:"update-capable reported",False:"update capability not reported",None:"capability unknown"}[item["updatable"]]
            lines.append(f"  {item['name']} · {item['version'] or 'version unknown'} · {support}")
    lines += ["", "SAFETY", "  This review installs nothing, loads no modules and does not refresh or flash firmware.",
              "  A package recommendation is not proof of compatibility or a trusted package source. Unbound devices are not automatically faulty.",
              "  Firmware update availability was not checked. Review native tools and vendor instructions before changing anything."]
    return "\n".join(lines)
