"""Local battery and sleep overview using existing read-only diagnostics."""
import math
from power_diagnostics import collect_power
from sleep_diagnostics import collect_sleep

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Power and sleep settings", "Choose screen-off, sleep and lid behavior in native settings. Save work before testing sleep or hibernation.", ("systemsettings", "kcm_powerdevilprofilesconfig")),
    ("Battery diagnostics", "Review detailed reported battery capacity, cycle count, temperature and charger status. These are estimates, not a battery safety certification.", (f"{OS_ID}-jobs", "--page", "Battery & Power")),
    ("Screen brightness", "Review available backlight controls; external monitors may need their own buttons.", "display-controls"),
    ("Performance and gaming", "Review performance and cooling before switching to a high-power profile.", "gaming-guide"),
)


def percent(value, maximum=100):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= maximum:
        return "Unknown"
    return f"{value:.0f}%"


def summarize(power, sleep):
    """Display only known states and numerical estimates, never device or app identifiers."""
    ac = "Unknown"
    if power.get("ac_detected") is True:
        ac = {True: "Connected", False: "Not connected"}.get(power.get("ac_online"), "Unknown")
    profile = {"power-saver": "Battery saver", "balanced": "Balanced",
               "performance": "Performance"}.get(power.get("power_profile"), "Unknown")
    rows = ["External power: " + ac, "Power profile: " + profile]
    batteries = power.get("batteries") or []
    if not batteries:
        rows.append("System battery: None reported")
    for index, battery in enumerate(batteries[:8], 1):
        status = battery.get("status")
        if status not in ("Charging", "Discharging", "Full", "Not charging"):
            status = "Unknown"
        rows.append(f"Battery {index}: {percent(battery.get('capacity_percent'))} charge — {status}")
        rows.append("  Reported capacity estimate: " + percent(battery.get("health_percent"), 200))
    states = {"freeze": "light sleep", "standby": "standby", "mem": "suspend", "disk": "hibernate"}
    supported = [label for key, label in states.items() if key in (sleep.get("supported_states") or [])]
    rows.append("Kernel sleep states: " + (", ".join(supported) if supported else "Unknown"))
    count = sleep.get("inhibitor_count")
    rows.append("Reported sleep blockers: " + (str(count) if type(count) is int and count >= 0 else "Unknown"))
    rows.append("Battery run time and sleep/resume success: Not tested")
    return "\n".join(rows)


def local_report():
    return summarize(collect_power(), collect_sleep())
