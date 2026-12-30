<div align="center">
  <img src="docs/images/logo.svg" width="104" alt="Paksa OS logo">
  <h1>Paksa OS</h1>
  <p><strong>A practical Linux desktop with everyday tools, local-first assistance, and built-in endpoint protection.</strong></p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-2f9e8f" alt="GPL-3.0"></a>
    <img src="https://img.shields.io/badge/base-Ubuntu%2026.04%20LTS-2f9e8f" alt="Ubuntu 26.04 LTS">
    <img src="https://img.shields.io/badge/desktop-KDE%20Plasma-2f9e8f" alt="KDE Plasma">
    <a href="https://github.com/paksaitsolutions/Paksa-OS/actions"><img src="https://img.shields.io/badge/build-GitHub%20Actions-2f9e8f" alt="GitHub Actions"></a>
  </p>
</div>

![Paksa OS desktop](docs/images/desktop.png)

Paksa OS is an Ubuntu-based desktop distribution developed by **Paksa IT Solutions**. It combines a familiar KDE Plasma workspace with useful everyday applications, a guided system center, an optional AI assistant, user-controlled desktop automation, and an endpoint security layer designed to notice suspicious behavior and make it understandable to the person using the computer.

This repository contains the source needed to assemble the system: base configuration, package manifest, filesystem overlay, Debian packages, branding, build scripts, validation checks, update signing and the project documentation website.

> [!IMPORTANT]
> **Version 1.0 is in early development.** Test the exact build in a virtual machine first. Hardware support, security behavior and installer options must be validated on the target computer before production use. Back up important data before installing.

## Why Paksa OS is different

Most desktop distributions focus on the desktop environment, package selection and visual identity. Paksa OS is being built around a broader idea: **the operating system should help people get work done, reduce routine chores, and make important security events visible without taking control away from the user.**

| Differentiator | What it means in practice |
|---|---|
| **Paksa Guard** | A resident, local endpoint monitor looks for selected ransomware-like activity, remote interactive shells, suspicious executable locations, authentication failures, persistence changes, new administrators and disabled protections. It can freeze certain high-confidence suspicious process groups so the user can decide whether to stop or resume them. |
| **Plain-language security center** | Paksa OS Center explains security and performance findings in ordinary language, shows recent Guard events, and offers guided controls for supported settings. |
| **User-controlled Daily Jobs** | Optional scheduled chores organize Downloads, move aged downloads to Trash, convert files to PDF in a restricted environment, create weekly system reports and show reminders. Jobs are off until enabled and keep a history. |
| **Local-first Paksa AI** | Basic allowlisted OS help works without an API key or internet connection. Cloud AI is optional and uses the user's own eligible ChatGPT sign-in or API key. |
| **Approval before consequential actions** | Paksa AI previews supported state-changing actions and asks for one-time approval. Local actions are allowlisted; arbitrary shell execution is not provided. |

| **Action outcome verification** | Wi-Fi and Bluetooth power states are marked verified only when a read-only system query confirms the requested final state. Relative volume/brightness changes, application launches, notifications and session locking remain unverified because a reliable read-back cannot prove the action occurred. |
| **Paksa Guard visibility** | On explicit request, Paksa AI can display the current user's personal Guard alerts read-only. It cannot decide frozen-process actions or change Guard settings. |
| **Explicit AI security analysis** | Cloud analysis of personal Guard alerts is sent only after the user explicitly requests it; without a cloud connection, no alert data is transmitted. Analysis cannot perform containment. |
| **Cross-application help without surveillance** | Users can review copied text, attach supported documents, or explicitly select and approve a screenshot/window context. Paksa AI does not continuously watch or control other applications. |
| **Safe banking** | Opens a bank in a locked browser window of its own, and refuses while a remote-control program or screen sharing is active, as in phone scams. |
| **Startup menu lock** | A password stops people at the keyboard from changing how the computer starts, which would make them administrator. |
| **Family** | Parents can give a child an account with screen time, a filter for adult websites, and optional restrictions on directly launching downloaded programs. |
| **Company logins** | A computer can join Active Directory, so staff log in with their company account, also without a connection for a set number of days. |
| **Company console** | IT staff see the state of all their computers in one window, choose settings for each group, and can cut a computer off from the network when it is attacked. Every order is signed with a key that the network-facing service never holds. |
| **Company policy controls** | Administrators can configure supported device, camera, screen-lock, site and cloud-AI restrictions and forward selected journal events to a company log server over TLS. |
| **A focused update trust boundary** | The optional signed update channel is scoped to the Paksa desktop package rather than acting as a general replacement source for Ubuntu or Mozilla packages. |
| **Inspectable, reproducible source** | The distribution is assembled from readable configuration, scripts and overlays, with automated checks and GitHub build provenance for ISO artifacts. |

These are implementation goals and current source capabilities, not a claim that Paksa OS prevents every attack or replaces a managed enterprise endpoint detection and response (EDR) platform. See [Paksa Guard and Company Controls](https://paksaitsolutions.github.io/Paksa-OS/Paksa-Guard-and-Company-Controls) for the precise detection and response boundaries.

## At a glance

- **Base:** Ubuntu 26.04 LTS, configured as `resolute`
- **Desktop:** KDE Plasma
- **Architecture:** amd64
- **Installer/live system:** Calamares and casper
- **Persistent Paksa package:** `paksa-desktop`
- **Live-session package:** `paksa-installer` (removed after installation)
- **Build host:** Ubuntu 24.04 or newer, as documented by the project
- **License:** GPL-3.0 for the repository's build scripts, configuration and artwork; included upstream software retains its own licenses

## Main features

### Desktop and everyday software

Paksa OS provides a KDE Plasma desktop with taskbar, application launcher, desktop icons, window snapping, coordinated light/dark themes, wallpapers, login screen and boot branding. It includes a live session and a Calamares graphical installer.

Every installed computer gets Evolution, LibreOffice, Okular, PDF tools, PDF Arranger, Kleopatra, Kate, Gwenview, KolourPaint, VLC, Elisa, KDE Connect, Skanlite, KeePassXC, Plasma Vault, Backup, Timeshift and selected utilities. Firefox is installed separately from Mozilla's signed APT repository. Specialist applications such as HomeBank, GIMP, Kdenlive, OBS Studio, KRDC, qBittorrent and selected games are kept out of the default image and listed in [config/optional-applications.list](config/optional-applications.list) for installation when needed. Descriptive catalogue metadata is maintained in [config/optional-applications.json](config/optional-applications.json). [config/packages.list](config/packages.list) defines the core ISO packages, [config/post-index-packages.list](config/post-index-packages.list) lists packages installed after repository indexes are refreshed, and [config/download.list](config/download.list) lists apps downloaded in the background after installation to keep the ISO small.

![Paksa OS Center](docs/images/center.png)

### Paksa OS Center

Paksa OS Center is the desktop's human-readable control and status hub. The home page shows at a glance how the computer is doing: protection, speed, attacks and backup. The panel at the side shows how many things need attention on each page. **One search box at the top finds every setting and tool.** Type a word that you would use yourself, such as “dark mode”, “wifi password”, “excel” or “delete junk files”: typing mistakes are fine. Each result says in one sentence what it does and has the button that opens it or turns it on.

Its tabs cover:

- **Welcome:** whether anything needs attention, and shortcuts to common tasks and applications.
- **Security:** firewall, updates, AppArmor, Secure Boot, malware signatures, Guard status, safe DNS, phone access, USB controls, camera state, encryption and backup/restore status.
- **Speed:** power mode, memory pressure, disk space, startup time and startup applications.
- **Repair:** checks internet, printer, scanner, Bluetooth, sound, screen, battery, start-up, disk, speed and software, and puts a repair button next to each problem that it can repair: connect again, restart sound, turn a stopped printer on, start what did not start, finish an interrupted update, or clean up. Afterwards it checks that part again and says whether it helped.
- **Attacks:** recent Guard events, frozen programs awaiting a decision, and the ability to stop or allow a frozen process after reviewing the warning.

**Protect me** turns on the protections that are off, with one password. It first shows what each one does, so you can leave some out. “Block dangerous sites” starts unticked, because the Quad9 service then sees the names of the sites you visit. If a scan of Downloads finds harmful files, one button moves them to the Trash.

**First steps** opens at the first login and lists what a new computer needs: protections, a backup, and, if you like, a phone and accounts for children.

### Printer setup

Paksa includes CUPS, USB IPP support, network printer discovery and the desktop printer utilities. Device Doctor guides users through USB and network printer setup, recommends driverless IPP Everywhere/AirPrint where supported, opens the packaged printer setup application, and explains how to verify the result with a test page. Printer creation remains an explicit interactive action; Paksa does not silently fetch or run third-party drivers.

### Scanner setup

Device Doctor includes scanner discovery through SANE, distinguishes USB hardware visibility from a usable scanner backend, and guides users through USB and network scanner setup. It recommends driverless eSCL/AirScan when supported and opens Skanlite for an explicitly user-started preview and scan. Paksa does not access or upload scanned documents during diagnostics.

### Backup

Connect a USB drive, open **Backup** and choose a password. From then on your files are copied once a day whenever the drive is connected.

- **Older versions are kept** for up to two years, so a mistake or ransomware can't overwrite your only good copy. If most files change at once, Backup warns you and stops removing old versions for 60 days. The same goes after a serious Guard alert, and while Guard holds a suspicious program no backup runs.
- **The backup is encrypted.** You need the password on another computer, and nobody can recover it. Write it down.
- **Get files back** opens any day as a folder that you copy from.
- Unplug the drive when you don't need it. Malware that runs as you could damage a drive that stays connected.

Backup uses [restic](https://restic.net), so your files can also be restored without Paksa OS.

The Center is a diagnostic and guided-control interface. A green status is not proof that a computer is free from compromise.

### Paksa Guard: local endpoint protection

Paksa Guard is a system service implemented in `overlay/usr/libexec/@OS_ID@-guard`. It monitors selected local signals, including:

- Activity against planted decoy files intended to reveal ransomware-like bulk file modification.
- Shell processes whose standard input and output are connected to a non-local TCP socket.
- Programs running from selected unusual temporary or memory-backed locations.
- Changes to selected system persistence, authentication, administrator, SSH, package-source and user autostart locations.
- Repeated authentication failures and new administrator accounts.
- Firewall, AppArmor and automatic-update protections that were previously active and then become disabled.

For selected high-confidence events, Guard freezes the related process group using a stop signal. The user can review the event in Paksa OS Center and choose to stop the frozen process or allow it to continue. Guard does not claim to classify every malicious program, inspect every file, or automatically remediate every threat.

Events are written locally to a restricted event log with a per-line hash chain so later changes or removal can be detected by the log check. Events are also emitted to the system journal. The hash chain and local head checkpoint detect retained-chain changes and tail loss after checkpointing; they are not a remote immutable archive or a cryptographic signature. See the Guard documentation for retention and independently stored checkpoint checks.

Run the packaged verifier/checker as root when troubleshooting:

```bash
sudo /usr/libexec/paksa-guard --verify
sudo /usr/libexec/paksa-guard --check-log
```

The exact installed executable name follows `OS_ID`. The source path shown here is the default Paksa identity.

### Daily Jobs: small chores with a history

Daily Jobs is an optional user-session service. Every job is off by default and has its own switch. The same window has automations, reminders and history, live performance, a search for large files, and a check for each part of the computer that says in plain words what is wrong, with a button that repairs it where one is possible.

![Daily Jobs](docs/images/daily-jobs.png)

| Job | Behavior |
|---|---|
| Sort Downloads | Moves recognized, finished files into type-based folders after the selected age. It avoids overwriting existing names and records moves for undo. |
| Move old downloads to Trash | Moves files older than the chosen age to the desktop Trash, where they can be restored. |
| Make PDFs | Converts supported documents, spreadsheets, presentations and pictures placed in Documents/Make PDF. Conversion runs in a Bubblewrap-restricted environment with no network and limited file access; originals are retained. |
| Weekly report | Creates a DOCX summary of recent security findings, Guard events, installed updates, disk space and Daily Jobs activity. |
| Reminders | Displays one-time, daily, weekday or selected-weekday notifications. |
| Automations | The user's own rules: *when this happens, do that*. See below. |

#### Automations: when this happens, do that

Rules are made by choosing from lists, from a ready-made example, or in plain words, in Daily Jobs or by telling Paksa AI:

> *“When a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices by year.”*
> *“Every Friday at 17:00 back up my files.”* · *“When the battery is below 20%, save power.”*

- **When:** a time, a new file in a folder, a USB drive, joining a network (or one never used before), low battery, the charger, a nearly full disk, logging in.
- **Do:** check the file for viruses, move, copy, date or convert it to PDF, back up, sort Downloads, check the computer, open an app or folder, show a message, change power mode, colours or volume, lock the screen.
- **Safe by design:** a rule cannot hold commands or scripts, opens only apps that belong to the system, works only in the home folder (hidden folders are refused), never replaces a file, and moved files can be put back from History. Sentences are understood on the computer itself, without an AI service. Paksa AI shows the rule and asks before it creates one.

History is local and bounded. Sorting can be undone when the original and destination paths remain available. Trash items are restored through the desktop Trash. Daily Jobs does not silently overwrite files.

### PDF tools: sign, protect and search

For contracts, bank letters and forms, at home or at work. Open **PDF tools**, or right-click a PDF.

| Tool | What it does |
|---|---|
| Sign | Adds your digital signature. Create one yourself, or use a certificate file (`.p12`, `.pfx`) from your company or a certificate authority |
| Check signatures | Says in plain words who signed, whether the document was changed, and whether a known authority confirms the name |
| Protect with a password | Encrypts the PDF with AES-256 |
| Make text searchable | Recognises the text in scans and photos, on your own computer. Finds out by itself if it is English, Urdu, Arabic, Hindi or Russian; choose German, French, Spanish, Italian, Portuguese or Turkish yourself, unless it is the language of your computer. Urdu works in Naskh letters, not in Nastaliq or handwriting |
| Combine, Make smaller, Arrange pages | Joins PDFs, shrinks them for email, and moves, rotates or removes pages |

Each result is a new file, and nothing is sent anywhere. Files are opened locked in, without internet or your other files, because a PDF can be harmful.

### Paksa AI: assistance without unrestricted command execution

Paksa AI is a native Python/PyQt6 application. Its local mode can launch allowlisted apps, inspect selected system status, check available package updates without installing them, adjust supported desktop controls, toggle Wi-Fi/Bluetooth, lock the screen and perform guarded file operations.

**The private AI answers anything without an account, and nothing leaves the computer.** Click **Choose an AI** at the top of Paksa AI, choose the private AI and press Install. It suggests the size that suits the computer:

| Size | Download | Needs | Good for |
| --- | --- | --- | --- |
| Light | 1.3 GB | 6 GB of memory | Short texts and simple questions. Makes more mistakes |
| Standard | 2.7 GB | 8 GB, better 12 GB | Everyday questions, letters and summaries, in many languages |
| Strong | 5.7 GB | 16 GB and a fast processor | The best answers of the three |

- After the download it needs no internet. The AI engine runs locked in: it has no network at all and can't see your files, only what you type or attach.
- The model is used only if its fingerprint (SHA-256) is the one built into Paksa OS. A broken-off download goes on where it stopped.
- What you said to the private AI is never sent along if you later ask a cloud AI, and if the private AI is missing, Paksa AI never switches to a cloud by itself.
- For questions about Paksa OS itself, such as “How do I back up my files?”, the exact text from the built-in guide comes first, because small AIs can make up menus.
- It gives its memory back when it is not used. It can't see pictures, knows nothing about recent events, and like every AI it can be wrong: check what matters.
- For companies: `sudo python3 /usr/lib/paksa-ai/private_ai.py --install standard` installs it for everyone on a computer. It also works when company rules block online AI services. **Use a file** installs a model from a USB stick on computers without internet.

The engine is [llama.cpp](https://github.com/ggml-org/llama.cpp) from Ubuntu, and the models are Qwen 3.5 (Apache License 2.0), which are downloaded from Docker Hub and are not part of the ISO.

Its cloud mode is optional. Users can use the ChatGPT sign-in integration when eligible, or provide their own OpenAI API key. API usage is billed separately by OpenAI. No shared Paksa API key is embedded in the image.

**It looks for faults itself.** Ask “check my computer”, “why is my internet slow?”, “my printer doesn't work” or “am I hacked?”. Paksa AI checks internet, security, speed, disk, start-up, updates, sound, screen, battery, printer, Bluetooth and scanner on the computer, and answers in plain words what is wrong and what to do. This needs no account, only reads, and uses no AI service.

**Answers made on the computer stay there.** Check-ups, security alerts and found file names are never sent along when you later ask a cloud AI something. If you choose “analyze security alerts”, that question does send the alerts.

![Paksa AI](docs/images/paksa-ai.png)

**Talk with it, privately.** Speak a question and hear the answer, hands-free. It understands English very well, and many other languages, among them Urdu, with some mistakes. Speech is understood and spoken on the computer itself, by programs that are locked in without network. Nothing you say leaves the computer or is stored, and a voice alone can never approve a change.

**Speak to type, in any app.** Press Meta+H in a letter, an email or a web page and say what you want to write. The desktop asks once whether it may type for you.

**A clear, professional window.** The start page shows what to ask. The panel at the left has the tools and your earlier conversations, and the button at the top right always says who answers: this computer or an online service. It follows light mode, dark mode and large text.

Paksa AI supports:
- Multi-turn streamed text chat using the OpenAI Responses API.
- User-reviewed image, PDF, Office, OpenDocument, CSV and TSV context.
- Online voice of OpenAI, for those who choose it and have an API key.
- Work modes for spreadsheets, presentations, documents, coding, email and research.
- User-managed local memory notes and an optional local text-only conversation auto-save.
- Structured task planning and a local checklist.
- Approved desktop workflows built from allowlisted application launches.
- Explicitly approved screenshot and selected-window context.
- A read-only local security posture review.

It does not continuously monitor the clipboard, enumerate windows, read open documents in the background, or automate clicks inside other applications. See [Paksa AI integration](docs/CHATGPT-INTEGRATION.md) and the [Paksa AI wiki](https://paksaitsolutions.github.io/Paksa-OS/Paksa-AI).

### Safe banking

Open **Safe banking**, choose **Add a bank** once, and from then on open your bank from there.

- The bank opens in its own locked browser window: no add-ons, no saved passwords or history, and none of your files. Only the bank's own site opens, so a fake site from a message or a search can't take its place. Certificate warnings can't be skipped.
- It does not open while someone else could see or control the screen: a remote-control program such as AnyDesk, TeamViewer or RustDesk is running, or another app can see the screen, as in a video call or a screen recording. If that starts later, the bank's window is closed within seconds. This stops a common phone scam.
- It also waits if Guard has frozen a suspicious program and you have not decided about it yet.
- When you add a bank, addresses with look-alike letters are refused, and an address that is almost the same as a bank you already saved gives a warning.
- Statements that you download are kept in **Bank documents** inside your Documents folder.

Because nothing is remembered, some banks ask for a code at each login. If a page that belongs to your bank or card is blocked, add its site under **Change**. Safe banking lowers the risk, but can't protect a computer that an attacker already controls, and it only recognises remote-control programs that it knows.

### Family: a safe account for a child

Open **Family** and choose **Add a child**. A parent's password is needed for every change.

| Setting | What it does |
|---|---|
| Screen time | Hours a day, other hours on weekends, and a bedtime. The child is warned at 10 and 2 minutes, then the screen locks and programs stay open. A parent can give 15, 30 or 60 minutes more |
| Web | Blocks adult and harmful sites, or allows only the sites you choose. Google, Bing and YouTube use their safe mode |
| Apps | System app installation requires administrator approval; optional mount restrictions block direct execution from selected writable folders, not all ways of running code |

The child can always see their own rules. Nothing is reported to anyone, and sites that were visited are not recorded. The filter blocks most unsuitable sites, not all, and works only on this computer. Site names are looked up at Cloudflare's family service. A child who starts the computer from a USB stick gets around everything, so set a firmware password and encrypt the disk.

### Company logins (Active Directory)

Open **Company login**, enter the domain and an account that may add computers. Staff then choose **Other…** on the login screen and log in as `name@domain`. `LoginGroups`, `AdminGroup` and `OfflineLoginDays` in the policy file set who can log in, who can administer the computer, and how long people can work without a connection. Without `LoginGroups`, the login rules in the domain's group policies apply. Tested with a Samba Active Directory server, not yet with Windows Server or Microsoft Entra ID.

### Company console

Open **Company console** on a computer of the IT department that is always on, and choose **Open the console**. **Add computers** makes a connection code; paste it into **Company console** on each computer, or run `sudo /usr/libexec/paksa-console --connect < code.txt`. Then accept the computers.

- Shows which computers have an alert from Guard, a protection that is off, waiting updates, no disk encryption or no recent report. The list can be saved as a spreadsheet.
- Sets the company policy below for each group of computers.
- Cuts a computer off from the network, except for the console, and connects it again. Also installs updates and locks screens.
- Computers report their name, protections, updates, disk space and Guard's alerts. They don't report files, websites, messages or who is logged in, and people can see in Paksa OS Center that the company looks after their computer.

Computers only make outgoing connections, accept only the console whose certificate was in the code, and follow only orders signed for them. The signing key is encrypted with a passphrase that is asked for each order. There is deliberately no way to run commands or read files on a computer. An administrator of a computer can end its connection.

### Company policy controls

An administrator can create a root-owned `/etc/paksa/policy.conf` based on [policy.example.conf](overlay/usr/share/@OS_ID@/policy.example.conf). Supported policy settings include:

- Strict security rules after the CIS Benchmark (`SecurityLevel = strict`), for passwords, logins and the network. Our own check with OpenSCAP: 354 checks of level 1 met and 13 not, each [with the reason](https://paksaitsolutions.github.io/Paksa-OS/Paksa-Guard-and-Company-Controls#security-rules-after-the-cis-benchmark). This is not a certificate from CIS.
- USB storage allow, read-only or block.
- Blocking new USB devices while the screen is locked.
- Camera off.
- Blocking named websites and supported online AI service domains.
- Enforcing a screen-lock timeout.
- Forwarding selected security or all journal events to a company log server using syslog over TLS (RFC 5425), with optional client certificate authentication.

Validate a policy file before applying it:

```bash
sudo /usr/libexec/paksa-policy --check /path/to/policy.conf
```

A policy file with a validation error is not applied; the previously applied settings remain. These controls are local host policy mechanisms, not a full identity-management or device-compliance platform. Network-level domain blocking should also be enforced at the company's DNS, proxy or firewall layer.

## Security and privacy principles

- **No Paksa telemetry by default:** the project does not add a general Paksa analytics/telemetry service. If an administrator configures company log forwarding, selected journal events are sent to that configured destination. A computer that an administrator connects to a company console reports its state to that console only.
- **Local-first operation:** supported local AI commands and Guard monitoring operate on the device.
- **Explicit cloud sharing:** text and approved attachments are sent to the selected OpenAI service only when the user submits a cloud request.
- **No arbitrary shell interface in Paksa AI:** local actions use explicit handlers and allowlists.
- **Review before action:** supported AI state changes require a one-time user approval; Daily Jobs are individually opt-in.
- **Scoped update trust:** the Paksa APT source is pinned to `paksa-desktop`.
- **Defense in depth:** firewall, AppArmor, system hardening, safer browsing defaults, login lockout, Secure Boot support and package verification are complementary controls, not guarantees.

## System requirements

| | Minimum (project README) | Recommended for evaluation |
|---|---:|---:|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB | 4 GB or more |
| Storage | 20 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI |

Older and smaller computers get a lighter desktop by themselves: with up to 4 GB of memory or two processor cores, see-through blur is off and animations are shorter. You can change both in System Settings. On every computer, unused memory is compressed instead of written to a slow disk, the desktop keeps its own share of memory and goes first when the processor is busy, updates work quietly in the background, and if memory really runs out, one app is closed instead of the whole computer hanging. With 2 GB, open only a few apps and browser tabs at a time.

For video editing, use at least 8 GB RAM. Real hardware compatibility depends on the device and its firmware/drivers. Start with a VM profile of 4 GB RAM, 4 vCPUs and a 40 GB virtual disk.

## Get and verify an ISO

### Download

1. Open the [latest release](https://github.com/paksaitsolutions/Paksa-OS/releases/latest).
2. Download the file that ends in `.iso` and check it as the release describes.

If a release only shows "Source code", it was made by hand without an ISO. Choose another one.

### What downloads after installation

The ISO has everything to start, protect and install the system, with Firefox and LibreOffice. It leaves out other apps so that it stays under 2 GB: mail, the password manager, the engines of the private AI and the private voice, reading the text in scans, media players, more video formats, more printers, and more languages for spell checking, scans and typing. The list is [config/download.list](https://github.com/paksaitsolutions/Paksa-OS/blob/main/config/download.list).

- **With or without internet:** the installer finishes using the apps on the ISO. Additional apps are downloaded from Ubuntu's signed archive by a low-priority background service after the first start, but not over a metered connection. To start it yourself, choose **Download now** in Paksa OS Center. If you need the private AI or the private voice before that, its **Install** button brings its engine along.

### Performance and responsiveness

Paksa OS prioritizes a usable desktop before extra downloads, keeps existing protections enabled, and provides quick access to files, settings and performance from Center. For reproducible comparisons, see [performance testing](docs/PERFORMANCE.md). No universal speed claim is made without measurements on equivalent hardware.

### Build with GitHub Actions

1. Open [Actions → Build ISO](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/build.yml).
2. Select **Run workflow** on the branch/commit you intend to test.
3. After a successful run on `main`, the ISO is on the Releases page. Untick the release option for a private test build.
4. The whole ISO is also stored with the run as the `iso` artifact for 90 days. Downloading it needs a GitHub account.

Verify build provenance with the GitHub CLI:

```bash
gh attestation verify paksa-1.0-amd64.iso --repo paksaitsolutions/Paksa-OS
```

Use the exact filename produced by the workflow. Verify the checksum separately:

```bash
sha256sum -c paksa-1.0-amd64.iso.sha256
```

After installing, follow the [test checklist](https://paksaitsolutions.github.io/Paksa-OS/Test-on-a-Real-Computer) and tell us how it went.

## Build from source

The documented build host is Ubuntu 24.04 or newer, with at least 30 GB free space and internet access.

```bash
git clone https://github.com/paksaitsolutions/Paksa-OS.git
cd Paksa-OS
scripts/check.sh
sudo ./build.sh
```

The ISO and SHA-256 checksum are written to `output/`. For faster development compression:

```bash
sudo FAST=1 ./build.sh
```

Build only the Paksa Debian packages, without root:

```bash
scripts/package.sh
```

Test the ISO with QEMU/OVMF:

```bash
./run-vm.sh
```

Test a separate temporary BIOS or UEFI VM with networking disabled:

```bash
./run-vm.sh --bios --fresh --offline
./run-vm.sh --uefi --fresh --offline
```

The default UEFI test disk is retained; use `--installed` with the matching
firmware to boot a previously installed disposable persistent test disk
without the ISO. The launcher checks the ISO checksum before attaching it.
See [Release candidate and hardware validation](docs/RELEASE-CANDIDATE.md)
for exact-artifact evidence, VM capture review and physical hardware tests.

Do not test system-wide package installation on a production workstation. Use a disposable VM.

## How the system is assembled

| Stage | Script | Responsibility |
|---|---|---|
| Bootstrap | `scripts/10-bootstrap.sh` | Creates the Ubuntu base filesystem. |
| Packages | `scripts/20-packages.sh` | Installs the curated package manifest. |
| Browser | `scripts/25-browser.sh` | Adds Mozilla's signed repository, refreshes all configured indexes and installs Firefox with source pinning. |
| Customization | `scripts/30-customize.sh` | Builds/installs Paksa packages and post-index packages, applies identity and system configuration, enables core services and prepares initramfs. |
| ISO | `scripts/40-iso.sh` | Creates the compressed live filesystem and hybrid BIOS/UEFI ISO. |

The project packages separate persistent desktop integration from live installer configuration:

- `paksa-desktop`: desktop branding, Center, AI, Guard, Daily Jobs, policy and system integration.
- `paksa-installer`: Calamares and live-session integration; removed after installation.

## Repository map

```text
.github/workflows/  CI checks, AI validation, ISO build, signed updates and website deploy
branding/           Logo, wallpaper, installer and boot artwork generation
config/             OS identity, package manifest and public update-signing key
docs/               Integration/maintainer guides and screenshots
overlay/            Files installed into the target operating system
packaging/          Debian package lifecycle and theme setup
scripts/            Bootstrap, package, customization, ISO, validation and publishing
wiki-pages/         Markdown source for the Paksa OS documentation website
README.md           Project overview and developer entry point
```

## Documentation

The project website is built automatically from `wiki-pages/*.md` and published through GitHub Pages:

- [Paksa OS Documentation](https://paksaitsolutions.github.io/Paksa-OS/)
- [Paksa Guard and Company Controls](https://paksaitsolutions.github.io/Paksa-OS/Paksa-Guard-and-Company-Controls)
- [Daily Jobs](https://paksaitsolutions.github.io/Paksa-OS/Daily-Jobs)
- [Paksa AI](https://paksaitsolutions.github.io/Paksa-OS/Paksa-AI)
- [Update publishing guide](docs/UPDATES.md)
- [ChatGPT integration guide](docs/CHATGPT-INTEGRATION.md)

## Contributing and security reports

Bug reports, ideas and pull requests are welcome. Run `scripts/check.sh` before proposing a change and test the resulting ISO in a disposable VM. Read [CONTRIBUTING.md](CONTRIBUTING.md).

Do not publish exploitable vulnerabilities in public issues. Follow [SECURITY.md](SECURITY.md) and use GitHub's private vulnerability reporting.

## License and project identity

The repository's build scripts, configuration and artwork are licensed under [GNU GPL v3.0](LICENSE). Software included in the ISO retains its own license.

Paksa OS is an independent project by Paksa IT Solutions. It is not affiliated with or endorsed by Canonical, KDE, Mozilla or OpenAI. Ubuntu is a trademark of Canonical Ltd.; other names belong to their respective owners.

### Local Paksa Guard incident report

Ask Paksa AI **"incident report"**, **"review security incident"** or **"show security incident report"** for a local chronological summary of the personal Guard alert feed. It reports the available observation window, severity totals, repeated alert titles and individual event details, including recorded frozen-process counts and user decisions. The timeline is chronological but does not infer causality or claim that a compromise is confirmed. It is limited to the current user's feed (up to 50 events) and does not stop, resume or otherwise control processes.

The report also adds conservative, rule-based triage guidance for recognized Guard alert families (for example, possible ransomware, remote command sessions, password guessing, unexpected account changes and disabled protections). Guidance is advisory, asks the user to verify the event, and never executes containment or configuration changes.

Paksa AI also performs a fail-closed structural check of the personal Guard feed before displaying or analyzing it: safe ownership/permissions, file type and size, event schema, increasing event IDs, frozen-process evidence and recorded decisions. Malformed or inconsistent feeds are rejected rather than silently summarized. This is not cryptographic verification: the per-user feed is a filtered projection and cannot prove integrity of the global hash-linked log. Only Guard's privileged `--check-log` verifier can check that complete chain; Paksa AI does not invoke it or read the privileged log.

### Scheduled Guard log-integrity check

Paksa Guard now runs a restricted, read-only log-link check automatically 10 minutes after boot and approximately hourly. It publishes a small root-owned, world-readable status record (`/var/lib/paksa-guard/log-integrity.json`) for Paksa AI and other read-only interfaces. Paksa AI reads this record without running `sudo`, `pkexec`, shell commands or privileged services; use **review guard integrity** to inspect it. Results are marked unavailable or stale when no recent status exists, and a detected mismatch is shown as a warning. A consistent result means only that the internal event hash links and event structure checked out: the final event has no independent trusted checksum, so a final-record edit or tail truncation cannot be ruled out. This is not a tamper-proof audit log.

Independent Guard anchoring now has a protocol specification, a preview standalone collector in `services/paksa-log-collector/`, and an optional endpoint sender in `overlay/usr/libexec/@OS_ID@-guard-anchor`. The sender is packaged with a sandboxed oneshot service and timer template but is not enabled by default. When explicitly provisioned, it submits Guard-only event batches over mTLS, verifies signed receipts against an administrator-pinned Ed25519 public key and key ID, binds the previous receipt to the local event chain, and stores the receipt atomically. The offline receipt verifier and Paksa AI read-only status projection are now included. The verifier checks the stored Ed25519 receipt against the complete local Guard event chain through the acknowledged event and reports anchored, pending, stale, mismatch, error or unavailable. Its service and timer are optional and not enabled by default. End-to-end mTLS deployment tests and key rotation/revocation procedures remain outstanding. Existing company syslog forwarding remains separate and does not provide signed checkpoints. See [Guard remote log anchoring](docs/GUARD-REMOTE-ANCHORING.md) and the [collector deployment guide](services/paksa-log-collector/README.md).


### USB hardware diagnostics

Hardware Diagnostics reports connected USB device identities, interface classes and bound-driver status. Candidate kernel modules are informational only. Paksa does not load drivers, change device permissions or install firmware automatically.


### Bluetooth pairing and connection

Device Doctor includes a Bluetooth Connection Assistant for adapter/service/radio diagnostics and guided pairing through KDE Bluetooth Settings. Users verify the device identity and any PIN/passkey themselves. Paksa does not pair, trust or connect Bluetooth devices unattended.


### Wi-Fi signal diagnostics

Paksa Network Diagnostics reports current Wi-Fi signal strength, frequency and transmit bitrate when available, with guidance for weak links. No nearby-network scan or saved Wi-Fi credential access is performed.


### Network fault isolation

The Connectivity Assistant combines adapter state, Wi-Fi radio/link quality, global IP assignment, default route, DNS and verified TLS into a prioritized likely-cause diagnosis. It recommends targeted recovery without blindly resetting network settings or changing VPN/firewall/DNS policy.


### Printer queue troubleshooting

Device Doctor classifies common CUPS queue reasons (paper jam, paper/cover/consumables, unreachable printer and print pipeline errors) and suggests targeted recovery while preserving queued jobs and avoiding untrusted driver execution.


### Audio troubleshooting

Audio Diagnostics isolates common PipeWire/WirePlumber, missing output/input, default-device, mute/volume and Bluetooth audio-routing issues. The optional service restart is user-confirmed and scoped to the current user session; no audio content is captured.


### Display and graphics troubleshooting

Display Diagnostics identifies connected/disabled monitor outputs, current resolution and refresh rate, and graphics-controller driver binding through KDE/X11 and PCI metadata. It provides targeted cable, dock, monitor and signed-driver guidance without changing display or driver settings.


### Boot and startup troubleshooting

Startup Diagnostics checks failed system/user services, systemd boot timing, slow startup units, filesystem mount-table validation, common GRUB/systemd-boot assets and desktop autostart entries. It provides targeted next steps without restarting services or modifying boot, mount or EFI configuration.


### Battery and power diagnostics

A read-only battery and power utility reports current charge, estimated capacity health, charge cycles, adapter state and power-profile information, with practical guidance for common charging and runtime problems. It does not alter firmware or power policy.


### Software and package diagnostics

Daily Jobs includes read-only dpkg and APT dependency checks plus a no-download simulated repair summary. Package changes remain under KDE Discover and the existing Ubuntu package-management and administrator-approval controls.
