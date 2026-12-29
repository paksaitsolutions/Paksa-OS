"""Unprivileged display and accessibility command contracts."""
from dataclasses import dataclass
import re

SCHEMES = {"light": "@OS_ID_CAP@Light", "dark": "@OS_ID_CAP@Dark"}
SCHEME_STATUS = ("/usr/bin/kreadconfig6", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme")
BACKLIGHT_STATUS = ("/usr/bin/brightnessctl", "--machine-readable", "--class=backlight", "--list")
DEVICE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
ASSISTANCE = {
    "reader": ("/usr/bin/orca",),
    "reader-preferences": ("/usr/bin/orca", "--setup"),
    "fonts": ("/usr/bin/systemsettings", "kcm_fonts"),
    "accessibility": ("/usr/bin/systemsettings", "kcm_access"),
    "scaling": ("/usr/bin/systemsettings", "kcm_kscreen"),
}


def scheme_status(text):
    if not isinstance(text, str):
        return None
    name = text.strip()
    if not name or len(name) > 128 or "\n" in name or "\r" in name:
        return None
    return next((key for key, scheme in SCHEMES.items() if name == scheme), "other")


def scheme_command(choice):
    if not isinstance(choice, str) or choice not in SCHEMES:
        raise ValueError("Unknown Paksa color scheme")
    # Apply colors only, never the global theme or desktop layout.
    return ("/usr/bin/plasma-apply-colorscheme", SCHEMES[choice])


@dataclass(frozen=True)
class Backlight:
    name: str
    raw: int
    percent: int
    maximum: int


def backlights(text):
    """Parse brightnessctl's machine-readable list; never expose LED controls."""
    if not isinstance(text, str) or len(text) > 65536:
        return None
    found = []
    for line in text.splitlines():
        if not line.strip():
            continue
        items = line.split(",")
        if len(items) != 5:
            return None
        name, kind, raw, percent, maximum = items
        if kind != "backlight":
            continue
        if not DEVICE.fullmatch(name) or any(d.name == name for d in found):
            return None
        if not all(re.fullmatch(r"[0-9]{1,10}", n) for n in (raw, maximum)) or not re.fullmatch(r"[0-9]{1,3}%", percent):
            return None
        raw, percent, maximum = int(raw), int(percent[:-1]), int(maximum)
        if not 0 <= raw <= maximum or maximum < 1 or not 0 <= percent <= 100:
            return None
        found.append(Backlight(name, raw, percent, maximum))
    return tuple(found)


def brightness_target(device, percent):
    if not isinstance(device, Backlight) or not DEVICE.fullmatch(device.name) or not 1 <= device.maximum <= 2**32 - 1:
        raise ValueError("Invalid backlight")
    if type(percent) is not int or not 10 <= percent <= 100:
        raise ValueError("Choose brightness from 10% to 100%")
    # Absolute native brightness level; round to a supported step, never zero.
    return max(1, (device.maximum * percent + 50) // 100)


def brightness_command(device, percent, inventory):
    if not isinstance(inventory, tuple) or device not in inventory:
        raise ValueError("Select a detected backlight")
    target = brightness_target(device, percent)
    return ("/usr/bin/brightnessctl", "--class=backlight", "--device=" + device.name,
            "--min-value=1", "set", str(target))


def assistance_command(action):
    if not isinstance(action, str) or action not in ASSISTANCE:
        raise ValueError("Unknown accessibility action")
    return ASSISTANCE[action]
