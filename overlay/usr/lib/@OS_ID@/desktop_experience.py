"""Original Paksa settings navigation; no privileged operations or shell commands."""

OS_ID = "@OS_ID@"

# A fixed action directory. Native KDE tools retain their authentication and policy.
SECTIONS = (
    ("desktop", "Desktop and appearance", (
        ("preferences-desktop", "Desktop guide", "Find apps, manage taskbar pins, arrange windows and review keyboard shortcuts.", "desktop-guide"),
        ("preferences-desktop-display", "Display and accessibility", "Change Paksa colors and supported backlight brightness; open font, scaling and screen-reader tools.", "display-controls"),
        ("preferences-desktop-theme-global", "Appearance", "Choose a full desktop theme, including layout and other settings.", ("systemsettings", "kcm_lookandfeel")),
        ("preferences-desktop-display", "Display and scaling", "Arrange screens and adjust resolution and scale.", ("systemsettings", "kcm_kscreen")),
        ("preferences-desktop-keyboard-shortcuts", "Keyboard shortcuts", "Review or customize familiar shortcuts.", ("systemsettings", "kcm_keys")),
        ("preferences-desktop-accessibility", "Accessibility", "Make the computer easier to see and operate.", ("systemsettings", "kcm_access")),
    )),
    ("files", "Files and storage", (
        ("folder-favorites", "File Explorer Quick Access", "Open your configured personal folders and existing file tools.", "file-quick-access"),
        ("system-file-manager", "File Explorer", "Browse folders, search, preview files and use tabs in Dolphin.", ("dolphin",)),
        ("edit-delete", "Recycle bin (Trash)", "Review deleted files or restore them.", ("dolphin", "trash:/")),
        ("drive-harddisk", "Storage usage", "Find large files and duplicates before removing anything.", (f"{OS_ID}-jobs", "--page", "Storage Analyzer")),
    )),
    ("network", "Network and devices", (
        ("preferences-system", "Quick controls", "Turn Wi-Fi on or off, change speaker volume or mute audio directly in Paksa Center.", "quick-controls"),
        ("computer", "About this computer", "View your device model, processor, memory and storage without changing anything.", "device-overview"),
        ("network-wireless", "Wi-Fi and networking", "Connect to a network or configure VPN connections.", ("systemsettings", "kcm_networkmanagement")),
        ("preferences-system-bluetooth", "Bluetooth", "Pair and manage wireless accessories.", ("systemsettings", "kcm_bluetooth")),
        ("printer", "Printers and scanners", "Find devices and review guided fixes in Device Doctor.", (f"{OS_ID}-jobs", "--page", "Device Doctor")),
        ("audio-volume-high", "Sound and microphone", "Choose and test input and output devices.", ("systemsettings", "kcm_pulseaudio")),
        ("computer", "Intelligent Device Manager", "Review existing device binding, recommended driver packages and firmware inventory.", (f"{OS_ID}-jobs", "--page", "Intelligent Device Manager")),
        ("jockey", "Additional drivers", "Review drivers offered by Ubuntu. Installation requires approval.", ("software-properties-qt", "--open-tab=4")),
        ("tools-report-bug", "Diagnose hardware", "Check devices, networking, display and sound before making changes.", "repair"),
    )),
    ("apps", "Apps and notifications", (
        ("plasmadiscover", "App Store", "Find, install and remove software using Discover.", ("plasma-discover",)),
        ("preferences-desktop-default-applications", "Default apps", "Choose which applications open your files and links.", ("systemsettings", "kcm_componentchooser")),
        ("preferences-desktop-notification", "Notifications", "Choose how apps notify you and configure quiet periods.", ("systemsettings", "kcm_notifications")),
        ("system-run", "Startup apps", "Choose which apps start when you sign in.", ("systemsettings", "kcm_autostart")),
    )),
    ("accounts", "Accounts and security", (
        ("system-users", "User accounts", "Manage your login and account settings.", ("systemsettings", "kcm_users")),
        ("security-high", "Security and privacy", "Review protections and supported changes in Paksa Center.", "security"),
        ("dialog-warning", "Security events", "Review Paksa Guard alerts; a detection is not proof of malware.", "attacks"),
        ("preferences-desktop-screensaver", "Screen locking", "Choose when your computer locks.", ("systemsettings", "kcm_screenlocker")),
    )),
    ("updates", "Updates and restart", (
        ("system-software-update", "Software updates", "Check for updates and install them through Discover.", ("plasma-discover", "--mode", "update")),
        ("system-reboot", "Schedule a restart", "Select a restart time, confirm and cancel or postpone a system-wide restart.", "restart-schedule"),
        ("appointment-new", "Restart reminder", "Set a reminder for a convenient restart; this never restarts automatically.", (f"{OS_ID}-jobs", "--page", "Reminders")),
        ("battery", "Power and sleep", "Choose what happens when you leave the computer.", ("systemsettings", "kcm_powerdevilprofilesconfig")),
    )),
    ("recovery", "Backup and recovery", (
        ("system-reboot", "Recovery Center", "Review backup, snapshot, software and startup readiness before choosing existing recovery tools.", "recovery-center"),
        ("system-reboot", "Secure Startup Repair", "Review failed startup services and retry a supported enabled service with administrator approval.", "startup-repair"),
        ("drive-harddisk", "Guided Offline Recovery", "From trusted live media, review disks and recovery options without mounting or modifying storage.", "offline-recovery"),
        ("system-reboot", "Secure System Reset and Rollback", "Plan backup-first restoration or reinstall through the existing native tools.", "secure-reset"),
        ("drive-removable-media-usb", "Create recovery USB", "Verify a downloaded Paksa ISO and open the native USB image writer.", "recovery-media"),
        ("document-save-all", "Back up personal files", "Set up an encrypted USB backup and recover earlier file versions.", (f"{OS_ID}-backup",)),
        ("timeshift", "System restore points", "Set up or review snapshots; these do not replace personal file backups.", ("timeshift-launcher",)),
        ("configure", "Check and repair", "Diagnose problems and review supported repairs.", "repair"),
    )),
    ("assistance", "Help and assistance", (
        ("paksa-ai", "Ask Paksa AI", "Local help works without cloud sign-in; supported changes require approval.", ("/usr/bin/python3", "/usr/lib/paksa-ai/paksa_ai.py")),
        ("office-calendar", "Daily Jobs", "Configure optional chores, reminders and automations.", (f"{OS_ID}-jobs",)),
        ("go-home", "Welcome", "Return to your computer overview and first steps.", "home"),
    )),
)

SECTION_IDS = frozenset(s[0] for s in SECTIONS)
ROUTES = {"--settings": "", "--devices": "network", "--updates": "updates", "--recovery": "recovery",
          "--notifications": "apps", "--files": "files"}


def requested_section(arguments):
    """Return an allowlisted section or None when no Settings route is requested."""
    return next((ROUTES[arg] for arg in arguments if arg in ROUTES), None)


def section_rows(section="", live=False):
    """Only expose known categories; omit installed-system backup/restore and restart scheduling in a live session."""
    if not isinstance(section, str) or section not in SECTION_IDS | {""}:
        return ()
    return tuple((key, name, tuple(row for row in rows if not (
        live and (row[3] in ((f"{OS_ID}-backup",), ("timeshift-launcher",), "restart-schedule")))))
        for key, name, rows in SECTIONS if not section or key == section)


def setting_search_result(text, live=False, available=None):
    """Match the displayed Settings label exactly; do not guess another action.

    Return a non-launchable row for installed-only or unavailable tools. This
    keeps an exact query from falling through to a different fuzzy result.
    """
    if not isinstance(text, str) or len(text) > 200:
        return None
    query = " ".join(text.casefold().split())
    for key, _name, actions in SECTIONS:
        for icon, title, description, action in actions:
            if query != " ".join(title.casefold().split()):
                continue
            if not any(row[1] == title for row in section_rows(key, live)[0][2]):
                return icon, title, description + " This setting is available after installation.", None, None
            command = list(action) if isinstance(action, tuple) else action
            if isinstance(command, list) and available is not None and not available(command[0]):
                return icon, title, description + " This tool is not currently installed.", None, None
            return icon, title, description, "Open", command
    return None


def reboot_message(required, live=False):
    if live:
        return "You are trying Paksa OS in a live session. Install before configuring system updates."
    if required:
        return "A restart is required to finish an update. Save your work, then restart from the application menu. You can schedule a restart or set a reminder below."
    return "No restart is currently requested by the system. Discover can check for available updates."
