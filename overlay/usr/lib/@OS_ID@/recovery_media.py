"""Read-only verification of downloaded Paksa ISO images before native USB writing."""
import hashlib
import hmac
import os
import re
import stat

MAX_ISO_BYTES = 2_000_000_000  # Paksa's release build limit
SECTOR = 2048
CHUNK = 1024 * 1024
WRITER = "/usr/bin/isoimagewriter"
POLICY_DIR = "/var/lib/@OS_ID@/policy"


class MediaError(ValueError):
    """A safe, user-facing verification error."""


def expected_digest(text):
    """Accept a SHA-256 value, not an executable command or an arbitrary manifest."""
    text = text.strip() if isinstance(text, str) else ""
    if not re.fullmatch(r"[a-fA-F0-9]{64}", text):
        raise MediaError("Enter the 64 hexadecimal SHA-256 characters from the trusted release checksum.")
    return text.lower()


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def unchanged(path, checked):
    try:
        info = os.stat(path, follow_symlinks=False)
        return stat.S_ISREG(info.st_mode) and identity(info) == checked
    except OSError:
        return False


def _has_iso_descriptor(stream):
    """Recognize an ISO9660 primary descriptor, without claiming bootability."""
    stream.seek(16 * SECTOR)
    for _ in range(48):
        descriptor = stream.read(SECTOR)
        if len(descriptor) != SECTOR or descriptor[1:6] != b"CD001" or descriptor[6] != 1:
            return False
        if descriptor[0] == 1:
            return True
        if descriptor[0] not in (0, 2, 3):
            return False
    return False


def verify_image(path, checksum, cancelled=lambda: False, progress=lambda _percent: None):
    """Stream a regular, non-symlink ISO and fail if its identity changes mid-check."""
    expected = expected_digest(checksum)
    if not isinstance(path, str) or not os.path.isabs(path) or not path.lower().endswith(".iso"):
        raise MediaError("Choose a local .iso file.")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or not 17 * SECTOR <= before.st_size < MAX_ISO_BYTES:
                raise MediaError("Choose a regular Paksa ISO file below the 2 GB release limit.")
            if not _has_iso_descriptor(stream):
                raise MediaError("The file does not contain a recognized ISO9660 primary descriptor.")
            stream.seek(0)
            digest = hashlib.sha256()
            remaining = before.st_size
            while remaining:
                if cancelled():
                    raise MediaError("Verification cancelled.")
                data = stream.read(min(CHUNK, remaining))
                if not data:
                    raise MediaError("The file changed during verification.")
                digest.update(data)
                remaining -= len(data)
                progress((before.st_size - remaining) * 100 // before.st_size)
            if cancelled():
                raise MediaError("Verification cancelled.")
            if identity(os.fstat(stream.fileno())) != identity(before) or not unchanged(path, identity(before)):
                raise MediaError("The file changed during verification. Select it again.")
    except OSError:
        raise MediaError("The selected ISO could not be safely read.") from None
    if not hmac.compare_digest(digest.hexdigest(), expected):
        raise MediaError("SHA-256 does not match. Do not write this image; download it again from the official source.")
    return identity(before)


def writer_available():
    return os.path.isfile(WRITER) and os.access(WRITER, os.X_OK)


def policy_allows_writer():
    """Respect Paksa's applied USB policy flags; fail closed if they cannot be inspected."""
    for flag in ("usb-block", "usb-read-only"):
        try:
            os.stat(os.path.join(POLICY_DIR, flag), follow_symlinks=False)
        except FileNotFoundError:
            continue
        except OSError:
            return False
        return False
    return True
