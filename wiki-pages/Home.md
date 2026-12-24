# Paksa OS

**A practical Linux desktop with everyday tools, local-first assistance, and built-in endpoint protection.**

Paksa OS is an Ubuntu-based desktop distribution developed by **Paksa IT Solutions**. It combines KDE Plasma, a curated application collection, a guided system center, Paksa AI, opt-in desktop automation, local endpoint monitoring, and configurable company controls.

> **Development status:** Version 1.0 is in early development. Test the exact ISO in a virtual machine before installing it on physical hardware. Back up important data first.

## What makes Paksa OS different

Paksa OS is not just an Ubuntu desktop with a new wallpaper. The project is designed around five connected capabilities:

1. **A safer everyday desktop:** system hardening, firewall, AppArmor, Secure Boot support, login lockout, safer browser settings, file scanning and sandboxed document opening.
2. **Paksa Guard:** a local endpoint monitor that watches selected ransomware-like behavior, remote shells, suspicious program locations, authentication events, persistence changes, new administrators and disabled protections. Selected high-confidence process groups can be frozen for a human decision.
3. **Daily Jobs:** optional, scheduled desktop chores with visible history, collision-safe file moves, undo for supported moves, Trash-based cleanup, sandboxed PDF conversion, weekly reports and reminders.
4. **Paksa AI:** local OS assistance without an API key, plus optional cloud AI with user-approved context, constrained local actions and explicit approval for supported state changes.
5. **Company controls:** a root-owned policy file for supported USB, camera, screen-lock, website and online-AI restrictions, with optional TLS-protected journal forwarding to a company log server.

These features complement one another, but they do not make Paksa OS immune to attack or replace a full enterprise endpoint detection and response platform. See [Paksa Guard and Company Controls](Paksa-Guard-and-Company-Controls).

## Main features

- KDE Plasma desktop, coordinated light/dark themes, wallpapers, boot and login branding.
- Calamares graphical installer and casper live session.
- Paksa OS Center with security, speed and attack views.
- Paksa Guard local monitoring and user-reviewed process containment.
- Daily Jobs for file organization, PDF creation, reports and reminders.
- Paksa AI local help, cloud chat, document context, voice, task planning and approved workflows.
- APT package installation and optional signed updates for the Paksa desktop package.
- Reproducible build scripts, automated validation and GitHub ISO provenance.

## Project identity

| Property | Current configuration |
|---|---|
| Version | 1.0 |
| Codename | First Light |
| Base | Ubuntu 26.04 LTS (`resolute`) |
| Desktop | KDE Plasma |
| ISO architecture | amd64 |
| Installer | Calamares |
| Persistent package | `paksa-desktop` |
| Live-session package | `paksa-installer` |
| License | GPL-3.0 for repository-owned build/configuration/artwork |
| Maintainer | Paksa IT Solutions |

## Documentation

- [Getting Started](Getting-Started)
- [System Requirements](System-Requirements)
- [Download and Verify](Download-and-Verify)
- [Install and First Boot](Install-and-First-Boot)
- [Test on a Real Computer](Test-on-a-Real-Computer)
- [Desktop and Applications](Desktop-and-Applications)
- [Paksa AI](Paksa-AI)
- [Paksa Guard and Company Controls](Paksa-Guard-and-Company-Controls)
- [Daily Jobs](Daily-Jobs)
- [Security and Privacy](Security-and-Privacy)
- [Build from Source](Build-from-Source)
- [Architecture](Architecture)
- [Customization](Customization)
- [Updates and Signing](Updates-and-Signing)
- [Troubleshooting](Troubleshooting)
- [Contributing](Contributing)

## Trust and transparency

Paksa OS is an independent distribution. It is not an official Ubuntu, KDE, Mozilla or OpenAI product. The project does not add general Paksa analytics telemetry by default. If an administrator configures company log forwarding, selected system journal events are sent to that configured destination. Cloud AI requests send user-submitted content and approved attachments to the selected OpenAI service.

The repository is the implementation source of truth. Documentation describes checked-in behavior and does not imply that every ISO or optional update channel has already been built and published.