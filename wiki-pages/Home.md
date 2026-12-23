# Paksa OS

**An Ubuntu-based desktop operating system with KDE Plasma, a curated software collection, privacy-conscious system defaults, and Paksa AI built in.**

Paksa OS is developed by **Paksa IT Solutions**. The repository contains the configuration, build scripts, desktop overlay, package definitions, installer configuration, branding assets, and automation needed to produce a bootable ISO.

> **Development status:** Version 1.0 is identified in the source as early development. Test it in a virtual machine before installing it on physical hardware. Back up important data before installation.

## What Paksa OS provides

- KDE Plasma desktop with taskbar, application launcher, desktop icons, window management, and light/dark themes.
- Live environment and graphical Calamares installer.
- Paksa OS Center for first-run guidance, system checks, and common tasks.
- Security-oriented defaults: UFW, AppArmor, unattended security updates, safer browsing configuration, and optional privacy controls.
- Productivity, creative, communication, media, backup, and security applications.
- Paksa AI: native desktop assistant with free local OS-help and optional cloud AI through ChatGPT sign-in or a personal OpenAI API key.
- Script-driven ISO build and GitHub Actions build workflow.
- Optional signed update channel for the Paksa desktop package.

## Quick links

- [Getting Started](Getting-Started)
- [System Requirements](System-Requirements)
- [Download and Verify](Download-and-Verify)
- [Install and First Boot](Install-and-First-Boot)
- [Desktop and Applications](Desktop-and-Applications)
- [Paksa AI](Paksa-AI)
- [Security and Privacy](Security-and-Privacy)
- [Build from Source](Build-from-Source)
- [Architecture](Architecture)
- [Customization](Customization)
- [Updates and Signing](Updates-and-Signing)
- [Troubleshooting](Troubleshooting)
- [Contributing](Contributing)

## Project identity

| Property | Current source configuration |
|---|---|
| Project | Paksa OS |
| Version | 1.0 |
| Codename | First Light |
| Base | Ubuntu 26.04 LTS (suite: `resolute`) |
| Desktop | KDE Plasma |
| ISO architecture | amd64 |
| Installer | Calamares |
| Persistent desktop package | `paksa-desktop` |
| Live/installer package | `paksa-installer` |
| Repository | [paksaitsolutions/Paksa-OS](https://github.com/paksaitsolutions/Paksa-OS) |
| Maintainer | Paksa IT Solutions |

These values come from the checked-in configuration and scripts. Confirm them against the current `main` branch before publishing a release.

## Important boundaries

Paksa OS is an independent distribution project. It is not an official Ubuntu, KDE, Mozilla, or OpenAI product. Paksa AI is an independent integration and does not imply an OpenAI partnership.

The project README states that Paksa OS adds no telemetry of its own. Included third-party applications and optional online services may have their own data practices. Review the relevant privacy policies before enabling cloud features.

## Source of truth

The repository is the implementation source of truth. This wiki explains the checked-in design and usage; it is not evidence that an unbuilt ISO, update publication, or optional integration has already been released.