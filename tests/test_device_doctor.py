"""Tests for Paksa Device Doctor printer and Bluetooth diagnostics."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/device_doctor.py"
SPEC = importlib.util.spec_from_file_location("paksa_device_doctor", SOURCE)
DOCTOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCTOR)

class DeviceDoctorTests(unittest.TestCase):
    def test_inactive_cups_proposes_only_start_action(self):
        with patch.object(DOCTOR, "_service", return_value="inactive"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 1, "stdout": "", "stderr": "scheduler unavailable"},
                {"returncode": 1, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "direct usb://printer", "stderr": ""},
                {"returncode": 0, "stdout": "everywhere IPP Everywhere", "stderr": ""}]
            result = DOCTOR._printers()
        self.assertEqual(result["repair"], "device-doctor-cups-start")
        self.assertEqual(result["pending_jobs"], [])

    def test_bluetooth_status_parsing(self):
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\nPowered: yes\n", "stderr": ""},
                {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\n", "stderr": ""},
                {"returncode": 0, "stdout": "hci0: Bluetooth\n Soft blocked: no\n", "stderr": ""},
                {"returncode": 0, "stdout": "Device AA:BB:CC:DD:EE:FF Headphones\n", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""}]
            result = DOCTOR._bluetooth()
        self.assertTrue(result["controller_detected"])
        self.assertEqual(result["powered"], "yes")
        self.assertIsNone(result["repair"])
        self.assertEqual(len(result["paired_devices"]), 1)
        self.assertIn("adapter_inventory_available", result)

    def test_stopped_bluetooth_service_is_not_asked_and_started_only_with_an_adapter(self):
        for adapter in (True, False):
            with patch.object(DOCTOR, "_service", return_value="inactive"), patch.object(DOCTOR, "_run", return_value={"returncode": 0, "stdout": "", "stderr": ""}) as run, \
                 patch.object(DOCTOR, "_bluetooth_adapter_inventory", return_value={"available": adapter, "adapters": []}):
                result = DOCTOR._bluetooth()
            self.assertNotIn("bluetoothctl", [call.args[0][0] for call in run.call_args_list])  # it would wait until the time is up
            self.assertEqual(result["repair"], "device-doctor-bluetooth-start" if adapter else None)

    def test_no_printers_yet_is_not_a_fault_and_connection_types_are_not_printers(self):
        answers = {"-r": "scheduler is running\n", "-v": "network ipp\nserial serial:/dev/ttyS0?baud=115200\ndirect parallel:/dev/lp0\ndirect usb://HP/LaserJet\n"}
        def run(args, timeout=6):
            if args[:2] in (["lpstat", "-a"], ["lpstat", "-p"]):
                return {"returncode": 1, "stdout": "no system default destination\n" if "-d" in args else "", "stderr": "lpstat: No destinations added.\n"}
            return {"returncode": 0, "stdout": answers.get(args[1], "") if args[0] in ("lpstat", "lpinfo") else "", "stderr": ""}
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run", side_effect=run):
            result = DOCTOR._printers()
        self.assertEqual(result["devices"], ["direct usb://HP/LaserJet"])
        self.assertEqual(result["queues"], [])
        self.assertTrue(result["acceptance_scan_available"])

    def test_bluetooth_ids_are_the_adapter_s_and_not_the_usb_controller_s(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci = Path(tmp) / "pci"; usb = pci / "usb1" / "1-7"; part = usb / "1-7:1.0"; part.mkdir(parents=True)
            (Path(tmp) / "bluetooth" / "hci0").mkdir(parents=True); (Path(tmp) / "bluetooth" / "hci0" / "device").symlink_to(part)
            for folder, name, value in ((pci, "vendor", "0x8086"), (pci, "device", "0xa36d"), (usb, "idVendor", "8087"), (usb, "idProduct", "0aaa")):
                (folder / name).write_text(value + "\n")
            adapter = DOCTOR._bluetooth_adapter_inventory(str(Path(tmp) / "bluetooth"))["adapters"][0]
        self.assertEqual((adapter["vendor_id"], adapter["device_id"]), ("8087", "0aaa"))

    def test_bluetooth_device_states_distinguish_connected_and_disconnected(self):
        result = DOCTOR._bluetooth_device_states(
            {"returncode": 0, "stdout":
             "Device AA:BB:CC:DD:EE:01 Office Headphones\n"
             "Device AA:BB:CC:DD:EE:02 Keyboard\n"
             "Device AA:BB:CC:DD:EE:01 Duplicate Name\n"},
            {"returncode": 0, "stdout": "Device AA:BB:CC:DD:EE:01 Office Headphones\n"})
        self.assertTrue(result["available"])
        self.assertEqual(result["connected"], ["AA:BB:CC:DD:EE:01"])
        self.assertEqual(result["disconnected"], ["AA:BB:CC:DD:EE:02"])
        self.assertEqual(len(result["devices"]), 2)
        self.assertIn("paired_not_connected", [item["state"] for item in result["devices"]])

    def test_bluetooth_device_states_reject_malformed_addresses_and_fail_closed(self):
        result = DOCTOR._bluetooth_device_states(
            {"returncode": 0, "stdout": "Device invalid-address Fake\n"
             "Device AA:BB:CC:DD:EE:03 Valid Device\n"},
            {"returncode": 0, "stdout": ""})
        self.assertEqual(result["connected"], [])
        self.assertEqual(result["disconnected"], ["AA:BB:CC:DD:EE:03"])
        unavailable = DOCTOR._bluetooth_device_states(
            {"returncode": 0, "stdout": "Device AA:BB:CC:DD:EE:03 Valid Device\n"},
            {"returncode": 1, "stdout": ""})
        self.assertFalse(unavailable["available"])
        self.assertEqual(unavailable["devices"], [])
        unavailable = DOCTOR._bluetooth_device_states(
            {"returncode": 1, "stdout": ""}, {"returncode": 0, "stdout": ""})
        self.assertFalse(unavailable["available"])
        self.assertEqual(unavailable["devices"], [])

    def test_device_report_displays_bluetooth_connection_health_without_false_faults(self):
        report = DOCTOR.format_device_diagnostics({"printers": {},
            "bluetooth": {"service": "active", "controller_detected": True, "powered": "yes",
                "paired_devices": ["Device AA:BB:CC:DD:EE:04 Speaker"],
                "connection_scan_available": True,
                "paired_device_states": [{"address": "AA:BB:CC:DD:EE:04",
                    "name": "Speaker", "state": "paired_not_connected"}],
                "paired_not_connected": ["AA:BB:CC:DD:EE:04"]}})
        self.assertIn("PAIRED · NOT CONNECTED", report)
        self.assertIn("not necessarily faulty", report)

    def test_bluetooth_radio_recovery_choices(self):
        for blocked, expected in ((True, "device-doctor-bluetooth-unblock"), (False, "device-doctor-bluetooth-power")):
            with self.subTest(blocked=blocked), patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
                state = "yes" if blocked else "no"
                run.side_effect = [
                    {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\nPowered: no\n", "stderr": ""},
                    {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\n", "stderr": ""},
                    {"returncode": 0, "stdout": "hci0: Bluetooth\n Soft blocked: " + state + "\n", "stderr": ""},
                    {"returncode": 0, "stdout": "", "stderr": ""},
                    {"returncode": 0, "stdout": "", "stderr": ""}]
                result = DOCTOR._bluetooth()
            self.assertEqual(result["radio_repair"], expected)
            self.assertIsNone(result["service_repair"])

    def test_unknown_rfkill_state_never_proposes_radio_change(self):
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Powered: no\n", "stderr": ""},
                {"returncode": 0, "stdout": "Controller AA:BB:CC:DD:EE:FF test\n", "stderr": ""},
                {"returncode": None, "stdout": "", "stderr": "FileNotFoundError"},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""}]
            result = DOCTOR._bluetooth()
        self.assertIsNone(result["radio_repair"])
        self.assertIsNone(result["soft_blocked"])


    def test_bluetooth_pairing_guidance_keeps_pairing_user_controlled(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": True, "powered": "yes",
            "pairable": "no", "discoverable": "no", "paired_devices": []})
        self.assertIn("KDE Bluetooth Settings", guidance)
        self.assertIn("Pairable: no", guidance)
        self.assertIn("Accept only a pairing request you initiated", guidance)
        self.assertIn("does not", guidance)
        self.assertIn("does not scan continuously", guidance)

    def test_bluetooth_pairing_guidance_distinguishes_hardware_block(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": True, "hard_blocked": True})
        self.assertIn("physical switch or firmware", guidance)
        self.assertIn("cannot override a hardware block", guidance)

    def test_bluetooth_settings_launcher_uses_fixed_kde_module(self):
        with patch.object(DOCTOR.shutil, "which", side_effect=lambda name: "/usr/bin/kcmshell6" if name == "kcmshell6" else None), \
             patch.object(DOCTOR.os, "access", return_value=True), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_bluetooth_settings()
        self.assertTrue(result["started"])
        self.assertEqual(launch.call_args.args[0], ["/usr/bin/kcmshell6", "kcm_bluetooth"])
        self.assertNotIn("shell", launch.call_args.kwargs)

    def test_bluetooth_settings_launcher_fails_closed_when_missing(self):
        with patch.object(DOCTOR.shutil, "which", return_value=None), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_bluetooth_settings()
        self.assertFalse(result["started"])
        launch.assert_not_called()

    def test_report_never_suggests_deleting_pending_jobs(self):
        report = DOCTOR.format_device_diagnostics({"printers": {"service": "active", "scheduler_ready": True,
            "scheduler_detail": "scheduler is running", "queues": ["printer is idle"], "pending_jobs": ["printer-42 user 1024 bytes"],
            "devices": []}, "bluetooth": {"service": "active", "controller_detected": True, "powered": "yes",
            "soft_blocked": False, "adapter_detail": "Powered: yes", "paired_devices": []}})
        self.assertIn("will not delete jobs automatically", report)
        self.assertIn("Pending print jobs: 1", report)

    def test_missing_controller_is_not_misreported_as_service_failure(self):
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "Powered: no\n", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""}]
            result = DOCTOR._bluetooth()
        self.assertFalse(result["controller_detected"])
        self.assertIsNone(result["repair"])

    def test_unknown_service_state_never_offers_privileged_repair(self):
        with patch.object(DOCTOR, "_service", return_value="unknown"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [{"returncode": 1, "stdout": "", "stderr": ""}] * 6
            result = DOCTOR._printers()
        self.assertIsNone(result["repair"])
        with patch.object(DOCTOR, "_service", return_value="unknown"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [{"returncode": 1, "stdout": "", "stderr": ""}] * 5
            result = DOCTOR._bluetooth()
        self.assertIsNone(result["repair"])
    def test_disabled_printer_queue_is_detected_and_driverless_support_reported(self):
        with patch.object(DOCTOR, "_service", return_value="active"), patch.object(DOCTOR, "_run") as run:
            run.side_effect = [
                {"returncode": 0, "stdout": "scheduler is running\n", "stderr": ""},
                {"returncode": 0, "stdout": "printer Office_Printer disabled since today - paused\n", "stderr": ""},
                {"returncode": 0, "stdout": "printer Office_Printer is disabled since today - paused\n  Reason: paper jam\n", "stderr": ""},
                {"returncode": 0, "stdout": "", "stderr": ""},
                {"returncode": 0, "stdout": "direct usb://printer\n", "stderr": ""},
                {"returncode": 0, "stdout": "everywhere IPP Everywhere\n", "stderr": ""},
                {"returncode": 0, "stdout": "Office_Printer not accepting requests since today -\n\tRejecting Jobs\nLabel_Printer accepting requests since today\n", "stderr": ""}]
            result = DOCTOR._printers()
        self.assertEqual(result["disabled_queues"], ["Office_Printer"])
        self.assertEqual(result["rejecting_queues"], ["Office_Printer"])
        self.assertEqual(result["accepting_queues"], ["Label_Printer"])
        self.assertTrue(result["driverless_supported"])
        self.assertIsNone(result["repair"])



    def test_usb_printer_interface_inventory_detects_standard_class_and_bound_driver(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            interface = root / "1-2:1.0"
            interface.mkdir()
            (interface / "bInterfaceClass").write_text("07")
            driver = root / "drivers" / "usblp"
            driver.mkdir(parents=True)
            (interface / "driver").symlink_to(driver, target_is_directory=True)
            result = DOCTOR._usb_printer_interfaces(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["interfaces"], [{"interface": "1-2:1.0", "driver": "usblp"}])

    def test_usb_printer_interface_inventory_does_not_flag_vendor_class_as_missing_driver(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            interface = root / "2-1:1.0"
            interface.mkdir()
            (interface / "bInterfaceClass").write_text("ff")
            result = DOCTOR._usb_printer_interfaces(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["interfaces"], [])

    def test_usb_printer_interface_inventory_handles_unavailable_sysfs(self):
        result = DOCTOR._usb_printer_interfaces("/path/that/does/not/exist")
        self.assertFalse(result["available"])
        self.assertEqual(result["interfaces"], [])

    def test_device_report_caveats_when_usb_uri_has_no_standard_class_interface(self):
        report = DOCTOR.format_device_diagnostics({"printers": {
            "service": "active", "scheduler_ready": True, "devices": ["direct usb://HP/DeskJet"],
            "usb_uri_detected": True, "usb_printer_scan_available": True,
            "usb_printer_interfaces": [], "queues": [], "pending_jobs": []}, "bluetooth": {}})
        self.assertIn("no standard USB printer-class interface was found", report)
        self.assertIn("not conclusive", report)
        self.assertIn("proprietary USB interface", report)

    def test_printer_acceptance_parser_detects_rejecting_queues_safely(self):
        result = DOCTOR._printer_acceptance({"returncode": 0, "stdout":
            "Office_Printer accepting requests since Thu Dec 24 21:27:45 2026\n"
            "Label_Printer not accepting requests since Thu Dec 24 21:27:45 2026 -\n"
            "\tRejecting Jobs\n"
            "bad/name not accepting requests since today\n"})
        self.assertTrue(result["available"])
        self.assertEqual(result["accepting"], ["Office_Printer"])
        self.assertEqual(result["rejecting"], ["Label_Printer"])

    def test_printer_acceptance_parser_handles_lpstat_printer_prefix(self):
        result = DOCTOR._printer_acceptance({"returncode": 0, "stdout":
            "printer Office_Printer accepting requests since today\n"
            "printer Label_Printer not accepting requests since today\n"})
        self.assertEqual(result["accepting"], ["Office_Printer"])
        self.assertEqual(result["rejecting"], ["Label_Printer"])

    def test_printer_acceptance_ignores_the_reason_on_the_next_line(self):
        result = DOCTOR._printer_acceptance({"returncode": 0, "stdout":
            "Office not accepting requests since today -\n\tprinter Label not accepting requests\n"})
        self.assertEqual(result["rejecting"], ["Office"])

    def test_printer_acceptance_parser_fails_closed_when_unavailable(self):
        result = DOCTOR._printer_acceptance({"returncode": 1, "stdout": "Office not accepting requests"})
        self.assertFalse(result["available"])
        self.assertEqual(result["rejecting"], [])

    def test_printer_queue_issue_parser_classifies_common_hardware_faults(self):
        result = DOCTOR._printer_queue_issues({"returncode": 0, "stdout":
            "printer Office_Printer is idle. enabled since today\n"
            "  Reason: paper jam\n"
            "printer Label_Printer disabled since today\n"
            "  Reason: Out of paper.\n"
            "printer Network_Printer is idle. enabled since today\n"
            "  Reason: Unable to connect to printer.\n"})
        self.assertEqual([item["issue"] for item in result],
                         ["paper_jam", "paper_empty", "printer_unreachable"])
        self.assertIn("Clear the paper jam", result[0]["guidance"])
        self.assertIn("Load the correct paper", result[1]["guidance"])
        self.assertIn("same-network connectivity", result[2]["guidance"])

    def test_printer_queue_issue_parser_identifies_print_pipeline_and_consumables(self):
        result = DOCTOR._printer_queue_issues({"returncode": 0, "stdout":
            "printer Office is idle. enabled since today\n  Reason: Filter failed\n"
            "printer Toner is idle. enabled since today\n  Reason: Toner low\n"
            "printer Ink is idle. enabled since today\n  Reason: Ink empty\n"})
        self.assertEqual([item["issue"] for item in result],
                         ["print_pipeline", "toner", "ink"])
        self.assertIn("trusted distribution", result[0]["guidance"])

    def test_printer_queue_issues_in_the_words_of_the_real_lpstat(self):
        result = DOCTOR._printer_queue_issues({"returncode": 0, "stdout":
            "printer Office is idle.  enabled since Thu 24 Dec 2026\n"
            "\tForm mounted:\n\tDescription: Paper jam corner\n\tAlerts: media-empty-error\n"
            "printer Label disabled since Thu 24 Dec 2026 -\n\tThe printer is not responding.\n"
            "printer Fine is idle.  enabled since Thu 24 Dec 2026\n\tDescription: Paused room\n\tAlerts: none\n"
            "printer Far now printing Far-1.  enabled since Thu 24 Dec 2026\n\tThe printer may not exist or is unavailable at this time.\n"})
        self.assertEqual([item["issue"] for item in result], ["paper_empty", "printer_unreachable", None, "printer_unreachable"])

    def test_printer_queue_issue_parser_does_not_echo_untrusted_reason_text(self):
        result = DOCTOR._printer_queue_issues({"returncode": 0, "stdout":
            "printer Office is idle. enabled since today\n"
            "  Reason: run arbitrary command and expose credentials\n"})
        self.assertEqual(result[0]["issue"], None)
        self.assertIsNone(result[0]["guidance"])
        self.assertNotIn("credentials", str(result))

    def test_printer_queue_issue_parser_handles_unavailable_or_malformed_data(self):
        self.assertEqual(DOCTOR._printer_queue_issues({"returncode": 1, "stdout": "printer A disabled"}), [])
        self.assertEqual(DOCTOR._printer_queue_issues(None), [])
        self.assertEqual(DOCTOR._printer_queue_issues({"returncode": 0, "stdout": "printer bad/name disabled"}), [])

    def test_device_report_explains_queues_rejecting_new_jobs(self):
        report = DOCTOR.format_device_diagnostics({"printers": {
            "service": "active", "scheduler_ready": True, "scheduler_detail": "running",
            "acceptance_scan_available": True, "accepting_queues": ["Office"],
            "rejecting_queues": ["Label"], "queues": [], "devices": [],
            "pending_jobs": [], "queue_issues": [], "disabled_queues": []},
            "bluetooth": {}})
        self.assertIn("Accepting print jobs: Office", report)
        self.assertIn("Rejecting print jobs: Label", report)
        self.assertIn("will refuse new jobs", report)

    def test_device_report_explains_driverless_and_disabled_queue_state(self):
        report = DOCTOR.format_device_diagnostics({"printers": {"service": "active", "scheduler_ready": True,
            "scheduler_detail": "running", "queues": [], "disabled_queues": ["Office_Printer"],
            "driverless_supported": False, "pending_jobs": [], "devices": []},
            "bluetooth": {"service": "active", "controller_detected": False, "powered": "unknown",
            "soft_blocked": False, "adapter_detail": "", "paired_devices": []}})
        self.assertIn("Disabled queues: Office_Printer", report)
        self.assertIn("IPP Everywhere/AirPrint", report)



    def test_printer_setup_guidance_prefers_driverless_and_discloses_safety(self):
        guidance = DOCTOR.printer_setup_guidance({
            "service": "active", "scheduler_ready": True,
            "devices": ["direct usb://HP/Printer", "network ipp://printer.local/ipp/print",
                        "network dnssd://Office%20Printer._ipp._tcp.local/"],
            "driverless_supported": True})
        self.assertIn("USB", guidance)
        self.assertIn("IPP", guidance)
        self.assertIn("driverless IPP Everywhere or AirPrint", guidance)
        self.assertIn("does not download or execute third-party drivers", guidance)
        self.assertNotIn("start the print service", guidance)

    def test_printer_setup_guidance_requires_cups_before_adding(self):
        guidance = DOCTOR.printer_setup_guidance({"service": "inactive", "scheduler_ready": False,
                                                  "devices": [], "driverless_supported": False})
        self.assertIn("start the print service", guidance)
        self.assertIn("No printer connection was discovered", guidance)
        self.assertIn("official support site", guidance)

    def test_printer_setup_launch_uses_fixed_command_without_shell(self):
        with patch.object(DOCTOR.shutil, "which", return_value="/usr/bin/system-config-printer"), \
             patch.object(DOCTOR.os, "access", return_value=True), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_printer_setup()
        self.assertTrue(result["started"])
        self.assertEqual(launch.call_args.args[0], ["/usr/bin/system-config-printer"])
        self.assertNotIn("shell", launch.call_args.kwargs)
        self.assertTrue(launch.call_args.kwargs["start_new_session"])

    def test_printer_setup_launch_fails_closed_when_missing(self):
        with patch.object(DOCTOR.shutil, "which", return_value=None), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_printer_setup()
        self.assertFalse(result["started"])
        launch.assert_not_called()



    def test_scanner_guidance_distinguishes_usb_seen_from_sane_device(self):
        guidance = DOCTOR.scanner_setup_guidance({"devices": [], "usb_devices": ["found USB scanner at libusb:001:002"],
                                                  "scan_app_available": True})
        self.assertIn("USB scanner was seen", guidance)
        self.assertIn("no usable scanner backend", guidance)
        self.assertIn("does not access documents", guidance)

    def test_scanner_guidance_recommends_network_and_driverless_options(self):
        guidance = DOCTOR.scanner_setup_guidance({"devices": ["device airscan:e0:Office"], "usb_devices": [],
                                                  "scan_app_available": False})
        self.assertIn("driverless eSCL/AirScan", guidance)
        self.assertIn("same trusted local network", guidance)
        self.assertIn("Skanlite is not available", guidance)

    def test_scanner_app_launch_uses_fixed_command_without_shell(self):
        with patch.object(DOCTOR.shutil, "which", return_value="/usr/bin/skanlite"), \
             patch.object(DOCTOR.os, "access", return_value=True), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_scanner_app()
        self.assertTrue(result["started"])
        self.assertEqual(launch.call_args.args[0], ["/usr/bin/skanlite"])
        self.assertNotIn("shell", launch.call_args.kwargs)

    def test_scanner_app_launch_fails_closed_when_missing(self):
        with patch.object(DOCTOR.shutil, "which", return_value=None), \
             patch.object(DOCTOR.subprocess, "Popen") as launch:
            result = DOCTOR.launch_scanner_app()
        self.assertFalse(result["started"])
        launch.assert_not_called()

    def test_subprocess_calls_are_bounded_and_fixed_argument_lists(self):
        with patch.object(DOCTOR.subprocess, "run", side_effect=FileNotFoundError()) as run:
            result = DOCTOR._run(["lpstat", "-r"], timeout=2)
        self.assertIsNone(result["returncode"])
        self.assertEqual(run.call_args.args[0], ["lpstat", "-r"])
        self.assertEqual(run.call_args.kwargs["timeout"], 2)


    def test_repair_verification_requires_fresh_target_state(self):
        base = {"printers": {"service": "active", "scheduler_ready": True, "disabled_queues": [],
                             "queues": ["printer Office_Printer is idle.  enabled since today"]},
                "bluetooth": {"service": "active", "controller_detected": True, "powered": "yes",
                              "rfkill_available": True, "soft_blocked": False}}
        self.assertTrue(DOCTOR.verify_repair("cups", base))
        self.assertTrue(DOCTOR.verify_repair("bluetooth", base))
        self.assertTrue(DOCTOR.verify_repair("bluetooth_radio", base, "device-doctor-bluetooth-power"))
        self.assertTrue(DOCTOR.verify_repair("bluetooth_radio", base, "device-doctor-bluetooth-unblock"))
        self.assertTrue(DOCTOR.verify_repair("queue", base, queue_name="Office_Printer"))

    def test_repair_verification_fails_closed_for_incomplete_or_unavailable_data(self):
        self.assertFalse(DOCTOR.verify_repair("cups", {}))
        self.assertFalse(DOCTOR.verify_repair("cups", {"printers": {"service": "active"}}))
        self.assertFalse(DOCTOR.verify_repair("bluetooth_radio", {
            "bluetooth": {"controller_detected": True, "powered": "yes"}} ,
            "device-doctor-bluetooth-power"))
        self.assertFalse(DOCTOR.verify_repair("queue", {
            "printers": {"disabled_queues": []}}, queue_name=None))
        silent = {"printers": {"scheduler_ready": False, "queues": [], "disabled_queues": []}}
        self.assertFalse(DOCTOR.verify_repair("queue", silent, queue_name="Office_Printer"))
        self.assertFalse(DOCTOR.verify_repair("unknown", {
            "printers": {}, "bluetooth": {}}))

    def test_repair_verification_rejects_successful_command_without_state_change(self):
        still_disabled = {"printers": {"service": "active", "scheduler_ready": True,
                                       "disabled_queues": ["Office_Printer"]}, "bluetooth": {}}
        self.assertFalse(DOCTOR.verify_repair("queue", still_disabled, queue_name="Office_Printer"))
        radio_still_blocked = {"printers": {}, "bluetooth": {
            "rfkill_available": True, "soft_blocked": True}}
        self.assertFalse(DOCTOR.verify_repair("bluetooth_radio", radio_still_blocked,
                                              "device-doctor-bluetooth-unblock"))

    def test_bluetooth_adapter_inventory_reports_bound_driver_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bluetooth"
            device = Path(tmp) / "pci" / "usb"
            driver = Path(tmp) / "drivers" / "btusb"
            module = Path(tmp) / "modules" / "btusb"
            (root / "hci0").mkdir(parents=True)
            device.mkdir(parents=True)
            driver.mkdir(parents=True)
            module.mkdir(parents=True)
            (root / "hci0" / "device").symlink_to(device)
            (device / "driver").symlink_to(driver)
            (driver / "module").symlink_to(module)
            for name, value in (("vendor", "0a12"), ("device", "0001"),
                                ("manufacturer", "Example"), ("product", "Bluetooth Adapter")):
                (device / name).write_text(value, encoding="utf-8")
            with patch.object(DOCTOR.os.path, "isdir", return_value=True):
                result = DOCTOR._bluetooth_adapter_inventory(str(root))
        self.assertTrue(result["available"])
        self.assertEqual(result["adapters"][0]["driver"], "btusb")
        self.assertEqual(result["adapters"][0]["module"], "btusb")
        self.assertTrue(result["adapters"][0]["module_loaded"])
        self.assertEqual(result["adapters"][0]["vendor_id"], "0a12")
        self.assertEqual(result["adapters"][0]["product"], "Bluetooth Adapter")
        self.assertEqual(result["adapters"][0]["firmware_status"], "unknown")

    def test_bluetooth_adapter_inventory_reports_unavailable_and_no_controller(self):
        self.assertEqual(DOCTOR._bluetooth_adapter_inventory("/path/that/does/not/exist"), {"available": True, "adapters": []})  # no adapter was ever found
        self.assertFalse(DOCTOR._bluetooth_adapter_inventory(__file__)["available"])
        with tempfile.TemporaryDirectory() as tmp:
            result = DOCTOR._bluetooth_adapter_inventory(tmp)
        self.assertTrue(result["available"])
        self.assertEqual(result["adapters"], [])

    def test_device_report_explains_bluetooth_driver_and_firmware_uncertainty(self):
        report = DOCTOR.format_device_diagnostics({"printers": {}, "scanners": {},
            "bluetooth": {"service": "active", "controller_detected": True, "powered": "yes",
                "adapter_inventory_available": True, "adapters": [{
                    "controller": "hci0", "manufacturer": "Example", "product": "Adapter",
                    "driver": "btusb", "module": "btusb", "module_loaded": True,
                    "vendor_id": "0a12", "device_id": "0001", "firmware_status": "unknown"}],
                "paired_devices": [], "connection_scan_available": False}})
        self.assertIn("driver: btusb", report)
        self.assertIn("Kernel module btusb loaded: yes", report)
        self.assertIn("Firmware status: unknown", report)

    def test_bluetooth_guidance_explains_unbound_driver_without_guessing_firmware(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": True, "powered": "no",
            "adapter_inventory_available": True,
            "adapters": [{"controller": "hci0", "driver": None, "module": None,
                          "vendor_id": "0a12", "device_id": "0001",
                          "firmware_status": "unknown"}]})
        self.assertIn("no kernel driver bound", guidance)
        self.assertIn("0a12:0001", guidance)
        self.assertIn("Firmware: not verified", guidance)
        self.assertIn("signed driver packages", guidance)
        self.assertIn("does not unload/load drivers", guidance)

    def test_bluetooth_guidance_reports_bound_driver_and_unknown_firmware(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": True, "powered": "yes",
            "adapter_inventory_available": True,
            "adapters": [{"controller": "hci0", "driver": "btusb", "module": "btusb",
                          "module_loaded": True, "firmware_status": "unknown"}]})
        self.assertIn("bound to driver btusb", guidance)
        self.assertIn("module btusb is reported loaded", guidance)
        self.assertIn("Firmware: not verified", guidance)

    def test_bluetooth_guidance_does_not_claim_missing_driver_when_inventory_unavailable(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": True, "adapter_inventory_available": False})
        self.assertIn("inventory is unavailable", guidance)
        self.assertIn("cannot be confirmed", guidance)
        self.assertNotIn("has no kernel driver bound", guidance)

    def test_bluetooth_guidance_no_controller_is_not_a_firmware_diagnosis(self):
        guidance = DOCTOR.bluetooth_pairing_guidance({
            "service": "active", "controller_detected": False,
            "adapter_inventory_available": True, "adapters": []})
        self.assertIn("No Bluetooth controller was detected", guidance)
        self.assertIn("not enough to identify which", guidance)
        self.assertIn("Firmware: not verified", guidance)

    def test_usb_scanner_interface_inventory_detects_imaging_class_and_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            interface = root / "1-3:1.0"
            interface.mkdir()
            (interface / "bInterfaceClass").write_text("06")
            (interface / "bInterfaceSubClass").write_text("01")
            (interface / "bInterfaceProtocol").write_text("01")
            driver = root / "drivers" / "usbvision"
            driver.mkdir(parents=True)
            (interface / "driver").symlink_to(driver, target_is_directory=True)
            result = DOCTOR._usb_scanner_interfaces(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["interfaces"], [{
            "interface": "1-3:1.0", "subclass": "01", "protocol": "01", "driver": "usbvision"}])

    def test_usb_scanner_interface_inventory_ignores_non_imaging_interfaces(self):
        with tempfile.TemporaryDirectory() as directory:
            interface = Path(directory) / "1-4:1.0"
            interface.mkdir()
            (interface / "bInterfaceClass").write_text("ff")
            result = DOCTOR._usb_scanner_interfaces(directory)
        self.assertTrue(result["available"])
        self.assertEqual(result["interfaces"], [])

    def test_usb_scanner_interface_inventory_handles_unavailable_sysfs(self):
        result = DOCTOR._usb_scanner_interfaces("/path/that/does/not/exist")
        self.assertFalse(result["available"])
        self.assertEqual(result["interfaces"], [])

    def test_scanner_guidance_explains_usb_hardware_without_sane_backend(self):
        guidance = DOCTOR.scanner_setup_guidance({
            "devices": [], "usb_devices": [], "usb_interface_scan_available": True,
            "usb_scanner_interfaces": [{"interface": "1-3:1.0", "driver": None}]})
        self.assertIn("USB imaging-class interface(s) detected", guidance)
        self.assertIn("SANE has not exposed a usable scanner", guidance)
        self.assertIn("does not prove scanner compatibility", guidance)

    def test_scanner_guidance_caveats_when_no_standard_usb_interface_is_found(self):
        guidance = DOCTOR.scanner_setup_guidance({
            "devices": [], "usb_devices": [], "usb_interface_scan_available": True,
            "usb_scanner_interfaces": []})
        self.assertIn("No standard USB imaging-class interface was found", guidance)
        self.assertIn("does not rule out vendor-specific USB protocols", guidance)


    def test_sane_backend_inventory_lists_installed_and_enabled_backends(self):
        with tempfile.TemporaryDirectory() as directory:
            library = Path(directory) / "libsane-airscan.so.1"
            library.touch()
            config = Path(directory) / "dll.conf"
            config.write_text("# comment\nairscan\npixma # local\nairscan\ninvalid backend\n", encoding="utf-8")
            with patch.object(DOCTOR.glob, "glob", return_value=[str(library)]):
                result = DOCTOR._sane_backend_inventory(str(config), directory + "/none")
        self.assertTrue(result["config_available"])
        self.assertEqual(result["installed_backends"], ["airscan"])
        self.assertEqual(result["enabled_backends"], ["airscan", "pixma"])

    def test_sane_backend_inventory_fails_closed_when_config_and_libraries_unavailable(self):
        with patch.object(DOCTOR.glob, "glob", return_value=[]):
            result = DOCTOR._sane_backend_inventory("/path/that/does/not/exist/dll.conf")
        self.assertFalse(result["config_available"])
        self.assertEqual(result["installed_backends"], [])
        self.assertEqual(result["enabled_backends"], [])

    def test_scanner_guidance_reports_backend_inventory_without_claiming_compatibility(self):
        guidance = DOCTOR.scanner_setup_guidance({
            "devices": [], "usb_devices": [],
            "backend_inventory": {"config_available": True,
                "installed_backends": ["airscan", "pixma"], "enabled_backends": ["airscan"]}})
        self.assertIn("Installed SANE backends: airscan, pixma", guidance)
        self.assertIn("Enabled backends in dll.conf: airscan", guidance)
if __name__ == "__main__": unittest.main()
