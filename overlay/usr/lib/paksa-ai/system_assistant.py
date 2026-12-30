"""Local, deterministic navigation for Paksa's existing system tools.

These guides are advice, not diagnoses or executable plans. No model, device
probe, subprocess, file read or network request is needed to select one.
"""
import re


# Each topic has a display name, exact aliases, guidance and a fixed command
# recognized by the existing desktop action approval path.
TOPICS = {
    "devices": (
        "Devices, drivers and firmware",
        ("devices", "drivers", "firmware", "device manager"),
        "Review the detected device, active kernel driver and distribution driver recommendations in Intelligent Device Manager. "
        "A recommendation is not an installation result. Use Device Doctor to investigate a problem. "
        "Only install trusted drivers or firmware through the supported tools after reviewing the requirements and authorization.",
        "open device manager",
    ),
    "connection": (
        "Internet and connectivity",
        ("internet", "network", "wifi", "wi-fi", "connection"),
        "Ask “why is my internet slow?” for the existing local connection check. "
        "Network Diagnostics can review connectivity and offer supported next steps. "
        "Do not disable a firewall, VPN or organization policy to make a connection work.",
        "open network diagnostics",
    ),
    "updates": (
        "Apps and updates",
        ("updates", "software updates", "app updates", "installing updates"),
        "Ask “check for updates” for a read-only review of the current package information. "
        "Use Discover to review and approve installing updates; save your work before any required restart. "
        "If updates failed, use Software Diagnostics from Daily Jobs rather than forcing package changes.",
        "open update settings",
    ),
    "storage": (
        "Disk space and files",
        ("storage", "disk space", "large files", "cleanup"),
        "Storage Analyzer helps identify large files and duplicates. Say “open file quick access” for your configured folders and native file tools. Review the exact files before choosing any cleanup. "
        "Keep backups and use Trash for recoverable deletion; the assistant will not delete files for you from this guide. "
        "If the disk is reporting errors, prioritize a tested backup rather than cleanup.",
        "open storage analyzer",
    ),
    "startup": (
        "Startup problems",
        ("startup", "startup repair", "boot problems", "failed services"),
        "Start with “check startup” for available local startup diagnostics. Secure Startup Repair reviews failed services "
        "and offers a retry only for supported, enabled services with administrator approval. "
        "If the installed system cannot boot, use trusted recovery media instead. Never change boot, encryption or security settings blindly.",
        "open startup repair",
    ),
    "recovery": (
        "Backups, reset and rollback",
        ("backup", "backups", "recovery", "reset", "rollback", "system reset", "reinstall", "offline recovery", "recovery usb"),
        "In Recovery settings, review your personal-file backup and system snapshot options separately. "
        "Test restoring files from an independent backup before rollback or reinstallation. "
        "Use Create recovery USB for a verified image, Guided Offline Recovery for storage review from live media, "
        "or Secure System Reset and Rollback for a backup-first plan. Native tools retain device selection and authorization; "
        "rollback or reinstall can remove data or revert security settings. Follow administrator guidance for managed computers.",
        "open recovery settings",
    ),
    "appearance": (
        "Display and accessibility",
        ("display", "accessibility", "appearance", "screen scaling", "text size"),
        "Open Desktop and appearance to review Display and accessibility, screen scaling, fonts, keyboard shortcuts and assistive settings. "
        "Change one setting at a time and keep a usable way to revert a display change.",
        "open paksa settings",
    ),
    "security": (
        "Security and privacy",
        ("security", "privacy", "paksa guard", "security alerts"),
        "Ask “review security alerts” or “review guard integrity” for the existing local Guard review. "
        "Alerts are observations, not proof of compromise. Review security and privacy in Center and escalate unexplained critical alerts. "
        "Do not turn off protections or override an administrator's policy.",
        "open security center",
    ),
}

# Deliberately exact how-to questions. These are local guidance, not commands.
PHRASE_TOPICS = {
    "how do i update my computer": "updates",
    "how can i update my computer": "updates",
    "how do i review my drivers": "devices",
    "how can i review my drivers": "devices",
    "how do i check my firmware": "devices",
    "how do i troubleshoot my internet": "connection",
    "how do i free up disk space": "storage",
    "how do i repair startup": "startup",
    "how do i back up my files": "recovery",
    "how do i recover my files": "recovery",
    "how do i roll back my system": "recovery",
    "how do i reset my computer": "recovery",
    "how do i create a recovery usb": "recovery",
    "how do i make text bigger": "appearance",
    "how do i review security alerts": "security",
}

# Suggestions after an existing diagnostic run are optional navigation, never
# a new diagnosis or an instruction to run an action without approval.
CHECK_TOPICS = {
    "network": "connection", "software": "updates", "app_permissions": "security",
    "security": "security", "speed": "storage", "disk": "storage", "startup": "startup",
    "crash": "startup", "screen": "appearance", "printer": "devices", "scanner": "devices",
    "bluetooth": "devices", "input": "devices", "camera": "devices",
    "usb_device": "devices", "usb_storage": "storage", "sound": "devices",
    "battery": "devices", "thermal": "devices", "sleep": "devices",
}


def system_guidance(text):
    """Return fixed advice only for an explicit local guide request, else None."""
    if not isinstance(text, str) or len(text) > 200:
        return None
    words = re.sub(r"\s+", " ", text.casefold().strip()).rstrip(" .?!")
    words = re.sub(r"^please ", "", words)
    if words in ("system assistant", "paksa system assistant", "system help", "help with my computer"):
        lines = ["Paksa Intelligent System Assistant — local guidance",
                 "Choose a topic by typing one of these requests:"]
        lines.extend(f"• Help with {topic[1][0]} — {topic[0]}" for topic in TOPICS.values())
        lines += ["For observations about this computer, ask “check my computer”.",
                  "This guide runs locally without an AI account. It has not inspected or changed your computer."]
        return "\n".join(lines)
    topic = TOPICS.get(PHRASE_TOPICS.get(words))
    if topic is None:
        match = re.fullmatch(r"(?:help with|guide me through|show me how to review) (?:my )?(.+)", words)
        if match:
            topic = next((item for item in TOPICS.values() if match.group(1) in item[1]), None)
    if topic is None:
        return None
    title, _, guidance, command = topic
    return (f"{title}\n\n{guidance}\n\n"
            f"To open the existing tool, type “{command}”. Paksa AI will ask for approval before launching it. "
            "The tool makes its own checks and any further changes require its normal controls.\n\n"
            "Local guidance only — no inspection, repair or change was performed.")


def review_hint(wanted):
    """Offer at most two distinct, fixed guides relevant to the checks requested."""
    if not isinstance(wanted, (list, tuple)):
        return ""
    if wanted == ["everything"] or wanted == ("everything",):
        return "For guided next steps, ask “system assistant”."
    topics = []
    for name in wanted:
        if not isinstance(name, str):
            continue
        topic = CHECK_TOPICS.get(name)
        if topic is not None and topic not in topics:
            topics.append(topic)
        if len(topics) == 2:
            break
    if not topics:
        return ""
    commands = " or ".join(f"“help with {TOPICS[topic][1][0]}”" for topic in topics)
    return f"For optional next-step guidance, ask {commands}. No repair is started by this suggestion."
