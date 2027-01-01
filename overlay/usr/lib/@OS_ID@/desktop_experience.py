"""Original Paksa settings navigation; no privileged operations or shell commands."""

import json
import unicodedata

OS_ID = "@OS_ID@"
FAVORITES_SECTION = "favorites"
FAVORITES_KEY = "settings-favorites-v1"

# A fixed action directory. Native KDE tools retain their authentication and policy.
SECTIONS = (
    ("desktop", "Desktop and appearance", (
        ("preferences-desktop", "Desktop guide", "Find apps, manage taskbar pins, arrange windows and review keyboard shortcuts.", "desktop-guide"),
        ("preferences-desktop-display", "Display and accessibility", "Change Paksa colors and supported backlight brightness; open font, scaling and screen-reader tools.", "display-controls"),
        ("preferences-desktop-theme-global", "Appearance", "Choose a full desktop theme, including layout and other settings.", ("systemsettings", "kcm_lookandfeel")),
        ("video-display", "Projectors and multiple screens", "Check reported outputs and find display setup and presentation privacy options.", "presentation-review"),
        ("preferences-desktop-display", "Display and scaling", "Arrange screens and adjust resolution and scale.", ("systemsettings", "kcm_kscreen")),
        ("preferences-desktop-keyboard-shortcuts", "Keyboard shortcuts", "Review or customize familiar shortcuts.", ("systemsettings", "kcm_keys")),
        ("preferences-desktop-accessibility", "Accessibility and language guide", "Find reading, typing and accessibility options in English or Urdu.", "accessibility-guide"),
        ("preferences-desktop-accessibility", "Accessibility", "Make the computer easier to see and operate.", ("systemsettings", "kcm_access")),
        ("preferences-desktop-wallpaper", "Wallpaper", "Choose your desktop background picture.", ("systemsettings", "kcm_wallpaper")),
        ("preferences-desktop-font", "Text size", "Make letters larger or choose a font. For everything on screen, use Display and scaling.", ("systemsettings", "kcm_fonts")),
        ("redshift-status-on", "Night light", "Choose warmer screen colours in the evening.", ("systemsettings", "kcm_nightlight")),
    )),
    ("personal", "Language, time and input", (
        ("input-keyboard", "Keyboard and languages", "Choose typing layouts (including Urdu), repeat speed and keyboard options.", ("systemsettings", "kcm_keyboard")),
        ("input-mouse", "Mouse", "Change pointer speed, scrolling direction and left-handed use.", ("systemsettings", "kcm_mouse")),
        ("input-touchpad", "Touchpad", "Configure tapping, pointer speed and scrolling on laptops.", ("systemsettings", "kcm_touchpad")),
        ("preferences-desktop-locale", "Language and region", "Choose your display language and regional date, number and currency formats.", ("systemsettings", "kcm_regionandlang")),
        ("preferences-system-time", "Date and time", "Review the clock, time zone and automatic time settings.", ("systemsettings", "kcm_clock")),
    )),
    ("files", "Files and storage", (
        ("folder-favorites", "File Explorer Quick Access", "Open your configured personal folders and existing file tools.", "file-quick-access"),
        ("system-file-manager", "File Explorer", "Browse folders, search, preview files and use tabs in Dolphin.", ("dolphin",)),
        ("edit-delete", "Recycle bin (Trash)", "Review deleted files or restore them.", ("dolphin", "trash:/")),
        ("drive-harddisk", "Storage and backup", "Review free space, existing file tools and personal-file protection.", "storage-review"),
        ("drive-harddisk", "Storage usage", "Find large files and duplicates before removing anything.", (f"{OS_ID}-jobs", "--page", "Storage Analyzer")),
    )),
    ("network", "Network and devices", (
        ("preferences-system", "Quick controls", "Turn Wi-Fi on or off, change speaker volume or mute audio directly in Paksa Center.", "quick-controls"),
        ("computer", "About this computer", "View your device model, processor, memory and storage without changing anything.", "device-overview"),
        ("kdeconnect", "Phone integration and file sharing", "Review phone pairing, file sharing, notification and clipboard permissions with KDE Connect.", "phone"),
        ("network-wireless", "Network and connectivity", "Review local connection state and find existing connection controls and troubleshooting.", "connectivity-guide"),
        ("network-wireless", "Wi-Fi and networking", "Connect to a network or configure VPN connections.", ("systemsettings", "kcm_networkmanagement")),
        ("preferences-system-bluetooth", "Bluetooth", "Pair and manage wireless accessories.", ("systemsettings", "kcm_bluetooth")),
        ("printer", "Printing and scanning", "Choose printer setup, print jobs, scanning, PDF tools and diagnostics.", "printing-guide"),
        ("printer", "Printers and scanners", "Find devices and review guided fixes in Device Doctor.", (f"{OS_ID}-jobs", "--page", "Device Doctor")),
        ("audio-volume-high", "Audio and meeting readiness", "Check local audio state and find call setup and privacy controls.", "meeting-review"),
        ("audio-volume-high", "Sound and microphone", "Choose and test input and output devices.", ("systemsettings", "kcm_pulseaudio")),
        ("computer", "Intelligent Device Manager", "Review existing device binding, recommended driver packages and firmware inventory.", (f"{OS_ID}-jobs", "--page", "Intelligent Device Manager")),
        ("jockey", "Additional drivers", "Review drivers offered by Ubuntu. Installation requires approval.", ("software-properties-qt", "--open-tab=4")),
        ("tools-report-bug", "Diagnose hardware", "Check devices, networking, display and sound before making changes.", "repair"),
    )),
    ("apps", "Apps and notifications", (
        ("wine", "Run Windows apps", "Review native alternatives, local compatibility tools and safe application migration.", "compatibility-guide"),
        ("plasmadiscover", "App Store", "Find, install and remove software using Discover.", ("plasma-discover",)),
        ("preferences-desktop-default-applications", "Default apps", "Choose which applications open your files and links.", ("systemsettings", "kcm_componentchooser")),
        ("preferences-desktop", "App permissions", "Review the capabilities granted to Flatpak apps; other application types use their existing protections.", ("systemsettings", "kcm_app-permissions")),
        ("preferences-desktop-notification", "Notifications", "Choose how apps notify you and configure quiet periods.", ("systemsettings", "kcm_notifications")),
        ("system-run", "Startup apps", "Choose which apps start when you sign in.", ("systemsettings", "kcm_autostart")),
    )),
    ("accounts", "Accounts and security", (
        ("system-users", "Accounts and identity overview", "Review local sign-in readiness and choose existing account, screen lock, Family and company login controls.", "identity-review"),
        ("system-users", "User accounts", "Manage your login and account settings.", ("systemsettings", "kcm_users")),
        ("security-high", "Privacy review", "Review local protection findings and privacy controls without changing settings.", "privacy-review"),
        ("security-high", "Security and privacy", "Review protections and supported changes in Paksa Center.", "security"),
        ("dialog-warning", "Security events", "Review Paksa Guard alerts; a detection is not proof of malware.", "attacks"),
        ("preferences-desktop-screensaver", "Screen locking", "Choose when your computer locks.", ("systemsettings", "kcm_screenlocker")),
    )),
    ("updates", "Updates and restart", (
        ("system-software-update", "Update and maintenance overview", "Review local update history, restart requests and current APT configuration.", "maintenance-review"),
        ("system-software-update", "Software updates", "Check for updates and install them through Discover.", ("plasma-discover", "--mode", "update")),
        ("system-reboot", "Schedule a restart", "Select a restart time, confirm and cancel or postpone a system-wide restart.", "restart-schedule"),
        ("appointment-new", "Restart reminder", "Set a reminder for a convenient restart; this never restarts automatically.", (f"{OS_ID}-jobs", "--page", "Reminders")),
        ("speedometer", "Performance and gaming", "Review gaming readiness, thermal readings, graphics, power and existing performance controls.", "gaming-guide"),
        ("battery", "Battery and sleep overview", "Review current battery, charger, power profile and sleep support.", "power-review"),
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
        ("tools-report-bug", "System health and diagnostics", "Review selected system checks and choose existing diagnostic tools.", "health-review"),
        ("paksa-ai", "Ask Paksa AI", "Local help works without cloud sign-in; supported changes require approval.", ("/usr/bin/python3", "/usr/lib/paksa-ai/paksa_ai.py")),
        ("office-calendar", "Daily Jobs", "Configure optional chores, reminders and automations.", (f"{OS_ID}-jobs",)),
        ("preferences-system", "All system settings", "Open the full KDE System Settings for advanced options.", ("systemsettings",)),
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


# A small, fixed synonym vocabulary helps beginners find familiar concepts.
# It selects existing rows only; no user text is ever part of a command.
FILTER_ALIASES = {
    "Keyboard and languages": "keyboard layout typing urdu arabic hindi input switch",
    "Touchpad": "trackpad tap gesture laptop scrolling",
    "Mouse": "cursor pointer speed left handed scroll",
    "Language and region": "locale translation english urdu currency country number format",
    "Date and time": "clock timezone time zone calendar",
    "Wallpaper": "background image picture",
    "Text size": "font letters bigger read",
    "Night light": "blue light warm colours",
    "App permissions": "flatpak access privacy camera files",
    "Privacy review": "privacy permissions security review data sharing cloud ai camera microphone guard alerts",
    "Run Windows apps": "software compatibility application migration wine bottles exe msi native alternatives",
    "Performance and gaming": "gaming steam games gpu temperature thermal gamemode fps performance optimization",
    "Wi-Fi and networking": "wifi wireless internet ethernet vpn",
    "Recycle bin (Trash)": "deleted files restore trash recycle bin",
    "Software updates": "update upgrade patches",
    "Phone integration and file sharing": "android iphone mobile phone kde connect send receive photos clipboard notification pairing",
}


# Fixed local aliases, never generated commands or a translation service.
URDU_ALIASES = {
    "Keyboard and languages": ("کی بورڈ", "اردو کی بورڈ", "کی بورڈ اور زبانیں"),
    "Language and region": ("زبان اور علاقہ", "زبان"),
    "Text size": ("متن کا سائز", "لکھائی کا سائز"),
    "Display and scaling": ("اسکرین کا سائز", "ڈسپلے"),
    "Accessibility": ("رسائی", "آسان رسائی"),
    "Accessibility and language guide": ("رسائی اور زبان کی رہنمائی",),
    "Wallpaper": ("پس منظر", "وال پیپر"),
    "Night light": ("رات کی روشنی",),
    "Wi-Fi and networking": ("وائی فائی", "انٹرنیٹ"),
    "File Explorer": ("فائلیں", "فائل ایکسپلورر"),
    "Software updates": ("اپ ڈیٹس", "سافٹ ویئر اپ ڈیٹس"),
    "Back up personal files": ("بیک اپ",),
    "Phone integration and file sharing": ("فون", "فائل شیئرنگ"),
}

def normalize_setting_query(text):
    """Accept Arabic/Urdu keyboard variants and optional Arabic vowel marks."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.translate(str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی", "ـ": ""}))
    return " ".join("".join(ch for ch in text if not (
        "\u0600" <= ch <= "\u06ff" and unicodedata.category(ch) == "Mn")).split())


# English title, Urdu title, English instruction, Urdu instruction, fixed route.
ACCESSIBILITY_GUIDE = (
    ("Text size", "متن کا سائز",
     "Choose a larger font for easier reading.",
     "آسانی سے پڑھنے کے لیے بڑا فونٹ منتخب کریں۔",
     ("systemsettings", "kcm_fonts")),
    ("Display and scaling", "اسکرین کا سائز",
     "Make the whole desktop larger or adjust your screen resolution.",
     "پورے ڈیسک ٹاپ کا سائز بڑھائیں یا اسکرین کی ریزولوشن تبدیل کریں۔",
     ("systemsettings", "kcm_kscreen")),
    ("Accessibility", "آسان رسائی",
     "Review keyboard assistance, visual alerts and other accessibility options.",
     "کی بورڈ کی مدد، بصری انتباہات اور رسائی کے دیگر اختیارات دیکھیں۔",
     ("systemsettings", "kcm_access")),
    ("Screen reader and colors", "اسکرین ریڈر اور رنگ",
     "Open Paksa display controls to review colors, screen-reader setup and supported brightness.",
     "رنگ، اسکرین ریڈر کی ترتیب اور دستیاب روشنی کے اختیارات کے لیے پاکسا ڈسپلے کنٹرول کھولیں۔",
     "display-controls"),
    ("Keyboard and languages", "کی بورڈ اور زبانیں",
     "In Keyboard layouts, add Urdu if available and choose a shortcut to switch layouts.",
     "کی بورڈ لے آؤٹ میں اردو دستیاب ہو تو شامل کریں اور زبان بدلنے کا شارٹ کٹ منتخب کریں۔",
     ("systemsettings", "kcm_keyboard")),
    ("Language and region", "زبان اور علاقہ",
     "Review available display languages and regional formats. Not every app is translated.",
     "دستیاب زبانیں اور علاقائی فارمیٹ دیکھیں۔ ہر ایپ کا ترجمہ دستیاب نہیں ہے۔",
     ("systemsettings", "kcm_regionandlang")),
    ("Keyboard shortcuts", "کی بورڈ شارٹ کٹس",
     "Find or customize keyboard shortcuts without needing a mouse.",
     "ماؤس کے بغیر کام کرنے کے لیے کی بورڈ شارٹ کٹس دیکھیں یا تبدیل کریں۔",
     ("systemsettings", "kcm_keys")),
)


def favorite_titles(raw):
    """Decode local preferences, accepting only exact known setting labels."""
    if not isinstance(raw, str) or len(raw) > 16384:
        return ()
    try:
        values = json.loads(raw)
    except (ValueError, RecursionError):
        return ()
    if not isinstance(values, list):
        return ()
    known = {row[1] for _, _, rows in SECTIONS for row in rows}
    return tuple(dict.fromkeys(title for title in values if isinstance(title, str) and title in known))


def toggle_favorite(raw, title, live=False):
    """Return the new serialized preference and whether the title is pinned."""
    titles = list(favorite_titles(raw))
    if not any(title == row[1] for _, _, rows in section_rows(live=live) for row in rows):
        return json.dumps(titles), False
    pinned = title not in titles
    if pinned:
        titles.append(title)
    else:
        titles.remove(title)
    return json.dumps(titles), pinned


def filter_section_rows(section="", live=False, query="", favorites=""):
    """Filter visible categories without changing their exact allowlisted actions."""
    if not isinstance(query, str) or len(query) > 200:
        return ()
    words = normalize_setting_query(query).split()
    if section == FAVORITES_SECTION:
        pinned = frozenset(favorite_titles(favorites))
        visible = tuple((key, name, tuple(row for row in rows if row[1] in pinned))
                        for key, name, rows in section_rows(live=live))
        visible = tuple(group for group in visible if group[2])
    else:
        visible = section_rows(section, live)
    if not words:
        return visible
    results = []
    for key, name, rows in visible:
        matched = tuple(row for row in rows if all(
            word in normalize_setting_query(" ".join((name, row[1], row[2], FILTER_ALIASES.get(row[1], ""), *URDU_ALIASES.get(row[1], ()))))
            for word in words))
        if matched:
            results.append((key, name, matched))
    return tuple(results)


def setting_search_result(text, live=False, available=None):
    """Match the displayed Settings label exactly; do not guess another action.

    Return a non-launchable row for installed-only or unavailable tools. This
    keeps an exact query from falling through to a different fuzzy result.
    """
    if not isinstance(text, str) or len(text) > 200:
        return None
    query = normalize_setting_query(text)
    for key, _name, actions in SECTIONS:
        for icon, title, description, action in actions:
            if not query or query not in {normalize_setting_query(label) for label in (title, *URDU_ALIASES.get(title, ()))}:
                continue
            if not any(row[1] == title for row in section_rows(key, live)[0][2]):
                return icon, title, description + " This setting is available after installation.", None, None
            command = list(action) if isinstance(action, tuple) else action
            if isinstance(command, list) and available is not None and not available(command[0]):
                return icon, title, description + " This tool is not currently installed.", None, None
            return icon, title, description, "Open", command
    return None


# First-day guidance routes only to existing settings and applications.
# Review status is self-reported, never evidence that a system change succeeded.
SETUP_KEY = "first-steps-reviewed-v1"
SETUP_TASKS = (
    ("connect", "Connect to your network and devices", "Review Wi-Fi, Bluetooth, printers and other connected devices.", "network"),
    ("language", "Language, keyboard and time", "Choose your typing languages, regional formats, time zone and clock.", "personal"),
    ("appearance", "Personalize your desktop", "Choose wallpaper, appearance, display scaling and accessibility options.", "desktop"),
    ("migration", "Move files from another computer", "Keep your original files and a verified backup. Copy documents, pictures and other personal files from a separate backup drive into your personal folders using File Explorer. Verify the copies open before removing the drive. Do not format a disk or overwrite files you need. Windows programs and saved credentials are not migrated by copying their folders.", "file-quick-access"),
    ("apps", "Get your applications", "Review native alternatives for old apps, compatibility limits and safe installation through Discover.", "compatibility-guide"),
    ("updates", "Review software updates", "Use Discover to check updates. Save your work before restarting when needed.", "updates"),
    ("privacy", "Review security and privacy", "Review accounts, screen locking and Paksa security protections. Changes still require your approval.", "accounts"),
    ("backup", "Set up ongoing backups", "Choose a separate backup drive and test restoring a sample file. Reviewing this step does not mean a backup exists.", "recovery"),
)


def setup_reviewed(raw):
    """Read only allowlisted self-reported review IDs from local preferences."""
    if not isinstance(raw, str) or len(raw) > 4096:
        return ()
    try:
        values = json.loads(raw)
    except (ValueError, RecursionError):
        return ()
    if not isinstance(values, list):
        return ()
    selected = {value for value in values if isinstance(value, str)}
    return tuple(key for key, _, _, _ in SETUP_TASKS if key in selected)


def set_setup_reviewed(raw, key, reviewed):
    """Change one known review marker; never run a tool or store user files."""
    selected = set(setup_reviewed(raw))
    if isinstance(key, str) and key in {task[0] for task in SETUP_TASKS} and type(reviewed) is bool:
        if reviewed:
            selected.add(key)
        else:
            selected.discard(key)
    return json.dumps([task[0] for task in SETUP_TASKS if task[0] in selected])


def phone_permission_summary(configured, available):
    """A marker records Paksa's requested permission, not firewall or pairing state."""
    status = ("Paksa phone-sharing permission is recorded." if configured else
              "No Paksa phone-sharing permission is recorded.")
    if not available:
        status += " KDE Connect is not currently available."
    return status + " This is not a check of firewall activity or device pairing."


def phone_permission_action(allow):
    """Only the two existing administrator-authorized helper actions."""
    return {True: "phone-on", False: "phone-off"}.get(allow) if type(allow) is bool else None


def reboot_message(required, live=False):
    if live:
        return "You are trying Paksa OS in a live session. Install before configuring system updates."
    if required:
        return "A restart is required to finish an update. Save your work, then restart from the application menu. You can schedule a restart or set a reminder below."
    return "No restart is currently requested by the system. Discover can check for available updates."

