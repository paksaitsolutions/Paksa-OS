"""Paksa AI's check-up: which questions it takes, and that its answers are plain and complete."""
import ast, sys, types, unittest
from pathlib import Path
from unittest import mock
AI = Path(__file__).resolve().parents[1] / "overlay/usr/lib/paksa-ai"
sys.path.insert(0, str(AI))
sys.path.insert(0, str(AI.parent / "@OS_ID@"))
import check_up


class Questions(unittest.TestCase):
    def test_problems_with_this_computer(self):
        for text, wanted in {
            "check my computer": ["everything"], "Check my PC for problems": ["everything"], "What's wrong with my computer?": ["everything"], "is my computer ok": ["everything"],
            "why is my internet slow?": ["network"], "My internet is not working": ["network"], "check my internet": ["network"], "no internet": ["network"], "I can't open any website": [],
            "my printer doesn't work": ["printer"], "why won't my printer print": ["printer"], "I have no sound": ["sound"], "my microphone is not working": ["sound"],
            "fix my printer": ["printer"], "test my battery": ["battery"], "why does my battery drain so fast": ["battery"], "my computer is slow": ["speed"], "why is my laptop so slow": ["speed"],
            "my computer takes long to start": ["startup"], "the screen is black": ["screen"], "is my computer safe?": ["security"], "am I hacked?": ["security"], "bluetooth does not work": ["bluetooth"], "wifi not working": ["network"], "printer broken": ["printer"], "laptop very slow": ["speed"],
            "my bluetooth does not work": ["bluetooth"], "why can’t my computer find my scanner": []}.items():
            self.assertEqual(check_up.wanted_checks(text), wanted, text)

    def test_everything_else_stays_a_question_for_the_ai(self):
        for text in ["write a story about a slow printer", "what is the internet", "explain why the sound barrier is not a wall", "turn off wifi", "open my printer settings", "how do I fix this python script", "is Paris safe",
                     "translate: my printer is broken", "network status", "best laptop battery", "", None, "my internet " * 20, "find my battery report", "create a network diagram", "check for updates", "check wifi", "volume up", "system status"]:
            self.assertIn(check_up.wanted_checks(text), ([],) if text != "check wifi" else (["network"],), text)


class Answers(unittest.TestCase):
    def ask(self, wanted, **found):
        checks = {name: (label, (lambda n=name: found.get(n, [("good", "Fine here.", "")]))) for name, (label, _) in check_up.CHECKS.items()}
        with mock.patch.object(check_up, "CHECKS", checks): return check_up.answer(wanted, lambda: found.get("security", [("good", "Safe.", "")]))

    def test_everything_shows_what_is_wrong_first_and_names_the_rest(self):
        text = self.ask(["everything"], disk=[("bad", "The disk is failing.", "Back up today.")], printer=[("look", "No printer has been added yet.", "")])
        self.assertIn("1 thing needs attention", text); self.assertIn("✗ Disk: The disk is failing.\n   → Back up today.", text)
        self.assertNotIn("No printer", text); self.assertIn("Fine: Internet", text); self.assertIn("Printer", text)
        self.assertIn("Everything looks fine", self.ask(["everything"]))

    def test_a_check_that_fails_does_not_hide_the_others(self):
        def broken(): raise OSError("x")
        with mock.patch.dict(check_up.CHECKS, {"sound": ("Sound", broken), "disk": ("Disk", lambda: [("good", "Fine.", "")])}):
            found = check_up.look(["sound", "disk"], None)
        self.assertIn("could not be checked", found["sound"][0][1]); self.assertEqual(found["disk"][0][0], "good")

    def test_every_fault_the_diagnostics_know_has_plain_words(self):
        good = {"online", "audio_devices_available", "bluetooth_audio_output", "bluetooth_audio_input", "display_detected"}
        for file, function, table in (("network", "diagnose_network_path", check_up.NETWORK), ("audio", "diagnose_audio", check_up.SOUND), ("display", "diagnose_display", check_up.SCREEN)):
            tree = ast.parse((AI.parent / f"@OS_ID@/{file}_diagnostics.py").read_text())
            body = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == function)
            causes = {v.value for n in ast.walk(body) if isinstance(n, ast.Dict) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and k.value == "cause"}
            self.assertEqual(causes - good, set(table), file)

    def test_keyboard_and_mouse_check_reports_missing_input_node(self):
        result = {"available": True, "devices": [{"name": "USB Keyboard", "kind": "keyboard",
                  "node_present": False, "readable": False}]}
        found = check_up.check_input(result)
        self.assertIn("input device node is missing", found[0][1])
        self.assertIn("Reconnect the device", found[0][2])

    def test_keyboard_and_mouse_check_reports_restricted_access_without_changing_permissions(self):
        result = {"available": True, "devices": [{"name": "USB Mouse", "kind": "mouse",
                  "node_present": True, "readable": False}]}
        found = check_up.check_input(result)
        self.assertIn("current-user access is restricted", found[0][1])
        self.assertIn("Do not change device permissions globally", found[0][2])

    def test_keyboard_and_mouse_check_distinguishes_unavailable_inventory(self):
        found = check_up.check_input({"available": False, "devices": []})
        self.assertIn("detection is unavailable", found[0][1])

    def test_thermal_reports_critical_temperature(self):
        found = check_up.check_thermal({"temperatures": [{"device": "CPU", "sensor": "Package", "celsius": 97.0}],
                                        "cooling": {"fans": []}})
        self.assertEqual(found[0][0], "bad")
        self.assertIn("very high temperature", found[0][1])
        self.assertIn("shut the computer down", found[0][2])

    def test_thermal_reports_high_temperature_and_fan_fault(self):
        found = check_up.check_thermal({"temperatures": [{"device": "CPU", "sensor": "Package", "celsius": 88.0}],
                                        "cooling": {"fans": [{"label": "CPU fan", "fault": True}]}})
        self.assertEqual(len(found), 2)
        self.assertIn("high temperature", found[0][1])
        self.assertIn("hardware fan fault", found[1][1])

    def test_thermal_does_not_treat_zero_rpm_as_a_fault(self):
        found = check_up.check_thermal({"temperatures": [{"device": "CPU", "sensor": "Package", "celsius": 45.0}],
                                        "cooling": {"fans": [{"label": "CPU fan", "rpm": 0, "fault": False}]}})
        self.assertEqual(found[0][0], "good")
        self.assertIn("zero RPM can be normal", found[0][2])

    def test_thermal_distinguishes_missing_telemetry(self):
        found = check_up.check_thermal({"temperatures": [], "cooling": {"fans": []}})
        self.assertIn("telemetry are unavailable", found[0][1])

    def test_thermal_questions_route_to_local_check(self):
        for question in ("my laptop is overheating", "computer fan is not working",
                         "my computer is too hot"):
            self.assertEqual(check_up.wanted_checks(question), ["thermal"], question)

    def test_crash_and_restart_questions_route_to_local_check(self):
        for question in ("my computer crashed", "my laptop restarted itself",
                         "my computer has a blue screen", "unexpected shutdown on my PC"):
            self.assertEqual(check_up.wanted_checks(question), ["crash"], question)

    def test_crash_check_reports_categories_without_raw_logs(self):
        found = check_up.check_crash({"available": True, "categories": [
            {"code": "out_of_memory", "detail": "The previous boot recorded a memory-exhaustion event."}]})
        self.assertIn("memory-exhaustion", found[0][1])
        self.assertNotIn("journalctl", found[0][1])

    def test_crash_check_distinguishes_missing_journal(self):
        found = check_up.check_crash({"available": False, "categories": [], "records_examined": 0})
        self.assertIn("history is unavailable", found[0][1])

    def test_time_questions_route_to_local_check(self):
        for question in ("my computer time is wrong", "clock is not synchronised",
                         "date and time are incorrect", "time sync is not working"):
            self.assertEqual(check_up.wanted_checks(question), ["time"], question)

    def test_time_check_reports_unsynchronised_clock(self):
        found = check_up.check_time({"available": True, "CanNTP": "yes", "NTP": "yes",
                                     "NTPSynchronized": "no", "Timezone": "Asia/Karachi"})
        self.assertIn("not currently confirmed as synchronised", found[0][1])
        self.assertIn("Certificate errors", found[0][2])

    def test_time_check_reports_disabled_network_sync(self):
        found = check_up.check_time({"available": True, "CanNTP": "yes", "NTP": "no",
                                     "NTPSynchronized": "no"})
        self.assertIn("synchronisation is disabled", found[0][1])

    def test_time_check_distinguishes_unavailable_status(self):
        found = check_up.check_time({"available": False})
        self.assertIn("status is unavailable", found[0][1])

    def test_time_check_does_not_claim_external_clock_validation(self):
        found = check_up.check_time({"available": True, "CanNTP": "yes", "NTP": "yes",
                                     "NTPSynchronized": "yes"})
        self.assertEqual(found[0][0], "good")
        self.assertIn("does not independently validate", found[0][2])
    def test_application_launch_questions_route_to_local_check(self):
        for question in ("my app won't open", "this application cannot open", "my program fails to launch"):
            self.assertEqual(check_up.wanted_checks(question), ["launcher"], question)

    def test_launcher_check_reports_missing_application_executable(self):
        found = check_up.check_launchers({"available": True, "issues": [{"name": "Broken App", "reason": "exec_missing"}]})
        self.assertIn("Broken App", found[0][1])
        self.assertIn("Reinstall or repair", found[0][2])

    def test_launcher_check_distinguishes_unavailable_inventory(self):
        found = check_up.check_launchers({"available": False, "issues": []})
        self.assertIn("could not be checked", found[0][1])

    def test_application_crash_questions_route_to_local_check(self):
        for question in ("my application keeps crashing", "apps crash on opening", "my app keeps closing"):
            self.assertEqual(check_up.wanted_checks(question), ["app_crash"], question)

    def test_application_crash_check_reports_repeated_app_only(self):
        found = check_up.check_application_crashes({"available": True, "applications": [{"application": "firefox", "crashes": 3}]})
        self.assertIn("firefox", found[0][1])
        self.assertIn("last seven days", found[0][1])

    def test_application_crash_check_distinguishes_unavailable_history(self):
        found = check_up.check_application_crashes({"available": False, "applications": []})
        self.assertIn("history is unavailable", found[0][1])

    def test_sleep_and_wake_questions_route_to_local_check(self):
        for question in ("my laptop will not sleep", "my computer will not wake up",
                         "my laptop is not resuming", "my computer cannot hibernate"):
            self.assertEqual(check_up.wanted_checks(question), ["sleep"], question)

    def test_sleep_inhibitor_is_explained_without_terminating_apps(self):
        found = check_up.check_sleep({"supported_states": ["mem"], "memory_modes": ["deep"], "inhibitor_count": 2})
        self.assertIn("preventing the computer from sleeping", found[0][1])
        self.assertIn("does not terminate them", found[0][2])

    def test_sleep_unavailable_is_not_misreported_as_hardware_failure(self):
        found = check_up.check_sleep({"supported_states": [], "memory_modes": [], "inhibitor_count": None})
        self.assertIn("did not report supported sleep states", found[0][1])

    def test_sleep_supported_is_reported_without_claiming_resume_was_tested(self):
        found = check_up.check_sleep({"supported_states": ["mem"], "memory_modes": ["deep"], "inhibitor_count": 0})
        self.assertEqual(found[0][0], "good")
        self.assertIn("does not test actual suspend or wake hardware", found[0][2])

    def test_usb_device_reports_unconfigured_device(self):
        result = {"available": True, "devices": [{"manufacturer": "Example", "product": "Phone",
                  "issues": [{"code": "usb_not_configured"}]}]}
        found = check_up.check_usb_device(result)
        self.assertIn("detected but has no active USB configuration", found[0][1])
        self.assertIn("another USB port", found[0][2])

    def test_usb_device_respects_authorization_policy(self):
        result = {"available": True, "devices": [{"product": "Managed device",
                  "issues": [{"code": "usb_not_authorized"}]}]}
        found = check_up.check_usb_device(result)
        self.assertIn("blocked by the current USB authorization policy", found[0][1])
        self.assertIn("Do not bypass", found[0][2])

    def test_usb_device_distinguishes_unavailable_inventory_and_no_devices(self):
        found = check_up.check_usb_device({"available": False, "devices": []})
        self.assertIn("detection is unavailable", found[0][1])
        found = check_up.check_usb_device({"available": True, "devices": []})
        self.assertIn("No external USB devices", found[0][1])

    def test_usb_device_questions_route_to_local_check(self):
        for question in ("my USB device is not detected", "my phone is not connecting to computer",
                         "android not recognized"):
            self.assertEqual(check_up.wanted_checks(question), ["usb_device"], question)

    def test_camera_reports_missing_device_node(self):
        found = check_up.check_camera({"available": True, "devices": [
            {"name": "Integrated Webcam", "node": "/dev/video0", "node_present": False, "readable": False}]})
        self.assertIn("device node is missing", found[0][1])
        self.assertIn("Reconnect the camera", found[0][2])

    def test_camera_reports_restricted_access_without_changing_permissions(self):
        found = check_up.check_camera({"available": True, "devices": [
            {"name": "USB Camera", "node": "/dev/video0", "node_present": True, "readable": False}]})
        self.assertIn("current-user access is restricted", found[0][1])
        self.assertIn("Do not change device permissions globally", found[0][2])

    def test_camera_distinguishes_unavailable_inventory_from_no_camera(self):
        found = check_up.check_camera({"available": False, "devices": []})
        self.assertIn("detection is unavailable", found[0][1])
        found = check_up.check_camera({"available": True, "devices": []})
        self.assertIn("No webcam or camera device node", found[0][1])

    def test_camera_questions_route_to_local_check(self):
        for question in ("my webcam is not working", "camera not detected", "my laptop camera is black"):
            self.assertEqual(check_up.wanted_checks(question), ["camera"], question)

    def test_keyboard_and_mouse_questions_route_to_local_check(self):
        for question in ("my keyboard is not working", "mouse not detected", "touchpad not responding"):
            self.assertEqual(check_up.wanted_checks(question), ["input"], question)

    def test_usb_storage_detects_unmounted_drive_without_mounting_it(self):
        result = {"available": True, "devices": [{"label": "Backup", "path": "/dev/sdb1",
                  "filesystem": "exfat", "mountpoints": [], "read_only": False}]}
        found = check_up.check_usb_storage(result)
        self.assertIn("detected but is not mounted", found[0][1])
        self.assertIn("file manager", found[0][2])

    def test_usb_storage_warns_against_formatting_unknown_filesystem(self):
        result = {"available": True, "devices": [{"label": "Unknown drive", "filesystem": None,
                  "mountpoints": [], "read_only": False}]}
        found = check_up.check_usb_storage(result)
        self.assertIn("no filesystem reported", found[0][1])
        self.assertIn("Do not format", found[0][2])

    def test_usb_storage_reports_detection_unavailable_separately_from_absence(self):
        found = check_up.check_usb_storage({"available": False, "devices": []})
        self.assertIn("detection is unavailable", found[0][1])
        self.assertIn("could not be checked", found[0][1])

    def test_usb_storage_question_routes_to_local_check(self):
        self.assertEqual(check_up.wanted_checks("my USB drive is not showing"), ["usb_storage"])
        self.assertEqual(check_up.wanted_checks("my flash drive is not mounting"), ["usb_storage"])

    def test_scanner_reports_usb_hardware_without_claiming_a_driver_fault(self):
        result = {"devices": [], "usb_devices": ["found USB scanner"], "usb_scanner_interfaces": [],
                  "scanimage_available": True, "scanimage_checked": True,
                  "usb_probe_available": True, "usb_probe_checked": True}
        found = check_up.check_scanner(result)
        self.assertIn("USB scanner hardware is visible", found[0][1])
        self.assertIn("SANE has not found", found[0][1])
        self.assertIn("supported SANE backend", found[0][2])

    def test_scanner_does_not_claim_no_device_when_scanimage_is_unavailable(self):
        result = {"devices": [], "usb_devices": [], "usb_scanner_interfaces": [],
                  "scanimage_available": False, "scanimage_checked": False,
                  "usb_probe_available": True, "usb_probe_checked": True}
        found = check_up.check_scanner(result)
        self.assertIn("discovery could not be completed", found[0][1])
        self.assertIn("cannot yet confirm", found[0][2])

    def test_scanner_reports_no_device_only_after_successful_discovery(self):
        result = {"devices": [], "usb_devices": [], "usb_scanner_interfaces": [],
                  "scanimage_available": True, "scanimage_checked": True,
                  "usb_probe_available": True, "usb_probe_checked": True}
        found = check_up.check_scanner(result)
        self.assertIn("No usable scanner was found", found[0][1])
        self.assertIn("same trusted Wi-Fi or LAN", found[0][2])

    def test_detects_usb_printer_interface_without_a_usable_cups_connection(self):
        result = {"service": "active", "scheduler_ready": True, "queues": [],
                  "usb_printer_interfaces": [{"interface": "1-2:1.0", "driver": "usblp"}],
                  "device_scan_available": True, "usb_uri_detected": False}
        found = check_up.check_printer(result)
        self.assertIn("USB printer interface is visible", found[0][1])
        self.assertIn("usable USB printer connection", found[0][1])
        self.assertIn("USB cable", found[0][2])
        self.assertEqual(found[0][3], "open:Add a printer")

    def test_visible_printer_connection_without_queue_guides_user_to_add_it(self):
        result = {"service": "active", "scheduler_ready": True, "queues": [],
                  "usb_printer_interfaces": [], "device_scan_available": True,
                  "usb_uri_detected": True, "devices": ["direct usb://Example/Printer"]}
        found = check_up.check_printer(result)
        self.assertIn("connection is visible", found[0][1])
        self.assertIn("no printer queue", found[0][1])

    def test_missing_device_scan_does_not_claim_usb_hardware_fault(self):
        result = {"service": "active", "scheduler_ready": True, "queues": [],
                  "usb_printer_interfaces": [{"interface": "1-2:1.0"}],
                  "device_scan_available": False, "usb_uri_detected": False}
        found = check_up.check_printer(result)
        self.assertIn("No printer has been added", found[0][1])

    def test_printer_queue_faults_are_explained_from_device_doctor_evidence(self):
        result = {"service": "active", "scheduler_ready": True,
                  "queues": ["printer Office is idle. enabled"], "disabled_queues": [],
                  "rejecting_queues": [], "pending_jobs": [],
                  "queue_issues": [{"queue": "Office", "issue": "paper_jam",
                                    "guidance": "Clear the paper jam using the manufacturer's instructions."}]}
        found = check_up.check_printer(result)
        self.assertEqual(found[0][0], "bad")
        self.assertIn("paper jam", found[0][1])
        self.assertIn("Clear the paper jam", found[0][2])
        self.assertEqual(found[0][3], "open:Add a printer")

    def test_disabled_printer_with_specific_fault_keeps_safe_queue_repair(self):
        result = {"service": "active", "scheduler_ready": True,
                  "queues": ["printer Office disabled"], "disabled_queues": ["Office"],
                  "rejecting_queues": [], "pending_jobs": [],
                  "queue_issues": [{"queue": "Office", "issue": "paper_jam",
                                    "guidance": "Clear the jam first."}]}
        found = check_up.check_printer(result)
        self.assertIn("paper jam", found[0][1])
        self.assertEqual(found[0][3], "printer-on:Office")

    def test_bluetooth_connect_is_offered_only_for_known_paired_addresses(self):
        result = {"service": "active", "powered": "yes", "soft_blocked": False,
                  "paired_not_connected": ["AA:BB:CC:DD:EE:FF", "not-an-address"],
                  "connected_devices": [],
                  "paired_device_states": [
                      {"address": "AA:BB:CC:DD:EE:FF", "name": "Known Headphones", "state": "paired_not_connected"},
                      {"address": "not-an-address", "name": "Untrusted text", "state": "paired_not_connected"},
                      {"address": "11:22:33:44:55:66", "name": "Already connected", "state": "connected"}]}
        found = check_up.check_bluetooth(result)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][1], "Known Headphones is paired but not connected.")
        self.assertEqual(found[0][3], "bluetooth-connect:AA_BB_CC_DD_EE_FF")
        self.assertIn("recognize this device", found[0][2])
        result["paired_device_states"] = [{"address": "not-an-address", "name": "Invalid", "state": "paired_not_connected"}]
        self.assertEqual(check_up.check_bluetooth(result)[0][3], "open:Bluetooth")

    def test_flatpak_permission_request_routes_to_local_check(self):
        self.assertEqual(check_up.wanted_checks("check app permissions"), ["app_permissions"])
        self.assertEqual(check_up.wanted_checks("check Flatpak permissions"), ["app_permissions"])

    def test_flatpak_permission_check_explains_broad_access_without_revoking_it(self):
        modules = {"flatpak_permissions": types.SimpleNamespace(
            collect_flatpak_permissions=lambda: {},
            diagnose_flatpak_permissions=lambda result: {"cause":"broad_permissions","apps":[
                {"id":"org.example.Editor","findings":["broad_filesystem","all_devices"]}]})}
        with mock.patch.dict(sys.modules, modules):
            found = check_up.check_app_permissions({})
        self.assertIn("broad filesystem access", found[0][1])
        self.assertIn("all device classes", found[0][1])
        self.assertIn("do not revoke", found[0][2])

    def test_flatpak_permission_check_distinguishes_unavailable(self):
        modules = {"flatpak_permissions": types.SimpleNamespace(
            collect_flatpak_permissions=lambda: {},
            diagnose_flatpak_permissions=lambda result: {"cause":"unavailable"})}
        with mock.patch.dict(sys.modules, modules):
            self.assertIn("could not be inspected", check_up.check_app_permissions({})[0][1])

    def test_disk_check_detects_inode_exhaustion_even_with_free_space(self):
        modules = {"hardware_diagnostics": types.SimpleNamespace(disk_health=lambda: {"devices": []}),
                   "performance": types.SimpleNamespace(snapshot=lambda: {"disk": {"free": 40e9, "total": 100e9}})}
        with mock.patch.dict(sys.modules, modules):
            found = check_up.check_disk(inode_usage={"total": 100000, "free": 500, "used_percent": 99.5})
        self.assertIn("almost no free file entries", found[0][1])
        self.assertIn("even though disk space remains", found[0][1])

    def test_disk_check_warns_about_low_inode_headroom(self):
        modules = {"hardware_diagnostics": types.SimpleNamespace(disk_health=lambda: {"devices": []}),
                   "performance": types.SimpleNamespace(snapshot=lambda: {"disk": {"free": 40e9, "total": 100e9}})}
        with mock.patch.dict(sys.modules, modules):
            found = check_up.check_disk(inode_usage={"total": 100000, "free": 4000, "used_percent": 96})
        self.assertIn("running low on free file entries", found[0][1])

    def test_root_inode_usage_handles_unavailable_filesystem_stats(self):
        with mock.patch.object(check_up.os, "statvfs", side_effect=OSError("unavailable")):
            self.assertIsNone(check_up._root_inode_usage("/"))
    def test_a_failing_disk_and_a_full_disk(self):
        modules = {"hardware_diagnostics": types.SimpleNamespace(disk_health=lambda: {"devices": [{"status": "warning", "detail": "ACME 1 · FAILING", "device": "/dev/sda"}]}),
                   "performance": types.SimpleNamespace(snapshot=lambda: {"disk": {"free": 2e9, "total": 100e9}})}
        with mock.patch.dict(sys.modules, modules): found = check_up.check_disk()
        self.assertEqual([f[0] for f in found], ["bad", "bad"]); self.assertIn("ACME 1 reports", found[0][1])


class Advice(unittest.TestCase):
    def test_what_it_tells_people_to_say_is_understood(self):
        from local_assistance import interpret_local_request
        said = [w for w in __import__("re").findall("“([^”{]+)”", (AI / "check_up.py").read_text()) if w.startswith(("turn on", "unmute", "volume"))]
        self.assertEqual(sorted(said), ["turn on Bluetooth", "turn on Wi-Fi", "unmute", "volume up"])
        for words in said: self.assertEqual(interpret_local_request(words)["kind"], "command", words)


class Privacy(unittest.TestCase):
    def test_answers_made_on_this_computer_never_reach_the_cloud(self):
        source = (AI / "paksa_ai.py").read_text(); tree = ast.parse(source); space = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in ("local_exchange", "for_the_model", "for_the_cloud"): exec(ast.get_source_segment(source, node), space)
        talk = [{"role": "user", "content": "hi"}, *space["local_exchange"]("review security alerts", "secret"), {"role": "assistant", "content": "hello"}]
        self.assertEqual(space["for_the_cloud"](talk), [talk[0], talk[-1]])
        self.assertEqual([set(m) for m in space["for_the_model"](talk)], [{"role", "content"}] * 4)
        self.assertNotIn("list(self.messages), auth_type", source)


if __name__ == "__main__": unittest.main()
