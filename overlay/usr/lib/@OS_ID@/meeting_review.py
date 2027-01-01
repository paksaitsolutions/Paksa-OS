"""Privacy-preserving audio readiness and fixed routes for calls and meetings."""
from audio_diagnostics import collect_audio

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Sound settings", "Choose the intended speakers and microphone. Use the native test controls yourself and keep playback at a comfortable level.", ("systemsettings", "kcm_pulseaudio")),
    ("Audio diagnostics", "Review detailed audio service and device findings in Daily Jobs. Restarting audio services requires your approval and can interrupt calls.", (f"{OS_ID}-jobs", "--page", "Audio Diagnostics")),
    ("Bluetooth headset", "Pair only devices you recognize. Choose the appropriate headset profile for calls; playback and microphone quality may differ.", ("systemsettings", "kcm_bluetooth")),
    ("Camera and microphone privacy", "Review camera restrictions, app permissions and physical mute switches. A software mute indication alone is not proof that a microphone or camera cannot be accessed.", "privacy-review"),
    ("Application permissions", "Review Flatpak permissions in System Settings and browser site permissions separately. Allow camera and microphone only for trusted apps when required.", ("systemsettings", "kcm_app-permissions")),
    ("Network connection", "Review local connectivity before joining a call. A connected adapter does not prove internet or meeting-service reachability.", "connectivity-guide"),
)


def summarize(audio):
    """Show only counts and bounded volume/mute fields; never endpoint names."""
    def device_state(key, default):
        data = audio.get(key) or {}
        if data.get("available") is not True:
            return "Unknown"
        devices = data.get("devices") or []
        present = bool(default) and any(row.get("name") == default for row in devices)
        return f"{len(devices)} reported; default " + ("reported" if present else "not confirmed")

    def volume(key):
        data = audio.get(key) or {}
        if data.get("available") is not True:
            return "Unknown"
        level = data.get("level_percent")
        level = f"{level}%" if type(level) is int and 0 <= level <= 1000 else "Unknown level"
        muted = {True: "Muted", False: "Not muted"}.get(data.get("muted"), "Mute unknown")
        return level + " — " + muted

    server = {True: "Responded", False: "Did not respond"}.get(audio.get("server_available"), "Unknown")
    return "\n".join((
        "Audio control service: " + server,
        "Output devices: " + device_state("sinks", audio.get("default_sink")),
        "Input devices: " + device_state("sources", audio.get("default_source")),
        "Output volume: " + volume("sink_volume"),
        "Microphone level: " + volume("source_volume"),
        "Sound playback, recording, camera and call quality: Not tested",
    ))


def local_report():
    """Only reuse existing bounded local audio-control queries; no recording or camera probe."""
    return summarize(collect_audio())
