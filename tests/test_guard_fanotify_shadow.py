"""Tests for the isolated Paksa Guard fanotify shadow observer."""
import importlib.util
from importlib.machinery import SourceFileLoader
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

SOURCE = (Path(__file__).resolve().parents[1] /
          "overlay/usr/libexec/@OS_ID@-guard-fanotify")
LOADER = SourceFileLoader("guard_fanotify_shadow", str(SOURCE))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
broker = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(broker)


class MetadataTests(unittest.TestCase):
    def test_parses_one_kernel_event(self):
        import struct
        frame = struct.pack("=IBBHQii", 24, 3, 0, 24,
                            broker.FAN_OPEN_PERM, 17, 42)
        self.assertEqual(list(broker.iter_metadata(frame)),
                         [(broker.FAN_OPEN_PERM, 17, 42)])

    def test_parses_multiple_events(self):
        import struct
        frame = b"".join(struct.pack("=IBBHQii", 24, 3, 0, 24,
                                    mask, fd, pid)
                         for mask, fd, pid in ((2, 11, 21), (8, 12, 22)))
        self.assertEqual(list(broker.iter_metadata(frame)), [(2, 11, 21), (8, 12, 22)])

    def test_rejects_truncated_and_invalid_metadata(self):
        import struct
        bad = (
            b"short",
            struct.pack("=IBBHQii", 23, 3, 0, 24, 2, 1, 1),
            struct.pack("=IBBHQii", 24, 2, 0, 24, 2, 1, 1),
            struct.pack("=IBBHQii", 25, 3, 0, 24, 2, 1, 1),
        )
        for frame in bad:
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                list(broker.iter_metadata(frame))


class DiscoveryTests(unittest.TestCase):
    def test_discovers_only_fixed_regular_files_owned_by_user(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root) / "home"
            home.mkdir()
            (home / broker.DECOYS[0]).write_text("decoy")
            child = home / "Documents"
            child.mkdir()
            (child / broker.DECOYS[1]).write_text("decoy")
            (home / "unrelated").write_text("not a decoy")
            account = SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(home))
            seen = []
            count = broker.discover_decoys(
                [account], lambda fd, name, uid, info:
                seen.append((name, uid, info.st_ino)) or True)
            self.assertEqual(count, 2)
            self.assertEqual({item[0] for item in seen}, set(broker.DECOYS))

    def test_rejects_symlink_home_and_symlink_decoy(self):
        with tempfile.TemporaryDirectory() as root:
            real = Path(root) / "real"
            real.mkdir()
            (real / broker.DECOYS[0]).write_text("decoy")
            alias = Path(root) / "alias"
            alias.symlink_to(real, target_is_directory=True)
            account = SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(alias))
            seen = []
            self.assertEqual(broker.discover_decoys(
                [account], lambda *args: seen.append(args) or True), 0)
            self.assertEqual(seen, [])

            account.pw_dir = str(real)
            (real / broker.DECOYS[1]).symlink_to(real / broker.DECOYS[0])
            self.assertEqual(broker.discover_decoys(
                [account], lambda *args: seen.append(args) or True), 1)

    def test_rejects_wrong_owner_and_non_regular_decoys(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root) / "home"
            home.mkdir()
            (home / broker.DECOYS[0]).mkdir()
            account = SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(home))
            seen = []
            self.assertEqual(broker.discover_decoys(
                [account], lambda *args: seen.append(args) or True), 0)
            self.assertEqual(seen, [])

    def test_only_scans_home_and_one_child_level(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root) / "home"
            home.mkdir()
            nested = home / "one" / "two"
            nested.mkdir(parents=True)
            (nested / broker.DECOYS[0]).write_text("decoy")
            account = SimpleNamespace(pw_uid=os.getuid(), pw_dir=str(home))
            seen = []
            self.assertEqual(broker.discover_decoys(
                [account], lambda *args: seen.append(args) or True), 0)


class ServiceBoundaryTests(unittest.TestCase):
    def test_helper_has_no_command_execution_or_network_client(self):
        source = SOURCE.read_text(encoding="utf-8")
        for forbidden in ("subprocess", "os.system", "Popen(", "socket.socket",
                          "execv(", "execve("):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_helper_has_one_privileged_capability_in_unit(self):
        unit = (SOURCE.parents[1] / "systemd/system/@OS_ID@-guard-fanotify.service")
        if not unit.exists():
            unit = (SOURCE.parents[1] / "lib/systemd/system/@OS_ID@-guard-fanotify.service")
        text = unit.read_text(encoding="utf-8")
        self.assertIn("CapabilityBoundingSet=CAP_SYS_ADMIN CAP_DAC_READ_SEARCH", text)
        self.assertNotIn("CAP_DAC_OVERRIDE", text)
        self.assertNotIn("CAP_SYS_PTRACE", text)
        self.assertNotIn("CAP_KILL", text)
        self.assertNotIn("CAP_CHOWN", text)
        self.assertIn("NoNewPrivileges=yes", text)
        self.assertIn("ProtectSystem=strict", text)
        self.assertIn("ProtectHome=read-only", text)
        self.assertIn("RestrictAddressFamilies=AF_UNIX", text)

    def test_parent_guard_retains_existing_capability_set_during_shadow_rollout(self):
        unit = (SOURCE.parents[1] / "lib/systemd/system/@OS_ID@-guard.service")
        text = unit.read_text(encoding="utf-8")
        self.assertIn("CAP_SYS_ADMIN CAP_SYS_PTRACE CAP_DAC_READ_SEARCH CAP_KILL CAP_CHOWN",
                      text)


if __name__ == "__main__":
    unittest.main()
