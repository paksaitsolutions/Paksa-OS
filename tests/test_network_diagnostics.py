"""Tests for Paksa read-only network diagnostics."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "overlay/usr/lib/@OS_ID@/network_diagnostics.py"
SPEC = importlib.util.spec_from_file_location("paksa_network_diagnostics", SOURCE)
NETWORK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(NETWORK)


class NetworkDiagnosticsTests(unittest.TestCase):
    def test_reads_default_gateway_from_proc_route(self):
        with tempfile.TemporaryDirectory() as directory:
            route = Path(directory) / "route"
            route.write_text("Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
                             "wlan0 00000000 0102A8C0 0003 0 0 100 00000000 0 0 0\n")
            self.assertEqual(NETWORK.default_gateway(str(route)), "192.168.2.1")

    def test_no_default_gateway(self):
        with tempfile.TemporaryDirectory() as directory:
            route = Path(directory) / "route"
            route.write_text("Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
                             "wlan0 0001A8C0 0102A8C0 0001 0 0 100 00FFFFFF 0 0 0\n")
            self.assertIsNone(NETWORK.default_gateway(str(route)))

    def test_gateway_probe_is_bounded_and_reports_connection(self):
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): return False
        completed = type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            result = NETWORK.check_gateway("192.168.1.1", timeout=0.5)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(run.call_args.args[0], ["ping", "-n", "-c", "1", "-W", "2", "--", "192.168.1.1"])
        self.assertEqual(run.call_args.kwargs["timeout"], 0.5)

    def test_dns_failure_is_reported_without_exception(self):
        failed = type("Result", (), {"returncode": 2, "stdout": "", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=failed):
            result = NETWORK.check_dns()
        self.assertEqual(result["status"], "fail")
        self.assertIn("DNS lookup failed", result["detail"])

    def test_dns_success_limits_displayed_addresses(self):
        completed = type("Result", (), {"returncode": 0, "stdout": "".join("192.0.2.{} STREAM example.com\n".format(i) for i in range(1, 8)), "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            result = NETWORK.check_dns()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["addresses"]), 4)

    def test_tls_probe_uses_verified_context_and_fixed_endpoint(self):
        class Secure:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def version(self): return "TLSv1.3"
        class Raw:
            def settimeout(self, value): self.timeout = value
            def __enter__(self): return self
            def __exit__(self, *args): return False
        class Context:
            def wrap_socket(self, raw, server_hostname):
                self.hostname = server_hostname
                return Secure()
        context = Context()
        with patch.object(NETWORK.ssl, "create_default_context", return_value=context), \
             patch.object(NETWORK.socket, "create_connection", return_value=Raw()) as connect:
            result = NETWORK.check_tls()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(connect.call_args.args[0], ("1.1.1.1", 443))
        self.assertEqual(context.hostname, "cloudflare-dns.com")
        self.assertEqual(result["tls_version"], "TLSv1.3")



    def test_wifi_link_parses_current_signal_frequency_and_bitrate(self):
        completed = type("Result", (), {"returncode": 0,
            "stdout": "Connected to aa:bb:cc:dd:ee:ff\nSSID: Office WiFi\nfreq: 5180\nsignal: -61.00 dBm\ntx bitrate: 433.3 MBit/s\n",
            "stderr": ""})()
        devices = {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            result = NETWORK.wifi_link_status(devices)
        self.assertEqual(result["interfaces"][0]["quality"], "good")
        self.assertEqual(result["interfaces"][0]["frequency_mhz"], 5180)
        self.assertEqual(result["interfaces"][0]["tx_bitrate"], "433.3 MBit/s")
        self.assertEqual(run.call_args.args[0], ["iw", "dev", "wlan0", "link"])

    def test_wifi_link_identifies_weak_signal_without_scanning(self):
        completed = type("Result", (), {"returncode": 0,
            "stdout": "Connected to aa:bb:cc:dd:ee:ff\nfreq: 2412\nsignal: -82 dBm\n",
            "stderr": ""})()
        devices = {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            result = NETWORK.wifi_link_status(devices)
        self.assertEqual(result["interfaces"][0]["quality"], "weak")
        self.assertNotIn("--scan", run.call_args.args[0])
        self.assertIn("no nearby-network scan", result["detail"])

    def test_wifi_link_rejects_untrusted_interface_names(self):
        devices = {"status": "ok", "devices": [{"device": "wlan0;id", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run") as run:
            result = NETWORK.wifi_link_status(devices)
        self.assertEqual(result["status"], "unavailable")
        run.assert_not_called()

    def test_wifi_link_handles_disconnected_and_missing_iw(self):
        devices = {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi"}]}
        completed = type("Result", (), {"returncode": 0, "stdout": "Not connected.\n", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            self.assertEqual(NETWORK.wifi_link_status(devices)["interfaces"][0]["status"], "disconnected")
        with patch.object(NETWORK.subprocess, "run", side_effect=FileNotFoundError()):
            self.assertEqual(NETWORK.wifi_link_status(devices)["interfaces"][0]["status"], "unavailable")

    def test_report_explains_weak_wifi_signal(self):
        report = NETWORK.format_diagnostics({
            "network_manager": {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi", "state": "connected", "connection": "Home"}]},
            "wifi_link": {"status": "ok", "interfaces": [{"interface": "wlan0", "status": "connected",
                "signal_dbm": -80, "quality": "weak", "frequency_mhz": 2412, "tx_bitrate": None}]},
            "gateway": {"address": "192.168.1.1", "status": "ok", "detail": "reachable"},
            "dns": {"status": "ok", "detail": "resolved"}, "internet_tls": {"status": "ok", "detail": "verified"},
            "vpn": {"status": "inactive"}, "wifi_radio": {}, "wifi_power": {}, "networking": {}})
        self.assertIn("Signal is weak", report)
        self.assertIn("Move closer to the access point", report)



    def test_ethernet_link_reports_carrier_speed_and_duplex(self):
        with tempfile.TemporaryDirectory() as directory:
            interface = Path(directory) / "enp2s0"
            interface.mkdir()
            (interface / "carrier").write_text("1")
            (interface / "operstate").write_text("up")
            (interface / "speed").write_text("1000")
            (interface / "duplex").write_text("full")
            devices = {"status": "ok", "devices": [{"device": "enp2s0", "type": "ethernet"}]}
            result = NETWORK.ethernet_link_status(devices, directory)
        self.assertEqual(result["interfaces"][0]["carrier"], 1)
        self.assertEqual(result["interfaces"][0]["speed_mbps"], 1000)
        self.assertEqual(result["interfaces"][0]["duplex"], "full")

    def test_ethernet_link_reports_no_carrier_and_handles_missing_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            interface = Path(directory) / "eth0"
            interface.mkdir()
            (interface / "carrier").write_text("0")
            devices = {"status": "ok", "devices": [{"device": "eth0", "type": "ethernet"}]}
            result = NETWORK.ethernet_link_status(devices, directory)
        self.assertEqual(result["interfaces"][0]["carrier"], 0)
        self.assertIsNone(result["interfaces"][0]["speed_mbps"])

    def test_ethernet_link_rejects_untrusted_interface_names(self):
        devices = {"status": "ok", "devices": [{"device": "eth0;id", "type": "ethernet"}]}
        with patch.object(NETWORK, "open", create=True) as reader:
            result = NETWORK.ethernet_link_status(devices, "/sys/class/net")
        self.assertEqual(result["status"], "unavailable")
        reader.assert_not_called()

    def test_report_includes_ethernet_link_diagnostics(self):
        report = NETWORK.format_diagnostics({"network_manager": {"status": "ok", "devices": []},
            "ethernet_link": {"status": "ok", "interfaces": [{"interface": "eth0", "carrier": 0,
                "operstate": "down", "speed_mbps": None, "duplex": None}]}})
        self.assertIn("ETHERNET LINK STATUS", report)
        self.assertIn("no physical link", report)

    def test_address_status_reports_global_ip_families_without_values(self):
        completed = type("Result", (), {"returncode": 0,
            "stdout": '[{"ifname":"wlan0","addr_info":[{"family":"inet","scope":"global","local":"192.0.2.4"},{"family":"inet6","scope":"global","local":"2001:db8::1"}]}]',
            "stderr": ""})()
        devices = {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            result = NETWORK.address_status(devices)
        self.assertEqual(result["interfaces"], [{"device": "wlan0", "status": "assigned", "ipv4": True, "ipv6": True}])
        self.assertNotIn("192.0.2.4", str(result))

    def test_address_status_identifies_missing_global_address(self):
        completed = type("Result", (), {"returncode": 0,
            "stdout": '[{"ifname":"wlan0","addr_info":[{"family":"inet","scope":"link","local":"169.254.1.2"}]}]',
            "stderr": ""})()
        devices = {"status": "ok", "devices": [{"device": "wlan0", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            result = NETWORK.address_status(devices)
        self.assertEqual(result["interfaces"][0]["status"], "no_global_address")

    def test_address_status_rejects_unsafe_interface_name(self):
        devices = {"status": "ok", "devices": [{"device": "wlan0;id", "type": "wifi"}]}
        with patch.object(NETWORK.subprocess, "run") as run:
            result = NETWORK.address_status(devices)
        self.assertEqual(result["status"], "unavailable")
        run.assert_not_called()

    def test_path_diagnosis_prioritizes_hardware_block(self):
        result = {"network_manager": {"status": "ok", "devices": []},
                  "wifi_radio": {"hard_blocked": True},
                  "dns": {"status": "fail"}, "internet_tls": {"status": "fail"}}
        self.assertEqual(NETWORK.diagnose_network_path(result)["cause"], "hardware_radio_block")

    def test_path_diagnosis_identifies_address_assignment_failure(self):
        result = {"network_manager": {"status": "ok", "devices": [{"device": "wlan0", "state": "connected"}]},
                  "addresses": {"status": "ok", "interfaces": [{"device": "wlan0", "status": "no_global_address"}]}}
        diagnosis = NETWORK.diagnose_network_path(result)
        self.assertEqual(diagnosis["cause"], "no_global_address")
        self.assertIn("DHCP", diagnosis["detail"])

    def test_path_diagnosis_separates_dns_from_upstream_failure(self):
        base = {"network_manager": {"status": "ok", "devices": [{"device": "eth0", "state": "connected"}]},
                "addresses": {"status": "ok", "interfaces": [{"device": "eth0", "status": "assigned"}]},
                "gateway": {"status": "ok"}}
        dns_case = {**base, "dns": {"status": "fail"}, "internet_tls": {"status": "ok"}}
        upstream_case = {**base, "dns": {"status": "ok"}, "internet_tls": {"status": "fail"}}
        self.assertEqual(NETWORK.diagnose_network_path(dns_case)["cause"], "dns_failure")
        self.assertEqual(NETWORK.diagnose_network_path(upstream_case)["cause"], "upstream_or_policy")

    def test_path_diagnosis_does_not_call_ping_failure_a_router_fault(self):
        result = {"network_manager": {"status": "ok", "devices": [{"device": "eth0", "state": "connected"}]},
                  "addresses": {"status": "ok", "interfaces": [{"device": "eth0", "status": "assigned"}]},
                  "gateway": {"status": "unknown"}, "dns": {"status": "unknown"}, "internet_tls": {"status": "unknown"}}
        self.assertEqual(NETWORK.diagnose_network_path(result)["cause"], "inconclusive")

    def test_report_explains_dns_failure_with_tls_success(self):
        result = {"network_manager": {"status": "ok", "devices": []},
                  "gateway": {"address": "192.168.1.1", "status": "ok", "detail": "reachable"},
                  "dns": {"status": "fail", "detail": "DNS lookup failed: gaierror"},
                  "internet_tls": {"status": "ok", "detail": "verified"}}
        report = NETWORK.format_diagnostics(result)
        self.assertIn("DNS lookup failed", report)
        self.assertIn("Internet TLS works but DNS lookup failed", report)


    def test_active_connections_parses_only_type_and_device(self):
        completed = type("Result", (), {"returncode": 0, "stdout": "802-11-wireless:wlan0" + chr(10) + "vpn:tun0" + chr(10), "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            result = NETWORK.active_connections()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["connections"], [{"type": "802-11-wireless", "device": "wlan0"},
                                                  {"type": "vpn", "device": "tun0"}])
        self.assertNotIn("password", run.call_args.args[0])

    def test_vpn_status_distinguishes_active_inactive_and_unknown(self):
        self.assertEqual(NETWORK.vpn_status({"status": "ok", "connections": [{"type": "vpn", "device": "tun0"}]})["status"], "active")
        self.assertEqual(NETWORK.vpn_status({"status": "ok", "connections": [{"type": "802-11-wireless", "device": "wlan0"}]})["status"], "inactive")
        self.assertEqual(NETWORK.vpn_status({"status": "unavailable", "connections": []})["status"], "unknown")

    def test_active_connections_unavailable_is_safe(self):
        with patch.object(NETWORK.subprocess, "run", side_effect=FileNotFoundError()):
            self.assertEqual(NETWORK.active_connections(), {"status": "unavailable", "connections": []})


    def test_wifi_radio_only_offers_software_unblock_when_hardware_clear(self):
        output = "0: phy0: Wireless LAN" + chr(10) + chr(9) + "Soft blocked: yes" + chr(10) + chr(9) + "Hard blocked: no" + chr(10)
        completed = type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            result = NETWORK.wifi_radio_status()
        self.assertEqual(result["repair"], "connectivity-wifi-unblock")
        self.assertEqual(run.call_args.args[0], ["rfkill", "list", "wifi"])

    def test_wifi_radio_never_offers_repair_for_hardware_block(self):
        output = "0: phy0: Wireless LAN" + chr(10) + chr(9) + "Soft blocked: yes" + chr(10) + chr(9) + "Hard blocked: yes" + chr(10)
        completed = type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            result = NETWORK.wifi_radio_status()
        self.assertIsNone(result["repair"])
        self.assertTrue(result["hard_blocked"])

    def test_wifi_radio_unknown_state_never_offers_repair(self):
        completed = type("Result", (), {"returncode": 0, "stdout": "0: phy0: Wireless LAN\n", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=completed):
            result = NETWORK.wifi_radio_status()
        self.assertEqual(result["status"], "unknown")
        self.assertIsNone(result["repair"])

    def test_wifi_power_and_networking_switches_offer_narrow_repairs(self):
        disabled = type("Result", (), {"returncode": 0, "stdout": "disabled", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=disabled) as run:
            self.assertEqual(NETWORK.wifi_power_status()["repair"], "connectivity-wifi-on")
            self.assertEqual(run.call_args.args[0], ["nmcli", "radio", "wifi"])
        with patch.object(NETWORK.subprocess, "run", return_value=disabled) as run:
            self.assertEqual(NETWORK.networking_status()["repair"], "network-on")
            self.assertEqual(run.call_args.args[0], ["nmcli", "networking"])

    def test_network_repair_status_unknown_is_not_actionable(self):
        unavailable = type("Result", (), {"returncode": 1, "stdout": "", "stderr": ""})()
        with patch.object(NETWORK.subprocess, "run", return_value=unavailable):
            self.assertIsNone(NETWORK.wifi_power_status()["repair"])
            self.assertIsNone(NETWORK.networking_status()["repair"])

    def test_nmcli_unavailable_is_handled(self):
        with patch.object(NETWORK.subprocess, "run", side_effect=FileNotFoundError()):
            result = NETWORK.active_devices()
        self.assertEqual(result, {"status": "unavailable", "devices": []})

    def test_disconnected_is_not_connected(self):
        def report(state):
            return NETWORK.format_diagnostics({"network_manager": {"status": "ok", "devices": [
                {"device": "wlan0", "type": "wifi", "state": state, "connection": ""}]}})
        self.assertIn("Wi-Fi is not reported as connected", report("disconnected"))
        for state in ("connected", "connected (externally)"):
            self.assertNotIn("Wi-Fi is not reported as connected", report(state))

    def test_only_loopback_and_a_disconnected_card_is_no_link(self):
        devices = [{"device": "lo", "type": "loopback", "state": "connected (externally)"},
                   {"device": "wlan0", "type": "wifi", "state": "disconnected"}]
        self.assertEqual(NETWORK.diagnose_network_path({"network_manager": {"status": "ok", "devices": devices}})["cause"], "link_not_connected")

    def test_programs_are_asked_in_english(self):
        completed = NETWORK.subprocess.CompletedProcess([], 0, "disabled\n", "")
        with patch.object(NETWORK.subprocess, "run", return_value=completed) as run:
            self.assertEqual(NETWORK.networking_status()["repair"], "network-on")
        self.assertEqual(run.call_args.kwargs["env"]["LC_ALL"], "C")


if __name__ == "__main__":
    unittest.main()
