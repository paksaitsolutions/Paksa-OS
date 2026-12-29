"""Balanced default and optional application package policy tests."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def package_names(path):
    result=[]
    for line in path.read_text(encoding="utf-8").splitlines():
        value=line.split("#",1)[0].strip()
        if value: result.append(value.split()[0])
    return result
class ApplicationPackagePolicyTests(unittest.TestCase):
    def test_no_package_is_in_both_default_and_optional_manifests(self):
        base=package_names(ROOT/"config/packages.list"); optional=package_names(ROOT/"config/optional-applications.list")
        self.assertEqual(len(base),len(set(base))); self.assertEqual(len(optional),len(set(optional)))
        self.assertFalse(set(base)&set(optional))
    def test_downloaded_apps_are_listed_once_and_the_essentials_are_on_the_iso(self):
        base=set(package_names(ROOT/"config/packages.list")); later=package_names(ROOT/"config/download.list")
        self.assertEqual(len(later),len(set(later))); self.assertFalse(set(later)&base)
        self.assertFalse(set(later)&set(package_names(ROOT/"config/optional-applications.list")))
        # To start, connect, protect, back up and write a document without internet
        self.assertTrue({"calamares","network-manager","linux-firmware","ufw","apparmor","clamav","restic","libreoffice-writer","fonts-wqy-microhei"}<=base)
        script=(ROOT/"scripts/package.sh").read_text(encoding="utf-8"); self.assertIn("config/download.list",script); self.assertIn("optional-applications.{json,list}",script)
    def test_specialist_packages_are_optional_not_default(self):
        expected={"homebank","gimp","kdenlive","obs-studio","krdc","qbittorrent","kpat","kmines"}
        self.assertTrue(expected.issubset(set(package_names(ROOT/"config/optional-applications.list"))))
        self.assertFalse(expected&set(package_names(ROOT/"config/packages.list")))
    def test_core_desktop_and_protection_remain_default(self):
        base=set(package_names(ROOT/"config/packages.list"))|set(package_names(ROOT/"config/download.list"))
        expected={"dolphin","plasma-desktop","plasma-discover","libreoffice-writer","libreoffice-calc","libreoffice-impress","evolution","okular","clamav","apparmor","ufw","keepassxc","sane-airscan","printer-driver-all","orca","fcitx5"}
        self.assertTrue(expected.issubset(base))
    def test_firefox_stays_on_the_separate_mozilla_signed_flow(self):
        base=set(package_names(ROOT/"config/packages.list")); optional=set(package_names(ROOT/"config/optional-applications.list"))
        browser=(ROOT/"scripts/25-browser.sh").read_text(encoding="utf-8")
        self.assertNotIn("firefox",base); self.assertNotIn("firefox",optional)
        self.assertIn("packages.mozilla.org",browser)
        self.assertIn("35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3",browser)
        self.assertIn("Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc",browser)
        self.assertIn("Pin-Priority: 1000",browser)
        self.assertIn("Pin-Priority: -1",browser)
        self.assertIn("Dir::Etc::sourcelist=/etc/apt/sources.list.d/mozilla.sources",browser)
        self.assertIn("Dir::Etc::sourceparts=-",browser)
        self.assertNotIn("Debug::pkgAcquire",browser)
        self.assertNotIn("mozilla.list",browser)

    def test_catalogue_metadata_matches_optional_package_manifest(self):
        import json
        data=json.loads((ROOT/"config/optional-applications.json").read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"],1)
        self.assertEqual(data["catalogue_id"],"paksa-optional-applications")
        entries=data["entries"]
        self.assertEqual(len(entries),len({entry["id"] for entry in entries}))
        self.assertEqual({entry["package_id"] for entry in entries},set(package_names(ROOT/"config/optional-applications.list")))
        required={"id","name","summary","category","package_id","delivery","source","publisher","license","architecture","permissions","support_status"}
        for entry in entries:
            self.assertEqual(set(entry),required)
            self.assertTrue(all(isinstance(entry[key],str) and entry[key].strip() for key in required))
            self.assertEqual(entry["delivery"],"optional")
            self.assertEqual(entry["source"],"ubuntu-archive")
            self.assertIn("not a Paksa-certified",entry["support_status"])

    def test_package_checker_validates_both_manifests(self):
        checker=(ROOT/"scripts/check.sh").read_text(encoding="utf-8")
        self.assertIn("cat config/packages.list config/download.list config/optional-applications.list",checker)
if __name__=="__main__": unittest.main()
