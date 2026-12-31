"""The Center's “Protect me” button, its helper, and what it reads from the virus scanner."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

OVERLAY = Path(__file__).resolve().parents[1] / "overlay/usr"
TEXT = (OVERLAY / "bin/@OS_ID@-center").read_text()
M = {"re": re, "os": os, "HELPER": "/helper", "WARN": "warn"}
exec(TEXT[TEXT.index("PROTECT = {"):TEXT.index("GOOD, WARN, INFO, BAD")], M)
exec(TEXT[TEXT.index("def can_protect"):TEXT.index("class Checker")], M)



class ApplicationCatalogue(unittest.TestCase):
    def setUp(self):
        import json
        self.json = json
        self.catalogue = Path(__file__).resolve().parents[1] / "overlay/usr/share/@OS_ID@/optional-applications.json"
        self.packages = Path(__file__).resolve().parents[1] / "overlay/usr/share/@OS_ID@/optional-applications.list"
        self.catalogue.parent.mkdir(parents=True, exist_ok=True)
        self.catalogue.write_text((Path(__file__).resolve().parents[1] / "config/optional-applications.json").read_text())
        self.packages.write_text((Path(__file__).resolve().parents[1] / "config/optional-applications.list").read_text())
        self.addCleanup(self.catalogue.unlink); self.addCleanup(self.packages.unlink)
        self.module = {"os": os, "json": json, "re": re, "subprocess": type("Subprocess", (), {"TimeoutExpired": subprocess.TimeoutExpired, "DEVNULL": subprocess.DEVNULL})(),
                       "CATALOGUE_FILE": str(self.catalogue), "OPTIONAL_PACKAGES_FILE": str(self.packages),
                       "CATALOGUE_FIELDS": set("id name summary category package_id delivery source publisher license architecture permissions support_status".split())}
        start = TEXT.index("def load_application_catalogue")
        end = TEXT.index("\n\nPROTECT = {", start)
        exec(TEXT[start:end], self.module)

    def test_catalogue_loads_and_matches_allowlist(self):
        entries = self.module["load_application_catalogue"](str(self.catalogue), str(self.packages))
        self.assertEqual(len(entries), 8)
        self.assertEqual({x["package_id"] for x in entries},
                         {line.strip() for line in self.packages.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")})

    def test_rejects_package_not_in_allowlist(self):
        data = self.json.loads(self.catalogue.read_text()); data["entries"][0]["package_id"] = "bash"
        self.catalogue.write_text(self.json.dumps(data))
        with self.assertRaises(ValueError):
            self.module["load_application_catalogue"](str(self.catalogue), str(self.packages))

    def test_rejects_duplicate_and_invalid_package_ids(self):
        data = self.json.loads(self.catalogue.read_text()); data["entries"][1]["id"] = data["entries"][0]["id"]
        self.catalogue.write_text(self.json.dumps(data))
        with self.assertRaises(ValueError):
            self.module["load_application_catalogue"](str(self.catalogue), str(self.packages))

    def test_package_status_is_read_only_and_validates_identifier(self):
        calls = []
        self.module["subprocess"].run = lambda args, **kwargs: calls.append(args) or type("R", (), {"returncode": 0, "stdout": "gimp\tinstalled\n", "stderr": ""})()
        self.assertEqual(self.module["application_package_status"]("gimp"), "Installed")
        self.assertEqual(calls[0][:3], ["dpkg-query", "-W", "-f=${Package}\t${db:Status-Status}\n"])
        self.assertEqual(self.module["application_package_status"]("gimp;id"), "Status unavailable")
        self.assertEqual(len(calls), 1)

    def test_batch_status_distinguishes_absence_partial_and_unknown(self):
        calls = []
        result = type("R", (), {"returncode": 1,
            "stdout": "gimp\tinstalled\ninkscape\tconfig-files\nkdenlive\thalf-configured\n",
            "stderr": "dpkg-query: no packages found matching blender\n"})()
        self.module["subprocess"].run = lambda args, **kwargs: calls.append((args, kwargs)) or result
        states = self.module["application_package_statuses"](["gimp", "inkscape", "kdenlive", "blender", "missing", "gimp", "x;id"])
        self.assertEqual(states, {"gimp": "Installed", "inkscape": "Not installed",
                                  "kdenlive": "Needs attention", "blender": "Not installed",
                                  "missing": "Status unavailable"})
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0][3:], ["--", "gimp", "inkscape", "kdenlive", "blender", "missing"])
        self.assertEqual(calls[0][1]["stdin"], subprocess.DEVNULL)
        result.stderr += "permission denied\n"
        self.assertEqual(set(self.module["application_package_statuses"](["gimp", "blender"]).values()),
                         {"Status unavailable"})
        result.returncode, result.stderr = 0, ""
        self.assertEqual(self.module["application_package_statuses"](["missing"]), {"missing": "Status unavailable"})

    def test_batch_status_timeout_and_invalid_identifiers_are_safe(self):
        def timeout(*_args, **_kwargs):
            raise subprocess.TimeoutExpired("dpkg-query", 5)
        self.module["subprocess"].run = timeout
        self.assertEqual(self.module["application_package_statuses"](["gimp"]), {"gimp": "Status unavailable"})
        self.assertEqual(self.module["application_package_statuses"](["--help", "x;id", None]), {})


class Center(unittest.TestCase):
    def test_offers_only_what_protects(self):
        on = lambda what, icon="info": (icon, "", "", "Turn on", ["pkexec", "/helper", what])
        found = M["can_protect"]([on("firewall-on", "warn"), on("usb-lock-on"), on("usb-lock-off"), on("camera-off"), on("network-off"), on("clean-up"), ("info", "", "", None, None), ("info", "", "", "Scan", "scan"),
                                  ("warn", "", "", "Stop", ["pkexec", "/helper", "guard-stop", "4"]), ("info", "", "", "Open", ["timeshift-launcher"])])
        self.assertEqual(found, [("firewall-on", True), ("usb-lock-on", False)])

    def test_every_offer_can_be_reached_and_done(self):
        helper = (OVERLAY / "libexec/@OS_ID@-helper").read_text(); allowed = re.search(r"case \"\$what\" in (\S+)\)", helper)[1].split("|")
        self.assertEqual(set(allowed), set(M["PROTECT"]))
        for what in allowed: self.assertIn(f"\n  {what})", helper); self.assertIn(f'HELPER, "{what}"]', TEXT)

    def test_tab_numbers_match_the_tabs(self):
        names = re.findall(r'self\.tabs\.addTab\(.*"([A-Z]\w+)"\)$', TEXT, re.M); places = re.search(r"^APPLICATIONS_TAB, SECURITY_TAB, SPEED_TAB, ATTACKS_TAB, REPAIR_TAB = (\d), (\d), (\d), (\d), (\d)", TEXT, re.M)
        self.assertEqual([names[int(n)] for n in places.groups()], ["Applications", "Security", "Speed", "Attacks", "Repair"]); self.assertEqual(names[0], "Home"); self.assertNotRegex(TEXT, r"(setCurrentIndex|setTabIcon)\(\d")

    def test_home_page_opens_what_exists(self):
        home = TEXT[TEXT.index("def welcome_page"):TEXT.index("def show_overview")]; names = re.findall(r'\("[\w-]+", "([A-Z][^"]+)", (?:\[|")', home); self.assertEqual(len(names), 22); self.assertEqual(len(set(names)), 22); self.assertIn("Repair an existing computer", names); self.assertIn("Quick Access", names); self.assertIn("Favorite settings", names)
        launch = TEXT[TEXT.index("def launch(self"):TEXT.index("def connect_phone")]
        for word in re.findall(r'\("[\w-]+", "[^"]+", "([\w-]+)"\)', home): self.assertIn(f'command == "{word}"', launch)
        for own in re.findall(r'f"\{OS_ID\}-([\w-]+)"', home): self.assertTrue((OVERLAY / f"bin/@OS_ID@-{own}").exists(), own)

    def test_live_session_offers_installation_and_recovery_guidance(self):
        summary = TEXT[TEXT.index("def show_summary"):TEXT.index("def steps(")]; self.assertLess(summary.index("if LIVE: return"), summary.index("self.status.show_result(")); self.assertIn('"Install", ["sudo", "-E", "calamares"]', TEXT); self.assertIn('"Guided Offline Recovery", "offline-recovery"', TEXT)

    def test_catalogue_is_read_when_the_page_is_opened(self):
        page = TEXT[TEXT.index("def applications_page"):TEXT.index("def show_applications")]; self.assertNotIn("load_application_catalogue", page); self.assertIn("self.show_applications() if page == APPLICATIONS_TAB", TEXT); self.assertEqual(TEXT.count("application_package_statuses("), 3)  # definition, compatibility wrapper, background refresh
        self.assertNotRegex(TEXT[TEXT.index("def filter_applications"):TEXT.index("def about")], r"apt|pkexec|HELPER")  # it only opens Discover

    def test_a_page_from_the_side_closes_the_search(self): self.assertIn("self.tabs.chosen.connect(self.search.clear)", TEXT)

    def test_infected_files(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("a.exe", "b: x FOUND.zip"): Path(d, n).touch()
            out = f"{d}/a.exe: Win.Test.EICAR_HDB-1 FOUND\n{d}/b: x FOUND.zip: Eicar FOUND\n{d}/gone: Eicar FOUND\n{d}/a.exe: Access denied ERROR\nLibClamAV Warning: old\nrelative: Eicar FOUND"
            self.assertEqual(M["infected"](out), [f"{d}/a.exe", f"{d}/b: x FOUND.zip"])


class Helper(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        for tool in ("systemctl", "ufw"):
            f = self.dir / tool; f.write_text(f'#!/bin/sh\necho "{tool} $*" >> {self.dir}/done\ncase "$*" in *"$FAIL"*) [ -z "$FAIL" ] || exit 1;; esac\n'); f.chmod(0o755)
        self.helper = self.dir / "helper"; text = (OVERLAY / "libexec/@OS_ID@-helper").read_text().replace("PATH=/usr/sbin", f"PATH={self.dir}:/usr/sbin").replace("/etc/", f"{self.dir}/etc/")
        self.helper.write_text(text); self.helper.chmod(0o755); (self.dir / "etc/apt/apt.conf.d").mkdir(parents=True)

    def run_it(self, *what, fail=""):
        (self.dir / "done").unlink(missing_ok=True); r = subprocess.run([self.helper, "protect", *what], capture_output=True, text=True, env={**os.environ, "FAIL": fail})
        return r, (self.dir / "done").read_text().splitlines() if (self.dir / "done").exists() else []

    def test_turns_on_all_that_was_chosen(self):
        r, done = self.run_it("firewall-on", "updates-on", "usb-lock-on"); self.assertEqual((r.returncode, len(done)), (0, 3))
        self.assertEqual((self.dir / "etc/apt/apt.conf.d/20auto-upgrades").read_text(), (OVERLAY.parent / "etc/apt/apt.conf.d/20auto-upgrades").read_text())

    def test_one_failure_does_not_stop_the_rest_and_is_named(self):
        r, done = self.run_it("firewall-on", "guard-on", "usb-lock-on", fail="guard"); self.assertEqual((r.returncode, len(done)), (1, 3))
        self.assertEqual(r.stderr.split(), ["guard-on"])

    def test_nothing_else_gets_through(self):
        for odd in ("network-off", "protect", "firewall-on;id", "", "guard-stop"):
            r, done = self.run_it("firewall-on", odd); self.assertEqual((r.returncode, done), (2, []))


if __name__ == "__main__":
    unittest.main()
