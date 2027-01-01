<div align="center">
  <a href="https://paksaitsolutions.github.io/Paksa-OS/"><img src="docs/images/logo.svg" width="96" alt=""></a>
  <h1>Paksa OS</h1>
  <p><strong>A free desktop system that looks after you, for home and business.</strong></p>
  <p>It notices attacks and asks you what to do, takes over daily chores,<br>and has an AI that works on your own computer.</p>
  <p>
    <a href="https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/check.yml"><img src="https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/check.yml/badge.svg?branch=main" alt="Checks"></a>
    <a href="https://github.com/paksaitsolutions/Paksa-OS/releases/latest"><img src="https://img.shields.io/github/v/release/paksaitsolutions/Paksa-OS?label=release&color=14766a" alt="Latest release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-14766a" alt="License: GPL-3.0"></a>
    <img src="https://img.shields.io/badge/base-Ubuntu%2026.04%20LTS-14766a" alt="Based on Ubuntu 26.04 LTS">
    <img src="https://img.shields.io/badge/desktop-KDE%20Plasma-14766a" alt="Desktop: KDE Plasma">
  </p>
  <p>
    <b><a href="https://paksaitsolutions.github.io/Paksa-OS/Download-and-Verify">Download</a></b> ·
    <a href="https://paksaitsolutions.github.io/Paksa-OS/">Website</a> ·
    <a href="https://paksaitsolutions.github.io/Paksa-OS/Guides">Guides</a> ·
    <a href="https://paksaitsolutions.github.io/Paksa-OS/Screenshots">Screenshots</a> ·
    <a href="https://paksaitsolutions.github.io/Paksa-OS/Business">For business</a> ·
    <a href="CONTRIBUTING.md">Take part</a>
  </p>
</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/desktop-dark.webp">
  <img src="docs/images/desktop-light.webp" alt="The Paksa OS desktop with its start menu open">
</picture>

> [!IMPORTANT]
> **Paksa OS is in active development.** It is tested in virtual machines, but not yet on many real computers. Try it from a USB stick or in a virtual machine first, and back up your files before you install it.

**Contents:** [What it does](#what-it-does) · [Security](#security) · [Try it](#try-it) · [Build it](#build-it) · [How it is made](#how-it-is-made) · [Current limits](#current-limits) · [Take part](#take-part) · [License](#license)

## What it does

| | |
|---|---|
| **[Paksa Guard](https://paksaitsolutions.github.io/Paksa-OS/Paksa-Guard)** | Watches for signs of an attack, such as ransomware or a command line that is controlled from outside. It freezes the program, explains in plain words what happened, and you decide |
| **[Paksa AI](https://paksaitsolutions.github.io/Paksa-OS/Paksa-AI)** | A private AI that runs on your computer, without an account or internet. It also repairs common problems and asks before it changes anything. ChatGPT is possible if you choose it |
| **[Speak to type](https://paksaitsolutions.github.io/Paksa-OS/Paksa-AI#speak-to-type-in-any-app)** | Press Windows key + H in any app. What you say is understood on the computer itself |
| **[Daily Jobs](https://paksaitsolutions.github.io/Paksa-OS/Daily-Jobs)** | Describe a chore in your own words: “When a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices by year”. Everything is off until you switch it on |
| **[Paksa OS Center](https://paksaitsolutions.github.io/Paksa-OS/Desktop-and-Applications#paksa-os-center)** | One window for security, speed and repair, with a search box that finds every setting |
| **[Safe Banking](https://paksaitsolutions.github.io/Paksa-OS/Safe-Banking)** | Opens your bank in a locked window, and closes it when someone could see or control your screen |
| **[Office and PDF](https://paksaitsolutions.github.io/Paksa-OS/Office-and-PDF)** | LibreOffice for Word, Excel and PowerPoint files. Sign, check, protect, combine and search PDFs without uploading them |
| **[Family](https://paksaitsolutions.github.io/Paksa-OS/Family)** | Screen time and a safe web for children, without recording what they visit |
| **[Backup](https://paksaitsolutions.github.io/Paksa-OS/Backup)** | Encrypted and daily, with older versions of every file |
| **[Check and Repair](https://paksaitsolutions.github.io/Paksa-OS/Check-and-Repair)** | Finds out why the internet, sound, printer or another part doesn't work, with a button to repair what it can |
| **[For companies](https://paksaitsolutions.github.io/Paksa-OS/Company-Controls)** | Company logins, one console for all computers, policies, strict rules after the CIS Benchmark, and logs to your own server |

It looks familiar if you know Windows, and it switches to a lighter desktop by itself on older computers.

<table>
  <tr>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/center-dark.webp"><img src="docs/images/center-light.webp" alt="Paksa OS Center"></picture></td>
    <td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/paksa-ai-dark.webp"><img src="docs/images/paksa-ai-light.webp" alt="Paksa AI"></picture></td>
  </tr>
  <tr>
    <td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/automations-dark.webp"><img src="docs/images/automations-light.webp" alt="Automations in Daily Jobs"></picture></td>
    <td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/security-dark.webp"><img src="docs/images/security-light.webp" alt="The security page of Paksa OS Center"></picture></td>
  </tr>
</table>

## Security

- **From the first start:** a firewall, automatic signed updates, AppArmor, a hardened kernel and Secure Boot support. Encrypting the disk is one choice in the installer.
- **Strange files open locked in**, without internet and without your other files.
- **The AI can't run commands.** It can only use a fixed list of actions, and each change needs your click.
- **The company console can't run commands or read files**, on purpose. Each of its orders is signed for one computer.
- **No tracking and no account.** The private AI and the private voice have no network access.
- **Checked in public:** with the strict level, our own check finds 354 points of the CIS Benchmark for Ubuntu 26.04 (level 1, workstation) met and 13 not met, [each with the reason](https://paksaitsolutions.github.io/Paksa-OS/Security-Benchmark). This is not a certificate.

No system can stop every attack. What it can't do is part of the [security guide](https://paksaitsolutions.github.io/Paksa-OS/Security-and-Privacy#what-it-cant-do), and the [security engineering programme](docs/SECURITY-ENGINEERING-PROGRAMME.md) has the threat model and the tests. Please report weaknesses [in private](SECURITY.md).

## Try it

1. **[Download the ISO and matching SHA-256 file from the latest published release](https://github.com/paksaitsolutions/Paksa-OS/releases/latest)** (about 1.9 GB). Use the actual downloaded filenames, not the example below, and verify both the file and who built it:

   ```bash
   sha256sum -c paksa-2.0.1-amd64.iso.sha256
   gh attestation verify paksa-2.0.1-amd64.iso --repo paksaitsolutions/Paksa-OS
   ```

   New versioned CI builds are artifacts until an explicit release is published. The numbering begins at 2.0.1, increments through 2.0.9, then 3.0.0 through 3.0.9, and so on. Failed or cancelled runs consume their number; retrying the same run retains it.

2. Write it to a USB stick with [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie), and start the computer from it. Your disk stays as it is.
3. If you like it, choose **Install Paksa OS** on the desktop. [How to install](https://paksaitsolutions.github.io/Paksa-OS/Install-and-First-Boot)

| | At least | Better |
|---|---|---|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB | 4 GB, or 8 GB for the private AI and video editing |
| Disk | 20 GB | 40 GB |

To stay under 2 GB, the ISO leaves out mail, media players, the password manager and some other parts. They come from Ubuntu's signed archive in the background after the first start. The list is [config/download.list](config/download.list).

Did you try it on a real computer? The [test checklist](https://paksaitsolutions.github.io/Paksa-OS/Test-on-a-Real-Computer) takes an hour, and [your result](https://github.com/paksaitsolutions/Paksa-OS/issues) helps us more than anything else.

## Build it

You need Ubuntu 24.04 or newer, 30 GB of free space and the internet.

```bash
git clone https://github.com/paksaitsolutions/Paksa-OS.git
cd Paksa-OS
scripts/check.sh           # all checks and tests
sudo ./build.sh            # the ISO, in output/      (FAST=1 for a quick test build)
scripts/package.sh         # only our Debian packages, without root
./run-vm.sh                # starts the ISO in QEMU   (--bios, --uefi, --fresh, --offline, --installed)
```

Or let GitHub do it: [Actions → Build ISO](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/build.yml) → **Run workflow**. A run on `main` publishes a release with the ISO, unless you untick that.

Name, colours, apps and rules are easy to change for your own edition: see [Customization](https://paksaitsolutions.github.io/Paksa-OS/Customization). Details: [Build from source](https://paksaitsolutions.github.io/Paksa-OS/Build-from-Source).

## How it is made

Paksa OS is Ubuntu 26.04 LTS with KDE Plasma, Firefox from Mozilla, LibreOffice, and two packages of our own: `paksa-desktop`, with everything described above, and `paksa-installer`, which is removed after the installation. Ubuntu and Mozilla deliver their security updates directly.

| Step of `build.sh` | What it does |
|---|---|
| `scripts/10-bootstrap.sh` | Creates the Ubuntu base |
| `scripts/20-packages.sh` | Installs the apps in `config/packages.list` |
| `scripts/25-browser.sh` | Adds Mozilla's signed source and Firefox |
| `scripts/30-customize.sh` | Installs our packages, name and settings |
| `scripts/40-iso.sh` | Makes the ISO for BIOS and UEFI |

```text
overlay/      Our programs and settings, as they are placed on the computer
config/       Name and version, lists of apps, the public update key
packaging/    The two Debian packages
branding/     Logo, wallpaper, installer and start pictures
scripts/      Build, checks, signed updates, website
tests/        Automatic tests, run for every change
services/     A log collector for companies
wiki-pages/   The guides
website/      The home page and design of the website
docs/         Documents for maintainers and engineers
```

For maintainers: [publishing updates](docs/UPDATES.md) · [release candidates and hardware tests](docs/RELEASE-CANDIDATE.md) · [performance](docs/PERFORMANCE.md) · [roadmap for apps](docs/APPLICATION-ROADMAP.md) · [ChatGPT connection](docs/CHATGPT-INTEGRATION.md)

## Current limits

- Tested mostly in virtual machines. Real computers, and speaking into a real microphone, need more testing.
- No independent security test and no certificate yet.
- Company logins are tested with Samba Active Directory, not yet with Windows Server. The console is tested between two virtual machines and with a simulated list of 1,000 computers.
- Windows programs don't run by themselves. Some work with Bottles.
- The windows of Paksa OS itself are in English for now.

## Take part

Everyone can help: test it on your computer, report a problem, improve a guide or write code. Start with [CONTRIBUTING.md](CONTRIBUTING.md), and run `scripts/check.sh` before you send a change. Found a weakness? Please follow [SECURITY.md](SECURITY.md) and don't write about it in public.

## License

Our scripts, programs, settings and artwork are free under the [GNU GPL v3.0](LICENSE). The software on the ISO keeps its own licenses.

Paksa OS is an independent project by Paksa IT Solutions. It is not affiliated with or endorsed by Canonical, KDE, Mozilla or OpenAI. Ubuntu is a trademark of Canonical Ltd. Other names belong to their owners.
