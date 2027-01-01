# Architecture

How Paksa OS is put together: an Ubuntu base, a list of packages, our own files on top, two Debian packages and a bootable ISO. For developers and reviewers.

## Build flow

```text
config/os.conf + config/packages.list (on the ISO) + config/download.list (downloaded after the first start)
                |
                v
      10-bootstrap.sh
       Ubuntu rootfs
                |
                v
      20-packages.sh
     apt package install
                |
                v
      25-browser.sh
  Mozilla signed repository
                |
                v
     30-customize.sh
 Paksa packages + system setup
                |
                v
       40-iso.sh
  SquashFS + BIOS/UEFI boot
                |
                v
         output/*.iso
```

## Main layers

| Layer | Technology / role |
|---|---|
| Base | Ubuntu 26.04 LTS, suite `resolute` |
| Package management | APT and Debian packages |
| Desktop | KDE Plasma, SDDM, Wayland and X11 sessions |
| Live environment | casper |
| Installer | Calamares |
| Boot | GRUB, shim and signed EFI components |
| Filesystem image | SquashFS with zstd compression |
| ISO creation | xorriso |
| Paksa AI | Python 3, PyQt6; on the computer llama.cpp, whisper.cpp and ONNX Runtime; optionally OpenAI |
| Local credential storage | Python Keyring and desktop secret service |
| Paksa Guard | Python service using Linux process, fanotify/inotify, procfs and journal signals |
| Daily Jobs | Python/PyQt6 user-session service and local state |
| Company log forwarding | systemd journal to syslog over TLS |
| Automation | GitHub Actions |

## Repository layout

```text
.github/workflows/  CI, Paksa AI validation, ISO, updates and website
branding/           Artwork generation and custom assets
config/             OS identity, package manifest and public update key
docs/               Integration/maintainer guides and screenshots
overlay/            Files installed into the target root filesystem
packaging/          Debian package lifecycle and theme generation
scripts/            Bootstrap, package, customization, ISO and publishing
services/           Optional log collector for companies
tests/              Automated tests
website/            Design, home page and search of this website
wiki-pages/         The guides on this website, as Markdown
README.md           Project overview and developer entry point
```

## Paksa packages

### paksa-desktop

Persistent package containing the desktop theme and defaults, Paksa OS Center, Paksa AI, Paksa Guard, Daily Jobs, policy service, desktop actions and system integration. It is the target of the optional signed Paksa update channel.

### paksa-installer

Live-session package containing Calamares configuration, installer desktop entry and live-session integration. It is removed after installation; the persistent desktop package remains.

## Paksa Guard architecture

Guard is a system service. It uses Linux kernel interfaces and system information to watch selected signals:
- fanotify/inotify on planted decoy files for suspicious modification/deletion behavior.
- procfs and socket tables to identify shell processes with non-local network-connected standard streams and selected unusual executable locations.
- system journal events for authentication failures.
- periodic snapshots of selected system/user persistence and security configuration paths.
- checks for previously enabled firewall, AppArmor and automatic updates becoming disabled.

For selected high-confidence signals, Guard freezes the related process group. Paksa OS Center displays the event and offers a human decision. The event log is local, access-restricted and hash-chained line by line; system journal emission allows configured enterprise forwarding.

This is a focused local detection system, not a claim of comprehensive EDR coverage or guaranteed malware identification.

## Daily Jobs architecture

Daily Jobs runs as a user-session service. User preferences are stored under XDG config, and bounded history/state under XDG state. Jobs include file sorting, moving old downloads to desktop Trash, sandboxed PDF conversion, weekly DOCX reporting and reminders. Jobs are individually opt-in. File moves avoid replacement and can be undone when paths remain available.

## Paksa AI architecture

The native assistant combines:
- PyQt6 user interface and local allowlisted OS handlers.
- OpenAI Responses API over HTTPS for cloud text and supported attachments.
- A private AI (llama.cpp) and a private voice (whisper.cpp, ONNX Runtime), locked in without a network.
- Realtime API over WebSocket for the optional online voice.
- PKCE OAuth and JWKS-backed ID-token verification for ChatGPT sign-in.
- Python Keyring for tokens and API keys.
- Local extraction of bounded document context before cloud submission.
- User-managed local notes, optional text-only conversation auto-save and approval-gated workflows.

Paksa AI does not provide arbitrary shell execution or unrestricted application automation.

## Company policy architecture

A root-owned `/etc/paksa/policy.conf` is validated by the policy service. Supported settings are applied through system configuration, state flags and systemd integration. Optional log forwarding reads selected system journal events and sends RFC 5425 syslog over TLS, with server verification and optional client certificates.

## Update trust model

The optional Paksa APT repository signs its Release metadata using a maintainer-controlled GPG key. The public key is embedded in the package and APT source. APT preferences pin that source to `paksa-desktop`, so it cannot replace arbitrary Ubuntu or Mozilla packages. The signing workflow runs in a protected GitHub environment separate from the package build job.
