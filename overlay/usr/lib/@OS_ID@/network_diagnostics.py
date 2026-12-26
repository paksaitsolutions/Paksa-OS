"""User-triggered, read-only network diagnostics for Paksa OS."""
import ipaddress
import json
import os
import socket
import ssl
import subprocess
import time


def _run(args, **options):
    """Programs answer in the user's language, and the checks below look for English words."""
    return subprocess.run(args, env={**os.environ, "LC_ALL": "C"}, **options)


def active_devices():
    """Return NetworkManager device state using fixed, read-only arguments."""
    try:
        result = _run(
            ["nmcli", "--terse", "--escape", "yes", "--fields", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"],
            capture_output=True, text=True, timeout=4, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unavailable", "devices": []}
    if result.returncode != 0:
        return {"status": "unavailable", "devices": []}
    devices = []
    for line in result.stdout.splitlines():
        fields = line.split(":", 3)
        if len(fields) == 4:
            devices.append({"device": fields[0][:32], "type": fields[1][:32],
                            "state": fields[2][:64], "connection": fields[3][:80]})
    return {"status": "ok", "devices": devices}


def active_connections():
    """Return active NetworkManager connection types without reading credentials or profiles."""
    try:
        result = _run(
            ["nmcli", "--terse", "--escape", "yes", "--fields", "TYPE,DEVICE", "connection", "show", "--active"],
            capture_output=True, text=True, timeout=4, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unavailable", "connections": []}
    if result.returncode != 0:
        return {"status": "unavailable", "connections": []}
    connections = []
    for line in result.stdout.splitlines():
        fields = line.split(":", 1)
        if len(fields) == 2:
            kind, device = fields
            connections.append({"type": kind[:32].replace("\\:", ":"), "device": device[:32].replace("\\:", ":")})
    return {"status": "ok", "connections": connections}



def wifi_link_status(devices=None):
    """Read current Wi-Fi association quality only; does not scan for nearby networks."""
    devices = devices if isinstance(devices, dict) else active_devices()
    if devices.get("status") != "ok":
        return {"status": "unknown", "interfaces": []}
    wifi_names = [item.get("device", "") for item in devices.get("devices", [])
                  if item.get("type", "").lower() == "wifi"
                  and isinstance(item.get("device"), str)
                  and 0 < len(item["device"]) <= 32
                  and all(char.isalnum() or char in "_.-" for char in item["device"])]
    results = []
    for interface in wifi_names[:8]:
        try:
            result = _run(["iw", "dev", interface, "link"], capture_output=True,
                                    text=True, timeout=3, check=False)
        except (OSError, subprocess.TimeoutExpired):
            results.append({"interface": interface, "status": "unavailable"})
            continue
        if result.returncode != 0:
            results.append({"interface": interface, "status": "unavailable"})
            continue
        output = result.stdout
        if "Not connected." in output:
            results.append({"interface": interface, "status": "disconnected"})
            continue
        signal = None
        frequency = None
        bitrate = None
        for line in output.splitlines():
            stripped = line.strip()
            if stripped.startswith("signal:"):
                try:
                    signal = float(stripped.split(":", 1)[1].strip().split()[0])
                except (ValueError, IndexError):
                    pass
            elif stripped.startswith("freq:"):
                try:
                    frequency = int(stripped.split(":", 1)[1].strip().split()[0])
                except (ValueError, IndexError):
                    pass
            elif stripped.startswith("tx bitrate:"):
                bitrate = stripped.split(":", 1)[1].strip()[:48]
        quality = ("excellent" if signal is not None and signal >= -55 else
                   "good" if signal is not None and signal >= -67 else
                   "fair" if signal is not None and signal >= -75 else
                   "weak" if signal is not None else "unknown")
        results.append({"interface": interface, "status": "connected",
                        "signal_dbm": signal, "quality": quality,
                        "frequency_mhz": frequency, "tx_bitrate": bitrate})
    return {"status": "ok" if results else "unavailable", "interfaces": results,
            "detail": "Current association only; no nearby-network scan was performed."}



def ethernet_link_status(devices=None, root="/sys/class/net"):
    """Read wired carrier and negotiated link metadata without changing interface state."""
    devices = devices if isinstance(devices, dict) else active_devices()
    if devices.get("status") != "ok":
        return {"status": "unknown", "interfaces": []}
    names = [item.get("device", "") for item in devices.get("devices", [])
             if item.get("type", "").lower() in ("ethernet", "802-3-ethernet")
             and isinstance(item.get("device"), str)
             and 0 < len(item["device"]) <= 32
             and all(ch.isalnum() or ch in "_.-" for ch in item["device"])]
    interfaces = []
    for name in names[:16]:
        base = os.path.join(root, name)
        try:
            with open(os.path.join(base, "carrier"), encoding="ascii") as stream:
                carrier_raw = stream.read(16).strip()
            carrier = int(carrier_raw) if carrier_raw in ("0", "1") else None
        except (OSError, ValueError):
            carrier = None
        def read_value(filename, allowed):
            try:
                with open(os.path.join(base, filename), encoding="ascii") as stream:
                    value = stream.read(64).strip()
                return value if value in allowed else None
            except (OSError, UnicodeError):
                return None
        speed = None
        try:
            with open(os.path.join(base, "speed"), encoding="ascii") as stream:
                raw = stream.read(32).strip()
            parsed = int(raw)
            if 0 < parsed <= 100000:
                speed = parsed
        except (OSError, ValueError):
            pass
        interfaces.append({"interface": name, "carrier": carrier,
                           "operstate": read_value("operstate", ("up", "down", "unknown", "dormant", "lowerlayerdown", "notpresent", "testing")),
                           "speed_mbps": speed,
                           "duplex": read_value("duplex", ("half", "full", "unknown"))})
    return {"status": "ok" if interfaces else "unavailable", "interfaces": interfaces,
            "detail": "Read-only wired link metadata; no interface settings are changed."}


def address_status(devices=None):
    """Report whether interfaces have global IP addresses without exposing address values."""
    devices = devices if isinstance(devices, dict) else active_devices()
    if devices.get("status") != "ok":
        return {"status": "unknown", "interfaces": []}
    interfaces = []
    for item in devices.get("devices", [])[:16]:
        name = item.get("device", "")
        if not isinstance(name, str) or not name or len(name) > 32 or not all(c.isalnum() or c in "_.-" for c in name):
            continue
        try:
            result = _run(["ip", "-j", "address", "show", "dev", name],
                                    capture_output=True, text=True, timeout=3, check=False)
            if result.returncode != 0:
                interfaces.append({"device": name, "status": "unavailable"})
                continue
            entries = json.loads(result.stdout)
            if not isinstance(entries, list):
                raise ValueError("unexpected ip output")
            ipv4 = ipv6 = False
            for entry in entries:
                for address in entry.get("addr_info", []):
                    if address.get("scope") != "global":
                        continue
                    if address.get("family") == "inet":
                        ipv4 = True
                    elif address.get("family") == "inet6":
                        ipv6 = True
            interfaces.append({"device": name, "status": "assigned" if ipv4 or ipv6 else "no_global_address",
                               "ipv4": ipv4, "ipv6": ipv6})
        except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, json.JSONDecodeError):
            interfaces.append({"device": name, "status": "unavailable"})
    return {"status": "ok" if interfaces else "unavailable", "interfaces": interfaces}


def diagnose_network_path(result):
    """Prioritize likely local network failure points without treating blocked probes as proof."""
    result = result if isinstance(result, dict) else {}
    nm = result.get("network_manager", {})
    devices = nm.get("devices", []) if isinstance(nm, dict) else []
    radio = result.get("wifi_radio", {})
    addresses = result.get("addresses", {})
    gateway = result.get("gateway", {})
    dns = result.get("dns", {})
    tls = result.get("internet_tls", {})
    if nm.get("status") != "ok":
        return {"cause": "network_manager_unavailable", "title": "Network service unavailable",
                "detail": "NetworkManager could not provide interface status. Check that NetworkManager is installed and running.",
                "next_step": "Open System Settings → Network or ask an administrator to check NetworkManager."}
    if radio.get("hard_blocked") is True:
        return {"cause": "hardware_radio_block", "title": "Wi-Fi hardware switch is blocking the radio",
                "detail": "The wireless adapter reports a hardware/firmware block.",
                "next_step": "Use the laptop wireless switch, function key or firmware setting. Paksa cannot override a hardware block."}
    if radio.get("soft_blocked") is True:
        return {"cause": "software_radio_block", "title": "Wi-Fi software block detected",
                "detail": "The Wi-Fi radio is blocked by software.",
                "next_step": "Choose “Turn on Wi-Fi”, then check again."}
    active = any(is_connected(item) for item in devices)
    if not active:
        return {"cause": "link_not_connected", "title": "No network link is connected",
                "detail": "NetworkManager does not report a connected Wi-Fi or Ethernet interface.",
                "next_step": "Check the Wi-Fi association or Ethernet cable, then select the network in KDE Network Settings."}
    address_entries = addresses.get("interfaces", []) if isinstance(addresses, dict) else []
    connected_names = {item.get("device") for item in devices if is_connected(item)}
    address_rows = [item for item in address_entries if item.get("device") in connected_names]
    if address_rows and all(item.get("status") == "no_global_address" for item in address_rows):
        return {"cause": "no_global_address", "title": "Connected link has no global IP address",
                "detail": "The active interface has no global IPv4 or IPv6 address. Address assignment (often DHCP on home networks) may have failed.",
                "next_step": "Reconnect to the network from KDE Network Settings. If it persists, restart the router's DHCP service or contact the network administrator."}
    if gateway.get("status") == "fail":
        return {"cause": "no_default_route", "title": "No default network route",
                "detail": gateway.get("detail", "No default gateway was found."),
                "next_step": "Check router connectivity and the network's address/gateway assignment. Do not change static network settings unless you know the required values."}
    if dns.get("status") == "fail" and tls.get("status") == "ok":
        return {"cause": "dns_failure", "title": "DNS resolution problem",
                "detail": "A verified external TLS connection works, but the DNS lookup failed.",
                "next_step": "Review the configured DNS resolver or router DNS settings. If this is a managed network or VPN, keep its required DNS policy."}
    if dns.get("status") == "ok" and tls.get("status") == "fail":
        return {"cause": "upstream_or_policy", "title": "External connectivity is restricted or unavailable",
                "detail": "DNS works, but the tested external TLS endpoint could not be reached.",
                "next_step": "Check for a captive portal, proxy, firewall policy, VPN restriction or ISP outage. Do not disable the firewall or VPN automatically."}
    if dns.get("status") == "ok" and tls.get("status") == "ok":
        return {"cause": "online", "title": "Basic internet connectivity is working",
                "detail": "DNS and the tested external TLS endpoint both responded.",
                "next_step": "If one application or website still fails, troubleshoot that service, browser proxy or application-specific connection."}
    return {"cause": "inconclusive", "title": "Network checks are inconclusive",
            "detail": "The available probes do not isolate a single failure point. ICMP or external probes may be filtered by the network.",
            "next_step": "Check the router and network administrator status, then repeat diagnostics. Avoid resetting all network settings."}

def vpn_status(connections):
    """Summarize active VPN/WireGuard connection presence without exposing profile details."""
    if connections.get("status") != "ok":
        return {"status": "unknown", "active": []}
    active = sorted({item["type"] for item in connections.get("connections", [])
                     if item.get("type", "").lower() in ("vpn", "wireguard")})
    return {"status": "active" if active else "inactive", "active": active}


def wifi_radio_status():
    """Read Wi-Fi rfkill state; never offer to override a physical hardware block."""
    try:
        result = _run(["rfkill", "list", "wifi"], capture_output=True,
                                text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unknown", "soft_blocked": None, "hard_blocked": None, "repair": None}
    if result.returncode != 0:
        return {"status": "unknown", "soft_blocked": None, "hard_blocked": None, "repair": None}
    values = {}
    for line in result.stdout.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        if key in ("soft blocked", "hard blocked") and value.strip().lower() in ("yes", "no"):
            values[key] = value.strip().lower() == "yes"
    soft, hard = values.get("soft blocked"), values.get("hard blocked")
    repair = "connectivity-wifi-unblock" if soft is True and hard is False else None
    return {"status": "ok" if soft is not None and hard is not None else "unknown",
            "soft_blocked": soft, "hard_blocked": hard, "repair": repair}


def wifi_power_status():
    """Read NetworkManager's Wi-Fi radio switch without changing it."""
    try:
        result = _run(["nmcli", "radio", "wifi"], capture_output=True,
                                text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unknown", "enabled": None, "repair": None}
    value = result.stdout.strip().lower()
    if result.returncode != 0 or value not in ("enabled", "disabled"):
        return {"status": "unknown", "enabled": None, "repair": None}
    enabled = value == "enabled"
    return {"status": "ok", "enabled": enabled,
            "repair": "connectivity-wifi-on" if not enabled else None}


def networking_status():
    """Read NetworkManager's global networking switch."""
    try:
        result = _run(["nmcli", "networking"], capture_output=True,
                                text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unknown", "enabled": None, "repair": None}
    value = result.stdout.strip().lower()
    if result.returncode != 0 or value not in ("enabled", "disabled"):
        return {"status": "unknown", "enabled": None, "repair": None}
    enabled = value == "enabled"
    return {"status": "ok", "enabled": enabled,
            "repair": "network-on" if not enabled else None}


def default_gateway(route_path="/proc/net/route"):
    """Read the IPv4 default route without invoking a shell."""
    try:
        with open(route_path, encoding="ascii") as stream:
            lines = stream.read().splitlines()[1:]
    except OSError:
        return None
    for line in lines:
        fields = line.split()
        if len(fields) < 8 or fields[1] != "00000000":
            continue
        try:
            gateway = socket.inet_ntoa(bytes.fromhex(fields[2])[::-1])
            if int(fields[3], 16) & 0x2 and gateway != "0.0.0.0":
                return gateway
        except (ValueError, OSError):
            continue
    return None


def check_gateway(gateway, timeout=3.0):
    if not gateway:
        return {"status": "fail", "detail": "No IPv4 default gateway was found."}
    try:
        target = str(ipaddress.IPv4Address(gateway))
    except ipaddress.AddressValueError:
        return {"status": "unknown", "detail": "The default gateway address is invalid."}
    started = time.monotonic()
    try:
        result = _run(["ping", "-n", "-c", "1", "-W", "2", "--", target],
                                capture_output=True, text=True, timeout=timeout, check=False)
        if result.returncode == 0:
            return {"status": "ok", "detail": "Default gateway replied to ICMP echo.",
                    "latency_ms": round((time.monotonic() - started) * 1000, 1)}
        return {"status": "unknown", "detail": "Gateway did not answer ICMP; the router or firewall may block ping."}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "unknown", "detail": "Gateway ICMP probe unavailable: " + type(exc).__name__}


def check_dns(hostname="example.com", timeout=4.0):
    started = time.monotonic()
    try:
        result = _run(["getent", "ahosts", hostname], capture_output=True,
                                text=True, timeout=timeout, check=False)
        addresses = sorted({line.split()[0] for line in result.stdout.splitlines()
                            if line.split() and line.split()[0]})
        if result.returncode != 0 or not addresses:
            return {"status": "fail", "detail": "DNS lookup failed or returned no addresses."}
        return {"status": "ok", "detail": "DNS resolved " + hostname + ".",
                "addresses": addresses[:4], "latency_ms": round((time.monotonic() - started) * 1000, 1)}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "fail", "detail": "DNS lookup failed: " + type(exc).__name__}


def check_tls(timeout=4.0):
    """Verify a TLS connection to Cloudflare's public DNS endpoint; send no application data."""
    started = time.monotonic()
    context = ssl.create_default_context()
    try:
        with socket.create_connection(("1.1.1.1", 443), timeout=timeout) as raw:
            raw.settimeout(timeout)
            with context.wrap_socket(raw, server_hostname="cloudflare-dns.com") as secured:
                return {"status": "ok", "detail": "Verified TLS connection to Cloudflare public DNS endpoint.",
                        "tls_version": secured.version(),
                        "latency_ms": round((time.monotonic() - started) * 1000, 1)}
    except (OSError, ssl.SSLError) as exc:
        return {"status": "fail", "detail": "External verified TLS connection failed: " + type(exc).__name__}


def run_diagnostics():
    """Run bounded checks only when explicitly requested by the user."""
    network = active_devices()
    connections = active_connections()
    gateway = default_gateway()
    radio = wifi_radio_status()
    wifi_power = wifi_power_status()
    networking = networking_status()
    return {"network_manager": network, "active_connections": connections, "wifi_link": wifi_link_status(network), "ethernet_link": ethernet_link_status(network), "addresses": address_status(network), "vpn": vpn_status(connections),
            "wifi_radio": radio, "wifi_power": wifi_power, "networking": networking,
            "gateway": {"address": gateway, **check_gateway(gateway)},
            "dns": check_dns(), "internet_tls": check_tls()}


def is_connected(device):
    """NetworkManager also says "disconnected", and it always lists the computer's own loopback as connected."""
    return str(device.get("state", "")).lower().startswith("connected") and device.get("type") != "loopback"


def format_diagnostics(result):
    lines = ["PAKSA OS — NETWORK DIAGNOSTICS", ""]
    nm = result.get("network_manager", {})
    lines.append("NETWORK INTERFACE")
    if nm.get("status") != "ok":
        lines.append("  NetworkManager status unavailable.")
    elif not nm.get("devices"):
        lines.append("  No devices returned by NetworkManager.")
    else:
        for item in nm["devices"]:
            lines.append("  {device} · {type} · {state} · {connection}".format(**item))
    wired = result.get("ethernet_link", {})
    lines += ["", "ETHERNET LINK STATUS"]
    if wired.get("status") != "ok":
        lines.append("  Wired link details unavailable or no Ethernet interface reported.")
    for item in wired.get("interfaces", []):
        carrier = item.get("carrier")
        state = "physical link detected" if carrier == 1 else "no physical link" if carrier == 0 else "carrier status unavailable"
        lines.append("  {} · {}".format(item.get("interface", "Ethernet"), state))
        lines.append("    State: {} · Speed: {} · Duplex: {}".format(
            item.get("operstate") or "unknown",
            "{} Mbps".format(item["speed_mbps"]) if item.get("speed_mbps") else "unavailable",
            item.get("duplex") or "unavailable"))
        if carrier == 0:
            lines.append("    Check the cable, router/switch port and link LEDs. This does not prove the adapter is faulty.")
    link_quality = result.get("wifi_link", {})
    lines += ["", "WI-FI LINK QUALITY"]
    if link_quality.get("status") != "ok":
        lines.append("  Current Wi-Fi link details unavailable; no nearby-network scan was performed.")
    elif not link_quality.get("interfaces"):
        lines.append("  No Wi-Fi interfaces reported by NetworkManager.")
    for item in link_quality.get("interfaces", []):
        lines.append("  {} · {}".format(item.get("interface", "Wi-Fi"), item.get("status", "unknown")).upper())
        if item.get("status") == "connected":
            lines.append("    Signal: {} dBm ({})".format(item.get("signal_dbm", "unknown"), item.get("quality", "unknown")))
            lines.append("    Frequency: {} MHz · transmit rate: {}".format(item.get("frequency_mhz", "unknown"), item.get("tx_bitrate") or "unknown"))
            if item.get("quality") == "weak":
                lines.append("    Signal is weak. Move closer to the access point, reduce obstructions, or try a supported 2.4/5 GHz band.")
            elif item.get("quality") == "fair":
                lines.append("    Signal is moderate. Moving closer or reducing walls/obstructions may improve reliability.")
    path_diagnosis = diagnose_network_path(result)
    lines += ["", "LIKELY CAUSE", "  " + path_diagnosis["title"],
              "  " + path_diagnosis["detail"],
              "  Recommended next step: " + path_diagnosis["next_step"]]
    address_info = result.get("addresses", {})
    lines += ["", "IP ADDRESS ASSIGNMENT"]
    if address_info.get("status") != "ok":
        lines.append("  Address status unavailable.")
    else:
        for item in address_info.get("interfaces", []):
            state = "IPv4 and IPv6" if item.get("ipv4") and item.get("ipv6") else "IPv4" if item.get("ipv4") else "IPv6" if item.get("ipv6") else "no global IP address"
            lines.append("  {} · {}".format(item.get("device", "interface"), state))
    links = result.get("active_connections", {})
    lines.append("")
    lines.append("ACTIVE CONNECTIONS")
    if links.get("status") != "ok":
        lines.append("  Active connection details unavailable.")
    elif not links.get("connections"):
        lines.append("  No active NetworkManager connections were reported.")
    else:
        for item in links["connections"][:20]:
            lines.append("  {type} · {device}".format(**item))
    radio = result.get("wifi_radio", {})
    lines += ["", "WI-FI RADIO",
              "  No Wi-Fi adapter was reported." if radio.get("status", "unknown") != "ok" else
              "  OK · software block: " + ("yes" if radio.get("soft_blocked") else "no") +
              " · hardware block: " + ("yes" if radio.get("hard_blocked") else "no")]
    wifi_power = result.get("wifi_power", {})
    lines += ["", "WI-FI POWER",
              "  " + wifi_power.get("status", "unknown").upper() +
              " · " + ("enabled" if wifi_power.get("enabled") is True else "disabled" if wifi_power.get("enabled") is False else "unknown")]
    networking = result.get("networking", {})
    lines += ["", "NETWORKING SWITCH",
              "  " + networking.get("status", "unknown").upper() +
              " · " + ("enabled" if networking.get("enabled") is True else "disabled" if networking.get("enabled") is False else "unknown")]
    vpn = result.get("vpn", {})
    lines += ["", "VPN STATUS", "  " + vpn.get("status", "unknown").upper()]
    if vpn.get("active"):
        lines.append("  Active tunnel types: " + ", ".join(vpn["active"]))
    gateway = result.get("gateway", {})
    lines += ["", "DEFAULT GATEWAY", "  " + str(gateway.get("address") or "Not found"),
              "  " + gateway.get("status", "unknown").upper() + ": " + gateway.get("detail", "No result.")]
    dns = result.get("dns", {})
    lines += ["", "DNS RESOLUTION", "  " + dns.get("status", "unknown").upper() + ": " + dns.get("detail", "No result.")]
    if dns.get("addresses"):
        lines.append("  Addresses: " + ", ".join(dns["addresses"]))
    tls = result.get("internet_tls", {})
    lines += ["", "INTERNET TLS CONNECTIVITY",
              "  " + tls.get("status", "unknown").upper() + ": " + tls.get("detail", "No result.")]
    if tls.get("tls_version"):
        lines.append("  Protocol: " + tls["tls_version"])
    lines += ["", "INTERPRETATION"]
    devices = nm.get("devices", []) if nm.get("status") == "ok" else []
    wifi = [item for item in devices if item.get("type", "").lower() == "wifi"]
    ethernet = [item for item in devices if item.get("type", "").lower() in ("ethernet", "802-3-ethernet")]
    if wifi and not any(is_connected(item) for item in wifi):
        lines.append("  Wi-Fi is not reported as connected. Check airplane mode, the adapter switch and the selected network in KDE Network settings.")
    if ethernet and not any(is_connected(item) for item in ethernet):
        lines.append("  Ethernet is not reported as connected. Check the cable, port and router/switch link.")
    if vpn.get("status") == "active":
        lines.append("  A VPN/WireGuard connection is active. If only selected sites fail, compare behavior with your VPN provider's documented settings; do not disable it automatically.")
    elif vpn.get("status") == "inactive":
        lines.append("  No VPN/WireGuard tunnel is reported as active. This is informational; a VPN may not be required.")
    if radio.get("hard_blocked") is True:
        lines.append("  Wi-Fi is blocked by a physical hardware switch or firmware setting. Use the laptop's wireless key/switch or firmware settings; Paksa will not override it.")
    elif radio.get("soft_blocked") is True:
        lines.append("  Wi-Fi has a software radio block. Choose “Turn on Wi-Fi” if you want to clear it.")
    if wifi_power.get("enabled") is False and radio.get("hard_blocked") is not True:
        lines.append("  NetworkManager Wi-Fi radio is switched off. You can explicitly approve turning it on.")
    if networking.get("enabled") is False:
        lines.append("  NetworkManager global networking is disabled. You can explicitly approve enabling networking.")
    if gateway.get("status") == "fail":
        lines.append("  Check Wi-Fi/Ethernet association, router power and the local network connection.")
    elif dns.get("status") == "fail" and tls.get("status") == "ok":
        lines.append("  Internet TLS works but DNS lookup failed. Review the configured DNS resolver or network policy.")
    elif tls.get("status") == "fail" and dns.get("status") == "ok":
        lines.append("  DNS works but the external TLS probe failed. A firewall, proxy, captive portal or upstream outage may be involved.")
    elif dns.get("status") == "ok" and tls.get("status") == "ok":
        lines.append("  DNS and the tested external TLS endpoint are reachable. Other websites or services may still be unavailable.")
    else:
        lines.append("  Results are inconclusive. A failed probe can also be caused by a firewall or network policy.")
    lines += ["", "Privacy: the DNS check queries example.com and the TLS check connects to 1.1.1.1:443 with certificate verification. No credentials or user files are accessed."]
    return "\n".join(lines)
