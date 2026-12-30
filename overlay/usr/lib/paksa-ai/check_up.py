"""“Why is my internet slow?” and “Check my computer”: Paksa AI looks for itself and answers in plain words.

Everything here only reads, on this computer. It changes nothing and uses no AI service."""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

LIBRARY = "/usr/lib/@OS_ID@"
OS_NAME = "@OS_NAME@"

# ---------- Which part does the question mean? ----------
THINGS = (
    ("network", r"internet|wi-?fi|wi fi|network|web ?sites?|web ?pages?|online"),
    ("printer", r"printers?|printing|print"),
    ("scanner", r"scanners?|scanning"),
    ("bluetooth", r"bluetooth"),
    ("input", r"keyboard|key ?board|mouse|touchpad|trackpad|trackball|touch ?screen"),
    ("camera", r"cameras?|webcams?"),
    ("sound", r"sound|audio|speakers?|headphones?|headset|microphone|mic"),
    ("screen", r"screen|monitor|display|projector"),
    ("battery", r"battery|charger|charging"),
    ("time", r"clock|(?:system|computer|laptop|pc) time|date and time|time sync|time synchronisation|time synchronization|ntp"),
    ("thermal", r"overheat(?:ing|s)?|fan|cooling|temperature|too hot"),
    ("sleep", r"suspend|sleep(?:ing)?|hibernate|hibernat(?:e|ing)|wake up|waking up|resum(?:e|es|ed|ing)"),
    ("app_crash", r"(?:applications?|apps?|programs?) (?:[a-z]+ ){0,3}(?:crash(?:es|ed|ing)?|clos(?:e|es|ed|ing))"),
    ("crash", r"crash(?:es|ed|ing)?|unexpected shutdown|blue screen|reboot(?:ed|s|ing)?|restart(?:ed|s|ing)?"),
    ("startup", r"start-?up|starting|starts?|boot|boots|booting"),
    ("usb_storage", r"usb drive|flash drive|memory stick|usb stick|external drive|removable drive"),
    ("usb_device", r"usb device|usb port|usb cable|usb connection|phone|mobile|android"),
    ("disk", r"disk|hard drive|drive|ssd|storage"),
    ("software", r"updates?|updating|packages?|installing"),
    ("app_permissions", r"flatpak(?: permissions?)?|app permissions?|application permissions?|permissions"),
    ("security", r"safe|secure|security|hacked|virus|viruses|malware"),
)
COMPUTER = r"computer|pc|laptop|system|everything|machine"
TROUBLE = (r"slow|slowly|crash(?:es|ed|ing)?|reboot(?:ed|s|ing)?|restart(?:ed|s|ing)?|shut down|shutdown|blue screen|not work(?:ing)?|(?:does|do|did|is|are|wo|ca)n['’]?t|cannot|can not|does not|do not|will not|broken|dead|stopped|problems?|trouble|wrong|fail(?:s|ed|ing)?|"
           r"no|not|incorrect|wrong|hang(?:s|ing)?|freez(?:es|ing)|stuck|lost|issues?|error|drains?|draining|flicker(?:s|ing)?|black|long|hot|overheat(?:ing|s)?|offline|disconnect(?:s|ed|ing)?")
CHECK = r"(?:please )?(?:check|check up|test|diagnose|troubleshoot|fix|repair|examine|look at)(?: up)?(?: on)?"
OTHER = (r"write|story|poem|essay|e-?mail|letter|translate|explain|code|python|script|function|mean|means|between|best|buy|recommend|price|film|movie|book|"
         r"screenshot|window|turn|open|find|sort|make|create|your|history|share")


def wanted_checks(text):
    """The parts to look at, or [] for anything that isn't clearly about this computer: that stays a question for the AI."""
    if not isinstance(text, str) or len(text) > 120: return []
    words = re.sub(r"\s+", " ", text.casefold()).strip(" .!?")
    if not words or len(words.split()) > 12: return []
    if re.search(r"\b(?:my |this |the )?(?:app|application|program)\b", words) and re.search(r"\b(?:won.t open|cannot open|can.t open|will not start|won.t start|does not start|fails to launch|will not launch|won.t launch|not launching)\b", words): return ["launcher"]
    if re.search(rf"\b(?:{OTHER})\b", words): return []
    has = lambda pattern: re.search(rf"\b(?:{pattern})\b", words)
    things = [name for name, pattern in THINGS if has(pattern)]
    if "app_crash" in things and "crash" in things: things.remove("crash")
    if "crash" in things and has("blue screen") and "screen" in things: things.remove("screen")
    if "app_crash" in things and re.match(r"(?:apps?|applications?|programs?) ", words): return ["app_crash"]
    if "usb_storage" in things and "disk" in things: things.remove("disk")
    if "usb_storage" in things and "usb_device" in things: things.remove("usb_device")
    if re.fullmatch(rf"{CHECK} (?:my |this |the |whole |entire )*(?:{COMPUTER})(?: for (?:problems|errors|faults))?|health check|check[ -]?up", words): return ["everything"]
    if re.fullmatch(rf"(?:is|are) (?:my |this |the )*(?:{COMPUTER}) (?:ok|okay|healthy|fine|all right|alright)|what(?:['’]?s| is) wrong with (?:my |this |the )*(?:{COMPUTER})", words): return ["everything"]
    named = next((n for n, pattern in THINGS if re.fullmatch(rf"{CHECK} (?:my |this |the )*(?:{pattern})(?: (?:connection|health|status|problems?|speed|sound|time|security))?", words)), None)
    if named: return [named]
    if re.fullmatch(rf"(?:am i|is (?:my |this |the )*(?:{COMPUTER})|are we|was i|has (?:my |this |the )*(?:{COMPUTER}) been) (?:safe|secure|hacked|protected)", words): return ["security"]
    mine = has(r"my|this|the|i|i['’]m|we") or re.match(r"(?:no|cannot|can['’]?t) ", words) or re.match(r"(?:why )?(?:is|does|are)\b", words)
    mine = mine or (len(words.split()) <= 5 and any(re.match(rf"(?:{pattern}|{COMPUTER})\b", words) for _, pattern in THINGS))  # "printer not working"
    if not mine or not (has(TROUBLE) or "app_crash" in things): return []
    if "startup" in things and not has(COMPUTER + "|start-?up|boot|boots|booting"): things.remove("startup")
    if "startup" in things and set(things) - {"startup"} and not has("start-?up|boot|boots|booting"): things.remove("startup")
    if things: return [t for t in things if t != "security"][:2] or ["security"]
    return ["speed"] if has(COMPUTER) and has("slow|slowly|hangs?|hanging|freezes|freezing|stuck|hot") else ["everything"] if has(COMPUTER) and has("problems?|wrong|trouble|issues?") else []


# ---------- What was found, in plain words ----------
# A check looks for itself, or judges the result that it is given. It gives a list of (level, what is the matter, what to do, repair). Level: "bad", "look" (worth a look) or "good".
# The repair is optional: a name from repair.py, or “open:” and a name from catalogue.py. Center shows it as a button.
NETWORK = {
    "network_manager_unavailable": ("The network service of this computer does not answer.", "Restart the computer. If it stays like this, ask whoever looks after this computer."),
    "hardware_radio_block": ("Wi-Fi is switched off with a button or key on this computer.", "Press the Wi-Fi or airplane key, or use the switch on the side of the laptop."),
    "software_radio_block": ("Wi-Fi is switched off.", "Say “turn on Wi-Fi”, or click the network icon at the bottom right.", "wifi-on"),
    "link_not_connected": ("This computer is not connected to any network.", "Click the network icon at the bottom right and choose your Wi-Fi, or check the network cable.", "open:Wi-Fi and network"),
    "no_global_address": ("It is connected, but the router gives this computer no address.", "Turn the router off, wait 30 seconds and turn it on again. At work, tell your network administrator.", "reconnect"),
    "no_default_route": ("It is connected, but the network shows no way to the internet.", "Disconnect and connect again. If that does not help, restart the router.", "reconnect"),
    "dns_failure": ("The internet itself works, but the names of websites can't be looked up.", "Restart the router. You can also turn on “Block dangerous sites” in Center → Security, which looks names up elsewhere. At work, ask first.", "reconnect"),
    "upstream_or_policy": ("Names can be looked up, but the internet can't be reached.", "In a hotel, café or office, open Firefox: there may be a sign-in page. Otherwise your internet provider may have a fault.", "reconnect"),
    "inconclusive": ("The internet can't be reached, and it isn't clear where it stops.", "See whether your phone has internet on the same Wi-Fi. If not, restart the router; if it does, disconnect this computer and connect it again.", "reconnect"),
}
SOUND = {
    "audio_services_unavailable": ("The sound service is not running.", "Open Daily jobs → Audio Diagnostics and choose the button that restarts sound.", "sound-restart"),
    "audio_server_unavailable": ("The sound service does not answer.", "Open Daily jobs → Audio Diagnostics and choose the button that restarts sound.", "sound-restart"),
    "no_output_device": ("No speakers or headphones were found.", "Check the plug or cable. With HDMI, turn the screen on first.", "open:Sound"),
    "default_output_missing": ("Sound goes to a device that is no longer there.", "Click the speaker icon at the bottom right and choose your speakers or headphones.", "open:Sound"),
    "output_muted": ("The sound is off or at zero.", "Say “unmute” or “volume up”, or click the speaker icon at the bottom right.", "unmute"),
    "no_input_device": ("Speakers work, but no microphone was found.", "Check its plug, and whether it has a mute switch.", "open:Sound"),
    "default_input_missing": ("The chosen microphone is no longer there.", "Click the speaker icon at the bottom right and choose another microphone.", "open:Sound"),
}
SCREEN = {
    "display_probe_unavailable": ("The screen settings could not be read.", "Sign out and in again, then ask once more."),
    "no_display_detected": ("No connected screen was reported.", "Check that the screen is on, its cable, and the input chosen on the screen itself.", "open:Screens"),
    "connected_display_disabled": ("A connected screen is turned off in the settings.", "Press the Windows key and P, or turn it on in System Settings → Display.", "open:Screens"),
    "gpu_driver_unbound": ("The graphics chip has no driver.", "Install all updates in Discover, then restart. Do not use driver scripts from websites.", "open:Hardware drivers"),
}


def _from(table, diagnosis, good):
    cause = diagnosis.get("cause")
    if cause in table: return [("bad", *table[cause])]
    return [("good", good, "")]


def check_network(result=None):
    from network_diagnostics import diagnose_network_path, run_diagnostics
    result = result or run_diagnostics(); found = _from(NETWORK, diagnose_network_path(result), "The internet works.")
    if found[0][0] == "bad" and result.get("networking", {}).get("repair") == "network-on": found = [("bad", "All networks are switched off on this computer.", "Turn them on again. Your Wi-Fi then connects by itself.", "network-on")]
    elif found[0][0] == "bad" and result.get("wifi_power", {}).get("repair") == "connectivity-wifi-on" and result.get("wifi_radio", {}).get("hard_blocked") is not True: found = [("bad", *NETWORK["software_radio_block"])]
    signals = [x["signal_dbm"] for x in result.get("wifi_link", {}).get("interfaces", []) if isinstance(x.get("signal_dbm"), (int, float))]
    if signals and max(signals) < -72: found.append(("look", "The Wi-Fi signal is weak. That makes the internet slow.", "Go closer to the router, take away what stands in between, or use a cable."))
    delay = result.get("gateway", {}).get("latency_ms")
    if isinstance(delay, (int, float)) and delay > 150: found.append(("look", f"Your router answers slowly ({round(delay)} ms).", "Many devices or a big download may be using it. Restart the router if it stays like this."))
    if found[0][0] == "good" and len(found) == 1: found[0] = ("good", "The internet works, and your router answers normally.", "If one website is slow, the fault is probably with that website.")
    return found


def check_printer(result=None):
    from device_doctor import _printers
    result = result or _printers()
    if result.get("service") != "active" or not result.get("scheduler_ready"):
        return [("bad", "The print service is not running.", "Open Daily jobs → Device Doctor and choose the button that starts it.", "printing-start")]
    queues = [line.split()[1] for line in result.get("queues") or [] if line.split()[:1] == ["printer"] and len(line.split()) > 1]
    if not queues:
        if result.get("usb_printer_interfaces") and result.get("device_scan_available") and not result.get("usb_uri_detected"):
            return [("look", "A USB printer interface is visible, but CUPS has not found a usable USB printer connection.",
                     "Check the USB cable and printer power, reconnect the cable, then check again. If it persists, install only a trusted distribution or manufacturer driver and review printer settings.",
                     "open:Add a printer")]
        if result.get("usb_uri_detected") or result.get("devices"):
            return [("look", "A printer connection is visible, but no printer queue has been configured.",
                     "Add the detected printer in System Settings → Printers. Prefer driverless IPP where the printer supports it.",
                     "open:Add a printer")]
        return [("look", "No printer has been added yet.", "Turn the printer on, check its USB or network connection, then add it.", "open:Add a printer")]
    queue_issues = {item.get("queue"): item for item in result.get("queue_issues") or []
                    if isinstance(item, dict) and isinstance(item.get("queue"), str)}
    found = []
    for name in queues:
        issue = queue_issues.get(name, {})
        cause = issue.get("issue")
        if cause and issue.get("guidance"):
            titles = {"paper_jam": "reports a paper jam", "paper_empty": "has run out of paper",
                      "cover_open": "has an open cover", "toner": "needs its toner checked",
                      "ink": "needs its ink checked", "printer_unreachable": "cannot be reached",
                      "print_pipeline": "has a driver or print-backend problem",
                      "queue_paused": "is paused"}
            found.append(("bad", f"The printer “{name}” {titles.get(cause, 'reports a problem')}.", issue["guidance"],
                          f"printer-on:{name}" if name in (result.get("disabled_queues") or []) else "open:Add a printer"))
        elif name in (result.get("disabled_queues") or []):
            found.append(("bad", f"The printer “{name}” is stopped.", "Check paper, ink and its cable or Wi-Fi. Then open Daily jobs → Device Doctor to turn it on again.", f"printer-on:{name}"))
        elif name in (result.get("rejecting_queues") or []):
            found.append(("bad", f"The printer “{name}” refuses new pages.", "Open System Settings → Printers and allow it to accept jobs.", "open:Add a printer"))
    waiting = len(result.get("pending_jobs") or [])
    if waiting: found.append(("look", f"{waiting} document{'s are' if waiting > 1 else ' is'} waiting to be printed.", "Check that the printer is on and has paper. You can cancel old ones in System Settings → Printers.", "open:Add a printer"))
    return found or [("good", f"Printing is ready: {', '.join(queues[:3])}.", "If nothing comes out, check that the printer is on, and its paper and ink.")]


def check_scanner(result=None):
    from device_doctor import _scanners
    result = result or _scanners()
    if result.get("devices"):
        return [("good", "A scanner is ready.", "")]
    usb_seen = bool(result.get("usb_devices") or result.get("usb_scanner_interfaces"))
    if usb_seen:
        return [("look", "USB scanner hardware is visible, but SANE has not found a usable scanner.",
                 "Check that the scanner is powered on and reconnect its cable. Then check for a supported SANE backend in Ubuntu's signed packages or the manufacturer's official Linux support. Do not install generic driver scripts.")]
    if not result.get("scanimage_available") or not result.get("scanimage_checked"):
        return [("look", "Scanner discovery could not be completed because the SANE scan utility is unavailable or did not respond.",
                 "Install or repair the distribution's SANE scanner packages, then run Device Doctor again. This check cannot yet confirm whether a scanner is connected.")]
    if not result.get("usb_probe_available") or not result.get("usb_probe_checked"):
        return [("look", "No usable scanner was listed, and the USB scanner probe is unavailable.",
                 "Check scanner power and its USB or network connection. A network scanner must be on the same trusted Wi-Fi or LAN. Run Device Doctor again after scanner discovery tools are available.")]
    return [("look", "No usable scanner was found on this computer.",
             "Turn the scanner on and check its cable or network connection. Keep a network scanner on the same trusted Wi-Fi or LAN, then run Device Doctor again.")]


def check_bluetooth(result=None):
    from device_doctor import _bluetooth
    result = result or _bluetooth()
    if result.get("adapter_inventory_available") and not result.get("adapters"): return [("look", "This computer has no Bluetooth.", "A small USB Bluetooth adapter adds it.")]
    if result.get("hard_blocked"): return [("bad", "Bluetooth is switched off with a key or switch.", "Press the airplane or Bluetooth key of this computer.")]
    if result.get("service") != "active": return [("bad", "The Bluetooth service is not running.", "Open Daily jobs → Device Doctor and choose the button that starts it.", "bluetooth-start")]
    if result.get("soft_blocked") or result.get("powered") == "no": return [("bad", "Bluetooth is off.", "Say “turn on Bluetooth”.", "bluetooth-on")]
    if result.get("paired_not_connected") and not result.get("connected_devices"):
        devices = [item for item in result.get("paired_device_states", [])
                   if item.get("state") == "paired_not_connected"
                   and re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", item.get("address", ""))]
        if devices:
            found = []
            for item in devices[:5]:
                name = re.sub(r"[^A-Za-z0-9 _.-]", "", item.get("name") or "Bluetooth device")[:48].strip() or "Bluetooth device"
                address = item["address"].replace(":", "_")
                action_id = "bluetooth-connect"
                action = action_id + ":" + address
                found.append(("look", f"{name} is paired but not connected.", "Make sure it is powered on and nearby. Connect only if you recognize this device.", action))
            return found
        return [("look", "Bluetooth is on, but none of your devices is connected.", "Turn the device on, bring it close, and click it under the Bluetooth icon at the bottom right.", "open:Bluetooth")]
    return [("good", "Bluetooth is on.", "")]


def check_input(result=None):
    from hardware_diagnostics import input_device_inventory
    result = result or input_device_inventory()
    if not result.get("available"):
        return [("look", "Keyboard and mouse detection is unavailable; input hardware could not be checked.",
                 "Reconnect the device and run Hardware Diagnostics again. Check the system input-device services if the inventory remains unavailable.")]
    devices = result.get("devices") or []
    if not devices:
        return [("look", "Linux has not reported any keyboard or pointing-device input nodes.",
                 "For USB devices, check the cable, receiver and another port. For wireless devices, check batteries and reconnect them. For a laptop touchpad, check its function key and desktop touchpad settings.")]
    kinds = {"keyboard": [], "keyboard-like": [], "mouse": [], "pointer-like": [], "touchpad": [], "touchscreen": [], "trackball": []}
    for item in devices:
        kind = item.get("kind")
        if kind in kinds:
            kinds[kind].append(item)
    found = []
    for kind, label in (("keyboard", "keyboard"), ("keyboard-like", "keyboard-like device"),
                        ("mouse", "mouse"), ("pointer-like", "pointing device"),
                        ("touchpad", "touchpad"), ("touchscreen", "touchscreen"),
                        ("trackball", "trackball")):
        for item in kinds[kind][:4]:
            if not item.get("node_present"):
                found.append(("look", f"{item.get('name') or label} is listed, but its input device node is missing.",
                              "Reconnect the device and check its driver and USB/Bluetooth connection in Hardware Diagnostics."))
            elif not item.get("readable"):
                found.append(("look", f"{item.get('name') or label} is present, but current-user access is restricted.",
                              "Check desktop input permissions and session policy. Do not change device permissions globally."))
    return found or [("good", "Keyboard and pointing-device input nodes are present.", "If a device still does not respond, check its batteries, physical switches and desktop input settings.")]


def check_sound(result=None):
    from audio_diagnostics import collect_audio, diagnose_audio
    return _from(SOUND, diagnose_audio(result or collect_audio()), "Sound is on, and speakers were found.")


def check_usb_device(result=None):
    from hardware_diagnostics import usb_inventory
    result = result or usb_inventory()
    if not result.get("available"):
        return [("look", "USB device detection is unavailable; the system inventory could not be read.",
                 "Check Hardware Diagnostics again. Do not install a driver until the exact device and model are identified.")]
    devices = result.get("devices") or []
    if not devices:
        return [("look", "No external USB devices were reported by the system.",
                 "Reconnect the device directly, try another port, and use a known data-capable cable. Some charging cables do not carry data.")]
    found = []
    for item in devices[:12]:
        name = " ".join(part for part in (item.get("manufacturer"), item.get("product")) if part) or "USB device"
        issues = {issue.get("code") for issue in item.get("issues", []) if isinstance(issue, dict)}
        if "usb_not_authorized" in issues:
            found.append(("look", f"{name} is blocked by the current USB authorization policy.",
                          "Review the device authorization policy with the system administrator. Do not bypass company or security policy."))
        if "usb_not_configured" in issues:
            found.append(("look", f"{name} is detected but has no active USB configuration.",
                          "Reconnect it directly to another USB port, check its power and cable, then run the check again."))
        if "usb_no_interfaces" in issues:
            found.append(("look", f"{name} is detected but exposes no USB interfaces.",
                          "Check the cable, port and device power. If it persists, test the device on another computer."))
    return found or [("good", f"USB device enumeration is working ({len(devices)} device{'s' if len(devices) != 1 else ''} detected).",
                      "If one device still does not work, check its application, device mode and exact model's supported Linux driver.")]


def check_camera(result=None):
    from hardware_diagnostics import camera_inventory
    result = result or camera_inventory()
    if not result.get("available"):
        return [("look", "Camera detection is unavailable; hardware presence could not be determined.",
                 "Check Hardware Diagnostics again after system updates. This check does not activate the camera.")]
    devices = result.get("devices") or []
    if not devices:
        return [("look", "No webcam or camera device node was reported.",
                 "Check the physical privacy shutter, camera function key, BIOS/UEFI camera setting and USB connection. Some virtual cameras may not appear here.")]
    found = []
    for item in devices[:8]:
        name = item.get("name") or item.get("node") or "Camera"
        if not item.get("node_present"):
            found.append(("look", f"{name} is listed, but its camera device node is missing.",
                          "Reconnect the camera and check its driver and USB connection in Hardware Diagnostics."))
        elif not item.get("readable"):
            found.append(("look", f"{name} is present, but current-user access is restricted.",
                          "Check application camera permissions and desktop privacy controls. Do not change device permissions globally."))
    return found or [("good", f"Camera hardware is visible ({len(devices)} device{'s' if len(devices) != 1 else ''}).",
                      "If an app cannot use it, check that app's camera permission and close other video-call apps.")]


def check_screen(result=None):
    from display_diagnostics import collect_display, diagnose_display
    return _from(SCREEN, diagnose_display(result or collect_display()), "A screen is connected and turned on.")


def check_thermal(result=None):
    from hardware_diagnostics import cooling_fan_inventory, temperatures
    result = result or {"temperatures": temperatures(), "cooling": cooling_fan_inventory()}
    readings = [item for item in result.get("temperatures", [])
                if isinstance(item.get("celsius"), (int, float))]
    cooling = result.get("cooling", {})
    fans = cooling.get("fans", []) if isinstance(cooling, dict) else []
    found = []
    for item in readings:
        value = item["celsius"]
        label = " ".join(str(part) for part in (item.get("device"), item.get("sensor")) if part) or "Temperature sensor"
        if value >= 95:
            found.append(("bad", f"{label} reports a very high temperature ({value:.1f} °C).",
                          "Save your work, stop demanding tasks and shut the computer down if the temperature remains high or it becomes unstable. Check vents and seek service."))
        elif value >= 85:
            found.append(("look", f"{label} reports a high temperature ({value:.1f} °C).",
                          "Check that vents are clear, use the computer on a hard surface and reduce demanding workloads."))
    for fan in fans:
        if fan.get("fault") is True:
            label = fan.get("label") or "Cooling fan"
            found.append(("bad", f"{label} reports a hardware fan fault.",
                          "Stop demanding workloads and arrange inspection using the manufacturer's service guidance. Do not open the power supply."))
    if found:
        return found[:8]
    if not readings and not fans:
        return [("look", "Temperature and fan telemetry are unavailable; cooling health could not be confirmed.",
                 "Some computers do not expose sensors to Linux. Check firmware or manufacturer diagnostics and watch for unusual heat, loud fan noise or unexpected shutdowns.")]
    if readings:
        peak = max(readings, key=lambda item: item["celsius"])
        return [("good", f"Reported temperatures are within the check-up alert range; highest reading is {peak['celsius']:.1f} °C.",
                 "Fan telemetry is observational only; zero RPM can be normal when a fan-stop mode is active.")]
    return [("look", "No readable temperature sensors were reported, but fan telemetry is available.",
             "Check firmware or manufacturer temperature diagnostics if the computer feels unusually hot.")]



def check_sleep(result=None):
    from sleep_diagnostics import collect_sleep, diagnose_sleep
    diagnosis = diagnose_sleep(result or collect_sleep())
    cause = diagnosis["cause"]
    if cause == "sleep_inhibited":
        return [("look", "An application or service may be preventing the computer from sleeping.",
                 diagnosis["detail"] + " Save work, close apps that may be keeping the computer awake, then check again. Paksa does not terminate them.")]
    if cause == "sleep_states_unavailable":
        return [("look", "The system did not report supported sleep states.",
                 diagnosis["detail"] + " Check firmware power settings, vendor updates and whether the system is running in a virtual machine.")]
    if cause == "memory_sleep_mode_unavailable":
        return [("look", "Suspend-to-RAM mode information is incomplete.",
                 diagnosis["detail"] + " Check firmware updates and the manufacturer's Linux support guidance.")]
    return [("good", "The kernel reports sleep support and no active inhibitor was detected.",
             "If the computer still fails to sleep or resume, check firmware updates and the system journal. This check does not test actual suspend or wake hardware.")]




def check_crash(result=None):
    from crash_diagnostics import collect_previous_boot, diagnose_previous_boot
    diagnosis = diagnose_previous_boot(result or collect_previous_boot())
    if diagnosis["cause"] == "history_unavailable":
        return [("look", "Previous-boot crash history is unavailable.",
                 diagnosis["detail"] + " Reproduce the problem and check again after confirming persistent journal storage is enabled.")]
    if diagnosis["cause"] == "kernel_fault_signatures":
        return [("look", item["detail"], "Back up important work. Check recent kernel, firmware and driver updates, and arrange hardware service if the problem repeats.")
                for item in diagnosis.get("categories", [])[:5]]
    return [("good", "No recognised previous-boot kernel failure signature was found.",
             "This does not prove the shutdown was normal. Application crashes and sudden power loss may not leave a kernel journal record.")]




def check_application_crashes(result=None):
    from application_crash_diagnostics import collect_application_crashes, diagnose_application_crashes
    diagnosis = diagnose_application_crashes(result or collect_application_crashes())
    if diagnosis["cause"] == "history_unavailable":
        return [("look", "Application crash history is unavailable.",
                 diagnosis["detail"] + " Re-run after confirming the system coredump service is available.")]
    if diagnosis["cause"] == "application_crashes":
        return [("look", "“{}” has {} recorded crash{} in the last seven days.".format(
                    item["application"], item["crashes"], "es" if item["crashes"] != 1 else ""),
                 "Update the application from a trusted source, check its settings and extensions, and review its application-specific logs. Back up unsaved work.")
                for item in diagnosis["applications"][:8]]
    return [("good", "No recent application core-dump records were found.",
             "Apps that close without producing a core dump are not covered by this check.")]


def check_launchers(result=None):
    from launcher_diagnostics import collect_launcher_health, diagnose_launcher_health
    diagnosis = diagnose_launcher_health(result or collect_launcher_health())
    if diagnosis["cause"] == "inventory_unavailable":
        return [("look", "Desktop application launchers could not be checked.",
                 diagnosis["detail"] + " Check that the application directories are accessible.")]
    if diagnosis["cause"] == "missing_launcher_target":
        return [("look", "The launcher for “{}” points to an executable that is missing or unavailable.".format(
                    item["name"]),
                 "Reinstall or repair that application using Discover or its trusted publisher. Do not download replacement executables from unknown sites.")
                for item in diagnosis["issues"][:8]]
    return [("good", "No missing executable targets were found in the inspected application launchers.",
             "This checks launcher metadata only; it does not test whether every application can actually start.")]


def check_app_permissions(result=None):
    from flatpak_permissions import collect_flatpak_permissions, diagnose_flatpak_permissions
    diagnosis = diagnose_flatpak_permissions(result or collect_flatpak_permissions())
    if diagnosis["cause"] == "unavailable":
        return [("look", "Flatpak application permissions could not be inspected.",
                 "Check that Flatpak is installed and its application metadata is accessible. This is not proof that installed apps have safe permissions.")]
    if diagnosis["cause"] == "broad_permissions":
        labels = {"broad_filesystem": "broad filesystem access", "all_devices": "access to all device classes",
                  "system_bus": "system D-Bus access", "session_bus": "session D-Bus access"}
        found = []
        for app in diagnosis["apps"]:
            categories = [labels[x] for x in app.get("findings", []) if x in labels]
            if categories:
                app_id = re.sub(r"[^A-Za-z0-9_.-]", "", app.get("id", ""))[:100]
                found.append(("look", f"Flatpak app {app_id} requests " + ", ".join(categories) + ".",
                              "Review this app's publisher, purpose and permissions in System Settings → App Permissions. Broad access may be intentional; do not revoke permissions without checking what the app needs."))
        return found[:8]
    if diagnosis["unavailable"]:
        return [("look", f"No broad permissions were flagged among {diagnosis['checked']} inspected Flatpak apps, but {diagnosis['unavailable']} permission record(s) could not be read.",
                 "Review unavailable apps manually in System Settings → App Permissions.")]
    return [("good", f"No broad permission categories were flagged in {diagnosis['checked']} inspected Flatpak apps.",
             "This is a screening check, not a security certification. Review app permissions when installing or updating software.")]


def check_time(result=None):
    """Read system clock synchronisation state without changing time or timezone."""
    if result is None:
        try:
            completed = subprocess.run(
                ["timedatectl", "show", "--property=NTPSynchronized", "--property=NTP",
                 "--property=CanNTP", "--property=Timezone"],
                capture_output=True, text=True, timeout=3, check=False)
            if completed.returncode != 0:
                result = {"available": False}
            else:
                values = {}
                for line in completed.stdout.splitlines():
                    if "=" in line:
                        key, value = line.split("=", 1)
                        values[key] = value.strip()
                result = {"available": True, **values}
        except (OSError, subprocess.TimeoutExpired):
            result = {"available": False}
    if not result.get("available"):
        return [("look", "System time synchronisation status is unavailable.",
                 "Check that systemd time-status tools are installed and the system time service is accessible.")]
    if result.get("CanNTP") == "no":
        return [("look", "This system does not report network time synchronisation as available.",
                 "Check network access and system time-service support. On managed computers, ask the administrator before changing time policy.")]
    if result.get("NTP") == "no":
        return [("look", "Automatic network time synchronisation is disabled.",
                 "Review Date & Time settings. Do not change time-service policy on a managed computer without approval.")]
    if result.get("NTPSynchronized") == "no":
        return [("look", "The system clock is not currently confirmed as synchronised.",
                 "Check internet connectivity and Date & Time settings, then run the check again. Certificate errors may persist until the clock is correct.")]
    return [("good", "The system reports that its clock is synchronised.",
             "This check verifies the time-service status; it does not independently validate the clock against an external trusted time source.") ]

def check_battery(result=None):
    from power_diagnostics import collect_power
    result, found = result or collect_power(), []
    for battery in result.get("batteries") or []:
        health, charge = battery.get("health_percent"), battery.get("capacity_percent")
        if isinstance(health, (int, float)) and health < 80:
            found.append(("bad" if health < 60 else "look", f"The battery is worn: it holds about {round(health)}% of what it held when new.", "It will run shorter. " + ("Have it replaced soon." if health < 60 else "This is normal after some years.")))
        if isinstance(charge, int) and charge < 20 and result.get("ac_online") is not True: found.append(("look", f"The battery is nearly empty ({charge}%).", "Connect the charger."))
        if result.get("ac_online") is True and battery.get("status") == "Discharging": found.append(("look", "The charger is connected, but the battery is still going down.", "Use the charger that came with the computer: another may be too weak."))
    return found or [("good", "The battery is in good shape." if result.get("batteries") else "This computer has no battery.", "")]


def check_startup(result=None):
    from startup_diagnostics import collect_startup
    result = collect_startup() if result is None else result; found = []; seconds = result.get("boot_duration_seconds")
    failed = result.get("system_failed_units") or []
    if failed: found.append(("bad", f"{len(failed)} part{'s' if len(failed) > 1 else ''} of the system did not start: {', '.join(failed[:4])}.", "Open Secure Startup Repair to review eligible services. Other failures need individual investigation.", "open:Secure Startup Repair"))
    if result.get("fstab_check") == "issues": found.append(("look", "A disk in the list of disks to open at start-up has a problem.", "Open Daily jobs → Startup Diagnostics for details."))
    if isinstance(seconds, (int, float)) and seconds > 60: found.append(("look", f"The last start took {round(seconds)} seconds.", "Open Daily jobs → Performance to see which apps start by themselves, and turn off what you don't need.", "open:Apps that start by themselves"))
    if result.get("user_failed_units"):
        found.append(("look", "Some services in your current session failed.", "Open Startup Diagnostics to review them.", "open:Secure Startup Repair"))
    if result.get("system_failed_units") is None or result.get("fstab_check") not in ("passed", "issues") or result.get("user_failed_units") is None:
        found.append(("look", "Some startup checks are unavailable.", "Review the available evidence before making changes.", "open:Secure Startup Repair"))
    return found or [("good", f"No common startup issue was reported.{f' Startup took {round(seconds)} seconds.' if isinstance(seconds, (int, float)) else ''}", "")]


def _root_inode_usage(path="/"):
    """Return root filesystem inode usage, or None when the filesystem does not expose it."""
    try:
        stats = os.statvfs(path)
        total, free = stats.f_files, stats.f_ffree
        if not isinstance(total, int) or not isinstance(free, int) or total <= 0 or not 0 <= free <= total:
            return None
        return {"total": total, "free": free, "used_percent": 100 * (total - free) / total}
    except OSError:
        return None


def check_disk(health=None, inode_usage=None):
    from hardware_diagnostics import disk_health
    from performance import snapshot
    found, space = [], snapshot()["disk"]
    for disk in (health or disk_health()).get("devices") or []:
        if disk.get("status") == "warning": found.append(("bad", f"The disk {str(disk.get('detail') or disk.get('device')).split(' · ')[0]} reports that it is failing.", "Back up your files today (Center → Back up my files), then have the disk replaced.", "open:Back up my files"))
    free = space["free"] / space["total"] if space.get("total") else 1
    if free < .10: found.append(("bad" if free < .05 else "look", f"Only {space['free'] / 1e9:.1f} GB is free.", "Open Daily jobs → Storage Analyzer to see what takes the space, and empty the Trash.", "clean-up"))
    inode_usage = _root_inode_usage() if inode_usage is None else inode_usage
    if isinstance(inode_usage, dict) and isinstance(inode_usage.get("used_percent"), (int, float)):
        used = inode_usage["used_percent"]
        if 0 <= used <= 100 and used >= 99:
            found.append(("bad", "The root filesystem has almost no free file entries (inodes). New files may fail even though disk space remains.",
                          "Use Storage Analyzer to locate directories containing very large numbers of small files. Review before deleting anything; do not remove system files."))
        elif 0 <= used <= 100 and used >= 95:
            found.append(("look", "The root filesystem is running low on free file entries (inodes).",
                          "Review directories containing many small files in Storage Analyzer. Check what they are before removing anything."))
    return found or [("good", f"No disk reports a fault, and {space['free'] / 1e9:.0f} GB is free.", "")]


def check_usb_storage(result=None):
    from hardware_diagnostics import removable_storage_inventory
    result = result or removable_storage_inventory()
    if not result.get("available"):
        return [("look", "USB storage detection is unavailable, so the drive state could not be checked.",
                 "Reconnect the drive and run Hardware Diagnostics. If it remains unavailable, check that the system's block-device tools are installed.")]
    devices = result.get("devices") or []
    if not devices:
        return [("look", "No USB or removable storage device is currently visible.",
                 "Reconnect the drive directly, try another USB port or cable, and check whether it appears in Hardware Diagnostics → Removable Storage.")]
    found = []
    for item in devices[:8]:
        label = item.get("label") or item.get("model") or item.get("path") or "Removable drive"
        if item.get("read_only"):
            found.append(("look", f"{label} reports read-only status.",
                          "Check the drive's physical lock switch and any system or device write-protection policy. Copy important readable files before further troubleshooting."))
        if not item.get("filesystem"):
            found.append(("look", f"{label} has no filesystem reported.",
                          "Do not format it if it may contain files. Check the partition and filesystem with a trusted disk utility, and back up recoverable data first."))
        elif not item.get("mountpoints"):
            found.append(("look", f"{label} is detected but is not mounted.",
                          "Open the file manager and select the drive. If it fails, inspect the filesystem and system logs before attempting repair."))
    return found or [("good", f"Removable storage is detected and mounted ({len(devices)} device{'s' if len(devices) != 1 else ''}).", "")]


def check_speed():
    from performance import cpu_percent, process_usage, snapshot
    before = snapshot(); time.sleep(2); now = snapshot(); found = []
    memory, busy = now["memory"], cpu_percent(before["cpu"], now["cpu"])
    programs = process_usage(before, now); total = memory.get("total", 0)
    if total and memory.get("available", 0) / total < .10:
        largest = max(programs, key=lambda p: p.get("rss", 0), default={}).get("name")
        found.append(("bad", "The memory is nearly full." + (f" “{largest}” uses the most." if largest else ""), "Close apps and browser tabs that you don't need.", "open:What makes the computer busy"))
    heavy = max(programs, key=lambda p: p.get("cpu_percent", 0), default={})
    if heavy.get("cpu_percent", 0) >= 40: found.append(("look", f"“{heavy.get('name')}” keeps the computer busy ({round(heavy['cpu_percent'])}% of its power).", "If you aren't using it, close it.", "open:What makes the computer busy"))
    elif busy >= 85: found.append(("look", f"The computer is very busy ({round(busy)}%).", "Wait a moment: updates or a virus scan may be running."))
    found += [f for f in check_disk() if f[0] != "good"]
    return found or [("good", f"The computer has room to work: {round(busy)}% busy, {memory.get('available', 0) / 1e9:.1f} GB of memory free.", "If one app is slow, close it and open it again.")]


def check_software(result=None):
    from package_diagnostics import collect_package_health, diagnose_package_health
    bad = [f for f in diagnose_package_health(result or collect_package_health()) if f.get("level") == "warning"]
    if bad: return [("bad", "Installing or updating apps was interrupted, or something is missing.", "Restart the computer and open Discover → Updates. Details: Daily jobs → Software Diagnostics.", "packages")]
    return [("good", "Installed software is in order.", "")]


CHECKS = {"network": ("Internet", check_network), "security": ("Security", None), "speed": ("Speed", check_speed), "disk": ("Disk", check_disk), "startup": ("Start-up", check_startup),
          "software": ("Apps and updates", check_software), "app_permissions": ("App permissions", check_app_permissions), "sound": ("Sound", check_sound), "screen": ("Screen", check_screen), "battery": ("Battery", check_battery), "time": ("Clock and time", check_time),
          "printer": ("Printer", check_printer), "bluetooth": ("Bluetooth", check_bluetooth), "scanner": ("Scanner", check_scanner), "usb_storage": ("USB storage", check_usb_storage), "input": ("Keyboard and mouse", check_input), "camera": ("Camera", check_camera), "usb_device": ("USB devices", check_usb_device), "thermal": ("Cooling and temperature", check_thermal), "sleep": ("Sleep and wake", check_sleep), "crash": ("Crashes and unexpected restarts", check_crash), "app_crash": ("Application crashes", check_application_crashes), "launcher": ("Application launchers", check_launchers)}
OPTIONAL = {"printer", "bluetooth", "scanner", "usb_storage", "input", "camera", "usb_device", "thermal", "sleep", "crash", "app_crash", "launcher", "app_permissions"}  # not having one is nothing to report in a check of everything


def look(names, security):
    """Runs the checks at the same time. One that fails must not hide the others."""
    if LIBRARY not in sys.path: sys.path.append(LIBRARY)
    def one(name):
        try: return (security if name == "security" else CHECKS[name][1])()
        except Exception as error: return [("look", f"This could not be checked ({type(error).__name__}).", "")]
    with ThreadPoolExecutor(4) as pool: return dict(zip(names, pool.map(one, names)))


def answer(wanted, security):
    """The answer as text. security: a function that gives the findings about protection, as it needs Paksa AI's own checks."""
    everything = wanted == ["everything"]
    results = look(list(CHECKS) if everything else wanted, security)
    lines, fine = [], []
    for name, found in results.items():
        label = CHECKS[name][0]
        trouble = [f for f in found if f[0] == "bad" or (f[0] == "look" and not (everything and name in OPTIONAL and re.match(r"No |This computer has no", f[1])))]
        if everything and not trouble: fine.append(label); continue
        for level, what, todo, *_ in sorted(trouble or found, key=lambda f: ("bad", "look", "good").index(f[0])):
            lines.append(f"{'✗' if level == 'bad' else '!' if level == 'look' else '✓'} {label}: {what}" + (f"\n   → {todo}" if todo else ""))
    if everything:
        start = f"I checked {len(results)} parts of this computer. " + (f"{len(lines)} thing{'s need' if len(lines) != 1 else ' needs'} attention:" if lines else "Everything looks fine.")
        lines = [start, *lines] + (["✓ Fine: " + ", ".join(fine) + "."] if fine and len(lines) else [])
    return "\n\n".join(lines) + "\n\nChecked on this computer. Nothing was changed, and no AI service saw it."
