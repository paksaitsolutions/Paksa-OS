"""Tests for Paksa AI's local knowledge library."""
import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"overlay/usr/lib/paksa-ai"))
from knowledge_library import build_selected_context,load_library,make_record,save_library,search_library

class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path=str(Path(self.temp.name)/"knowledge.json")
        self.first=make_record("Finance","Budget.xlsx","Revenue forecast and monthly cash flow.")
        self.second=make_record("HR","Employee handbook.pdf","Leave policy and employee benefits.")
    def test_save_load_search_and_project_spaces(self):
        records=save_library([self.first,self.second],self.path)
        self.assertEqual([x["id"] for x in load_library(self.path)],[self.first["id"],self.second["id"]])
        self.assertEqual(search_library(records,"cash flow",project="Finance")[0]["name"],"Budget.xlsx")
        self.assertEqual(search_library(records,"cash flow",project="HR"),[])
    def test_context_contains_only_selected_documents(self):
        context=build_selected_context([self.first,self.second],[self.second["id"]])
        self.assertIn("Employee handbook.pdf",context); self.assertNotIn("Budget.xlsx",context)
    def test_context_is_bounded(self):
        long_record=make_record("Finance","Long.txt","x"*1000)
        context=build_selected_context([long_record],[long_record["id"]],max_chars=350)
        self.assertLessEqual(len(context),350); self.assertIn("truncated",context)
    def test_content_tampering_is_rejected(self):
        with self.assertRaises(ValueError): save_library([{**self.first,"text":"Changed without digest update"}],self.path)
    def test_symlink_and_unsafe_permissions_are_rejected(self):
        save_library([self.first],self.path); link=str(Path(self.temp.name)/"linked.json")
        try: os.symlink(self.path,link)
        except OSError: self.skipTest("Symlink creation unavailable")
        with self.assertRaises(OSError): load_library(link)
        os.chmod(self.path,0o644)
        with self.assertRaises(ValueError): load_library(self.path)
    def test_limits_and_invalid_queries(self):
        with self.assertRaises(ValueError): make_record("Finance","empty.pdf","")
        with self.assertRaises(ValueError): search_library([self.first],"")
        with self.assertRaises(ValueError): save_library([self.first]*51,self.path)

if __name__=="__main__": unittest.main()
