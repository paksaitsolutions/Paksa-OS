"""Read-only gaming readiness using existing Paksa telemetry; no automatic tuning."""
import re
import shutil
from pathlib import Path
from performance import memory_info
from power_diagnostics import collect_power
from display_diagnostics import _gpu_controllers

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Power profiles", "Review the existing Speed page and choose a supported profile yourself.", "speed"),
    ("Performance monitor", "Inspect CPU, memory, running applications and startup in Daily Jobs.", (OS_ID + "-jobs", "--page", "Performance")),
    ("Graphics and drivers", "Review hardware binding and supported driver options in Device Manager.", (OS_ID + "-jobs", "--page", "Intelligent Device Manager")),
    ("Display settings", "Choose supported resolution and refresh rate in KDE.", ("systemsettings", "kcm_kscreen")),
    ("Steam", "Review the available publisher, source and permissions in Discover. Installation and game support are not guaranteed.", ("plasma-discover", "--search", "Steam")),
    ("KPatience", "Find this optional native card game in Discover.", ("plasma-discover", "--search", "KPatience")),
    ("KMines", "Find this optional native puzzle game in Discover.", ("plasma-discover", "--search", "KMines")),
    ("Windows game compatibility", "Review the existing compatibility guide. Anti-cheat, DRM and individual games may not work.", "compatibility-guide"),
)


def _read_attr(zone, name):
    try:
        with (zone / name).open(encoding="ascii") as stream:
            value = stream.read(129).strip()
        return value if len(value) <= 128 else ""
    except (OSError, UnicodeError):
        return ""


def thermal_snapshot(root="/sys/class/thermal"):
    """Bounded sysfs readings in millidegrees Celsius, with no assumed sensor thresholds."""
    try:
        zones = sorted(Path(root).glob("thermal_zone*"), key=lambda p: p.name)[:32]
    except OSError:
        return ()
    readings = []
    for zone in zones:
        if not re.fullmatch(r"thermal_zone[0-9]+", zone.name):
            continue
        name = _read_attr(zone, "type")
        raw = _read_attr(zone, "temp")
        if not re.fullmatch(r"[A-Za-z0-9_.:+-]{1,80}", name) or not re.fullmatch(r"-?[0-9]{1,7}", raw):
            continue
        value = int(raw)
        if -40000 <= value <= 150000:
            readings.append((name, round(value / 1000, 1)))
    return tuple(readings)


def readiness_report(memory=memory_info, power=collect_power, gpu=_gpu_controllers,
                     thermal=thermal_snapshot, which=shutil.which):
    """Advisory snapshot only; executable presence is not a benchmark or compatibility proof."""
    ram, supply, graphics, sensors = memory(), power(), gpu(), thermal()
    fmt = lambda n: f"{n / (1024 ** 3):.1f} GiB"
    lines = ["Memory available: " + (fmt(ram["available"]) + " of " + fmt(ram["total"])
                                    if ram.get("total", 0) > 0 else "Unavailable"),
             "Power profile: " + (supply.get("power_profile") or "Unavailable"),
             "External power: " + ("Online" if supply.get("ac_online") is True else
                                    "Offline" if supply.get("ac_online") is False else "Unavailable"),
             "Graphics: " + ("PCI inventory available" if graphics.get("available") else "Inventory unavailable")]
    devices = graphics.get("devices", [])
    if graphics.get("available") and not devices:
        lines.append("No PCI graphics controller reported.")
    for device in devices[:12]:
        lines.append((device.get("description") or "Graphics controller")[:180] +
                     " — driver: " + (device.get("driver") or "Not reported")[:100])
    lines.append("GameMode launcher: " + ("Found on PATH" if which("gamemoderun") else "Not found on PATH"))
    lines.append("Steam launcher: " + ("Found on PATH" if which("steam") else "Not found on PATH (other installation types not checked)"))
    lines.append("Thermal sensors:")
    if not sensors:
        lines.append("No readable thermal-zone readings; this does not mean the system is cool.")
    for name, value in sensors:
        lines.append(f"{name}: {value:.1f} °C")
    return "\n".join(lines)
