"""Tests for Paksa AI's bounded natural-language and local file-search helpers."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/lib/paksa-ai"))
from local_assistance import explain_local_error, interpret_local_request, local_help_text, search_home

class IntentTests(unittest.TestCase):
    def test_common_phrasing_maps_to_allowlisted_commands(self):
        cases = {"Please turn on the Wi-Fi":"wifi on", "enable bluetooth":"bluetooth on",
                 "make it louder":"volume up", "make screen brighter":"brightness up",
                 "lock my PC":"lock screen", "show my computer status":"system status",
                 "open the browser":"open browser"}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(interpret_local_request(text), {"kind":"command","command":expected})

    def test_folder_shortcuts_are_fixed(self):
        self.assertEqual(interpret_local_request("open my downloads"), {"kind":"folder","folder":"Downloads"})
        self.assertEqual(interpret_local_request("please open Documents folder"), {"kind":"folder","folder":"Documents"})
        self.assertIsNone(interpret_local_request("open ../../etc"))

    def test_file_search_intents_reject_paths(self):
        self.assertEqual(interpret_local_request("find files named annual report"), {"kind":"search","query":"annual report"})
        self.assertEqual(interpret_local_request("search my files for invoice"), {"kind":"search","query":"invoice"})
        self.assertIsNone(interpret_local_request("find files named ../../etc/passwd"))

    def test_email_and_calendar_shortcuts(self):
        self.assertEqual(interpret_local_request("open mail"), {"kind":"command","command":"open email"})
        self.assertEqual(interpret_local_request("open calendar"), {"kind":"command","command":"open calendar"})

    def test_ambiguous_requests_remain_chat(self):
        self.assertIsNone(interpret_local_request("tell me about Wi-Fi security"))
        self.assertIsNone(interpret_local_request("I want to find a better laptop"))

class SearchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.home=Path(self.temp.name)
        (self.home/"Documents").mkdir(); (self.home/"Downloads").mkdir()
        (self.home/"Documents"/"Annual Report.pdf").write_text("private contents")
        (self.home/"Downloads"/"annual-report-final.docx").write_text("private contents")
        (self.home/".hidden").mkdir(); (self.home/".hidden"/"Annual Report secret.txt").write_text("hidden")
        try: (self.home/"linked").symlink_to(self.home/"Documents",target_is_directory=True)
        except OSError: pass

    def test_search_checks_names_only_and_skips_hidden_and_symlinks(self):
        results,truncated=search_home("annual report",home=str(self.home))
        paths=[path for _,path in results]
        self.assertFalse(truncated)
        self.assertIn(str(self.home/"Documents"/"Annual Report.pdf"),paths)
        self.assertIn(str(self.home/"Downloads"/"annual-report-final.docx"),paths)
        self.assertNotIn(str(self.home/".hidden"/"Annual Report secret.txt"),paths)
        self.assertFalse(any(path.startswith(str(self.home/"linked")) for path in paths))

    def test_search_rejects_paths_and_invalid_limits(self):
        with self.assertRaises(ValueError): search_home("../secret",home=str(self.home))
        with self.assertRaises(ValueError): search_home("invoice",home=str(self.home),max_results=0)

    def test_search_respects_result_limit(self):
        for index in range(8): (self.home/"Downloads"/f"invoice-{index}.pdf").write_text("x")
        results,truncated=search_home("invoice",home=str(self.home),max_results=3)
        self.assertEqual(len(results),3); self.assertTrue(truncated)

class ProductivityIntegrationTests(unittest.TestCase):
    def test_file_types_map_only_to_fixed_apps_and_arguments(self):
        from local_assistance import productivity_openers
        self.assertEqual(productivity_openers("/home/user/report.docx"), [("LibreOffice Writer","libreoffice",["--writer"])])
        self.assertEqual(productivity_openers("/home/user/budget.xlsx"), [("LibreOffice Calc","libreoffice",["--calc"])])
        self.assertEqual(productivity_openers("/home/user/slides.pptx"), [("LibreOffice Impress","libreoffice",["--impress"])])
        self.assertEqual(productivity_openers("/home/user/contract.pdf"), [("Paksa PDF tools","paksa-pdf",[])])
        self.assertEqual(productivity_openers("/home/user/message.eml"), [("Evolution Mail","evolution",[])])
        self.assertEqual(productivity_openers("/home/user/unknown.bin"), [])

class HelpAndRecoveryTests(unittest.TestCase):
    def test_help_includes_examples_and_safety_boundary(self):
        help_text=local_help_text()
        self.assertIn("find files named invoice",help_text)
        self.assertIn("names only",help_text)
        self.assertIn("never runs arbitrary shell commands",help_text)

    def test_error_guidance_adds_next_step(self):
        message=explain_local_error("Permission denied")
        self.assertIn("Permission denied",message)
        self.assertIn("will not bypass",message)

if __name__=="__main__": unittest.main()
