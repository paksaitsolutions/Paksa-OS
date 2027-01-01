"""One search for every setting and tool, and the repair buttons: what is offered exists, and words that people use find it."""
import importlib.util, re, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]; OVERLAY = ROOT / "overlay/usr"


def load(name):
    text = (OVERLAY / f"lib/@OS_ID@/{name}.py").read_text(); module = type(sys)(name); exec(compile(text, name, "exec"), module.__dict__); return module


C, R = load("catalogue"), load("repair")
HELPER = (OVERLAY / "libexec/@OS_ID@-helper").read_text(); CENTER = (OVERLAY / "bin/@OS_ID@-center").read_text(); JOBS = "".join((OVERLAY / f"lib/@OS_ID@/{name}_window.py").read_text() for name in ("jobs", "checks"))
CHECK_UP = (OVERLAY / "lib/paksa-ai/check_up.py").read_text()


class Search(unittest.TestCase):
    def test_words_that_people_use(self):
        for words, wanted in {"printer": "Add a printer", "prnter": "Add a printer", "dark mode": "Dark or light colours", "wifi password": "Wi-Fi and network", "Wi-Fi": "Wi-Fi and network", "make text bigger": "Text size", "backup": "Back up my files",
                              "virus": "Scan Downloads for viruses", "urdu keyboard": "Keyboard and languages", "bank": "Safe banking", "excel": "Make a spreadsheet", "vpn": "Wi-Fi and network", "delete junk files": "Clean up the disk", "child": "Family",
                              "bluetooth headphones": "Bluetooth", "change password": "Change my password", "hdmi": "Screens", "sign a pdf": "PDF tools", "task manager": "What makes the computer busy", "chatgpt without account": "Private AI",
                              "how do i turn off the camera": "Turn the camera off", "my computer has a problem": "Check and repair", "night light": "Night light", "install an app": "Get apps", "updates": "Updates"}.items():
            found = [t[1] for t in C.find(words)]; self.assertIn(wanted, found[:2], f"{words}: {found[:5]}")
        for nothing in ("", "   ", "zzzzqq", "؟", "a" * 5000): self.assertEqual(C.find(nothing), [])

    def test_everything_offered_exists(self):
        self.assertEqual(len({t[1] for t in C.THINGS}), len(C.THINGS)); pages = re.findall(r'addTab\([^\n]*?"([A-Z][\w &]+)"\)', JOBS)
        for icon, name, others, how, command in C.THINGS:
            self.assertTrue(icon and how.endswith((".", "!")), name)
            if isinstance(command, str): self.assertIn(f'if command == "{command}":', CENTER)
            elif command[0] == "pkexec": self.assertIn(f"\n  {command[2]})", HELPER)
            elif command[1:2] == ["--page"]: self.assertIn(command[2], pages)

    def test_guide_for_the_private_ai(self):
        self.assertIn("encrypted copies on a USB drive", C.guide("How do I back up my files here?")); self.assertEqual(C.guide("What is the capital of France?"), ""); self.assertEqual(C.guide("Please write a thank-you note to print"), ""); self.assertLess(len(C.guide("backup printer wifi screen sound password usb bank virus pdf")), 1500)

    def test_how_to_questions_get_the_exact_words(self):
        for question, wanted in {"How do I back up my files here?": "Back up my files", "how can I add a printer": "Add a printer", "Where do I change the wallpaper?": "Wallpaper", "And how do I get an old version back?": "Back up my files", "how do I make the text bigger?": "Text size",
                                 "How do I turn on dark mode?": "Dark or light colours", "Can I run a Windows program?": "Run Windows apps", "How do I connect my phone?": "Connect your phone", "How do I sign a PDF?": "PDF tools", "how do I scan a file for viruses": "Scan Downloads for viruses",
                                 "How do I take a screenshot?": "Take a screenshot", "How do I change my password?": "Change my password",
                                 "How do I run faster?": None, "How do I set up email?": "Email and calendar",
                                 "How do I cook rice?": None, "How do I write a letter to my landlord about the broken heating?": None, "What is a printer?": None, "Where is Paris?": None, "How are you?": None, "How does a car engine work?": None, "How do I learn English?": None, "How do I": None}.items():
            found = C.shown_first(question); self.assertEqual(found and found[1], wanted, question)

    def test_hidden_menu_entry_hides_the_one_of_the_same_name(self):
        """Ubuntu's "Additional Drivers" needs a program that a Plasma desktop doesn't have; /usr/local/share hides it."""
        with tempfile.TemporaryDirectory() as ours, tempfile.TemporaryDirectory() as ubuntus:
            entry = "[Desktop Entry]\nType=Application\nName=Additional Drivers\nExec=lxqt-sudo drivers\n"
            Path(ubuntus, "drivers.desktop").write_text(entry); Path(ours, "drivers.desktop").write_text(entry + "NoDisplay=true\n")
            self.assertEqual(len(C.others((ubuntus,), "en")), 1); self.assertEqual(C.others((ours, ubuntus), "en"), [])

    def test_other_apps_and_settings(self):
        with tempfile.TemporaryDirectory() as d:
            put = lambda name, text: Path(d, name + ".desktop").write_text("[Desktop Entry]\nType=Application\n" + text)
            put("org.gimp", "Name=GIMP\nName[de]=Bildbearbeitung\nKeywords=photo;\nExec=gimp %U\n[Desktop Action new]\nName=Wrong\n"); put("hidden", "Name=Hidden\nNoDisplay=true\n"); put("kcm_joy", "Name=Game Controller\nNoDisplay=true\n")
            put("kcm_mouse", "Name=Mouse again\n"); put("gnome", "Name=Gnome only\nOnlyShowIn=GNOME;\n"); put("firefox2", "Name=Office\nExec=/usr/bin/libreoffice --draw\n"); Path(d, "broken.desktop").write_bytes(b"\xff\xfe\x00")
            self.assertEqual([(t[1], t[4]) for t in C.others((d,), "en")], [("Game Controller", ["systemsettings", "kcm_joy"]), ("GIMP", ["gio", "launch", f"{d}/org.gimp.desktop"])]); self.assertEqual(C.others((d,), "de")[1][1], "Bildbearbeitung")


class Repair(unittest.TestCase):
    def test_every_button_of_the_check_up_does_something(self):
        names = set(re.findall(r'"(open:[^"]+|[a-z]+(?:-[a-z]+)*)"\)\)?(?:,|\]|$| for)', CHECK_UP, re.M)); offered = {n for n in names if n.startswith("open:") or n in R.REPAIRS} | {"printer-on"}
        # Dynamic per-device actions are assembled from a validated action ID.
        offered.update(re.findall(r'action_id\s*=\s*"(bluetooth-connect)"', CHECK_UP))
        self.assertEqual({n for n in offered if not n.startswith("open:")}, set(R.REPAIRS)); self.assertIn('f"printer-on:{name}"', CHECK_UP)
        for name in offered:
            self.assertTrue(R.label(name))
            if name.startswith("open:"): self.assertIn(name[5:], [t[1] for t in C.THINGS])
        self.assertIsNone(R.label("rm -rf")); self.assertIsNone(R.label(None))

    def test_only_what_the_helper_knows(self):
        for _, steps in R.REPAIRS.values():
            for step in steps:
                if step[0] == "pkexec": self.assertIn(f"\n  {step[2]})", HELPER)

    def test_results_in_plain_words(self):
        done = lambda code: mock.Mock(returncode=code)
        with mock.patch.object(R.time, "sleep"), mock.patch.object(R.subprocess, "run", return_value=done(0)) as run:
            self.assertEqual(R.run("printer-on:Office_1"), ""); self.assertEqual(run.call_args[0][0][-2:], ["device-doctor-cups-enable", "Office_1"])
            for bad in ("printer-on:", "printer-on:a b", "printer-on:-x", "printer-on:a;b"):
                run.reset_mock(); self.assertIn("can't be repaired", R.run(bad)); run.assert_not_called()
            run.return_value = done(126); self.assertEqual(R.run("clean-up"), "Nothing was changed.")
            run.return_value = done(127); self.assertIn("administrator", R.run("clean-up"))
            run.side_effect = [done(1), done(0), done(0)]; self.assertEqual(R.run("wifi-on"), "")
            run.side_effect = subprocess.TimeoutExpired("x", 1); self.assertIn("too long", R.run("clean-up"))

    def test_bluetooth_connect_targets_only_a_valid_paired_device_address(self):
        done = mock.Mock(returncode=0)
        with mock.patch.object(R.time, "sleep"), mock.patch.object(R.subprocess, "run", return_value=done) as run:
            self.assertEqual(R.label("bluetooth-connect:AA_BB_CC_DD_EE_FF"), "Connect")
            self.assertEqual(R.run("bluetooth-connect:AA_BB_CC_DD_EE_FF"), "")
            self.assertEqual(run.call_args.args[0], ["bluetoothctl", "connect", "AA:BB:CC:DD:EE:FF"])
            for invalid in ("bluetooth-connect:", "bluetooth-connect:AA_BB_CC_DD_EE_FG",
                            "bluetooth-connect:AA_BB_CC_DD_EE_FF;shutdown",
                            "bluetooth-connect:AA:BB:CC:DD:EE:FF"):
                run.reset_mock()
                self.assertIn("can't be repaired", R.run(invalid))
                run.assert_not_called()


    def test_repairing_software_never_removes_an_app(self):
        part = HELPER[HELPER.index("  repair-packages)"):]; self.assertIn("--no-remove", part[:part.index(";;")])


if __name__ == "__main__": unittest.main()
