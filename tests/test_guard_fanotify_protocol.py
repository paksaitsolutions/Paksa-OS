"""Tests for the isolated Guard fanotify broker IPC protocol."""
import importlib.util
import json
import os
import socket
import tempfile
import struct
import unittest
from pathlib import Path
from unittest.mock import Mock

SOURCE = (Path(__file__).resolve().parents[1] /
          "overlay/usr/lib/@OS_ID@/guard_fanotify_protocol.py")
SPEC = importlib.util.spec_from_file_location("guard_fanotify_protocol", SOURCE)
protocol = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(protocol)


def raw_message(value):
    body = json.dumps(value, separators=(",", ":")).encode("ascii")
    return struct.pack("!I", len(body)) + body


class FrameTests(unittest.TestCase):
    def test_event_round_trip(self):
        frame = protocol.encode_event(1, "open_permission", 123, 1000, 7, 9, 5000)
        message = protocol.decode_frame(frame)
        self.assertEqual(message["event_id"], 1)
        self.assertEqual(message["event"], "open_permission")

    def test_verdict_round_trip(self):
        self.assertEqual(protocol.decode_frame(protocol.encode_verdict(4, "DENY"))["verdict"], "DENY")

    def test_rejects_truncated_and_length_mismatch(self):
        frame = protocol.encode_verdict(1, "ALLOW")
        for broken in (b"", frame[:3], frame[:-1], frame + b"x"):
            with self.subTest(frame=broken), self.assertRaises(protocol.ProtocolError):
                protocol.decode_frame(broken)

    def test_rejects_oversized_frame_before_json_parse(self):
        with self.assertRaisesRegex(protocol.ProtocolError, "length"):
            protocol.decode_frame(struct.pack("!I", protocol.MAX_FRAME + 1) + b"{}")

    def test_rejects_non_ascii_and_invalid_json(self):
        for body in (b"\xff", b"{bad"):
            frame = struct.pack("!I", len(body)) + body
            with self.assertRaises(protocol.ProtocolError):
                protocol.decode_frame(frame)

    def test_rejects_duplicate_json_keys(self):
        body = b'{"version":1,"version":1,"type":"verdict","event_id":1,"verdict":"ALLOW"}'
        with self.assertRaisesRegex(protocol.ProtocolError, "duplicate"):
            protocol.decode_frame(struct.pack("!I", len(body)) + body)

    def test_rejects_unknown_version_and_fields(self):
        good = {"version": 2, "type": "verdict", "event_id": 1, "verdict": "ALLOW"}
        with self.assertRaisesRegex(protocol.ProtocolError, "version"):
            protocol.decode_frame(raw_message(good))
        good["version"] = 1; good["extra"] = True
        with self.assertRaisesRegex(protocol.ProtocolError, "fields"):
            protocol.decode_frame(raw_message(good))

    def test_rejects_boolean_or_negative_integer_fields(self):
        base = {"version": 1, "type": "event", "event_id": 1,
                "event": "modify", "pid": 10, "uid": 1000,
                "device": 1, "inode": 2, "deadline_ns": 500}
        for key, value in (("pid", True), ("uid", -1), ("event_id", 0),
                           ("deadline_ns", 0)):
            changed = dict(base); changed[key] = value
            with self.subTest(key=key), self.assertRaises(protocol.ProtocolError):
                protocol.decode_frame(raw_message(changed))

    def test_rejects_unknown_event_and_verdict(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.encode_event(1, "execute", 2, 1000, 1, 1, 500)
        with self.assertRaises(protocol.ProtocolError):
            protocol.encode_verdict(1, "RUN_COMMAND")
        with self.assertRaises(protocol.ProtocolError):
            protocol.encode_event(1, [], 2, 1000, 1, 1, 500)
        with self.assertRaises(protocol.ProtocolError):
            protocol.encode_verdict(1, [])
        event = {"version": 1, "type": "event", "event_id": 1,
                 "event": [], "pid": 2, "uid": 1000, "device": 1,
                 "inode": 1, "deadline_ns": 500}
        with self.assertRaises(protocol.ProtocolError):
            protocol.decode_frame(raw_message(event))
        verdict = {"version": 1, "type": "verdict", "event_id": 1, "verdict": []}
        with self.assertRaises(protocol.ProtocolError):
            protocol.decode_frame(raw_message(verdict))

    def test_rejects_non_object_message(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.decode_frame(raw_message([]))


class LifecycleTests(unittest.TestCase):
    def test_event_can_be_completed_once(self):
        events = protocol.OutstandingEvents()
        events.register(10, 1000, 100)
        self.assertEqual(events.complete(10, "ALLOW", 999), "ALLOW")
        with self.assertRaises(protocol.ProtocolError):
            events.complete(10, "ALLOW", 999)

    def test_rejects_stale_or_duplicate_registration(self):
        events = protocol.OutstandingEvents()
        events.register(10, 1000, 100)
        events.register(11, 1000, 100)
        for event_id in (10, 9, 11):
            if event_id == 11:
                events.complete(11, "ALLOW", 200)
            with self.subTest(event_id=event_id), self.assertRaises(protocol.ProtocolError):
                events.register(event_id, 2000, 100)

    def test_unhashable_verdict_is_rejected(self):
        events = protocol.OutstandingEvents()
        events.register(1, 100, 1)
        with self.assertRaises(protocol.ProtocolError):
            events.complete(1, [], 2)

    def test_expired_reply_is_rejected_and_removed(self):
        events = protocol.OutstandingEvents()
        events.register(1, 100, 1)
        with self.assertRaisesRegex(protocol.ProtocolError, "after"):
            events.complete(1, "DENY", 100)
        self.assertEqual(events.pending, {})

    def test_expire_returns_and_removes_pending_ids(self):
        events = protocol.OutstandingEvents()
        events.register(1, 100, 1); events.register(2, 200, 1)
        self.assertEqual(events.expire(100), [1])
        self.assertEqual(events.pending, {2: 200})

    def test_queue_is_bounded(self):
        events = protocol.OutstandingEvents(maximum=1)
        events.register(1, 100, 1)
        with self.assertRaisesRegex(protocol.ProtocolError, "full"):
            events.register(2, 100, 1)

    def test_invalid_pending_limit_is_rejected(self):
        for limit in (0, protocol.MAX_PENDING + 1, True):
            with self.assertRaises(ValueError):
                protocol.OutstandingEvents(limit)


class SocketFilesystemTests(unittest.TestCase):
    def test_accepts_private_owned_socket_endpoint(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "guard")
            os.mkdir(directory, 0o700)
            path = os.path.join(directory, "broker.sock")
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(path)
                os.chmod(path, 0o600)
                self.assertTrue(protocol.validate_socket_endpoint(
                    directory, path, os.geteuid(), os.getegid()))
            finally:
                peer.close()

    def test_rejects_symlink_socket_and_wrong_permissions(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "guard")
            os.mkdir(directory, 0o700)
            path = os.path.join(directory, "broker.sock")
            target = os.path.join(directory, "target")
            Path(target).write_text("not a socket")
            os.symlink(target, path)
            with self.assertRaises(protocol.ProtocolError):
                protocol.validate_socket_endpoint(
                    directory, path, os.geteuid(), os.getegid())
            os.unlink(path)

            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(path)
                os.chmod(path, 0o666)
                with self.assertRaisesRegex(protocol.ProtocolError, "permissions"):
                    protocol.validate_socket_endpoint(
                        directory, path, os.geteuid(), os.getegid())
            finally:
                peer.close()

    def test_rejects_symlink_runtime_directory(self):
        with tempfile.TemporaryDirectory() as root:
            real = os.path.join(root, "real")
            os.mkdir(real, 0o700)
            alias = os.path.join(root, "alias")
            os.symlink(real, alias)
            path = os.path.join(alias, "broker.sock")
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(os.path.join(real, "broker.sock"))
                os.chmod(os.path.join(real, "broker.sock"), 0o600)
                with self.assertRaises(protocol.ProtocolError):
                    protocol.validate_socket_endpoint(
                        alias, path, os.geteuid(), os.getegid())
            finally:
                peer.close()

    def test_rejects_directory_or_socket_owner_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "guard")
            os.mkdir(directory, 0o700)
            path = os.path.join(directory, "broker.sock")
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(path)
                os.chmod(path, 0o600)
                with self.assertRaises(protocol.ProtocolError):
                    protocol.validate_socket_endpoint(
                        directory, path, os.geteuid() + 1, os.getegid())
                with self.assertRaises(protocol.ProtocolError):
                    protocol.validate_socket_endpoint(
                        directory, path, os.geteuid(), os.getegid() + 1)
            finally:
                peer.close()

    def test_rejects_group_or_world_accessible_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "guard")
            os.mkdir(directory, 0o700)
            path = os.path.join(directory, "broker.sock")
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(path)
                os.chmod(path, 0o600)
                os.chmod(directory, 0o750)
                with self.assertRaisesRegex(protocol.ProtocolError, "accessible"):
                    protocol.validate_socket_endpoint(
                        directory, path, os.geteuid(), os.getegid())
            finally:
                peer.close()

    def test_rejects_writable_directory_and_path_escape(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "guard")
            os.mkdir(directory, 0o700)
            os.chmod(directory, 0o777)
            path = os.path.join(directory, "broker.sock")
            peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                peer.bind(path)
                os.chmod(path, 0o600)
                with self.assertRaisesRegex(protocol.ProtocolError, "accessible"):
                    protocol.validate_socket_endpoint(
                        directory, path, os.geteuid(), os.getegid())
                with self.assertRaises(protocol.ProtocolError):
                    protocol.validate_socket_endpoint(
                        directory, os.path.join(root, "outside.sock"),
                        os.geteuid(), os.getegid())
            finally:
                peer.close()


class PeerCredentialTests(unittest.TestCase):
    def test_accepts_only_expected_root_peer(self):
        peer = Mock()
        peer.family = socket.AF_UNIX
        peer.type = socket.SOCK_STREAM
        peer.getsockopt.return_value = struct.pack("3i", 42, 0, 0)
        self.assertEqual(protocol.verify_peer_credentials(peer),
                         {"pid": 42, "uid": 0, "gid": 0})

    def test_rejects_non_unix_or_non_stream_socket(self):
        for family, kind in ((socket.AF_INET, socket.SOCK_STREAM),
                             (socket.AF_UNIX, socket.SOCK_DGRAM)):
            peer = Mock()
            peer.family = family
            peer.type = kind
            with self.assertRaisesRegex(protocol.ProtocolError, "AF_UNIX stream"):
                protocol.verify_peer_credentials(peer)

    def test_stream_transport_handles_fragmented_frames(self):
        left, right = socket.socketpair()
        try:
            frame = protocol.encode_verdict(7, "ALLOW")
            for byte in frame:
                right.sendall(bytes([byte]))
            self.assertEqual(protocol.recv_frame(left)["event_id"], 7)
        finally:
            left.close()
            right.close()

    def test_stream_transport_rejects_disconnect_and_oversize(self):
        left, right = socket.socketpair()
        right.close()
        try:
            with self.assertRaisesRegex(protocol.ProtocolError, "closed"):
                protocol.recv_frame(left)
        finally:
            left.close()

        left, right = socket.socketpair()
        try:
            right.sendall(struct.pack("!I", protocol.MAX_FRAME + 1))
            with self.assertRaisesRegex(protocol.ProtocolError, "length"):
                protocol.recv_frame(left)
        finally:
            left.close()
            right.close()

    def test_send_frame_rejects_unframed_data(self):
        peer = Mock()
        with self.assertRaises(protocol.ProtocolError):
            protocol.send_frame(peer, b"not a frame")
        peer.sendall.assert_not_called()

    def test_rejects_wrong_uid_and_invalid_pid(self):
        for raw in (struct.pack("3i", 42, 1000, 1000),
                    struct.pack("3i", 1, 0, 0)):
            peer = Mock()
            peer.family = socket.AF_UNIX
            peer.type = socket.SOCK_STREAM
            peer.getsockopt.return_value = raw
            with self.assertRaises(protocol.ProtocolError):
                protocol.verify_peer_credentials(peer)

    def test_mismatched_reply_cannot_consume_another_pending_event(self):
        client, parent = socket.socketpair()
        events = protocol.OutstandingEvents()
        events.register(24, 5_000_000_000, 1_000_000_000)
        import threading
        worker = threading.Thread(
            target=lambda: (protocol.recv_frame(parent),
                            parent.sendall(protocol.encode_verdict(24, "ALLOW"))))
        worker.start()
        try:
            with self.assertRaisesRegex(protocol.ProtocolError, "does not match"):
                protocol.request_event_verdict(
                    client, events, 25, "modify", 123, 1000, 5, 9,
                    5_000_000_000, lambda: 1_000_000_000)
            self.assertEqual(events.pending, {24: 5_000_000_000})
        finally:
            worker.join(timeout=2)
            client.close()
            parent.close()


class PermissionResponseLedgerTests(unittest.TestCase):
    def test_responds_once_and_rejects_duplicate_response(self):
        ledger = protocol.PermissionResponseLedger()
        ledger.register(1, 1000, 100)
        responses = []
        self.assertEqual(
            ledger.respond_once(1, "DENY", 999,
                                lambda event_id, verdict: responses.append((event_id, verdict))),
            "DENY")
        self.assertEqual(responses, [(1, "DENY")])
        with self.assertRaisesRegex(protocol.ProtocolError, "already answered"):
            ledger.respond_once(1, "ALLOW", 999, lambda *_: self.fail("duplicate write"))

    def test_late_verdict_is_converted_to_fail_open_allow(self):
        ledger = protocol.PermissionResponseLedger()
        ledger.register(2, 1000, 100)
        responses = []
        selected = ledger.respond_once(
            2, "DENY", 1000, lambda event_id, verdict: responses.append((event_id, verdict)))
        self.assertEqual(selected, "ALLOW")
        self.assertEqual(responses, [(2, "ALLOW")])

    def test_expiry_allows_each_event_exactly_once(self):
        ledger = protocol.PermissionResponseLedger()
        ledger.register(3, 100, 1)
        ledger.register(4, 200, 1)
        responses = []
        self.assertEqual(
            ledger.expire_and_allow(
                100, lambda event_id, verdict: responses.append((event_id, verdict))),
            [(3, "ALLOW")])
        self.assertEqual(responses, [(3, "ALLOW")])
        self.assertEqual(ledger.pending, {4: 200})

    def test_queue_saturation_does_not_register_extra_event(self):
        ledger = protocol.PermissionResponseLedger(maximum=1)
        ledger.register(5, 1000, 1)
        with self.assertRaisesRegex(protocol.ProtocolError, "full"):
            ledger.register(6, 1000, 1)
        self.assertEqual(ledger.pending, {5: 1000})

    def test_queue_saturation_immediately_allows_and_consumes_id(self):
        ledger = protocol.PermissionResponseLedger(maximum=1)
        ledger.register(5, 1000, 1)
        responses = []
        result = ledger.register_or_allow(
            6, 1000, 2,
            lambda event_id, verdict: responses.append((event_id, verdict)))
        self.assertEqual(result, "ALLOW")
        self.assertEqual(responses, [(6, "ALLOW")])
        self.assertEqual(ledger.pending, {5: 1000})
        with self.assertRaisesRegex(protocol.ProtocolError, "stale"):
            ledger.register_or_allow(6, 1000, 2, lambda *_: self.fail("replayed event"))

    def test_saturation_allow_write_failure_is_not_retryable(self):
        ledger = protocol.PermissionResponseLedger(maximum=1)
        ledger.register(5, 1000, 1)
        calls = []
        def fail(event_id, verdict):
            calls.append((event_id, verdict))
            raise OSError("write failed")
        with self.assertRaisesRegex(protocol.ProtocolError, "not retryable"):
            ledger.register_or_allow(6, 1000, 2, fail)
        self.assertEqual(calls, [(6, "ALLOW")])
        with self.assertRaises(protocol.ProtocolError):
            ledger.register_or_allow(6, 1000, 2, fail)

    def test_failed_kernel_write_is_not_retried(self):
        ledger = protocol.PermissionResponseLedger()
        ledger.register(7, 1000, 1)
        calls = []
        def failed_write(event_id, verdict):
            calls.append((event_id, verdict))
            raise OSError("simulated fanotify write failure")
        with self.assertRaisesRegex(protocol.ProtocolError, "not retryable"):
            ledger.respond_once(7, "DENY", 2, failed_write)
        with self.assertRaises(protocol.ProtocolError):
            ledger.respond_once(7, "ALLOW", 3, failed_write)
        self.assertEqual(calls, [(7, "DENY")])

    def test_expiry_attempts_all_events_even_if_one_write_fails(self):
        ledger = protocol.PermissionResponseLedger()
        ledger.register(8, 100, 1)
        ledger.register(9, 100, 1)
        calls = []
        def writer(event_id, verdict):
            calls.append((event_id, verdict))
            if event_id == 8:
                raise OSError("simulated write failure")
        with self.assertRaisesRegex(protocol.ProtocolError, "not retryable"):
            ledger.expire_and_allow(100, writer)
        self.assertEqual(calls, [(8, "ALLOW"), (9, "ALLOW")])
        self.assertEqual(ledger.pending, {})

    def test_invalid_limits_and_verdicts_are_rejected(self):
        for maximum in (0, protocol.MAX_PENDING + 1, True):
            with self.assertRaises(ValueError):
                protocol.PermissionResponseLedger(maximum)
        ledger = protocol.PermissionResponseLedger()
        ledger.register(10, 100, 1)
        with self.assertRaises(protocol.ProtocolError):
            ledger.respond_once(10, [], 2, lambda *_: None)
        self.assertIn(10, ledger.pending)

    def test_concurrent_duplicate_response_writes_at_most_once(self):
        import threading
        ledger = protocol.PermissionResponseLedger()
        ledger.register(11, 1000, 1)
        calls = []
        barrier = threading.Barrier(3)
        outcomes = []
        def worker(verdict):
            barrier.wait()
            try:
                outcomes.append(ledger.respond_once(
                    11, verdict, 2,
                    lambda event_id, selected: calls.append((event_id, selected))))
            except protocol.ProtocolError:
                outcomes.append("rejected")
        threads = [threading.Thread(target=worker, args=(v,)) for v in ("ALLOW", "DENY")]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=2)
        self.assertEqual(len(calls), 1)
        self.assertEqual(outcomes.count("rejected"), 1)
        self.assertEqual(len(outcomes), 2)


if __name__ == "__main__":
    unittest.main()


class SocketLifecycleTests(unittest.TestCase):
    def test_opens_only_private_owned_runtime_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            fd = protocol.open_private_runtime_directory(
                directory, os.geteuid(), os.getegid())
            try:
                self.assertTrue(os.fstat(fd).st_mode)
            finally:
                os.close(fd)
            os.chmod(directory, 0o750)
            with self.assertRaises(protocol.ProtocolError):
                protocol.open_private_runtime_directory(
                    directory, os.geteuid(), os.getegid())

    def test_rejects_symlink_runtime_directory(self):
        with tempfile.TemporaryDirectory() as root:
            real = os.path.join(root, "real")
            os.mkdir(real, 0o700)
            alias = os.path.join(root, "alias")
            os.symlink(real, alias)
            with self.assertRaises(protocol.ProtocolError):
                protocol.open_private_runtime_directory(
                    alias, os.geteuid(), os.getegid())

    def test_binds_private_listener_and_returns_pinned_identity(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            listener, directory_fd, identity = protocol.bind_private_listener(
                directory, expected_uid=os.geteuid(),
                expected_gid=os.getegid())
            try:
                info = os.stat("broker.sock", dir_fd=directory_fd,
                               follow_symlinks=False)
                self.assertTrue(stat_is_socket(info.st_mode))
                self.assertEqual((info.st_dev, info.st_ino), identity)
                self.assertEqual(info.st_uid, os.geteuid())
                self.assertEqual(info.st_gid, os.getegid())
                self.assertEqual(os.stat("broker.sock", dir_fd=directory_fd).st_mode & 0o777, 0o600)
                self.assertEqual(listener.family, socket.AF_UNIX)
                self.assertEqual(listener.type & 0xF, socket.SOCK_STREAM)
            finally:
                listener.close()
                os.close(directory_fd)

    def test_refuses_existing_socket_regular_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            path = os.path.join(directory, "broker.sock")
            Path(path).write_text("preserve me")
            with self.assertRaisesRegex(protocol.ProtocolError, "already exists"):
                protocol.bind_private_listener(
                    directory, expected_uid=os.geteuid(),
                    expected_gid=os.getegid())
            self.assertEqual(Path(path).read_text(), "preserve me")
            os.unlink(path)
            target = os.path.join(directory, "target")
            Path(target).write_text("target")
            os.symlink(target, path)
            with self.assertRaisesRegex(protocol.ProtocolError, "already exists"):
                protocol.bind_private_listener(
                    directory, expected_uid=os.geteuid(),
                    expected_gid=os.getegid())
            self.assertTrue(os.path.islink(path))

    def test_refuses_invalid_socket_basename(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            for name in ("", ".", "..", "../outside", "sub/socket", "\\x00"):
                with self.subTest(name=name), self.assertRaises(protocol.ProtocolError):
                    protocol.bind_private_listener(
                        directory, name, os.geteuid(), os.getegid())

    def test_does_not_remove_socket_on_listener_close(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            listener, directory_fd, identity = protocol.bind_private_listener(
                directory, expected_uid=os.geteuid(),
                expected_gid=os.getegid())
            listener.close()
            try:
                info = os.stat("broker.sock", dir_fd=directory_fd,
                               follow_symlinks=False)
                self.assertEqual((info.st_dev, info.st_ino), identity)
            finally:
                os.close(directory_fd)


def stat_is_socket(mode):
    import stat
    return stat.S_ISSOCK(mode)


class AuthenticatedTransportTests(unittest.TestCase):
    def test_accepts_authenticated_local_stream_peer(self):
        with tempfile.TemporaryDirectory() as root:
            directory = os.path.join(root, "runtime")
            os.mkdir(directory, 0o700)
            listener, directory_fd, _ = protocol.bind_private_listener(
                directory, expected_uid=os.geteuid(), expected_gid=os.getegid())
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                listener.settimeout(1)
                client.connect(os.path.join(directory, "broker.sock"))
                connection, credentials = protocol.accept_authenticated_connection(
                    listener, expected_uid=os.geteuid(), timeout=1)
                try:
                    self.assertEqual(credentials["uid"], os.geteuid())
                    self.assertEqual(credentials["pid"] > 1, True)
                finally:
                    connection.close()
            finally:
                client.close()
                listener.close()
                os.close(directory_fd)

    def test_rejects_non_stream_listener_and_invalid_timeout(self):
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            with self.assertRaises(protocol.ProtocolError):
                protocol.accept_authenticated_connection(listener)
        finally:
            listener.close()
        listener = Mock()
        listener.family = socket.AF_UNIX
        listener.type = socket.SOCK_STREAM
        for timeout in (0, -1, 31, True, "1"):
            with self.subTest(timeout=timeout), self.assertRaises(protocol.ProtocolError):
                protocol.accept_authenticated_connection(listener, timeout=timeout)
        listener.accept.assert_not_called()

    def test_receives_only_matching_single_use_verdict(self):
        events = protocol.OutstandingEvents()
        events.register(3, 1000, 100)
        left, right = socket.socketpair()
        try:
            right.sendall(protocol.encode_verdict(3, "DENY"))
            self.assertEqual(protocol.receive_verdict(left, events, 999),
                             (3, "DENY"))
            self.assertEqual(events.pending, {})
        finally:
            left.close()
            right.close()

    def test_rejects_event_frame_where_verdict_expected(self):
        events = protocol.OutstandingEvents()
        events.register(3, 1000, 100)
        left, right = socket.socketpair()
        try:
            right.sendall(protocol.encode_event(3, "modify", 10, 1000, 1, 2, 900))
            with self.assertRaisesRegex(protocol.ProtocolError, "expected a verdict"):
                protocol.receive_verdict(left, events, 200)
            self.assertIn(3, events.pending)
        finally:
            left.close()
            right.close()

    def test_rejects_wrong_event_id_and_expired_verdict(self):
        for event_id, now in ((4, 200), (3, 1000)):
            events = protocol.OutstandingEvents()
            events.register(3, 1000, 100)
            left, right = socket.socketpair()
            try:
                right.sendall(protocol.encode_verdict(event_id, "ALLOW"))
                with self.assertRaises(protocol.ProtocolError):
                    protocol.receive_verdict(left, events, now)
            finally:
                left.close()
                right.close()


class EventNotificationTests(unittest.TestCase):
    def test_sends_event_and_registers_deadline_before_write(self):
        events = protocol.OutstandingEvents()
        left, right = socket.socketpair()
        try:
            self.assertEqual(protocol.send_event_notification(
                left, events, 8, "open_permission", 42, 1000, 7, 9,
                5000, 100), 8)
            message = protocol.recv_frame(right)
            self.assertEqual(message["event_id"], 8)
            self.assertEqual(message["event"], "open_permission")
            self.assertEqual(events.pending, {8: 5000})
        finally:
            left.close()
            right.close()

    def test_rejects_full_queue_without_sending(self):
        events = protocol.OutstandingEvents(maximum=1)
        events.register(1, 5000, 100)
        left, right = socket.socketpair()
        try:
            with self.assertRaisesRegex(protocol.ProtocolError, "full"):
                protocol.send_event_notification(
                    left, events, 2, "modify", 42, 1000, 7, 9, 5000, 100)
            right.settimeout(0.05)
            with self.assertRaises(socket.timeout):
                right.recv(1)
        finally:
            left.close()
            right.close()


class DeadlineBoundExchangeTests(unittest.TestCase):
    def test_round_trip_uses_monotonic_deadline_and_restores_timeout(self):
        client, parent = socket.socketpair()
        client.settimeout(4.0)
        events = protocol.OutstandingEvents()
        observed = []
        def parent_side():
            event = protocol.recv_frame(parent)
            observed.append(event)
            parent.sendall(protocol.encode_verdict(event["event_id"], "ALLOW"))
        import threading
        worker = threading.Thread(target=parent_side)
        worker.start()
        try:
            verdict = protocol.request_event_verdict(
                client, events, 21, "open_permission", 123, 1000, 5, 9,
                5_000_000_000, lambda: 1_000_000_000)
            self.assertEqual(verdict, "ALLOW")
            self.assertEqual(client.gettimeout(), 4.0)
            self.assertEqual(observed[0]["event_id"], 21)
            self.assertEqual(events.pending, {})
        finally:
            worker.join(timeout=2)
            client.close()
            parent.close()


    def test_fragmented_verdict_cannot_extend_absolute_deadline(self):
        import threading
        import time
        client, parent = socket.socketpair()
        client.settimeout(3.0)
        events = protocol.OutstandingEvents()
        frame = protocol.encode_verdict(26, "ALLOW")
        def slow_sender():
            try:
                for byte in frame:
                    parent.sendall(bytes([byte]))
                    time.sleep(0.04)
            except OSError:
                pass
        worker = threading.Thread(target=slow_sender)
        worker.start()
        deadline = time.monotonic_ns() + 120_000_000
        try:
            with self.assertRaisesRegex(protocol.ProtocolError, "deadline-bound socket read failed|deadline expired"):
                protocol.request_event_verdict(
                    client, events, 26, "modify", 123, 1000, 5, 9,
                    deadline, time.monotonic_ns)
            self.assertEqual(client.gettimeout(), 3.0)
            self.assertEqual(events.pending, {})
        finally:
            worker.join(timeout=2)
            client.close()
            parent.close()

    def test_expired_deadline_is_rejected_before_transmission(self):
        client, parent = socket.socketpair()
        events = protocol.OutstandingEvents()
        try:
            with self.assertRaisesRegex(protocol.ProtocolError, "passed"):
                protocol.request_event_verdict(
                    client, events, 22, "modify", 123, 1000, 5, 9,
                    100, lambda: 100)
            self.assertEqual(events.pending, {})
            parent.settimeout(0.05)
            with self.assertRaises(socket.timeout):
                parent.recv(1)
        finally:
            client.close()
            parent.close()

    def test_mismatched_reply_is_rejected_and_pending_event_discarded(self):
        client, parent = socket.socketpair()
        events = protocol.OutstandingEvents()
        import threading
        worker = threading.Thread(
            target=lambda: (protocol.recv_frame(parent),
                            parent.sendall(protocol.encode_verdict(99, "DENY"))))
        worker.start()
        try:
            with self.assertRaises(protocol.ProtocolError):
                protocol.request_event_verdict(
                    client, events, 23, "modify", 123, 1000, 5, 9,
                    5_000_000_000, lambda: 1_000_000_000)
            self.assertEqual(events.pending, {})
        finally:
            worker.join(timeout=2)
            client.close()
            parent.close()
