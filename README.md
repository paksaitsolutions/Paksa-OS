<div align="center">
  <img src="docs/images/logo.svg" width="96" alt="Paksa OS logo">
  <h1>Paksa OS</h1>
  <p>A fully customized, open source desktop operating system for personal use, built to be secure and reliable.</p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-2f9e8f" alt="License: GPL-3.0"></a>
    <img src="https://img.shields.io/badge/base-Ubuntu%2024.04%20LTS-2f9e8f" alt="Base: Ubuntu 24.04 LTS">
    <img src="https://img.shields.io/badge/desktop-KDE%20Plasma-2f9e8f" alt="Desktop: KDE Plasma">
  </p>
</div>

![The Paksa OS desktop with the start menu open](docs/images/desktop.png)

Paksa OS is a complete Linux desktop with a familiar taskbar and start menu. This repository holds everything needed to build it: one command downloads the packages, applies the Paksa OS design and settings, and produces a bootable ISO.

> **Status:** 1.0 is in early development. Try it in a virtual machine first, and back up your files before installing it on a real computer.

## Contents

- [Features](#features)
- [System requirements](#system-requirements)
- [Get the ISO](#get-the-iso)
- [Try or install it](#try-or-install-it)
- [Customize it](#customize-it)
- [How the build works](#how-the-build-works)
- [Contributing](#contributing)
- [License](#license)

## AI assistant

Paksa OS includes **Paksa AI**, a native desktop assistant powered by the official OpenAI Responses API. Search for **Paksa AI** in the application launcher, add your own OpenAI API key in Settings, and start a conversation with live streaming responses. Export chats as JSON or Markdown when you choose; conversations are not saved automatically. The key is stored in your desktop keyring; API usage is billed separately from ChatGPT subscriptions.

Paksa AI is an independent Paksa IT Solutions integration, not an official OpenAI product or partnership. No shared API key is embedded in the OS image. See [ChatGPT integration and security](docs/CHATGPT-INTEGRATION.md).

## Features

**Desktop**
- Taskbar, start menu, desktop icons and window snapping
- Matching light and dark themes, wallpapers, login screen and boot screen
- Graphical installer, and a live mode that runs without changing your disk

**Apps included**
- Firefox, installed from Mozilla
- LibreOffice Writer, Calc and Impress
- VLC, Okular (PDF), Gwenview (photos), Kate (text editor), Spectacle (screenshots) and more
- Discover app store, which connects to [Flathub](https://flathub.org) after installation

**Security and reliability**
- Long-term support base that receives security updates from Ubuntu
- Security updates install automatically
- Firewall on by default, blocking unrequested incoming connections
- Boots with Secure Boot turned on
- Optional full-disk encryption in the installer
- No telemetry added by Paksa OS

![System Settings in the dark theme](docs/images/dark.png)

## System requirements

| | Minimum | Recommended |
|---|---|---|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB | 4 GB or more |
| Storage | 15 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI |

## Get the ISO

### Build on GitHub

You don't need a Linux computer for this.

1. Open the **Actions** tab, choose **Build ISO** and select **Run workflow**.
2. When it finishes, open the run and download the `iso` artifact.

### Build on your computer

You need Ubuntu 24.04 (a virtual machine works), 30 GB of free space and an internet connection.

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
| `OS_ID`, or removed apps or overlay files | Delete `build/`, then `sudo ./build.sh` |

## How the build works

| Step | What it does |
|---|---|
| `scripts/10-bootstrap.sh` | Creates the Ubuntu 24.04 base system |
| `scripts/20-packages.sh` | Installs the packages in `config/packages.list` |
| `scripts/25-browser.sh` | Installs Firefox from Mozilla, after checking Mozilla's signing key |
| `scripts/30-customize.sh` | Applies branding, theme, default settings and the installer |
| `scripts/40-iso.sh` | Compresses the system and writes the bootable ISO |

```
branding/   Script that draws the logo, wallpapers and boot images
config/     Identity and package list
overlay/    Files copied into the system
scripts/    Build steps
docs/       Images used in this README
```

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) to get started, and [SECURITY.md](SECURITY.md) to report a security problem privately.

## License

The build scripts, configuration and artwork in this repository are licensed under the [GNU General Public License v3.0](LICENSE). Software included in the ISO keeps its own licenses.

Paksa OS is an independent project by Paksa IT Solutions. It is not affiliated with or endorsed by Canonical, KDE or Mozilla. Ubuntu is a trademark of Canonical Ltd., and other names belong to their owners.
