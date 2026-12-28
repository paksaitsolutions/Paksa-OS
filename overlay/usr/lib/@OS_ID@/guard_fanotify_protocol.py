"""Strict, bounded IPC primitives for the future Paksa Guard fanotify broker.

This module deliberately does not open sockets or fanotify descriptors. It is
safe to unit-test before the broker is connected to the live Guard service.
"""
import json
import os
import socket
import stat
import struct
import threading

VERSION = 1
MAX_FRAME = 4096
MAX_PENDING = 128
EVENT_TYPES = frozenset({"open_permission", "modify", "close_write"})
VERDICTS = frozenset({"ALLOW", "DENY"})
_EVENT_KEYS = frozenset({
    "version", "type", "event_id", "event", "pid", "uid",
    "device", "inode", "deadline_ns",
})
_VERDICT_KEYS = frozenset({"version", "type", "event_id", "verdict"})


class ProtocolError(ValueError):
    """An IPC frame or event lifecycle transition is invalid."""


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ProtocolError(f"{name} must be an integer >= {minimum}")
    return value


def _object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ProtocolError("non-finite JSON number")


def _encode(message):
    try:
        body = json.dumps(message, ensure_ascii=True, separators=(",", ":"),
                          allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ProtocolError("message cannot be encoded") from exc
    if not body or len(body) > MAX_FRAME:
        raise ProtocolError("message size is outside the allowed range")
    return struct.pack("!I", len(body)) + body


def encode_event(event_id, event, pid, uid, device, inode, deadline_ns):
    _integer(event_id, "event_id", 1)
    _integer(pid, "pid")
    _integer(uid, "uid")
    _integer(device, "device")
    _integer(inode, "inode")
    _integer(deadline_ns, "deadline_ns", 1)
    if not isinstance(event, str) or event not in EVENT_TYPES:
        raise ProtocolError("unsupported event type")
    return _encode({
        "version": VERSION, "type": "event", "event_id": event_id,
        "event": event, "pid": pid, "uid": uid, "device": device,
        "inode": inode, "deadline_ns": deadline_ns,
    })


def encode_verdict(event_id, verdict):
    _integer(event_id, "event_id", 1)
    if not isinstance(verdict, str) or verdict not in VERDICTS:
        raise ProtocolError("unsupported verdict")
    return _encode({
        "version": VERSION, "type": "verdict", "event_id": event_id,
        "verdict": verdict,
    })


def decode_frame(frame):
    """Decode exactly one complete four-byte-length-prefixed JSON frame."""
    if not isinstance(frame, bytes) or len(frame) < 5:
        raise ProtocolError("truncated frame")
    size = struct.unpack("!I", frame[:4])[0]
    if size < 2 or size > MAX_FRAME:
        raise ProtocolError("invalid frame length")
    if len(frame) != size + 4:
        raise ProtocolError("frame length mismatch")
    try:
        message = json.loads(
            frame[4:].decode("ascii"),
            object_pairs_hook=_object_pairs,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("invalid JSON frame") from exc
    if not isinstance(message, dict):
        raise ProtocolError("message must be an object")
    if type(message.get("version")) is not int or message["version"] != VERSION:
        raise ProtocolError("unsupported protocol version")

    kind = message.get("type")
    if kind == "event":
        if frozenset(message) != _EVENT_KEYS:
            raise ProtocolError("event fields do not match the protocol")
        _integer(message["event_id"], "event_id", 1)
        _integer(message["pid"], "pid")
        _integer(message["uid"], "uid")
        _integer(message["device"], "device")
        _integer(message["inode"], "inode")
        _integer(message["deadline_ns"], "deadline_ns", 1)
        if not isinstance(message["event"], str) or message["event"] not in EVENT_TYPES:
            raise ProtocolError("unsupported event type")
    elif kind == "verdict":
        if frozenset(message) != _VERDICT_KEYS:
            raise ProtocolError("verdict fields do not match the protocol")
        _integer(message["event_id"], "event_id", 1)
        if not isinstance(message["verdict"], str) or message["verdict"] not in VERDICTS:
            raise ProtocolError("unsupported verdict")
    else:
        raise ProtocolError("unknown message type")
    return message


class OutstandingEvents:
    """Bounded, single-use event IDs; stale and duplicate replies are rejected."""

    def __init__(self, maximum=MAX_PENDING):
        if type(maximum) is not int or not 1 <= maximum <= MAX_PENDING:
            raise ValueError("invalid pending-event limit")
        self.maximum = maximum
        self.last_id = 0
        self.pending = {}

    def register(self, event_id, deadline_ns, now_ns):
        _integer(event_id, "event_id", 1)
        _integer(deadline_ns, "deadline_ns", 1)
        _integer(now_ns, "now_ns")
        if event_id <= self.last_id:
            raise ProtocolError("duplicate or stale event ID")
        if deadline_ns <= now_ns:
            raise ProtocolError("event deadline has passed")
        if len(self.pending) >= self.maximum:
            raise ProtocolError("pending-event queue is full")
        self.last_id = event_id
        self.pending[event_id] = deadline_ns

    def complete(self, event_id, verdict, now_ns):
        _integer(event_id, "event_id", 1)
        _integer(now_ns, "now_ns")
        if not isinstance(verdict, str) or verdict not in VERDICTS:
            raise ProtocolError("unsupported verdict")
        deadline = self.pending.get(event_id)
        if deadline is None:
            raise ProtocolError("unknown, duplicate, or stale event ID")
        del self.pending[event_id]
        if now_ns >= deadline:
            raise ProtocolError("event verdict arrived after its deadline")
        return verdict

    def expire(self, now_ns):
        _integer(now_ns, "now_ns")
        expired = [event_id for event_id, deadline in self.pending.items()
                   if now_ns >= deadline]
        for event_id in expired:
            del self.pending[event_id]
        return expired

    def discard(self, event_id):
        """Remove one locally abandoned event without reusing its identifier."""
        _integer(event_id, "event_id", 1)
        if event_id not in self.pending:
            raise ProtocolError("unknown or already completed event ID")
        del self.pending[event_id]


class PermissionResponseLedger:
    """Bounded, one-shot coordinator for broker-owned kernel permission events.

    Kernel event descriptors stay in the broker and are never represented by
    IPC data. The responder callback is the only adapter to the kernel API.
    Entries are removed before invoking it so ambiguous write failures cannot
    trigger a second response attempt for the same event.
    """

    def __init__(self, maximum=MAX_PENDING):
        if type(maximum) is not int or not 1 <= maximum <= MAX_PENDING:
            raise ValueError("invalid permission-event limit")
        self.maximum = maximum
        self.last_id = 0
        self.pending = {}
        self._lock = threading.Lock()

    def register(self, event_id, deadline_ns, now_ns):
        _integer(event_id, "event_id", 1)
        _integer(deadline_ns, "deadline_ns", 1)
        _integer(now_ns, "now_ns")
        with self._lock:
            if event_id <= self.last_id:
                raise ProtocolError("duplicate or stale permission event ID")
            if deadline_ns <= now_ns:
                raise ProtocolError("permission event deadline has passed")
            if len(self.pending) >= self.maximum:
                raise ProtocolError("permission-event queue is full")
            self.last_id = event_id
            self.pending[event_id] = deadline_ns

    def register_or_allow(self, event_id, deadline_ns, now_ns, responder):
        """Queue an event, or immediately allow it when the bounded queue is full.

        Event IDs are consumed in either case. If the immediate kernel response
        fails, the caller must fail the fanotify group closed as documented.
        """
        _integer(event_id, "event_id", 1)
        _integer(deadline_ns, "deadline_ns", 1)
        _integer(now_ns, "now_ns")
        if not callable(responder):
            raise ProtocolError("permission responder must be callable")
        with self._lock:
            if event_id <= self.last_id:
                raise ProtocolError("duplicate or stale permission event ID")
            if deadline_ns <= now_ns:
                raise ProtocolError("permission event deadline has passed")
            self.last_id = event_id
            saturated = len(self.pending) >= self.maximum
            if not saturated:
                self.pending[event_id] = deadline_ns
        if saturated:
            try:
                responder(event_id, "ALLOW")
            except Exception as exc:
                raise ProtocolError(
                    "queue-saturation ALLOW response failed; event is not retryable") from exc
            return "ALLOW"
        return "PENDING"

    def respond_once(self, event_id, verdict, now_ns, responder):
        """Write exactly one selected response; late verdicts become ALLOW."""
        _integer(event_id, "event_id", 1)
        _integer(now_ns, "now_ns")
        if not isinstance(verdict, str) or verdict not in VERDICTS:
            raise ProtocolError("unsupported permission verdict")
        if not callable(responder):
            raise ProtocolError("permission responder must be callable")
        with self._lock:
            deadline = self.pending.get(event_id)
            if deadline is None:
                raise ProtocolError("unknown or already answered permission event")
            del self.pending[event_id]
        selected = verdict if now_ns < deadline else "ALLOW"
        try:
            responder(event_id, selected)
        except Exception as exc:
            raise ProtocolError(
                "kernel permission response failed; event is not retryable") from exc
        return selected

    def expire_and_allow(self, now_ns, responder):
        """Resolve every expired event with ALLOW, attempting each only once."""
        _integer(now_ns, "now_ns")
        if not callable(responder):
            raise ProtocolError("permission responder must be callable")
        with self._lock:
            expired = [event_id for event_id, deadline in self.pending.items()
                       if now_ns >= deadline]
            for event_id in expired:
                del self.pending[event_id]
        results = []
        failures = []
        for event_id in expired:
            try:
                responder(event_id, "ALLOW")
                results.append((event_id, "ALLOW"))
            except Exception:
                failures.append(event_id)
        if failures:
            raise ProtocolError(
                "one or more kernel permission responses failed; events are not retryable")
        return results


def recv_exact(sock, size):
    """Read exactly size bytes; reject disconnects without accepting truncation."""
    _integer(size, "size", 1)
    if size > MAX_FRAME + 4:
        raise ProtocolError("read size exceeds the protocol limit")
    chunks = bytearray()
    while len(chunks) < size:
        try:
            chunk = sock.recv(size - len(chunks))
        except OSError as exc:
            raise ProtocolError("socket read failed") from exc
        if not chunk:
            raise ProtocolError("socket closed during frame")
        if not isinstance(chunk, bytes):
            raise ProtocolError("socket returned non-byte data")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_frame(sock):
    """Read one bounded frame from a stream socket.

    The caller must configure a finite socket timeout before calling this
    function. The length is checked before the body is read or allocated.
    """
    header = recv_exact(sock, 4)
    size = struct.unpack("!I", header)[0]
    if size < 2 or size > MAX_FRAME:
        raise ProtocolError("invalid frame length")
    return decode_frame(header + recv_exact(sock, size))



def recv_exact_until(sock, size, deadline_ns, clock_ns):
    """Read exactly size bytes while recomputing the remaining deadline."""
    _integer(size, "size", 1)
    _integer(deadline_ns, "deadline_ns", 1)
    if size > MAX_FRAME + 4 or not callable(clock_ns):
        raise ProtocolError("invalid deadline-bound read parameters")
    chunks = bytearray()
    while len(chunks) < size:
        now_ns = _integer(clock_ns(), "now_ns")
        remaining_ns = deadline_ns - now_ns
        if remaining_ns <= 0:
            raise ProtocolError("event deadline expired while receiving")
        try:
            sock.settimeout(remaining_ns / 1_000_000_000)
            chunk = sock.recv(size - len(chunks))
        except OSError as exc:
            raise ProtocolError("deadline-bound socket read failed") from exc
        if not chunk:
            raise ProtocolError("socket closed during deadline-bound frame")
        if not isinstance(chunk, bytes):
            raise ProtocolError("socket returned non-byte data")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_frame_until(sock, deadline_ns, clock_ns):
    """Receive one frame without allowing fragmented reads to extend deadline."""
    header = recv_exact_until(sock, 4, deadline_ns, clock_ns)
    size = struct.unpack("!I", header)[0]
    if size < 2 or size > MAX_FRAME:
        raise ProtocolError("invalid frame length")
    return decode_frame(
        header + recv_exact_until(sock, size, deadline_ns, clock_ns))



def send_frame(sock, frame):
    """Send one already-encoded frame; caller must configure a finite timeout."""
    if not isinstance(frame, bytes) or len(frame) < 5 or len(frame) > MAX_FRAME + 4:
        raise ProtocolError("invalid outbound frame")
    size = struct.unpack("!I", frame[:4])[0]
    if size != len(frame) - 4 or size > MAX_FRAME:
        raise ProtocolError("outbound frame length mismatch")
    try:
        sock.sendall(frame)
    except OSError as exc:
        raise ProtocolError("socket write failed") from exc


def verify_peer_credentials(sock, expected_uid=0):
    """Require a connected AF_UNIX stream peer with the expected effective UID."""
    _integer(expected_uid, "expected_uid")
    if (getattr(sock, "family", None) != socket.AF_UNIX
            or (getattr(sock, "type", 0) & 0xF) != socket.SOCK_STREAM):
        raise ProtocolError("peer socket must be an AF_UNIX stream")
    if not hasattr(socket, "SO_PEERCRED"):
        raise ProtocolError("peer credential verification is unavailable")
    try:
        raw = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED,
                              struct.calcsize("3i"))
        pid, uid, gid = struct.unpack("3i", raw)
    except (OSError, struct.error) as exc:
        raise ProtocolError("could not verify socket peer credentials") from exc
    if pid <= 1 or uid != expected_uid or gid < 0:
        raise ProtocolError("socket peer is not authorised")
    return {"pid": pid, "uid": uid, "gid": gid}



def open_private_runtime_directory(directory, expected_uid=0, expected_gid=0):
    """Open and validate a systemd-managed private runtime directory.

    The returned descriptor pins the directory inode. The caller owns it and
    must close it. This function never creates or changes filesystem objects.
    """
    _integer(expected_uid, "expected_uid")
    _integer(expected_gid, "expected_gid")
    if not isinstance(directory, str) or not os.path.isabs(directory):
        raise ProtocolError("runtime directory must be an absolute path")
    flags = (os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        directory_fd = os.open(directory, flags)
        info = os.fstat(directory_fd)
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != expected_uid
                or info.st_gid != expected_gid
                or stat.S_IMODE(info.st_mode) != 0o700):
            raise ProtocolError("runtime directory ownership or mode is invalid")
        return directory_fd
    except OSError as exc:
        if "directory_fd" in locals():
            os.close(directory_fd)
        raise ProtocolError("runtime directory is unavailable or unsafe") from exc
    except Exception:
        if "directory_fd" in locals():
            os.close(directory_fd)
        raise


def bind_private_listener(directory, socket_name="broker.sock",
                          expected_uid=0, expected_gid=0, backlog=8):
    """Bind a private AF_UNIX listener without replacing an existing endpoint.

    Returns (listener, directory_fd, (device, inode)). The caller must close
    both descriptors. The socket is intentionally not unlinked on shutdown:
    systemd owns RuntimeDirectory cleanup, avoiding unsafe pathname deletion.
    """
    if (not isinstance(socket_name, str) or not socket_name
            or socket_name in (".", "..") or "/" in socket_name
            or "\\x00" in socket_name):
        raise ProtocolError("invalid socket basename")
    _integer(backlog, "backlog", 1)
    directory_fd = open_private_runtime_directory(
        directory, expected_uid, expected_gid)
    path = os.path.join(directory, socket_name)
    try:
        try:
            os.stat(socket_name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise ProtocolError("socket endpoint already exists")
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            old_umask = os.umask(0o077)
            try:
                listener.bind(path)
            finally:
                os.umask(old_umask)
            # The runtime directory is private (0700) and owned by the
            # service UID, so no untrusted peer can substitute this entry
            # between bind and chmod.
            os.chmod(path, 0o600, follow_symlinks=False)
            info = os.stat(socket_name, dir_fd=directory_fd,
                           follow_symlinks=False)
            if (not stat.S_ISSOCK(info.st_mode)
                    or info.st_uid != expected_uid or info.st_gid != expected_gid
                    or stat.S_IMODE(info.st_mode) != 0o600):
                raise ProtocolError("bound socket failed ownership or mode validation")
            listener.listen(backlog)
            return listener, directory_fd, (info.st_dev, info.st_ino)
        except Exception:
            listener.close()
            # Never unlink by pathname here. systemd removes the private
            # RuntimeDirectory after the service exits.
            raise
    except Exception:
        os.close(directory_fd)
        raise


def validate_socket_endpoint(directory, socket_path, expected_uid=0, expected_gid=0):
    """Validate a pre-created private socket and its immediate parent directory.

    This is a read-only check. The service manager must create the directory
    and socket; callers must still bind/connect using a trusted lifecycle.
    """
    _integer(expected_uid, "expected_uid")
    _integer(expected_gid, "expected_gid")
    if not isinstance(directory, str) or not isinstance(socket_path, str):
        raise ProtocolError("socket paths must be strings")
    directory = os.path.abspath(directory)
    socket_path = os.path.abspath(socket_path)
    if os.path.dirname(socket_path) != directory:
        raise ProtocolError("socket must be directly inside its runtime directory")
    name = os.path.basename(socket_path)
    if name in ("", ".", ".."):
        raise ProtocolError("invalid socket endpoint name")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        directory_fd = os.open(directory, flags)
    except OSError as exc:
        raise ProtocolError("socket runtime directory is unavailable or unsafe") from exc
    try:
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode):
            raise ProtocolError("socket runtime path is not a real directory")
        if directory_info.st_uid != expected_uid or directory_info.st_gid != expected_gid:
            raise ProtocolError("socket runtime directory ownership is invalid")
        if stat.S_IMODE(directory_info.st_mode) & 0o077:
            raise ProtocolError("socket runtime directory is accessible by group or world")
        try:
            socket_info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as exc:
            raise ProtocolError("socket endpoint is unavailable") from exc
        if not stat.S_ISSOCK(socket_info.st_mode):
            raise ProtocolError("socket endpoint is not a Unix socket")
        if socket_info.st_uid != expected_uid or socket_info.st_gid != expected_gid:
            raise ProtocolError("socket endpoint ownership is invalid")
        if stat.S_IMODE(socket_info.st_mode) != 0o600:
            raise ProtocolError("socket endpoint permissions must be 0600")
    finally:
        os.close(directory_fd)
    return True


def accept_authenticated_connection(listener, expected_uid=0, timeout=1.0):
    """Accept one bounded-time AF_UNIX stream connection and verify its peer."""
    _integer(expected_uid, "expected_uid")
    if (getattr(listener, "family", None) != socket.AF_UNIX
            or (getattr(listener, "type", 0) & 0xF) != socket.SOCK_STREAM):
        raise ProtocolError("listener must be an AF_UNIX stream")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 30:
        raise ProtocolError("connection timeout must be between 0 and 30 seconds")
    try:
        listener.settimeout(float(timeout))
        connection, _ = listener.accept()
    except OSError as exc:
        raise ProtocolError("authenticated connection accept failed or timed out") from exc
    try:
        connection.settimeout(float(timeout))
        credentials = verify_peer_credentials(connection, expected_uid)
        return connection, credentials
    except Exception:
        connection.close()
        raise


def receive_verdict(connection, outstanding, now_ns):
    """Read one verdict and consume only its matching outstanding event."""
    if not isinstance(outstanding, OutstandingEvents):
        raise ProtocolError("invalid outstanding-event registry")
    message = recv_frame(connection)
    if message.get("type") != "verdict":
        raise ProtocolError("broker expected a verdict message")
    verdict = outstanding.complete(message["event_id"], message["verdict"], now_ns)
    return message["event_id"], verdict


def send_event_notification(connection, outstanding, event_id, event, pid, uid,
                            device, inode, deadline_ns, now_ns):
    """Register and send one bounded event notification to the Guard parent.

    The caller must use a connected, authenticated AF_UNIX stream and a finite
    socket timeout. A failed write leaves the ID pending until the caller
    expires it; IDs are never reused within this registry's lifetime.
    """
    if not isinstance(outstanding, OutstandingEvents):
        raise ProtocolError("invalid outstanding-event registry")
    frame = encode_event(event_id, event, pid, uid, device, inode, deadline_ns)
    outstanding.register(event_id, deadline_ns, now_ns)
    send_frame(connection, frame)
    return event_id


def request_event_verdict(connection, outstanding, event_id, event, pid, uid,
                          device, inode, deadline_ns, clock_ns):
    """Send one event and wait only until its monotonic permission deadline.

    The connection must already be authenticated. Its prior timeout is
    restored after the exchange. Any transport/protocol failure abandons the
    pending ID; callers must apply their documented fail-open kernel response.
    """
    if not callable(clock_ns):
        raise ProtocolError("monotonic clock callback is required")
    now_ns = clock_ns()
    _integer(now_ns, "now_ns")
    _integer(deadline_ns, "deadline_ns", 1)
    remaining_ns = deadline_ns - now_ns
    if remaining_ns <= 0:
        raise ProtocolError("event deadline has passed")
    previous_timeout = connection.gettimeout()
    timeout = remaining_ns / 1_000_000_000
    if previous_timeout is not None:
        timeout = min(timeout, previous_timeout)
    if timeout <= 0:
        raise ProtocolError("connection timeout leaves no response time")
    try:
        connection.settimeout(timeout)
        send_event_notification(connection, outstanding, event_id, event,
                                pid, uid, device, inode, deadline_ns, now_ns)
        message = recv_frame_until(connection, deadline_ns, clock_ns)
        if message.get("type") != "verdict":
            raise ProtocolError("broker expected a verdict message")
        if message["event_id"] != event_id:
            raise ProtocolError("verdict does not match requested event")
        return outstanding.complete(message["event_id"], message["verdict"],
                                    clock_ns())
    except Exception:
        if event_id in outstanding.pending:
            outstanding.discard(event_id)
        raise
    finally:
        connection.settimeout(previous_timeout)
