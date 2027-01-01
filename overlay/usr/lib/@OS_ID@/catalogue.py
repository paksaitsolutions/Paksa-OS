"""The guide to @OS_NAME@: every tool and setting, what people call it, and how it is used.

Center searches it, and Paksa AI's private AI reads the parts that belong to a question, so that it knows this system.
Each entry: (icon, name, other words for it, how it is used, command). A command is what Center can start."""
import difflib, glob, os, re

OS_ID, OS_NAME = "@OS_ID@", "@OS_NAME@"
HELPER = f"/usr/libexec/{OS_ID}-helper"
AI = ["/usr/bin/python3", "/usr/lib/paksa-ai/paksa_ai.py"]


def _settings(page): return ["systemsettings", page]
def _jobs(page): return [f"{OS_ID}-jobs", "--page", page]


THINGS = [
    # --- Security ---
    ("security-high", "Privacy review", "privacy review data sharing cloud ai permissions", "Review privacy and existing protection controls without changing settings.", "privacy-review"),
    ("security-high", "Security checks", "secure safe safety protect protection firewall hacked danger status", "Center → Security shows whether the firewall, updates, app protection and Guard are on. “Protect me” turns on what is missing.", "security"),
    ("security-high", "Protect me", "turn on protection firewall guard updates antivirus secure", "Turns on every missing protection with one password.", "protect"),
    ("dialog-warning", "Attacks", "hacker hacked guard alert ransomware intruder attack frozen program events", "Center → Attacks lists what Paksa Guard noticed. Guard freezes a program that behaves like an attack; choose “Stop it” unless you know the program and started it yourself.", "attacks"),
    ("network-disconnect", "Disconnect from the network", "offline emergency cut internet off hacked", "Cuts this computer off at once, for example when you think it is being attacked. The button on the Attacks page connects it again.", ["pkexec", HELPER, "network-off"]),
    ("network-connect", "Reconnect to the network", "online internet back", "Turns networking on again after it was cut off.", ["pkexec", HELPER, "network-on"]),
    ("edit-find", "Scan Downloads for viruses", "antivirus malware virus scanner clamav infected check file", "Checks the Downloads folder. For any other file or folder: right-click it in Dolphin and choose the virus scan.", "scan"),
    ("lock", "Safe banking", "bank online banking pay payment money secure browser finance", "Opens your bank in a separate, locked browser that other programs cannot look into. Add your bank's address once.", [f"{OS_ID}-safe-banking"]),
    ("view-filter", "Block dangerous sites", "dns quad9 phishing harmful websites malware block adverts", "Looks up site names through Quad9, encrypted, and blocks known harmful ones in every app. Turn it off again in Center → Security.", ["pkexec", HELPER, "safe-dns-on"]),
    ("drive-removable-media-usb", "Block USB devices while locked", "usb lock stick bad usb", "A new USB device does nothing while the screen is locked. Reconnect it after unlocking.", ["pkexec", HELPER, "usb-lock-on"]),
    ("camera-web", "Turn the camera off", "webcam camera privacy spy block", "Blocks the usual USB camera driver for every app. Turn it on again in Center → Security.", ["pkexec", HELPER, "camera-off"]),
    ("camera-web", "Turn the camera on", "webcam camera allow", "Allows the camera again.", ["pkexec", HELPER, "camera-on"]),
    ("keepassxc", "Store passwords", "password manager keepassxc keepass login vault", "KeePassXC keeps passwords in one encrypted file with one main password. Keep a copy of the file.", ["keepassxc"]),
    ("system-users", "Accounts and identity overview", "identity user account overview sign in local administrator work family", "Review local identity status and open existing account controls without changing settings.", "identity-review"),
    ("system-users", "Family", "children child kids parental control screen time limit websites", "Sets screen time and allowed websites for a child's own account.", [f"{OS_ID}-family"]),
    ("preferences-desktop-user-password", "Change my password", "login account user users add person picture", "System Settings → Users: change your password or picture, or add a person.", _settings("kcm_users")),
    ("preferences-desktop-screensaver", "Screen lock", "lock screen timeout minutes automatically away", "System Settings → Screen Locking: after how many minutes the screen locks. Windows key + L locks it at once.", _settings("kcm_screenlocker")),
    ("preferences-security-firewall", "Firewall rules", "firewall port allow incoming ufw", "The firewall blocks all incoming connections by default. Open a port only if a program really needs it.", _settings("kcm_firewall")),
    ("security-medium", "Open a file safely", "suspicious attachment unknown file dangerous sandbox open safely", "Right-click the file in Dolphin and choose “Open safely”. It opens locked in, without internet and without your other files.", ["dolphin"]),
    # --- Files and backup ---
    ("system-reboot", "Recovery Center", "startup repair backup snapshot restore recovery readiness broken update", "Center → Settings → Backup and recovery → Recovery Center reviews recovery readiness and opens existing tools. It does not automatically repair, reset or roll back the system.", "recovery-center"),
    ("system-reboot", "Secure Startup Repair", "boot failure failed service startup repair retry", "Review failed startup services and explicitly retry one supported enabled service after administrator authorization. No offline bootloader repair is performed.", [f"{OS_ID}-center", "--startup-repair"]),
    ("drive-harddisk", "Guided Offline Recovery", "offline system recovery unbootable system troubleshoot live usb disk partition boot", "In the trusted Paksa live session, review disk and partition observations and backup-first recovery guidance without mounting or changing storage. No installed system is identified or repaired automatically.", "offline-recovery"),
    ("system-reboot", "Secure System Reset and Rollback", "system reset reinstall rollback restore previous snapshot recovery factory", "Review personal backup and system snapshot evidence, complete a backup-first checklist and explicitly open native Timeshift or the live installer. No snapshot or disk is selected for you; reinstall may erase files.", "secure-reset"),
    ("drive-removable-media-usb", "Create recovery USB", "bootable recovery media iso image writer verify checksum sha256", "Verify the official Paksa ISO checksum and open KDE ISO Image Writer. The selected USB drive will be erased by the writer.", "recovery-media"),
    ("document-save-all", "Back up my files", "backup copy restore lost deleted old version recover external drive usb", "Backup keeps encrypted copies on a USB drive. Choose the drive once; after that it runs by itself whenever the drive is connected. “Get files back” opens any earlier day as a folder.", [f"{OS_ID}-backup"]),
    ("timeshift", "Restore points", "undo system update broke timeshift snapshot rollback go back", "Timeshift undoes changes to the system. It does not contain your own files: use Backup for those.", ["timeshift-launcher"]),
    ("folder-favorites", "File Explorer Quick Access", "quick access folders home downloads documents desktop pictures music videos places file explorer", "Review your configured personal folders and open them in Dolphin. Quick Access does not read or modify files.", "file-quick-access"),
    ("preferences-desktop", "Desktop guide", "taskbar panel pin apps arrange windows desktop workspace shortcuts", "Learn the default Paksa desktop navigation and open the existing native controls.", "desktop-guide"),
    ("system-file-manager", "Files", "file manager folder explorer dolphin documents copy move", "Dolphin is the file manager. Right-click a file for “Open safely”, virus scan and removing hidden details.", ["dolphin"]),
    ("drive-harddisk", "Storage and file protection", "storage capacity backup center free disk space personal files protection", "Check current filesystem capacity and open existing file tools and backup options.", "storage-review"),
    ("edit-find", "Find large files", "storage space full disk duplicates big files analyzer free up", "Daily jobs → Storage Analyzer finds large files and exact duplicates in a folder.", _jobs("Storage Analyzer")),
    ("edit-clear-all", "Clean up the disk", "free space delete junk old temporary cleaner full disk", "Removes downloaded installers, unused components and old logs. Your own files stay.", ["pkexec", HELPER, "clean-up"]),
    ("drive-harddisk", "Disks and partitions", "format usb stick partition erase drive", "KDE Partition Manager formats drives. Formatting erases everything on the drive.", ["partitionmanager"]),
    # --- Work ---
    ("system-run", "Automations", "automatic automate rule when this happens do that sort move invoice schedule", "Daily jobs → Automations: rules such as “when a PDF arrives in Downloads, move it to Documents”. You can also tell Paksa AI.", _jobs("Automations")),
    ("view-calendar-tasks", "Daily jobs", "chores sort downloads weekly report make pdf automatic tidy", "Sorts Downloads, cleans old downloads, makes PDFs and writes a weekly report. Every job is off until you turn it on.", _jobs("Jobs")),
    ("appointment-new", "Reminders", "remind alarm remember appointment notify", "Daily jobs → Reminders shows a message once, daily or weekly.", _jobs("Reminders")),
    ("libreoffice-writer", "Write a document", "word docx letter text writer office", "LibreOffice Writer opens and saves Word files.", ["libreoffice", "--writer"]),
    ("libreoffice-calc", "Make a spreadsheet", "excel xlsx table calc numbers budget", "LibreOffice Calc opens and saves Excel files.", ["libreoffice", "--calc"]),
    ("libreoffice-impress", "Make a presentation", "powerpoint pptx slides impress", "LibreOffice Impress opens and saves PowerPoint files.", ["libreoffice", "--impress"]),
    ("application-pdf", "PDF tools", "sign pdf signature combine merge split protect password smaller compress searchable edit fill form", "Signs, combines, protects, shrinks PDFs and makes scans searchable.", [f"{OS_ID}-pdf"]),
    ("evolution", "Email and calendar", "mail outlook evolution contacts exchange gmail", "Evolution handles mail, calendar and contacts, also for Microsoft 365 and Google accounts.", ["evolution"]),
    ("scanner", "Scan a document", "scanner paper scan skanlite", "Skanlite scans paper. Make the result searchable with PDF tools.", ["skanlite"]),
    ("paksa-ai", "Ask Paksa AI", "assistant ai chat question help explain", "Paksa AI answers questions, checks the computer and sets up automations. It asks before it changes anything.", AI),
    ("audio-input-microphone", "Speak to type", "dictate dictation voice typing speech to text microphone write letter hands free", "Press Windows key + H in any app and say what you want to write. Understood on this computer.", ["/usr/bin/python3", "/usr/lib/paksa-ai/dictate.py"]),
    ("audio-input-microphone", "Talk with Paksa AI", "voice speak speech microphone dictate dictation read aloud talk listen hands free", "Speak instead of typing, and hear the answers. Understood on this computer, nothing you say leaves it. Paksa AI → Voice.", [*AI, "--talk"]),
    ("paksa-ai", "Private AI", "local ai offline model chatgpt without account private llm", "An AI that runs on this computer, without an account; nothing you type leaves it. Paksa AI → “Choose an AI” installs it.", [*AI, "--private-ai"]),
    # --- Apps ---
    ("plasmadiscover", "Get apps", "install app store software download program discover remove uninstall", "Discover installs and removes apps from trusted sources. Avoid installers from websites.", ["plasma-discover"]),
    ("system-reboot", "Schedule a restart", "schedule reboot postpone cancel scheduled restart", "Center → Settings → Updates and restart lets you choose a delay and confirm a system-wide restart. Save all work first.", "restart-schedule"),
    ("system-software-update", "Update and maintenance overview", "maintenance overview update history apt transaction unfinished update", "Review local update records, restart marker and configured update intervals in Center.", "maintenance-review"),
    ("system-software-update", "Updates", "update upgrade new version security patches", "Security updates install by themselves. Discover → Updates shows the rest.", ["plasma-discover", "--mode", "update"]),
    ("wine", "Run Windows apps", "windows exe program bottles wine msi software compatibility application migration native alternatives", "Open Paksa’s compatibility guide to review native alternatives and Bottles. Windows programs may not work and can carry malware.", "compatibility-guide"),
    ("preferences-desktop-default-applications", "Default apps", "default browser open with standard program mail", "System Settings → Default Applications: which app opens links, mail, music and files.", _settings("kcm_componentchooser")),
    ("system-run", "Apps that start by themselves", "autostart startup login slow start disable", "System Settings → Autostart: remove what you don't need, so that logging in is faster.", _settings("kcm_autostart")),
    ("preferences-desktop-notification", "Notifications", "do not disturb quiet popups messages", "System Settings → Notifications: choose which apps may interrupt you. Click the bell at the bottom right for “Do not disturb”.", _settings("kcm_notifications")),
    ("preferences-desktop", "App permissions", "flatpak permission access files camera allow app", "System Settings → App Permissions: what each Flatpak app may reach.", _settings("kcm_app-permissions")),
    # --- Devices ---
    ("preferences-system", "Quick controls", "quick toggle radio mute speaker level", "Center → Settings → Network and devices opens direct Wi-Fi and sound controls.", "quick-controls"),
    ("printer", "Printing and scanning", "printing scanning documents printer scanner print center scan center", "Choose a printer, manage jobs, scan or process PDF files through existing tools.", "printing-guide"),
    ("printer", "Add a printer", "printer print queue paper cancel printing", "System Settings → Printers: turn the printer on and choose “Add”. Most printers need no driver.", _settings("kcm_printer_manager")),
    ("kdeconnect", "Connect your phone", "phone android iphone photos share kde connect sms", "Review phone permissions and native pairing, then share files, photos and notifications with KDE Connect.", "phone"),
    ("preferences-system-bluetooth", "Bluetooth", "headphones headset mouse pair wireless device", "System Settings → Bluetooth: put the device in pairing mode, then choose “Add”.", _settings("kcm_bluetooth")),
    ("network-wireless", "Network and connectivity", "connectivity center connection status hotspot proxy local connection", "Check local connection state and find existing native network controls. No internet probes or settings changes in this overview.", "connectivity-guide"),
    ("network-wireless", "Wi-Fi and network", "wifi internet network password cable vpn connection ethernet", "Click the network icon at the bottom right to choose a Wi-Fi. System Settings → Wi-Fi & Networking shows passwords and VPN.", _settings("kcm_networkmanagement")),
    ("audio-volume-high", "Sound", "speaker microphone volume audio headphones output input loud", "System Settings → Sound: choose the speakers and microphone, and test them.", _settings("kcm_pulseaudio")),
    ("audio-volume-high", "Audio and meeting readiness", "meeting calls conference audio readiness headset setup", "Review available audio routes and privacy controls before a call, without recording.", "meeting-review"),
    ("video-display", "Projectors and multiple screens", "presentation readiness projector external monitor extended desktop", "Review local display outputs and find native arrangement and presentation privacy controls.", "presentation-review"),
    ("video-display", "Screen brightness", "backlight dim brighter display brightness", "Center → Display and accessibility adjusts detected backlights; external monitors may not support this control.", "display-controls"),
    ("preferences-desktop-display", "Screens", "monitor resolution display second screen projector scale size bigger hdmi", "System Settings → Display: size, resolution and how two screens stand. Windows key + P switches for a projector.", _settings("kcm_kscreen")),
    ("computer", "Intelligent Device Manager", "driver recommendations firmware review device manager pci usb", "Daily jobs → Intelligent Device Manager reviews detected devices and distribution driver candidates without installing anything.", _jobs("Intelligent Device Manager")),
    ("jockey", "Hardware drivers", "driver nvidia graphics card gpu wifi driver", "Shows extra drivers for this computer. Restart after installing one.", ["software-properties-qt", "--open-tab=4"]),
    ("input-mouse", "Mouse", "mouse speed pointer scroll left handed click", "System Settings → Mouse: speed, scrolling direction and left-handed use.", _settings("kcm_mouse")),
    ("input-touchpad", "Touchpad", "touchpad tap click scroll gestures laptop", "System Settings → Touchpad: tapping to click, speed and scrolling.", _settings("kcm_touchpad")),
    ("input-keyboard", "Keyboard and languages", "keyboard layout language typing urdu arabic hindi type input switch", "System Settings → Keyboard → Layouts: add a layout such as Urdu. Windows key + Alt + K switches between them.", _settings("kcm_keyboard")),
    ("preferences-desktop-keyboard-shortcuts", "Keyboard shortcuts", "hotkey shortcut keys combination", "System Settings → Shortcuts shows and changes every shortcut.", _settings("kcm_keys")),
    # --- Look and use ---
    ("preferences-desktop-theme-global", "Dark or light colours", "dark mode light theme colours colors night look appearance", "Center → Settings → Desktop and appearance: apply Paksa light or dark colors without changing the desktop layout.", "display-controls"),
    ("preferences-desktop-wallpaper", "Wallpaper", "background picture desktop image", "Right-click the desktop and choose the wallpaper settings, or open them here.", _settings("kcm_wallpaper")),
    ("preferences-desktop-font", "Text size", "font bigger letters larger text small read", "System Settings → Fonts changes the letters. To enlarge everything, change the scale in System Settings → Display.", _settings("kcm_fonts")),
    ("redshift-status-on", "Night light", "blue light warm eyes evening sleep", "System Settings → Night Light: warmer colours in the evening.", _settings("kcm_nightlight")),
    ("preferences-desktop-accessibility", "Accessibility", "disability blind deaf screen reader orca sticky keys zoom magnifier", "System Settings → Accessibility: screen reader, sticky keys and visible bell. Windows key and + enlarges the screen.", _settings("kcm_access")),
    ("preferences-desktop-locale", "Language and region", "language english urdu date format currency country region translate", "System Settings → Region & Language: language, dates, numbers and money.", _settings("kcm_regionandlang")),
    ("preferences-system-time", "Date and time", "clock time zone date hour", "System Settings → Date & Time: time zone and clock.", _settings("kcm_clock")),
    ("spectacle", "Take a screenshot", "screenshot screen picture capture record video print", "Press the Print key. Spectacle also records the screen.", ["spectacle"]),
    ("accessories-calculator", "Calculator", "calculate sum maths percent", "KCalc is the calculator.", ["kcalc"]),
    # --- Speed and problems ---
    ("tools-report-bug", "System health and diagnostics", "health overview diagnostic report computer status", "Review cached Center results and choose existing troubleshooting tools.", "health-review"),
    ("tools-report-bug", "Check and repair", "computer pc laptop problem broken error fix repair not working troubleshoot diagnose health slow", "Center → Repair checks twelve parts of the computer and shows a repair button next to each problem.", "repair"),
    ("utilities-system-monitor", "What makes the computer busy", "task manager slow memory cpu close program hangs frozen processes kill", "System Monitor shows which program uses the most. Windows key + Esc or Ctrl + Alt + Esc closes one that hangs.", ["plasma-systemmonitor"]),
    ("battery", "Battery and sleep overview", "battery health charge power profile sleep resume laptop charger power center", "Review local battery, charger and sleep readings without making changes.", "power-review"),
    ("battery", "Power and battery", "battery sleep power saving energy lid shut down standby brightness", "System Settings → Power Management: when the screen turns off and the computer sleeps.", _settings("kcm_powerdevilprofilesconfig")),
    ("speedometer", "Fastest speed", "performance fast speed games boost", "Runs at full speed: more noise and less battery. Center → Speed changes it back.", ["powerprofilesctl", "set", "performance"]),
    ("battery-profile-powersave", "Save power", "battery saver longer quiet", "Uses less power. Center → Speed changes it back.", ["powerprofilesctl", "set", "power-saver"]),
    ("speedometer", "Performance and gaming", "gaming steam games temperature thermal gamemode fps readiness", "Review gaming readiness and existing graphics, performance and power tools in Center.", "gaming-guide"),
    ("utilities-system-monitor", "Performance", "speed monitor cpu memory startup services", "Daily jobs → Performance shows live use and advice.", _jobs("Performance")),
    ("network-wired", "Network diagnostics", "internet wifi dns gateway test connection", "Daily jobs → Network Diagnostics tests Wi-Fi, router, names and internet, one after the other.", _jobs("Network Diagnostics")),
    ("computer", "Hardware diagnostics", "hardware disk health memory processor device usb", "Daily jobs → Hardware Diagnostics lists the parts of this computer and the health of its disks.", _jobs("Hardware Diagnostics")),
    ("printer", "Device Doctor", "printer scanner bluetooth repair device not found", "Daily jobs → Device Doctor repairs printing, scanning and Bluetooth.", _jobs("Device Doctor")),
    ("package-x-generic", "Software diagnostics", "broken packages apt dpkg dependency", "Daily jobs → Software Diagnostics checks installed software.", _jobs("Software Diagnostics")),
    ("hwinfo", "About this computer", "version system information model processor memory ram", "Center → About this computer shows the model, architecture, memory, storage and kernel; KDE Info Center offers further details.", "device-overview"),
    # --- Organisations ---
    ("network-server", "Company console", "company manage computers rules policy fleet office organisation administrator", "Manages many computers from one: rules, alerts, and cutting off one that is attacked.", [f"{OS_ID}-console"]),
    ("system-users", "Company login", "active directory domain join microsoft work account freeipa", "Joins this computer to a company domain, so that people log in with their work account.", [f"{OS_ID}-company-login"]),
]

def others(folders=("/usr/local/share/applications", "/usr/share/applications", "/var/lib/flatpak/exports/share/applications"), language=os.environ.get("LANG", "")[:2]):
    """The apps and settings pages that are installed but have no entry above, from their menu files."""
    known = {t[4][1] for t in THINGS if isinstance(t[4], list) and t[4][0] == "systemsettings"} | {t[4][0] for t in THINGS if isinstance(t[4], list)}
    known |= {f"{OS_ID}-center", "org.kde.ConfigurePrinter", "system-config-printer"}
    found, seen = [], set()
    for folder in folders:
        for path in sorted(glob.glob(f"{folder}/*.desktop")):
            name = os.path.basename(path)[:-8]; page = name.startswith("kcm_"); entry = {}
            if name in seen or name in known or page and re.search(r"_x11$|mobile|landingpage|kded|qtquick", name): continue
            try:
                with open(path, encoding="utf-8") as f: text = f.read(200_000)
            except (OSError, ValueError): continue
            for line in text.partition("[Desktop Entry]")[2].partition("\n[")[0].splitlines():
                key, is_one, value = line.partition("=")
                if is_one: entry[key.strip()] = value.strip()
            seen.add(name)  # also if it is hidden: then it hides the one of the same name in a later folder, as in the menu
            say = lambda key: entry.get(f"{key}[{language}]") or entry.get(key, "")
            if entry.get("Type") != "Application" or not say("Name") or entry.get("Hidden") == "true" or not page and (entry.get("NoDisplay") == "true" or entry.get("Exec", "").split(" ")[0].rpartition("/")[2] in known): continue
            if entry.get("OnlyShowIn") and "KDE" not in entry["OnlyShowIn"].split(";"): continue
            found.append((say("Icon") or "applications-other", say("Name"), f"{say('GenericName')} {say('Keywords')} {entry['Name']}", say("Comment"), ["systemsettings", name] if page else ["gio", "launch", path]))
    return found


SMALL = set("a an has have does and any are at be can do does for from get how i in is it me my need of on open or please settings setting show that the this to turn use want what when where which why with you".split())
SMALL -= {"on"}


def words(text): return re.findall(r"[^\W_]+", text.casefold().replace("wi-fi", "wifi"))


def _score(token, name, others, how):
    if token in name: return 6
    if token in others: return 5
    if len(token) > 1 and any(w.startswith(token) for w in name): return 5
    if len(token) > 1 and any(w.startswith(token) for w in others): return 4
    stem = token.rstrip("s") if len(token) > 3 else token
    if len(token) > 4 and any(w[:5] == token[:5] for w in name + others) or stem != token and stem in name + others: return 3
    if len(token) > 3 and difflib.get_close_matches(token, name + others, 1, .82): return 2.5  # a typing mistake
    return 1 if len(token) > 3 and token in how else 0


def find(text, things=THINGS, most=12):
    """The entries that fit, best first. Every important word counts; one that fits nothing makes an entry less likely."""
    tokens = [t for t in words(text[:200]) if t not in SMALL] or words(text[:200])
    if not tokens: return []
    found = []
    for place, thing in enumerate(things):
        name, others, how = words(thing[1]), words(thing[2]), words(thing[3]); scores = [_score(t, name, others, how) for t in tokens]
        hit = sum(s > 1 for s in scores)
        if hit and hit * 2 >= len([t for t in tokens if t != "on"]): found.append((-sum(scores) / len(tokens) - (words(text) == name) * 5, place, thing))
    found.sort(key=lambda f: f[:2]); best = -found[0][0] if found else 0
    return [thing for score, _, thing in found if -score > best * .5][:most]


def guide(question, most=5):
    """What the private AI should know about this system for one question. Empty if the question is about something else."""
    if re.match(r"\W*(?:please |can you |could you )*(?:write|draft|compose|translate|summari[sz]e|rewrite|correct|shorten|tell|list|give|calculate|imagine)\b", question.casefold()): return ""  # a task, not a question about this system
    tokens = {t for t in words(question[:600]) if t not in SMALL and len(t) > 2}; found = []
    for place, thing in enumerate(THINGS):
        name, others = words(thing[1]), words(thing[2]); hits = [t for t in tokens if t in name or t in others or t.rstrip("s") in name + others]
        if hits: found.append((-len(hits), place, thing))
    return "\n".join(f"- {t[1]}: {t[3]}" for _, _, t in sorted(found, key=lambda f: f[:2])[:most])


HOW = r"(?:and |but |so |ok |please )*(?:how|where|can i|could i|is there|i want to|i need to|i would like to|what (?:do i|should i|to) do|which (?:app|program))\b"


def shown_first(question):
    """The entry that answers “How do I …?” about this computer, word for word, or None. An AI can make up a menu; this can't."""
    if len(question) > 140 or not re.match(HOW, question.strip().casefold()): return None
    tokens = [t for t in words(question) if t not in SMALL | set("and but so here this pc computer laptop paksa os should would like could there app again some file files change make set up do add start one".split())]
    if not tokens: return None
    best = next(iter(find(" ".join(tokens))), None)
    if not best: return None
    known = words(best[1]) + words(best[2]); fits = sum(_score(t, words(best[1]), words(best[2]), []) >= 3 for t in tokens)
    return best if known and fits * 3 >= len(tokens) * 2 else None

