"""Read-only display readiness, with native setup and presentation privacy routes."""
import re

from display_diagnostics import collect_display

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Arrange or mirror screens", "Use KDE Display Configuration to identify screens, arrange an extended desktop or mirror a presentation. Confirm the result on each physical screen.", ("systemsettings", "kcm_kscreen")),
    ("Adjust readability", "Use Paksa's display controls for supported brightness and colours, or KDE scaling and fonts. Preview changes before keeping them.", "display-controls"),
    ("Troubleshoot a missing screen", "Check power, selected monitor input, cable and dock. Open the existing display diagnostics for detailed evidence.", (f"{OS_ID}-jobs", "--page", "Display Diagnostics")),
    ("Review notification privacy", "Review notification popups and quiet periods before projecting. Check the intended screen or window in the presentation app; hiding popups does not hide other private content.", ("systemsettings", "kcm_notifications")),
    ("Check audio for a presentation", "Choose the intended audio output, including HDMI audio if available, and test it yourself.", "meeting-review"),
)


def summarize(data):
    """Bound display summaries and avoid disclosing connector or hardware names."""
    data = data if isinstance(data, dict) else {}
    source = data.get("probe")
    session = data.get("session_type")
    session_name = "Wayland" if session == "wayland" else "X11" if session == "x11" else "Unknown"
    lines = ["Desktop session: " + session_name]
    if data.get("probe_available") is not True or source not in ("kscreen-doctor", "xrandr"):
        lines.append("Connected and active outputs: Unknown")
    else:
        monitors = data.get("monitors")
        if not isinstance(monitors, list) or any(not isinstance(row, dict) or
                type(row.get("connected")) is not bool or type(row.get("enabled")) is not bool
                for row in monitors):
            lines.append("Connected and active outputs: Unknown")
        else:
            connected = [row for row in monitors if row["connected"]]
            active = [row for row in connected if row["enabled"]]
            lines.extend((f"Connected outputs: {len(connected)} reported",
                          f"Active outputs: {len(active)} reported",
                          f"Connected but inactive: {len(connected) - len(active)} reported"))
            for i, row in enumerate(active[:8], 1):
                mode = row.get("resolution")
                mode = mode if isinstance(mode, str) and re.fullmatch(r"[0-9]{2,5}x[0-9]{2,5}", mode) else "Unknown mode"
                hz = row.get("refresh_hz")
                rate = f"{hz:g} Hz" if type(hz) in (int, float) and 1 <= hz <= 1000 else "Unknown refresh"
                lines.append(f"  Active output {i}: {mode} — {rate}")
            if len(active) > 8:
                lines.append(f"  Plus {len(active) - 8} more active outputs.")
        if source == "xrandr" and session != "x11":
            lines.append("X11 fallback may report virtual outputs, not the physical monitor layout.")
    lines.append("Mirroring, visible image, scaling and projector privacy: Not verified")
    return "\n".join(lines)


def local_report():
    """Use only the existing bounded display probe; no settings are changed."""
    return summarize(collect_display())
