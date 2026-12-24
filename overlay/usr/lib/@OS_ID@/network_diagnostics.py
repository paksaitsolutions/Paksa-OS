"""User-triggered, read-only network diagnostics for Paksa OS."""
import ipaddress
import socket
import ssl
import subprocess
import time


def active_devices():
    """Return NetworkManager device state using fixed, read-only arguments."""
    try:
        result = subprocess.run(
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
        result = subprocess.run(["ping", "-n", "-c", "1", "-W", "2", "--", target],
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
        result = subprocess.run(["getent", "ahosts", hostname], capture_output=True,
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
    gateway = default_gateway()
    return {"network_manager": network, "gateway": {"address": gateway, **check_gateway(gateway)},
            "dns": check_dns(), "internet_tls": check_tls()}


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
