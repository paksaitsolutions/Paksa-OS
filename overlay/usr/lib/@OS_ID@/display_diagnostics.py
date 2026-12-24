"""Read-only display, monitor and graphics-driver diagnostics for Paksa OS."""
import os
import re
import shutil
import subprocess


def _run(args, timeout=5):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False,
                                env={**os.environ, "LC_ALL": "C"})
        return {"returncode": result.returncode, "stdout": result.stdout[:24000],
                "stderr": result.stderr[:1600]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": None, "stdout": "", "stderr": type(exc).__name__}


def _parse_kscreen(text):
    monitors = []
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        match = re.match(r"Output:\s+\d+\s+([A-Za-z0-9_.:-]{1,80})\s+(enabled|disabled)\s+(connected|disconnected)\b", line, re.I)
        if match:
            if current:
                monitors.append(current)
            current = {"name": match.group(1), "enabled": match.group(2).lower() == "enabled",
                       "connected": match.group(3).lower() == "connected",
                       "resolution": None, "position": None, "refresh_hz": None}
            continue
        if current is None:
            continue
        geometry = re.search(r"\bGeometry:\s*(-?\d+),(-?\d+)\s+(\d+)x(\d+)", line)
        if geometry:
            current["position"] = [int(geometry.group(1)), int(geometry.group(2))]
            current["resolution"] = "{}x{}".format(geometry.group(3), geometry.group(4))
        mode = re.search(r"\b(\d{3,5}x\d{3,5})@(\d+(?:\.\d+)?)\*", line)
        if mode:
            current["resolution"] = mode.group(1)
            current["refresh_hz"] = float(mode.group(2))
    if current:
        monitors.append(current)
    return monitors[:24]


def _parse_xrandr(text):
    monitors = []
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        match = re.match(r"^([A-Za-z0-9_.:-]{1,80})\s+(connected|disconnected)\b(.*)$", line)
        if match:
            if current:
                monitors.append(current)
            tail = match.group(3)
            mode = re.search(r"\b(\d{3,5}x\d{3,5})\+(-?\d+)\+(-?\d+)", tail)
            current = {"name": match.group(1), "connected": match.group(2) == "connected",
                       "enabled": bool(mode), "resolution": mode.group(1) if mode else None,
                       "position": [int(mode.group(2)), int(mode.group(3))] if mode else None,
                       "refresh_hz": None}
            continue
        if current and current["connected"] and current["resolution"] is None:
            mode = re.match(r"^(\d{3,5}x\d{3,5})\s+(.+)$", line)
            if mode and "*" in mode.group(2):
                current["resolution"] = mode.group(1)
                current["enabled"] = True
                refresh = re.search(r"(\d+(?:\.\d+)?)\*", mode.group(2))
                if refresh:
                    current["refresh_hz"] = float(refresh.group(1))
    if current:
        monitors.append(current)
    return monitors[:24]


def _gpu_controllers():
    if not shutil.which("lspci"):
        return {"available": False, "devices": []}
    result = _run(["lspci", "-nnk"], timeout=6)
    if result["returncode"] != 0:
        return {"available": False, "devices": []}
    devices = []
    current = None
    for raw in result["stdout"].splitlines():
        if not raw.startswith("\t") and re.search(r"(VGA compatible controller|3D controller|Display controller)", raw, re.I):
            if current:
                devices.append(current)
            current = {"description": raw.split(": ", 1)[-1][:180],
                       "driver": None, "modules": None}
        elif current and raw.strip().startswith("Kernel driver in use:"):
            current["driver"] = raw.split(":", 1)[1].strip()[:100]
        elif current and raw.strip().startswith("Kernel modules:"):
            current["modules"] = raw.split(":", 1)[1].strip()[:180]
    if current:
        devices.append(current)
    return {"available": True, "devices": devices[:12]}


def collect_display():
    """Collect monitor layout and GPU binding metadata; never changes display settings."""
    session = os.environ.get("XDG_SESSION_TYPE", "unknown").lower()
    kscreen = _run(["kscreen-doctor", "-o"], timeout=6) if shutil.which("kscreen-doctor") else {
        "returncode": None, "stdout": "", "stderr": "kscreen-doctor unavailable"}
    monitors = _parse_kscreen(kscreen["stdout"]) if kscreen["returncode"] == 0 else []
    source = "kscreen-doctor" if monitors else None
    xrandr = {"returncode": None, "stdout": "", "stderr": "xrandr unavailable"}
    if not monitors and shutil.which("xrandr"):
        xrandr = _run(["xrandr", "--query"], timeout=6)
        if xrandr["returncode"] == 0:
            monitors = _parse_xrandr(xrandr["stdout"])
            if monitors:
                source = "xrandr"
    probe_available = kscreen["returncode"] == 0 or xrandr["returncode"] == 0
    return {"session_type": session, "probe_available": probe_available,
            "probe": source or ("kscreen-doctor" if shutil.which("kscreen-doctor") else "xrandr"),
            "monitors": monitors, "gpu": _gpu_controllers(),
            "notes": {"kscreen": "available" if kscreen["returncode"] == 0 else "unavailable",
                      "xrandr": "available" if xrandr["returncode"] == 0 else "unavailable"}}


def diagnose_display(result):
    result = result if isinstance(result, dict) else {}
    monitors = result.get("monitors", [])
    gpu = result.get("gpu", {})
    if not result.get("probe_available"):
        return {"cause": "display_probe_unavailable", "title": "Display tools are unavailable",
                "detail": "Neither KDE's monitor query nor the X11 monitor query returned usable information. This can occur on a restricted session or when optional tools are absent.",
                "next_step": "Open KDE Display Configuration. If the page is unavailable, check that the Plasma desktop session is healthy."}
    connected = [item for item in monitors if item.get("connected")]
    enabled = [item for item in connected if item.get("enabled")]
    if not connected:
        return {"cause": "no_display_detected", "title": "No connected display was reported",
                "detail": "The active display query did not report a connected monitor. A dock, adapter, cable or monitor input may not be detected.",
                "next_step": "Check monitor power and selected input, reseat the HDMI/DisplayPort/USB-C cable, then reconnect the dock. Try another port or cable if available."}
    if not enabled:
        return {"cause": "connected_display_disabled", "title": "A connected display is disabled",
                "detail": "The display is reported as connected but no connected output is enabled.",
                "next_step": "Open KDE Display Configuration and enable the intended monitor. Do not change resolution blindly."}
    missing_driver = [item for item in gpu.get("devices", []) if not item.get("driver")]
    if gpu.get("available") and gpu.get("devices") and len(missing_driver) == len(gpu["devices"]):
        return {"cause": "gpu_driver_unbound", "title": "No kernel driver is bound to the detected graphics controller",
                "detail": "The PCI graphics inventory reports no active kernel driver for the detected graphics controller(s).",
                "next_step": "Check Ubuntu's supported signed driver packages and Secure Boot compatibility for this exact GPU. Do not install third-party driver scripts."}
    return {"cause": "display_detected", "title": "A display is connected and enabled",
            "detail": "Paksa can read the active monitor layout. This does not prove that the panel, cable or graphics output is free of intermittent faults.",
            "next_step": "If the screen is black or flickering, check monitor input and cable, then use KDE Display Configuration to select a supported refresh rate/resolution. For application-only rendering issues, check that application's graphics settings."}


def format_display(result):
    result = result if isinstance(result, dict) else {}
    lines = ["PAKSA OS — DISPLAY AND GRAPHICS DIAGNOSTICS", "",
             "SESSION", "  Type: " + str(result.get("session_type", "unknown")),
             "  Monitor query: " + ("available" if result.get("probe_available") else "unavailable"),
             "  Source: " + str(result.get("probe") or "none")]
    monitors = result.get("monitors", [])
    lines += ["", "MONITORS"]
    if not monitors:
        lines.append("  No monitor outputs were reported. This is not proof of a failed GPU.")
    for item in monitors:
        state = "connected" if item.get("connected") else "disconnected"
        if item.get("connected") and not item.get("enabled"):
            state += " · disabled"
        elif item.get("enabled"):
            state += " · enabled"
        detail = item.get("resolution") or "resolution unavailable"
        if item.get("refresh_hz") is not None:
            detail += " @ {} Hz".format(item["refresh_hz"])
        position = item.get("position")
        if position:
            detail += " · position {},{}".format(position[0], position[1])
        lines.append("  {} · {} · {}".format(item.get("name", "output"), state, detail))
    lines += ["", "GRAPHICS CONTROLLERS"]
    gpu = result.get("gpu", {})
    if not gpu.get("available"):
        lines.append("  PCI graphics inventory unavailable (lspci may be absent or restricted).")
    elif not gpu.get("devices"):
        lines.append("  No PCI graphics controller was reported. Integrated graphics may not be exposed through this inventory.")
    for item in gpu.get("devices", []):
        lines.append("  " + item.get("description", "Graphics controller"))
        lines.append("    Active driver: " + str(item.get("driver") or "not reported"))
        if item.get("modules"):
            lines.append("    Candidate modules: " + item["modules"])
    diagnosis = diagnose_display(result)
    lines += ["", "LIKELY CAUSE", "  " + diagnosis["title"], "  " + diagnosis["detail"],
              "  Recommended next step: " + diagnosis["next_step"],
              "", "SAFETY", "  Paksa only reads monitor and graphics metadata. It does not change resolution, refresh rate, GPU drivers, Secure Boot or boot parameters.",
              "  A failed monitor probe can mean the optional query utility is unavailable, not that the hardware is broken."]
    return "\n".join(lines)


def open_display_settings():
    """Open the fixed KDE display settings module; no settings are modified."""
    for program in ("kcmshell6", "systemsettings"):
        executable = shutil.which(program)
        if not executable or not os.path.isabs(executable) or not os.access(executable, os.X_OK):
            continue
        try:
            subprocess.Popen([executable, "kcm_kscreen"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, start_new_session=True)
        except OSError:
            continue
        return {"started": True, "reason": "KDE Display Configuration opened."}
    return {"started": False, "reason": "KDE Display Configuration is unavailable."}
