"""Bounded, administrator-approved startup service recovery; no bootloader writes."""
import subprocess

from startup_diagnostics import collect_startup, _run

OS_ID = "@OS_ID@"
# Keep this list identical to the privileged helper's explicit allowlist.
SERVICES = {
    "cups.service": "Printing",
    "bluetooth.service": "Bluetooth",
    "systemd-timesyncd.service": "Automatic time synchronization",
}


def collect_repair(live=False):
    if live:
        return {"live": True, "diagnostics": None, "eligible": []}
    diagnostics = collect_startup()
    failed = diagnostics.get("system_failed_units")
    eligible = []
    if isinstance(failed, list):
        for unit in SERVICES:
            if unit not in failed:
                continue
            state = _run(["/usr/bin/systemctl", "is-enabled", "--", unit])
            if state.get("returncode") == 0 and state.get("stdout", "").strip() == "enabled":
                eligible.append(unit)
    return {"live": False, "diagnostics": diagnostics, "eligible": eligible}


def retry_service(unit, live=False):
    """Called only after explicit GUI confirmation. Root helper revalidates eligibility."""
    if live or not isinstance(unit, str) or unit not in SERVICES:
        return "This service cannot be repaired here."
    try:
        done = subprocess.run(
            ["/usr/bin/pkexec", f"/usr/libexec/{OS_ID}-helper", "startup-start-service", unit],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900,
        )
    except subprocess.TimeoutExpired:
        return "The request timed out. Its outcome is unknown; check the refreshed status before trying again."
    except OSError:
        return "Administrator authorization or the repair helper is unavailable."
    if done.returncode == 0:
        return "The helper confirmed that the service started and was active. Review the refreshed diagnostics."
    if done.returncode == 126:
        return "Authorization was cancelled."
    if done.returncode == 127:
        return "Administrator authorization was denied or unavailable."
    if done.returncode == 3:
        return "The service is no longer an eligible enabled, failed service, or this is a live session."
    return "The service could not be confirmed active. Review the refreshed status and contact your administrator if needed."


def repair_summary(result):
    if result.get("live"):
        return ("Live recovery session. No installed system is inspected or modified here. "
                "If Paksa cannot boot, use verified recovery media and obtain help before changing "
                "partitions, encrypted volumes, GRUB or EFI settings.")
    diagnostics = result.get("diagnostics")
    if not isinstance(diagnostics, dict):
        return "Startup diagnostics are unavailable. No repair is offered."
    failed = diagnostics.get("system_failed_units")
    user = diagnostics.get("user_failed_units")
    def describe(units):
        if not isinstance(units, list):
            return "Unavailable"
        return ", ".join(str(unit) for unit in units[:40]) if units else "None reported"
    return ("Failed system units: " + describe(failed)
            + "\nFailed user-session units: " + describe(user)
            + "\nMount configuration check: " + str(diagnostics.get("fstab_check", "unavailable"))
            + "\n\nOnly listed, enabled, failed services can be started here. Other failures require "
              "individual investigation. These checks do not establish bootloader integrity; "
              "no filesystem, GRUB, EFI, service enablement or security policy is changed.")
