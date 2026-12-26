# Desktop and Applications

Paksa OS uses KDE Plasma as its desktop environment and supplies a curated set of applications for common personal and professional work.

## Desktop experience

The repository provides:

- Taskbar, application launcher, desktop icons and window snapping.
- Coordinated light and dark Plasma themes.
- Paksa wallpapers, login screen, boot splash and installer artwork.
- KDE System Settings, Discover and desktop utilities.
- Live session for evaluation and a Calamares installer.

![Paksa OS desktop](images/desktop.png)

## Paksa OS Center

Paksa OS Center is the main status and guided-control interface. Its pages are in the panel at the side; a number there says how many things need attention. In a small window the panel shows only the icons. **Ctrl+Tab** goes to the next page, and the search at the top finds every setting and tool.

- **Home:** how the computer is doing at a glance (protection, speed, attacks, backup), and shortcuts for every day, staying safe and setting up.
- **Applications:** useful apps that are not installed yet. **Get** opens KDE Discover, which installs them.
- **Security:** firewall, updates, AppArmor, Secure Boot, Guard, malware signatures, safe DNS, phone access, USB, camera, encryption and backup checks.
- **Speed:** power profile, memory, disk space, startup time and startup applications.
- **Attacks:** recent Guard events and decisions for processes that Guard has frozen.
- **Repair:** finds what is wrong with internet, sound, printer, disk and software, with a repair button where one is possible.

**Protect me** turns on the protections that are off, with one password. It first shows what each one does, so you can leave some out. “Block dangerous sites” starts unticked, because the Quad9 service then sees the names of the sites you visit. If a scan of Downloads finds harmful files, one button moves them to the Trash.

The Center explains findings in plain language. It is a diagnostic and guided-control interface, not a certification that the computer is secure.

![Paksa OS Center](images/center.png)

## Backup

Backup copies your home folder to a USB drive once a day whenever the drive is connected. It keeps older versions for up to two years and encrypts everything with a password that you choose. Nobody can recover that password, so write it down. **Get files back** shows each day as a folder. Unplug the drive when you don't need it.

If most files changed at once, or after a serious Guard alert, old versions are not removed for 60 days. While Guard holds a suspicious program, no backup runs.

Caches, the Trash and installed Flatpak apps are not included. Opened Vaults are only included in their locked form.

## Daily Jobs

Daily Jobs provides optional, user-session chores. Every job starts disabled. Users can enable sorting of Downloads, moving old files to Trash, converting selected files to PDF in a restricted environment, generating a weekly DOCX report and scheduling reminders.

The History tab records work. File sorting avoids overwriting names and supports undo when paths remain available. Old downloads go to desktop Trash rather than permanent deletion. See [Daily Jobs](Daily-Jobs).

## PDF tools

Open **PDF tools**, or right-click a PDF. Each result is a new file next to the original, and nothing is sent anywhere.

| Tool | What it does |
|---|---|
| Sign | Adds your digital signature. Create one yourself, or use a certificate file (`.p12`, `.pfx`) from your company or a certificate authority |
| Check signatures | Says in plain words who signed, whether the document was changed, and whether a known authority confirms the name |
| Protect with a password | Encrypts the PDF with AES-256 |
| Make text searchable | Recognises the text in scans and photos, on your own computer. Finds out by itself if it is English, Urdu, Arabic, Hindi or Russian; choose German, French, Spanish, Italian, Portuguese or Turkish yourself, unless it is the language of your computer. Urdu works in Naskh letters, not in Nastaliq or handwriting |
| Combine, Make smaller, Arrange pages | Joins PDFs, shrinks them for email, and moves, rotates or removes pages |

- A signature you create yourself proves that a document was not changed. It does not prove who you are, because nobody confirms your name. For that, use a certificate from your company or a certificate authority. Which signatures are legally binding depends on your country.
- Companies with their own certificate authority can put its certificate (PEM format, ending in `.crt`) in `/usr/local/share/ca-certificates/` and run `sudo update-ca-certificates`. **Check signatures** then confirms the names of their staff. This also makes the computer trust websites with certificates from that authority.
- **Check signatures** works offline, so it cannot tell if a certificate was cancelled early.
- Your key is stored encrypted with your signature password in `~/.local/share/paksa/signature/`. Nobody can recover a forgotten password.
- Text recognition can misread letters and numbers. Check amounts and account numbers yourself.

## Encrypted email

Evolution can sign and encrypt email in both common ways:

- **With a certificate (S/MIME)**, common in companies: import your `.p12` file in Evolution under **Edit → Preferences → Certificates**, then choose it in your account under **Security**.
- **With OpenPGP**, common among private users: create a key pair in **Kleopatra**, exchange public keys with the other person, then choose your key in your Evolution account under **Security**. Kleopatra also encrypts files.

Only the content is encrypted. The subject, sender and receiver stay readable.

## Home budget

**HomeBank** keeps track of your income, spending and budget. The data stays on your computer.

## Safe banking

Open **Safe banking**, choose **Add a bank** once, and from then on open your bank from there.

- The bank opens in its own locked browser window: no add-ons, no saved passwords or history, and none of your files. Only the bank's own site opens, so a fake site from a message or a search can't take its place. Certificate warnings can't be skipped.
- It does not open while someone else could see or control the screen: a remote-control program such as AnyDesk, TeamViewer or RustDesk is running, or another app can see the screen, as in a video call or a screen recording. If that starts later, the bank's window is closed within seconds. This stops a common phone scam.
- It also waits if Guard has frozen a suspicious program and you have not decided about it yet.
- When you add a bank, addresses with look-alike letters are refused, and an address that is almost the same as a bank you already saved gives a warning.
- Statements that you download are kept in **Bank documents** inside your Documents folder.

Good to know:

- The list of banks starts empty on purpose. Take the address from your bank card or a letter from the bank, not from a message. The green bar in the window shows the name of the bank's site.
- Nothing is remembered, so some banks ask for a code at each login or see the computer as new. You can copy passwords from KeePassXC.
- If a page is blocked that belongs to your bank or card, add its site under **Change**, in **Other sites it needs**. The common “I'm not a robot” checks are already allowed.
- Networks that open encrypted connections to inspect them, as some companies do, don't work with it.
- Limits: it can't protect a computer that an attacker already controls. A harmful program that already runs in your account could change the saved address or imitate the window, so look at the green bar. Only known remote-control programs are recognised.

## Family

Open **Family**, choose **Add a child** and set the rules. Each change needs a parent's password. The child's account must be of the type "Standard".

- **Screen time:** hours a day, other hours on weekends, and a bedtime. Only time with the screen unlocked counts. The child is warned at 10 and 2 minutes, then the screen locks. **More time** adds 15, 30 or 60 minutes, also after bedtime.
- **Web:** blocks adult and harmful sites and turns on the safe mode of Google, Bing and YouTube; or allows only the sites you choose. Other search engines are blocked, because they have no safe mode that can be enforced this way.
- **Apps:** system app installation needs administrator approval. The optional restriction blocks direct execution from selected writable folders, including shared temporary folders for everyone on the computer. It is not complete application allowlisting and does not prevent all other ways of running code.

The rules hold for every browser, and using another name server does not get around them. A VPN inside a browser add-on, or another device, can. Visited sites are not recorded.

## Application delivery strategy

Paksa OS follows a balanced model for home users, students, professionals, businesses, developers and IT administrators. Everyday applications are included in the default image; specialist tools remain optional. The goal is a consistent OS, not separate editions for each audience.

The current base image already includes a broad selection, including some specialist creative, media, finance, download and remote-access applications. These are candidates for review before the default image is finalized. Do not assume every application listed in the catalogue is preinstalled.

See the [Official Application Catalogue](Application-Catalogue) for the current package classification and [Application Integration Roadmap](Application-Roadmap) for the planned implementation sequence.

## Install more software

Use KDE Discover / Software Center, which is already included with Flatpak integration. Third-party remote availability depends on repository configuration. Paksa OS should only recommend trusted publishers and should show the source and permissions before installation. Paksa AI may explain or prepare an installation proposal, but it must not install, remove or upgrade software without explicit user approval.


## Language and accessibility

The package manifest includes fonts for multiple scripts, Chinese/Japanese/Korean input methods, spell-check dictionaries, Orca screen reader and speech-dispatcher components. Actual language and accessibility behavior depends on installed packages and user configuration.

## Hardware controls

Paksa OS Center exposes supported actions for phone connectivity, camera control, USB restrictions and other desktop settings. Some changes require administrator authentication. Company policy may override user-level choices on managed computers.

## Device troubleshooting

**Device Doctor** in Paksa Maintenance helps diagnose printers and Bluetooth. It checks the print scheduler, printer queues and discoverable connections, as well as Bluetooth service, adapter, radio and paired-device state. It can offer administrator-approved service startup and verifies the result. It never clears print jobs or removes Bluetooth pairings automatically. See [Device Doctor](Daily-Jobs#device-doctor).


Device Doctor can also identify disabled printer queues and offer a user-approved re-enable action without deleting queued documents. It checks whether driverless IPP printing is available and explains the compatibility path for supported network printers.


### Printer setup

Paksa includes CUPS, USB IPP support, network discovery, driverless scanning support and KDE's print manager, alongside the system printer setup utility. Device Doctor now provides a guided route into the packaged printer setup application. It recommends IPP Everywhere/AirPrint for compatible printers, explains USB and network discovery, and asks users to verify installation with a test page. Printer creation and any driver selection remain interactive in the desktop's trusted printer utility; Paksa does not silently install third-party drivers or change firewall rules.


### Scanner setup

Device Doctor checks SANE device discovery, USB scanner visibility and the availability of Skanlite. Its Scanner Setup Assistant explains USB and network setup, distinguishes hardware detection from a usable SANE backend, recommends driverless eSCL/AirScan when supported, and opens Skanlite. Scanning and saving documents remain user-initiated in the scanning application.


### USB device and driver checks

Hardware Diagnostics now inventories connected USB devices and reports their vendor/product IDs, interface classes, bound kernel drivers and (where available) candidate kernel modules. An unbound interface is a diagnostic clue, not proof of a missing driver. No kernel module is loaded automatically.


### Bluetooth Connection Assistant

Device Doctor guides users through Bluetooth pairing and connection recovery. It distinguishes an inactive service, missing controller, software block, hardware/firmware block and powered-off adapter, and reports adapter discoverability/pairability. The **Pair or connect a Bluetooth device** action opens KDE Bluetooth Settings. Pairing, PIN confirmation, trust and connection remain explicit user actions; Paksa never accepts requests or connects devices automatically.


### Wi-Fi link quality

Network Diagnostics now reports the active Wi-Fi interface's signal strength (dBm), frequency and transmit bitrate when the iw utility and driver expose them. It classifies signal quality and suggests practical placement checks for weak links. It reads only the current association and does not scan nearby networks or access saved credentials.


### Network fault isolation

Network Diagnostics reports global IP assignment (without displaying assigned addresses) and prioritizes likely link, address-assignment, default-route, DNS or upstream connectivity problems. It provides a targeted recovery recommendation and preserves existing VPN, firewall and DNS policy.


### Audio Diagnostics

Paksa checks PipeWire, PipeWire Pulse and WirePlumber user services, output/input device detection, default routes, mute/volume state and Bluetooth audio endpoint selection. It can open KDE Sound Settings and offers an explicit, user-confirmed restart of only the current user's audio services. It never captures microphone or playback content.


### Display and Graphics Diagnostics

Paksa checks KDE/X11 monitor detection, connected and disabled outputs, active geometry/resolution/refresh rate, and PCI graphics-controller driver binding. Users can open KDE Display Configuration. All checks are read-only; no automatic resolution, refresh-rate, GPU-driver or Secure Boot changes are made.


### Battery and Power Diagnostics

The Maintenance & Daily Jobs utility reports battery charge, kernel-reported full/design capacity health, charge cycles when exposed, external adapter state, power profile and CPU frequency governor. It distinguishes a battery that is not charging from a confirmed hardware fault and explains that vendor charge limits may be intentional. Desktop computers without batteries are reported normally. Checks are read-only; Paksa never changes firmware, charging thresholds, power profiles or CPU governors automatically.
