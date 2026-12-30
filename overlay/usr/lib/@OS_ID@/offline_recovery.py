"""Read-only live-session disk inventory and offline recovery guidance.

No mounting, raw device access, unlock, repair, bootloader, or write commands.
Device names are display identifiers, not authorization or installation identity.
"""
import json
import os
import re
import subprocess

OS_ID = "@OS_ID@"
DISK_TOOL = ("/usr/bin/partitionmanager",)
LSBLK = ("/usr/bin/lsblk", "--json", "--bytes", "--list", "--output",
         "KNAME,TYPE,SIZE,FSTYPE,RO,RM,MOUNTPOINTS,PKNAME,PARTTYPE,PTTYPE")
MAX_BYTES = 256 * 1024
MAX_DEVICES = 256
BLOCK_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}\Z")
LINUX_FS = frozenset(("ext4", "ext3", "ext2", "btrfs", "xfs"))
EFI_TYPES = frozenset(("c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "0xef", "ef"))
LIVE_MOUNTS = ("/cdrom", "/isodevice", "/run/live/medium", "/run/casper")
KNOWN_TYPES = frozenset(("disk", "part", "crypt", "lvm", "mpath", "md",
                         "raid0", "raid1", "raid4", "raid5", "raid6", "raid10"))


def live_session():
    try:
        with open("/proc/cmdline", "r", encoding="utf-8", errors="replace") as stream:
            return "boot=casper" in stream.read(8192).split()
    except OSError:
        return False


def _block_name(value):
    return value if isinstance(value, str) and BLOCK_NAME.fullmatch(value) else None


def _boolean(value):
    if type(value) is bool:
        return value
    if type(value) is int and value in (0, 1):
        return bool(value)
    return None


def _mount_state(value):
    # Missing, malformed and unknown are never interpreted as unmounted.
    if not isinstance(value, list) or not value or any(
            item is not None and (not isinstance(item, str) or not item) for item in value):
        return "unknown", False
    paths = [x for x in value if isinstance(x, str)]
    live = any(path == base or path.startswith(base + "/")
               for base in LIVE_MOUNTS for path in paths)
    return ("in use" if paths else "not reported mounted"), live


def parse_inventory(text):
    """Return sanitized observations, not raw lsblk details. Fail closed on invalid topology."""
    if not isinstance(text, str) or len(text) > MAX_BYTES:
        raise ValueError("inventory unavailable")
    value = json.loads(text)
    rows = value.get("blockdevices") if isinstance(value, dict) else None
    if not isinstance(rows, list) or len(rows) > MAX_DEVICES:
        raise ValueError("inventory unavailable")
    devices = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid record")
        kind = row.get("type")
        if not isinstance(kind, str):
            raise ValueError("invalid type")
        # The live squashfs, loopback, swap/zram and optical drives are not candidate disks.
        if kind not in KNOWN_TYPES:
            continue
        name = _block_name(row.get("kname"))
        if name is None or name in devices:
            raise ValueError("invalid device identifier")
        if name.startswith(("ram", "zram", "fd")) and kind == "disk":
            continue
        parent = _block_name(row.get("pkname"))
        if row.get("pkname") is not None and parent is None:
            raise ValueError("invalid parent identifier")
        size = row.get("size")
        if type(size) is not int or not 0 <= size <= 2**64 - 1:
            size = None
        filesystem = row.get("fstype")
        if not isinstance(filesystem, str):
            filesystem = ""
        filesystem = filesystem.lower()
        parttype = row.get("parttype")
        efi = isinstance(parttype, str) and parttype.lower() in EFI_TYPES
        mounts, live = _mount_state(row.get("mountpoints"))
        # Never retain mount paths or non-allowlisted filesystem metadata.
        fs = filesystem if filesystem in LINUX_FS | {"crypto_luks", "vfat", "fat", "fat32",
             "swap", "ntfs", "exfat", "lvm2_member", "linux_raid_member"} else ("other" if filesystem else "unknown")
        table = row.get("pttype")
        devices[name] = {"name": name, "kind": kind, "parent": parent, "size": size,
                         "filesystem": fs, "efi": efi, "mount": mounts,
                         "live": live, "readonly": _boolean(row.get("ro")),
                         "removable": _boolean(row.get("rm")),
                         "table": table if table in ("gpt", "dos") else "unknown"}
    # Walk ancestors; cycles, broken links and ambiguous mapper topology must not be trusted.
    def root(name):
        seen = set()
        while name in devices and name not in seen:
            seen.add(name)
            row = devices[name]
            if row["parent"] is None:
                return name if row["kind"] == "disk" else None
            name = row["parent"]
        return None
    roots = {name: root(name) for name in devices}
    live_roots = {roots[name] for name, row in devices.items() if row["live"] and roots[name] is not None}
    for name, row in devices.items():
        # A disk with mounted descendants is in use even when its own node has no mount.
        if row["kind"] == "disk":
            descendants = [item["mount"] for child, item in devices.items() if child != name and roots[child] == name]
            if "in use" in descendants:
                row["mount"] = "in use"
            elif "unknown" in descendants and row["mount"] != "in use":
                row["mount"] = "unknown"
        row["disk"] = roots[name]
        row["live"] = row["live"] or roots[name] in live_roots
        row["classification"] = classify(row)
    return sorted(devices.values(), key=lambda row: (row["disk"] or row["name"], row["kind"] != "disk", row["name"]))


def classify(row):
    if row["live"]:
        return "Live medium — do not modify"
    if row["mount"] == "in use":
        return "Mounted or in use — do not repair"
    if row["mount"] == "unknown" or row["disk"] is None:
        return "Incomplete evidence — investigate"
    if row["kind"] not in ("disk", "part") or row["filesystem"] in (
            "crypto_luks", "lvm2_member", "linux_raid_member"):
        return "Encrypted or complex storage — specialist review"
    if row["efi"]:
        return "EFI system partition — preserve"
    if row["filesystem"] in LINUX_FS:
        return "Possible Linux filesystem — identity unverified"
    if row["filesystem"] == "swap":
        return "Swap — not an installation"
    if row["kind"] == "disk" and row["filesystem"] == "unknown":
        return "Disk — review its partitions"
    return "Other or unknown volume — identity unverified"


def collect_offline(live=False):
    if not live or not live_session():
        return {"state": "installed", "firmware": "not checked", "devices": []}
    firmware = "UEFI" if os.path.isdir("/sys/firmware/efi") else "EFI not exposed by this live session"
    try:
        done = subprocess.run(LSBLK, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, errors="replace", timeout=12,
                              env={**os.environ, "LC_ALL": "C"})
        if done.returncode != 0:
            raise ValueError("inventory unavailable")
        rows = parse_inventory(done.stdout)
    except (ValueError, OSError, subprocess.TimeoutExpired, RecursionError):
        return {"state": "unavailable", "firmware": firmware, "devices": []}
    return {"state": "available", "firmware": firmware, "devices": rows}


def describe_device(row):
    size = f"{row['size'] / 1024**3:.1f} GiB" if row["size"] is not None else "size unknown"
    return f"{row['name']} · {size} · {row['kind']} · {row['filesystem']} — {row['classification']}"


def guidance(row):
    category = row["classification"]
    if row["live"]:
        step = "This device or its parent contains the reported live medium. Leave every partition on this disk alone."
    elif row["mount"] == "in use":
        step = "This volume is reported mounted or in use. Do not run filesystem repair against an active filesystem."
    elif row["mount"] == "unknown" or row["disk"] is None:
        step = "The mount state or parent disk could not be determined. Do not assume this volume is safe to modify."
    elif category.startswith("Encrypted or complex"):
        step = "Preserve the encrypted or layered storage configuration. Obtain your own recovery credentials and qualified help; this tool does not unlock or bypass encryption."
    elif row["efi"]:
        step = "Preserve this EFI partition. Its presence does not prove that a Paksa bootloader is installed or valid. Do not format it, change boot mode, or disable Secure Boot."
    elif row["filesystem"] in LINUX_FS:
        step = "This may hold Linux data or a Linux installation; its identity is not verified. Confirm the correct disk and make a separate backup before any repair. Existing filesystems are not mounted or checked by this tool."
    else:
        step = "Do not assume this is Paksa or a spare disk. Identify the volume and its owner before changing anything."
    flag = "Read-only flag: " + {True: "reported set", False: "reported clear", None: "unknown"}[row["readonly"]]
    removable = "Removable flag: " + {True: "reported set", False: "reported clear", None: "unknown"}[row["removable"]]
    return "\n".join((describe_device(row), f"Parent disk: {row['disk'] or 'unknown'}",
                     f"Mount evidence: {row['mount']}", f"Partition table reported: {row['table']}", flag, removable, "", step))


def overview(result):
    state = result.get("state")
    if state == "installed":
        return ("Offline recovery must be run from a trusted Paksa live USB. Prepare verified recovery media, "
                "save your files, and boot the live session without starting the installer.")
    if state != "available":
        return "Disk inventory could not be read. Do not assume any volume is safe to modify. Refresh or seek help."
    rows = result["devices"]
    message = [f"Current live-session firmware: {result['firmware']}. This does not establish the installed system's boot mode.",
               f"{len(rows)} disk or storage records inventoried; no installed operating system was identified.",
               "A live-medium marker is not guaranteed (for example, when booting an ISO from another device). Even an apparently unmounted disk may be in use. No repair eligibility is implied."]
    message += [describe_device(row) for row in rows]
    if not rows:
        message.append("No supported disk records were reported. Check connections or seek hardware support.")
    return "\n".join(message)
