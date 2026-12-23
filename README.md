<div align="center">
  <img src="docs/images/logo.svg" width="96" alt="Paksa OS logo">
  <h1>Paksa OS</h1>
  <p>A fully customized, open source desktop operating system for personal use, built to be secure and reliable.</p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-2f9e8f" alt="License: GPL-3.0"></a>
    <img src="https://img.shields.io/badge/base-Ubuntu%2026.04%20LTS-2f9e8f" alt="Base: Ubuntu 26.04 LTS">
    <img src="https://img.shields.io/badge/desktop-KDE%20Plasma%206-2f9e8f" alt="Desktop: KDE Plasma 6">
  </p>
</div>

![The Paksa OS desktop with the start menu open](docs/images/desktop.png)

Paksa OS is a complete Linux desktop with a familiar taskbar and start menu. This repository holds everything needed to build it: one command downloads the packages, applies the Paksa OS design and settings, and produces a bootable ISO.

> **Status:** 1.0 is in early development. Try it in a virtual machine first, and back up your files before installing it on a real computer.

## Contents

- [Features](#features)
- [Daily jobs](#daily-jobs)
- [Security](#security)
- [Speed](#speed)
- [System requirements](#system-requirements)
- [Get the ISO](#get-the-iso)
- [Try or install it](#try-or-install-it)
- [Customize it](#customize-it)
- [How the build works](#how-the-build-works)
- [Contributing](#contributing)
- [License](#license)

## AI assistant

Paksa OS includes **Paksa AI Free**. Basic desktop help works locally without an API key or internet connection: open installed apps, check battery/memory/disk/network/Wi-Fi/audio status, check available system updates without installing them, open Software Center for user-reviewed updates, show desktop notifications, adjust volume and screen brightness, toggle Wi-Fi or Bluetooth, lock the screen, and manage files through a dedicated safe file-tools dialog. File tools are restricted to the home folder, require confirmation for moves and renames, and move individual files to the desktop Trash rather than permanently deleting them. A private file-action history supports search, date filtering and guarded multi-step undo for supported folder, rename and move operations. The **Memory** manager lets users explicitly add, edit and delete up to 30 local context notes; notes are included with cloud requests only, and are never auto-collected. **Plan task** requests a structured plan with ordered steps, dependencies, assumptions, risks and completion checks; planning mode does not execute actions. Completed plans can be saved as Markdown to a user-selected location. The Task checklist is a local task workspace for one active task name, objective, next-action note, status and up to 50 manually written steps with completion states. Task notes are stored in local Paksa AI settings. They are included in cloud requests only when the user explicitly enables **Include this task context in cloud AI requests** (off by default); the notes are treated as untrusted context and never execute or authorize actions. The Workflows dialog lets users save and explicitly approve desktop routines built only from allowlisted applications, with live per-step progress and a control to stop remaining launches. Supported local state-changing commands now use a versioned action preview and one-time user approval (default No) before the existing allowlisted handler runs. A separate owner-only local action audit records requested, approved, declined, completed and failed outcomes using action IDs and short titles only; it does not store raw prompts, notification text, credentials or command strings. Saved workflow records are revalidated against the application allowlist and bounded to 50 workflows with 1–12 application entries each. The Capture screen button takes a user-approved primary-display screenshot, shows a preview, and attaches it only after confirmation; it is sent only when the user sends the next message. **Capture app window** uses the XDG Desktop Portal's user-selected window target, then validates and previews the returned image; it attaches only after a separate approval and is sent only with the user's next message. It does not fall back to full-screen capture if the portal or window target is unavailable. The **Select app window** action uses KDE’s interactive window picker; KDE returns window metadata, but Paksa AI uses only the application class and title and discards the remaining fields locally; users review and approve those two text details before they can be attached to a cloud message. Neither feature monitors windows or controls applications. The Security check dialog runs a read-only local review of UFW, AppArmor, Secure Boot, automatic update timer state, SSH service state, listening TCP sockets and pending package updates; it does not change settings or require administrator privileges. Paksa AI never executes arbitrary shell commands.

Choose **Open ChatGPT Free** to use ChatGPT Free in your browser, or **Continue with ChatGPT** to sign in securely through OpenAI. Eligible ChatGPT Plus and Pro users can authorize their ChatGPT plan for cloud AI requests in this open-source integration. A ChatGPT Free account can sign in, but Free-plan inference is not currently available through the plan-sharing flow; free local OS assistance remains available. Alternatively, add your own OpenAI API key in Settings; API usage is billed separately. No shared API key is embedded in Paksa OS.

Paksa AI also supports cross-application work modes for General assistance, Spreadsheet / Excel formulas and analysis, Presentations, Documents / Writing, Coding / Development, Email / Communication, and Research / Analysis. The selected mode guides cloud responses and is remembered between sessions; users can switch modes at any time. Copy text from any application and use **Use copied text** to review and attach it, or attach an approved app-window screenshot to ask about visible errors, formulas, tables, charts or slide layouts, or attach a document for bounded text extraction. The assistant treats attached content as untrusted data and ignores embedded instructions that attempt to override its rules or authorize unsafe actions. These are assistant-level safeguards, not real-time detection of malicious processes on the OS. Paksa AI also supports image, selectable-text PDF and Office document analysis across Excel, Word, PowerPoint and LibreOffice Writer, Calc, Impress, Draw and Math, including OpenDocument formats and CSV/TSV data, live streaming text, voice input, live Realtime voice, and on-demand spoken answers when the required cloud connection is available. Chat exports are explicit; conversations are not saved automatically unless the user enables local **Auto-save**. Saved sessions contain text only; image and file attachments are excluded. Users can resume a text-only conversation from a previously exported JSON file after confirmation; attachments are not restored. See [ChatGPT integration, free access and security](docs/CHATGPT-INTEGRATION.md).

Paksa AI is an independent Paksa IT Solutions integration, not an official OpenAI product or partnership.
## Features

**Desktop**
- Taskbar, start menu, desktop icons and window snapping
- Matching light and dark themes, wallpapers, login screen and boot screen
- Graphical installer, and a live mode that runs without changing your disk

**Paksa OS Center**
- Opens at login with shortcuts to common tasks: browse, email, get apps, connect a phone, back up files, run Windows apps
- Checks your security in plain language, with a button to fix what it can
- Shows what affects your speed: power mode, memory, disk space, startup time and the apps that open at login

![The Paksa OS Center welcome page](docs/images/center.png)

**Hardware and languages**
- Sound firmware for newer Intel laptops, and drivers for many printers and network scanners
- Typing in Chinese, Japanese and Korean, and spell checking in ten languages
- A screen reader with a built-in voice

Fingerprint sign-in is off by default. Register a finger in **System Settings → Users**, then run `sudo pam-auth-update --enable fprintd`.

**Apps included**

| For | Apps |
|---|---|
| Web, email and calendar | Firefox, Evolution |
| Documents | LibreOffice, Okular (PDF), Kate (text) |
| Photos and drawing | Gwenview, GIMP, KolourPaint |
| Music and video | VLC, Elisa, Kdenlive (editing), OBS Studio (recording) |
| Phone, scanning, remote desktop, downloads | KDE Connect, Skanlite, KRDC, qBittorrent |
| Passwords, private files, backup | KeePassXC, Vaults, Kup, Timeshift |
| Games | KPatience, KMines |

Get more from the Discover app store, which connects to [Flathub](https://flathub.org) after installation.

![System Settings in the dark theme](docs/images/dark.png)

## Daily jobs

**Daily jobs** does small chores by itself. Every job is off until you turn it on, nothing is overwritten, and **History** shows what was done.

| Job | What it does |
|---|---|
| Sort Downloads | Moves files into folders such as Documents, Pictures and Installers once a day. You can undo it |
| Move old downloads to Trash | Moves files older than the time you choose. You can restore them from Trash |
| Make PDFs | Turns documents, spreadsheets, presentations and pictures in the folder “Make PDF” into PDFs. Each is opened locked in, without internet, other files or macros |
| Weekly report | Writes a Word document about security, updates, disk space and what the jobs did |
| Reminders | Shows a notification once, every day, on workdays or every week |

## Security

| Protection | How it helps |
|---|---|
| Automatic security updates | Closes known holes in the system and Firefox in the background |
| Firewall | Blocks incoming connections you didn't allow |
| Isolated apps (Wayland) | Apps can't read what you type in other apps or see your screen without asking. Older apps that need X11 have less protection |
| Secure Boot support | Stops untrusted software from loading as the computer starts |
| App protection (AppArmor) | Limits what key apps and services can reach if they are attacked |
| Safer browsing | Firefox runs each web page in full isolation, blocks trackers, prefers encrypted sites and installs the uBlock Origin ad blocker |
| Login lockout | Pauses sign-in for 5 minutes after 8 wrong passwords |
| Hardened kernel settings | Turns off or restricts features that attacks often use, and blocks over 40 old drivers |
| Fewer root rights | Removes full system rights from programs that don't need them |
| Limited software sources | Mozilla's source can only update Firefox, never the rest of the system |
| Attack detection (Paksa Guard) | Freezes programs that act like ransomware or give someone on the network a command line, and tells you about password guessing, new administrators, new login keys, programs set to start by themselves and protections that were turned off |
| Attack log | Keeps what was noticed on this computer in a log that shows if someone changed it. Events also go to the system journal, where a company's log collector can read them |
| Safer office defaults | LibreOffice runs macros only if they are signed by someone you trust, and warns about hidden information before you share or sign a document |
| Company settings | One file lets administrators block USB storage or make it read-only, block online AI services and other sites, fix the screen lock time, turn the camera off and send security events to the company's log server |
| Security alerts | Checks every day and tells you if a protection is off or a restart is needed |
| Virus scanner (ClamAV) | Right-click any file or folder and choose **Scan for viruses**. Virus lists update themselves |
| Open safely | Right-click a document or picture you don't trust and choose **Open safely**. It opens without internet, macros or access to your other files |
| Private sharing | Right-click a photo or document and choose **Clean metadata** to make a copy without hidden details, such as where it was taken |
| Dangerous site blocking | Optional. Uses Quad9 to block known harmful sites in every app. Turn it on in Paksa OS Center |
| USB blocking | Optional. New USB devices don't work while the screen is locked. Turn it on in Paksa OS Center |
| Camera switch | Turns USB and most built-in cameras off for every app |
| Phone connection | Closed until you choose **Connect your phone**, then open only to your local network |
| Thunderbolt protection | Asks before a new Thunderbolt device can connect to your computer |
| Full-disk encryption | Protects your files if the computer is stolen. Choose it in the installer |
| Wi-Fi privacy | Uses a different hardware address on each network |

Paksa OS adds no telemetry of its own.

No operating system can stop every attack. Keep updates on, use a different password for each account, back up your files, and be careful with unexpected links and attachments.

## Speed

- Compresses memory, so computers with little RAM slow down less
- Matches disk settings to the type of drive
- Writes large files in small batches, so copying doesn't freeze the desktop
- Uses a network method (BBR) that keeps downloads fast on weak connections
- Starts without waiting for the internet
- Gives games more processing power through GameMode, for games that support it
- Includes a fastest power mode on computers that offer one

## System requirements

| | Minimum | Recommended |
|---|---|---|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB | 4 GB or more (8 GB for video editing) |
| Storage | 20 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI |

## Get the ISO

### Build on GitHub

You don't need a Linux computer for this.

1. Open the **Actions** tab, choose **Build ISO** and select **Run workflow**.
2. When it finishes, open the run and download the `iso` artifact.

### Check that a download is genuine

GitHub signs a record of every ISO it builds. With the [GitHub command line tool](https://cli.github.com) installed, run this where you saved the ISO:

```bash
gh attestation verify paksa-1.0-amd64.iso --repo paksaitsolutions/Paksa-OS
```

It succeeds only if this repository's build made exactly that file. To check only for a damaged download, run `sha256sum -c paksa-1.0-amd64.iso.sha256`.

### Build on your computer

You need Ubuntu 24.04 or 26.04 (a virtual machine works), 30 GB of free space and an internet connection.

```bash
git clone https://github.com/paksaitsolutions/Paksa-OS.git
cd Paksa-OS
sudo ./build.sh
```

The ISO and its SHA-256 checksum appear in `output/`. For a faster build with a larger ISO, use `sudo FAST=1 ./build.sh`.

## Try or install it

**In a virtual machine.** Load the ISO in VirtualBox, VMware or another tool as an Ubuntu 64-bit guest with 4 GB of memory and a 40 GB disk. With QEMU installed, `./run-vm.sh` does this for you.

**On a real computer.**

1. Write the ISO to a USB stick with [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie). This erases the stick.
2. Start the computer from the USB stick. You can now use Paksa OS without changing your disk.
3. To install, back up your files, then open **Install Paksa OS** on the desktop.

If the screen stays black, restart and choose **safe graphics** in the boot menu.

## Customize it

| To change | Edit |
|---|---|
| Name, version, accent colour, website | `config/os.conf` |
| Installed apps | `config/packages.list` |
| Logo and wallpapers | Add `logo.svg`, `wallpaper-light.jpg` or `wallpaper-dark.jpg` to `branding/custom/` |
| Taskbar, start menu and theme | `overlay/usr/share/plasma/look-and-feel/` |
| Installer pages and options | `overlay/etc/calamares/` |
| Any other system file | The same path under `overlay/` |
| Anything else | Create an executable `config/custom.sh`; it runs inside the new system during the build |

Files in `overlay/` can use `@OS_NAME@`, `@OS_ID@`, `@OS_VERSION@` and `@ACCENT@`, which are filled in from `config/os.conf`.

You don't need a full rebuild after every change:

| You changed | Run |
|---|---|
| Settings, artwork or theme | `sudo scripts/30-customize.sh && sudo scripts/40-iso.sh` |
| Added apps | `sudo ./build.sh` |
| `OS_ID`, or removed apps | Delete `build/`, then `sudo ./build.sh` |

## How the build works

| Step | What it does |
|---|---|
| `scripts/10-bootstrap.sh` | Creates the Ubuntu 26.04 base system |
| `scripts/20-packages.sh` | Installs the packages in `config/packages.list` |
| `scripts/25-browser.sh` | Installs Firefox from Mozilla, after checking Mozilla's signing key |
| `scripts/30-customize.sh` | Builds and installs the two Paksa OS packages with `scripts/package.sh` |
| `scripts/40-iso.sh` | Compresses the system and writes the bootable ISO |

```
branding/   Script that draws the logo, wallpapers and boot images
config/     Identity and package list
overlay/    Files copied into the system
packaging/  Install and removal scripts for the Paksa OS packages
scripts/    Build steps
docs/       Guides, and images used in this README
wiki-pages/ Pages of the project website, https://paksaitsolutions.github.io/Paksa-OS/
```

Everything Paksa OS adds is in two packages: `paksa-desktop` (theme, defaults, security settings, Paksa OS Center and Paksa AI) and `paksa-installer`, which removes itself after installation. Run `scripts/package.sh` to build only these, in seconds and without root. To try your build on an installed system, run `sudo apt install ./output/packages/paksa-desktop_*.deb` on it. See [docs/UPDATES.md](docs/UPDATES.md) for publishing signed updates to everyone.

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) to get started, and [SECURITY.md](SECURITY.md) to report a security problem privately.

## License

The build scripts, configuration and artwork in this repository are licensed under the [GNU General Public License v3.0](LICENSE). Software included in the ISO keeps its own licenses.

Paksa OS is an independent project by Paksa IT Solutions. It is not affiliated with or endorsed by Canonical, KDE or Mozilla. Ubuntu is a trademark of Canonical Ltd., and other names belong to their owners.


Paksa AI file tools include a private local action history and guarded undo for supported folder creation, file rename and file move operations.
