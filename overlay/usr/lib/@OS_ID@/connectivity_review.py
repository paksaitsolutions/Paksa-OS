"""Local-only connection overview; fixed routes to existing network tools."""
import network_diagnostics as diagnostics

OS_ID = "@OS_ID@"
ACTIONS = (
    ("Wi-Fi, Ethernet and VPN", "Connect to trusted networks or review saved profiles and VPN settings.", ("systemsettings", "kcm_networkmanagement")),
    ("Radio and quick controls", "Review network and radio switches. Changing them can disconnect you.", "quick-controls"),
    ("Internet and DNS troubleshooting", "Daily Jobs offers fuller diagnostics, including external DNS and HTTPS checks.", (f"{OS_ID}-jobs", "--page", "Network Diagnostics")),
    ("Mobile hotspot and proxy", "Review connection sharing and proxy settings in System Settings. Availability depends on hardware and network policy. Use a strong hotspot password and respect metered data limits.", ("systemsettings",)),
    ("Phone and local sharing", "Pair only with a recognized device on a trusted network.", "phone"),
    ("Network privacy", "Review protection and data sharing. VPN presence alone does not prove traffic is protected.", "privacy-review"),
)


def summarize(devices, networking, radio, wifi, vpn):
    """Render fixed labels and counts, not profile names, addresses or credentials."""
    def switch(value):
        if value.get("status") != "ok":
            return "Unknown"
        return {True: "Enabled", False: "Disabled"}.get(value.get("enabled"), "Unknown")

    def count(kind):
        if devices.get("status") != "ok":
            return "Unknown"
        items = [item for item in devices.get("devices", []) if item.get("type") in kind]
        connected = sum(item.get("state") in ("connected", "connected (externally)") for item in items)
        return f"{connected} connected / {len(items)} detected"

    block = "Unknown"
    if radio.get("status") == "ok":
        if radio.get("hard_blocked") is True:
            block = "Hardware blocked — review the physical switch"
        elif radio.get("soft_blocked") is True:
            block = "Software blocked — review radio controls"
        elif radio.get("hard_blocked") is False and radio.get("soft_blocked") is False:
            block = "Not blocked"
    vpn_label = {"active": "Active connection reported", "inactive": "No active VPN reported"}.get(vpn.get("status"), "Unknown")
    return "\n".join((
        "Networking: " + switch(networking),
        "Wi-Fi radio: " + switch(wifi),
        "Radio block: " + block,
        "Wi-Fi: " + count(("wifi", "802-11-wireless")),
        "Ethernet: " + count(("ethernet", "802-3-ethernet")),
        "VPN: " + vpn_label,
        "Internet reachability: Not tested",
    ))


def local_report():
    """Only existing bounded local queries; no scans, DNS, ping, TLS or profile changes."""
    devices = diagnostics.active_devices()
    connections = diagnostics.active_connections()
    return summarize(devices, diagnostics.networking_status(), diagnostics.wifi_radio_status(),
                     diagnostics.wifi_power_status(), diagnostics.vpn_status(connections))

