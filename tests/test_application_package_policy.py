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
        self.assertIn("firefox-candidate.awk", browser)
        self.assertIn('"firefox=$candidate"', browser)
        self.assertIn('"install ok installed $candidate"', browser)
        # This assertion checks shell source, not the output of printf.
        self.assertIn(r"printf '%s\n'", browser)
        self.assertIn("--allow-downgrades", browser)
        self.assertNotIn("Debug::pkgAcquire", browser)
        self.assertNotIn("mozilla.list", browser)

    def test_firefox_candidate_guard_uses_effective_version_priority(self):
        import subprocess
        guard = ROOT / "scripts/firefox-candidate.awk"
        # Actual failed ISO build policy output: package pin 1000 even though
        # the general Mozilla archive pin is shown as -1 on each source row.
        policy = """firefox:
  Installed: (none)
  Candidate: 162.0.2~build1
  Version table:
     1:1snap1-0ubuntu9.1 500
        500 http://archive.ubuntu.com/ubuntu resolute-updates/main amd64 Packages
     1:1snap1-0ubuntu8 500
        500 http://archive.ubuntu.com/ubuntu resolute/main amd64 Packages
     162.0.2~build1 1000
         -1 https://packages.mozilla.org/apt mozilla/main amd64 Packages
     162.0.1~build1 1000
         -1 https://packages.mozilla.org/apt mozilla/main amd64 Packages
     162.0~build1 1000
         -1 https://packages.mozilla.org/apt mozilla/main amd64 Packages
"""
        def run(value):
            return subprocess.run(["awk", "-f", str(guard)], input=value, text=True, capture_output=True)

        for name, value in (
            ("actual failed runner output", policy),
            ("source priority equals version", policy.replace("-1 https://", "1000 https://")),
            ("already installed", policy.replace("Installed: (none)", "Installed: 162.0.2~build1").replace("     162.0.2~build1 1000", " *** 162.0.2~build1 1000").replace("     162.0.1~build1 1000", "        100 /var/lib/dpkg/status\n     162.0.1~build1 1000")),
        ):
            with self.subTest(name=name):
                result = run(value)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), "162.0.2~build1")

        for name, value in (
            ("Ubuntu Snap is the candidate", policy.replace("Candidate: 162.0.2~build1", "Candidate: 1:1snap1-0ubuntu9.1")),
            ("candidate priority wrong", policy.replace("162.0.2~build1 1000", "162.0.2~build1 500")),
            ("different version has Mozilla", policy.replace("-1 https://packages.mozilla.org/apt mozilla/main amd64 Packages", "500 http://archive.ubuntu.com/ubuntu resolute/main amd64 Packages", 1)),
            ("candidate also offered elsewhere", policy.replace("     162.0.1~build1 1000", "        500 http://archive.ubuntu.com/ubuntu resolute/main amd64 Packages\n     162.0.1~build1 1000")),
            ("lookalike source", policy.replace("https://packages.mozilla.org/apt", "https://packages.mozilla.org.example/apt")),
            ("wrong suite", policy.replace("mozilla/main", "mozilla/other")),
            ("wrong architecture", policy.replace("mozilla/main amd64", "mozilla/main arm64")),
            ("no candidate", policy.replace("Candidate: 162.0.2~build1", "Candidate: (none)")),
            ("candidate missing from table", policy.replace("Candidate: 162.0.2~build1", "Candidate: 999.0")),
            ("duplicate candidate", policy.replace("Candidate: 162.0.2~build1", "Candidate: 162.0.2~build1\n  Candidate: 162.0.2~build1")),
            ("malformed source row", policy.replace("mozilla/main amd64 Packages", "mozilla/main amd64")),
            ("installed only", policy.replace("-1 https://packages.mozilla.org/apt mozilla/main amd64 Packages", "100 /var/lib/dpkg/status")),
        ):
            with self.subTest(name=name):
                result = run(value)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_apt_hook_packages_are_installed_after_repository_refresh(self):
        base = set(package_names(ROOT / "config/packages.list"))
        late = set(package_names(ROOT / "config/post-index-packages.list"))
        self.assertIn("command-not-found", late)
        self.assertNotIn("command-not-found", base)
        customize = (ROOT / "scripts/30-customize.sh").read_text(encoding="utf-8")
        self.assertIn("config/post-index-packages.list", customize)
        self.assertIn("in_fs apt-get install", customize)
        self.assertNotIn("apt-get update", customize)
        # Local .deb installation must also pass through the shared APT wrapper.
        self.assertIn('"${local_packages[@]}"', customize)
        self.assertNotIn('in_fs sh -c "apt-get install', customize)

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
