"""The repairs behind the buttons in Center → Repair and Daily jobs. Each one is fixed here: nothing from a check-up's text is ever run."""
import re, subprocess, time

HELPER = "/usr/libexec/@OS_ID@-helper"


def _root(*action): return ["pkexec", HELPER, *action]


REPAIRS = {  # name: (what the button says, the steps). A step is allowed to fail if a later one works; the part is checked again afterwards.
    "wifi-on": ("Turn on Wi-Fi", [["rfkill", "unblock", "wifi"], ["nmcli", "radio", "wifi", "on"], ["nm-online", "-q", "-t", "20"]]),
    "network-on": ("Turn networks on", [_root("network-on"), ["nm-online", "-q", "-t", "25"]]),
    "reconnect": ("Connect again", [["nmcli", "networking", "off"], ["sleep", "2"], ["nmcli", "networking", "on"], ["nm-online", "-q", "-t", "25"]]),
    "sound-restart": ("Restart sound", [["systemctl", "--user", "restart", "wireplumber.service", "pipewire-pulse.service", "pipewire.service"], ["sleep", "2"]]),
    "unmute": ("Turn sound on", [["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "40%"]]),
    "printing-start": ("Start printing", [_root("device-doctor-cups-start")]),
    "printer-on": ("Turn it on again", [_root("device-doctor-cups-enable", "{}")]),
    "bluetooth-start": ("Start Bluetooth", [_root("device-doctor-bluetooth-start")]),
    "bluetooth-on": ("Turn on Bluetooth", [["rfkill", "unblock", "bluetooth"], ["sleep", "1"], ["bluetoothctl", "power", "on"]]),
    "bluetooth-connect": ("Connect", [["bluetoothctl", "connect", "{}"]]),
    "packages": ("Repair", [_root("repair-packages")]),
    "clean-up": ("Clean up", [_root("clean-up")]),
}


def label(name):
    """What the button says, or None if there is no such repair. “open:Sound” opens something from the catalogue."""
    if not isinstance(name, str): return None
    if name.startswith("open:"): return "Open"
    return REPAIRS[name.partition(":")[0]][0] if name.partition(":")[0] in REPAIRS else None


def run(name):
    """Does one repair. Returns '' or what went wrong, in plain words."""
    if not isinstance(name, str): return "This can't be repaired from here."
    what, _, about = name.partition(":")
    if what not in REPAIRS: return "This can't be repaired from here."
    if about and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,126}", about): return "This can't be repaired from here."
    if what == "bluetooth-connect":
        if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2}", about): return "This can't be repaired from here."
        about = about.replace("_", ":")
    problem = ""
    for step in REPAIRS[what][1]:
        step = [about if part == "{}" else part for part in step]
        if "" in step: return "This can't be repaired from here."
        try: done = subprocess.run(step, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900 if step[0] == "pkexec" else 60)
        except FileNotFoundError: problem = "Something that this repair needs is not installed."; continue
        except subprocess.TimeoutExpired: problem = "It took too long."; continue
        if step[0] == "pkexec" and done.returncode == 126: return "Nothing was changed."
        if step[0] == "pkexec" and done.returncode == 127: return "Only an administrator of this computer can do this."
        problem = "" if done.returncode == 0 else "It did not work."
    time.sleep(1); return problem
