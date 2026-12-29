"""Balanced default and optional application package policy tests."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package_names(path):
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        value = line.split("#", 1)[0].strip()
        if value:
            result.append(value.split()[0])
    return result


class ApplicationPackagePolicyTests(unittest.TestCase):
    def test_all_package_manifests_are_unique_and_disjoint(self):
        manifests = ("packages.list", "download.list", "optional-applications.list", "post-index-packages.list")
        owners = {}
        for filename in manifests:
            names = package_names(ROOT / "config" / filename)
            self.assertEqual(len(names), len(set(names)), filename)
            for name in names:
                self.assertNotIn(name, owners, f"{name} appears in {owners.get(name)} and {filename}")
                owners[name] = filename

    def test_downloaded_apps_are_listed_once_and_the_essentials_are_on_the_iso(self):
        base = set(package_names(ROOT / "config/packages.list"))
        later = package_names(ROOT / "config/download.list")
        self.assertEqual(len(later), len(set(later)))
        self.assertFalse(set(later) & base)
        self.assertFalse(set(later) & set(package_names(ROOT / "config/optional-applications.list")))
        self.assertFalse(set(later) & set(package_names(ROOT / "config/post-index-packages.list")))
        self.assertTrue({"calamares", "network-manager", "linux-firmware", "ufw", "apparmor", "clamav", "restic", "libreoffice-writer", "fonts-wqy-microhei"} <= base)
        script = (ROOT / "scripts/package.sh").read_text(encoding="utf-8")
        self.assertIn("config/download.list", script)
        self.assertIn("optional-applications.{json,list}", script)

    def test_specialist_packages_are_optional_not_default(self):
        expected = {"homebank", "gimp", "kdenlive", "obs-studio", "krdc", "qbittorrent", "kpat", "kmines"}
        self.assertTrue(expected.issubset(set(package_names(ROOT / "config/optional-applications.list"))))
        self.assertFalse(expected & set(package_names(ROOT / "config/packages.list")))

    def test_core_desktop_and_protection_remain_default(self):
        base = set(package_names(ROOT / "config/packages.list")) | set(package_names(ROOT / "config/download.list"))
        expected = {"dolphin", "plasma-desktop", "plasma-discover", "libreoffice-writer", "libreoffice-calc", "libreoffice-impress", "evolution", "okular", "clamav", "apparmor", "ufw", "keepassxc", "sane-airscan", "printer-driver-all", "orca", "fcitx5"}
        self.assertTrue(expected.issubset(base))

    def test_firefox_stays_on_the_separate_mozilla_signed_flow(self):
        base = set(package_names(ROOT / "config/packages.list"))
        optional = set(package_names(ROOT / "config/optional-applications.list"))
        browser = (ROOT / "scripts/25-browser.sh").read_text(encoding="utf-8")
        self.assertNotIn("firefox", base)
        self.assertNotIn("firefox", optional)
        self.assertIn("packages.mozilla.org", browser)
        self.assertIn("35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3", browser)
        self.assertIn("Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc", browser)
        self.assertIn("Pin-Priority: 1000", browser)
        self.assertIn("Pin-Priority: -1", browser)
        self.assertLess(browser.index("Package: *"), browser.index("Package: firefox*"))
        self.assertIn("APT requires wildcard package pins to precede more-specific package pins.", browser)
        self.assertIn("in_fs apt-get", browser)
        self.assertIn("update; then", browser)
        self.assertNotIn("Dir::Etc::sourcelist", browser)
        self.assertNotIn("Dir::Etc::sourceparts", browser)
        # Deb822 source definitions deliberately put URI and suite on separate
        # lines. Validate both fields rather than an obsolete one-line apt-cache
        # presentation string.
        self.assertIn("URIs: https://packages.mozilla.org/apt", browser)
        self.assertIn("Suites: mozilla", browser)
        self.assertIn('$1 == "1000"', browser)
        self.assertIn("Check the priority on the Mozilla repository row itself", browser)
        import subprocess
        policy = """firefox:
  Installed: (none)
  Candidate: 162.0.2~build1
  Version table:
     1:1snap1-0ubuntu9.1 500
        500 http://archive.ubuntu.com/ubuntu resolute-updates/main amd64 Packages
     162.0.2~build1 1000
        1000 https://packages.mozilla.org/apt mozilla/main amd64 Packages"""
        guard = """  $1 ~ /^-?[0-9]+$/ && $2 == "https://packages.mozilla.org/apt" && $3 == "mozilla/main" {
    if ($1 == "1000") found = 1
  }
  END { exit !found }"""
        valid = subprocess.run(["awk", guard], input=policy, text=True, capture_output=True)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        wrong_priority_policy = policy.replace("1000 https://packages.mozilla.org", "-1 https://packages.mozilla.org")
        wrong_priority = subprocess.run(["awk", guard], input=wrong_priority_policy, text=True, capture_output=True)
        self.assertNotEqual(wrong_priority.returncode, 0)
        wrong_ubuntu_policy = policy.replace("1000 https://packages.mozilla.org", "-1 https://packages.mozilla.org").replace("500 http://archive.ubuntu.com/ubuntu resolute-updates/main", "1000 http://archive.ubuntu.com/ubuntu resolute-updates/main")
        wrong_ubuntu = subprocess.run(["awk", guard], input=wrong_ubuntu_policy, text=True, capture_output=True)
        self.assertNotEqual(wrong_ubuntu.returncode, 0)
        # This assertion checks shell source, not the output of printf.
        self.assertIn(r"printf '%s\n'", browser)
        self.assertIn("--allow-downgrades", browser)
        self.assertNotIn("Debug::pkgAcquire", browser)
        self.assertNotIn("mozilla.list", browser)

    def test_apt_hook_packages_are_installed_after_repository_refresh(self):
        base = set(package_names(ROOT / "config/packages.list"))
        late = set(package_names(ROOT / "config/post-index-packages.list"))
        self.assertIn("command-not-found", late)
        self.assertNotIn("command-not-found", base)
        customize = (ROOT / "scripts/30-customize.sh").read_text(encoding="utf-8")
        self.assertIn("config/post-index-packages.list", customize)
        self.assertIn("in_fs apt-get install", customize)
        self.assertNotIn("apt-get update", customize)

    def test_catalogue_metadata_matches_optional_package_manifest(self):
        import json
        data = json.loads((ROOT / "config/optional-applications.json").read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["catalogue_id"], "paksa-optional-applications")
        entries = data["entries"]
        self.assertEqual(len(entries), len({entry["id"] for entry in entries}))
        self.assertEqual({entry["package_id"] for entry in entries}, set(package_names(ROOT / "config/optional-applications.list")))
        required = {"id", "name", "summary", "category", "package_id", "delivery", "source", "publisher", "license", "architecture", "permissions", "support_status"}
        for entry in entries:
            self.assertEqual(set(entry), required)
            self.assertTrue(all(isinstance(entry[key], str) and entry[key].strip() for key in required))
            self.assertEqual(entry["delivery"], "optional")
            self.assertEqual(entry["source"], "ubuntu-archive")
            self.assertIn("not a Paksa-certified", entry["support_status"])

    def test_package_checker_validates_all_manifests(self):
        checker = (ROOT / "scripts/check.sh").read_text(encoding="utf-8")
        self.assertIn("cat config/packages.list config/download.list config/optional-applications.list config/post-index-packages.list", checker)


if __name__ == "__main__":
    unittest.main()
