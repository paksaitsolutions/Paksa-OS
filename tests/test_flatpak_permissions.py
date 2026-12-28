"""Tests for read-only Flatpak permission auditing."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
SOURCE=Path(__file__).resolve().parents[1]/"overlay/usr/lib/@OS_ID@/flatpak_permissions.py"
SPEC=importlib.util.spec_from_file_location("paksa_flatpak_permissions",SOURCE)
MOD=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MOD)

class FlatpakPermissionsTests(unittest.TestCase):
    def test_detects_broad_filesystem_and_device_access(self):
        found=MOD.parse_permissions("[Context]\\nfilesystems=home;host;\\ndevices=all;\\nsockets=session-bus;")
        self.assertEqual(found,["broad_filesystem","all_devices","session_bus"])
    def test_scoped_permissions_are_not_flagged_as_broad(self):
        self.assertEqual(MOD.parse_permissions("[Context]\\nfilesystems=xdg-download:ro;\\ndevices=dri;\\nsockets=x11;"),[])
    def test_malformed_or_missing_context_is_unavailable(self):
        self.assertIsNone(MOD.parse_permissions("not an ini file"))
        self.assertIsNone(MOD.parse_permissions("[Other]\\nkey=value"))
    def test_diagnosis_distinguishes_unavailable_from_clean(self):
        self.assertEqual(MOD.diagnose_flatpak_permissions({"available":False})["cause"],"unavailable")
        self.assertEqual(MOD.diagnose_flatpak_permissions({"available":True,"apps":[]})["cause"],"no_broad_permissions")
    def test_collect_uses_allowlisted_read_only_flatpak_queries(self):
        outputs=[{"returncode":0,"stdout":"org.example.Editor\\n"},{"returncode":0,"stdout":"[Context]\\nfilesystems=host;\\n"}]
        with patch.object(MOD.shutil,"which",return_value="/usr/bin/flatpak"), patch.object(MOD,"_run",side_effect=outputs) as run:
            result=MOD.collect_flatpak_permissions()
        self.assertEqual(result["apps"][0]["findings"],["broad_filesystem"])
        self.assertEqual(run.call_args_list[0].args[0],["flatpak","list","--app","--columns=application"])
        self.assertEqual(run.call_args_list[1].args[0],["flatpak","info","--show-permissions","org.example.Editor"])

if __name__=="__main__": unittest.main()
