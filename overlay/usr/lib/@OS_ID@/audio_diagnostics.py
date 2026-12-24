"""Read-only PipeWire/PulseAudio diagnostics with explicit user-approved recovery."""
import math
import os
import re
import shutil
import subprocess


def _run(args, timeout=4):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False,
                                env={**os.environ, "LC_ALL": "C"})
        return {"returncode": result.returncode, "stdout": result.stdout[:16000],
                "stderr": result.stderr[:1200]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": None, "stdout": "", "stderr": type(exc).__name__}


def _user_service(name):
    result = _run(["systemctl", "--user", "is-active", name], timeout=3)
    return result["stdout"].strip() if result["returncode"] in (0, 3, 4) and result["stdout"].strip() else "unknown"


def _device_list(kind):
    result = _run(["pactl", "list", "short", kind], timeout=4)
    if result["returncode"] != 0:
        return {"available": False, "devices": []}
    devices = []
    for line in result["stdout"].splitlines()[:40]:
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        name = fields[1].strip()
        if not name or len(name) > 160 or any(ord(char) < 32 for char in name):
            continue
        if kind == "sources" and name.endswith(".monitor"):
            continue  # the sound of a speaker, listed next to the microphones
        state = fields[4].strip()[:32] if len(fields) > 4 else "unknown"
        devices.append({"name": name, "state": state})
    return {"available": True, "devices": devices}


def _default_device(kind):
    result = _run(["pactl", "get-default-" + kind], timeout=3)
    value = result["stdout"].strip()
    if result["returncode"] != 0 or not value or len(value) > 160 or any(ord(char) < 32 for char in value):
        return None
    return value


def _volume(target):
    result = _run(["wpctl", "get-volume", target], timeout=3)
    if result["returncode"] != 0:
        return {"available": False, "level_percent": None, "muted": None}
    match = re.search(r"\bVolume:\s*([0-9]+(?:\.[0-9]+)?)(?:\s+\[([A-Z ]+)\])?", result["stdout"])
    if not match:
        return {"available": False, "level_percent": None, "muted": None}
    try:
        value = float(match.group(1))
    except ValueError:
        return {"available": False, "level_percent": None, "muted": None}
    if not math.isfinite(value) or value < 0 or value > 10:
        return {"available": False, "level_percent": None, "muted": None}
    return {"available": True, "level_percent": round(value * 100),
            "muted": "MUTED" in (match.group(2) or "")}


def collect_audio():
    """Collect bounded user-session audio state; never records or captures audio."""
    services = {name: _user_service(name) for name in
                ("pipewire.service", "pipewire-pulse.service", "wireplumber.service")}
    server = _run(["pactl", "info"], timeout=4)
    sinks, sources = _device_list("sinks"), _device_list("sources")
    default_sink, default_source = _default_device("sink"), _default_device("source")
    sink_volume = _volume("@DEFAULT_AUDIO_SINK@")
    source_volume = _volume("@DEFAULT_AUDIO_SOURCE@")
    server_name = None
    for line in server["stdout"].splitlines():
        if line.lower().startswith("server name:"):
            server_name = line.split(":", 1)[1].strip()[:120]
            break
    return {"services": services, "server_available": server["returncode"] == 0,
            "server_name": server_name, "sinks": sinks, "sources": sources,
            "default_sink": default_sink, "default_source": default_source,
            "sink_volume": sink_volume, "source_volume": source_volume}


def diagnose_audio(result):
    """Return likely audio failure and a safe next step."""
    result = result if isinstance(result, dict) else {}
    services = result.get("services", {})
    if not result.get("server_available"):
        stopped = [name for name, state in services.items() if state != "active"]
        if stopped:
            return {"cause": "audio_services_unavailable", "title": "Audio session services are not all active",
                    "detail": "Inactive or unavailable services: " + ", ".join(stopped),
                    "next_step": "Check the user-session PipeWire and WirePlumber services. Use the approved Restart Audio Services action, then run diagnostics again."}
        return {"cause": "audio_server_unavailable", "title": "Audio server is not responding",
                "detail": "The PulseAudio-compatible audio control server did not respond.",
                "next_step": "Check the user-session audio services and open Sound Settings. Restart audio services only after saving active work."}
    if not result.get("sinks", {}).get("devices"):
        return {"cause": "no_output_device", "title": "No audio output device detected",
                "detail": "The audio server is responding but reports no output sinks.",
                "next_step": "Check speakers/headphones, USB or HDMI connections, hardware mute and the selected audio profile in Sound Settings."}
    sinks = [item.get("name", "") for item in result["sinks"]["devices"]]
    if result.get("default_sink") not in sinks:
        return {"cause": "default_output_missing", "title": "Default output device is missing",
                "detail": "The configured default output is not present in the current device list.",
                "next_step": "Choose a connected output device in Sound Settings and set it as default."}
    volume = result.get("sink_volume", {})
    if volume.get("muted") is True or volume.get("level_percent") == 0:
        return {"cause": "output_muted", "title": "Audio output is muted or at zero volume",
                "detail": "The default output is muted or its reported volume is zero.",
                "next_step": "Unmute the output and raise its volume in KDE Sound Settings or the desktop audio control."}
    if not result.get("sources", {}).get("devices"):
        return {"cause": "no_input_device", "title": "No microphone or input device detected",
                "detail": "The audio server is responding but reports no input sources.",
                "next_step": "Check microphone connection, physical mute switch, privacy controls and input profile in Sound Settings."}
    sources = [item.get("name", "") for item in result["sources"]["devices"]]
    if result.get("default_source") not in sources:
        return {"cause": "default_input_missing", "title": "Default input device is missing",
                "detail": "The configured default microphone is not present in the current device list.",
                "next_step": "Choose a connected microphone in Sound Settings and set it as default."}
    if result.get("default_sink", "").startswith("bluez_output"):
        return {"cause": "bluetooth_audio_output", "title": "Bluetooth audio output is selected",
                "detail": "The default output is a Bluetooth audio endpoint.",
                "next_step": "Check that the headset is connected and choose the appropriate high-quality playback profile for music or headset profile for calls in Sound Settings."}
    if result.get("default_source", "").startswith("bluez_input"):
        return {"cause": "bluetooth_audio_input", "title": "Bluetooth microphone is selected",
                "detail": "The default input is a Bluetooth audio endpoint.",
                "next_step": "Check headset battery and connection, and choose the intended microphone profile in Sound Settings."}
    return {"cause": "audio_devices_available", "title": "Audio devices and default routes are available",
            "detail": "The audio server, output and input devices, and default routes are present.",
            "next_step": "If an application still has no sound, check its in-app output device, browser tab mute, application volume and audio permissions."}


def format_audio(result):
    result = result if isinstance(result, dict) else {}
    lines = ["PAKSA OS — AUDIO DIAGNOSTICS", "", "AUDIO SESSION SERVICES"]
    for name, state in result.get("services", {}).items():
        lines.append("  {}: {}".format(name, str(state).upper()))
    lines += ["", "AUDIO SERVER",
              "  Status: " + ("available" if result.get("server_available") else "unavailable"),
              "  Server: " + str(result.get("server_name") or "not reported")]
    for label, key, default, volume in (
            ("OUTPUT DEVICES", "sinks", "default_sink", "sink_volume"),
            ("INPUT DEVICES", "sources", "default_source", "source_volume")):
        lines += ["", label]
        collection = result.get(key, {})
        devices = collection.get("devices", []) if isinstance(collection, dict) else []
        if not devices:
            lines.append("  No devices reported.")
        for item in devices[:24]:
            marker = " (DEFAULT)" if item.get("name") == result.get(default) else ""
            lines.append("  {} · {}{}".format(item.get("name", "unknown"), item.get("state", "unknown"), marker))
        current = result.get(volume, {})
        if current.get("available"):
            lines.append("  Default level: {}%{}".format(current.get("level_percent"),
                         " · MUTED" if current.get("muted") else ""))
    diagnosis = diagnose_audio(result)
    lines += ["", "LIKELY CAUSE", "  " + diagnosis["title"], "  " + diagnosis["detail"],
              "  Recommended next step: " + diagnosis["next_step"],
              "", "PRIVACY AND SAFETY",
              "  Diagnostics inspect audio service/device state only. Paksa never records, listens to, stores or uploads microphone/audio content.",
              "  Restarting audio services is an optional user-session action and may briefly interrupt calls, recordings and playback."]
    return "\n".join(lines)


def open_sound_settings():
    """Open KDE's fixed audio settings module without shell execution."""
    for program in ("kcmshell6", "systemsettings"):
        executable = shutil.which(program)
        if not executable or not os.path.isabs(executable) or not os.access(executable, os.X_OK):
            continue
        try:
            subprocess.Popen([executable, "kcm_pulseaudio"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, start_new_session=True)
        except OSError:
            continue
        return {"started": True, "reason": "KDE Sound Settings opened."}
    return {"started": False, "reason": "KDE Sound Settings is unavailable."}


def restart_audio_services():
    """Restart only the current user's allowlisted audio services; never invoke a shell or pkexec."""
    result = _run(["systemctl", "--user", "restart", "wireplumber.service",
                   "pipewire-pulse.service", "pipewire.service"], timeout=12)
    return {"success": result["returncode"] == 0,
            "detail": "User audio services restarted." if result["returncode"] == 0 else
                      "Audio service restart failed or timed out. Open Sound Settings and review the user-session service status."}
