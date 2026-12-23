# Architecture

Paksa OS is assembled from a minimal Ubuntu base, a curated apt package set, a project overlay, two Paksa-owned Debian packages, and a bootable ISO image.

## High-level build architecture

```text
config/os.conf + config/packages.list
                 |
                 v
       scripts/10-bootstrap.sh
          Minimal Ubuntu rootfs
                 |
                 v
       scripts/20-packages.sh
        Ubuntu package installation
                 |
                 v
       scripts/25-browser.sh
       Mozilla Firefox repository
                 |
                 v
       scripts/30-customize.sh
       Paksa packages + system setup
                 |
                 v
        scripts/40-iso.sh
     SquashFS + BIOS/UEFI boot files
                 |
                 v
            output/*.iso
```

## Technology stack

| Layer | Technology |
|---|---|
| Base distribution | Ubuntu 26.04 LTS (configured as `resolute`) |
| Package management | APT and Debian packages |
| Desktop environment | KDE Plasma |
| Display/login | Wayland/X11 sessions and SDDM |
| Graphical installer | Calamares |
| Live environment | casper |
| Boot | GRUB, shim and signed EFI components |
| Filesystem image | SquashFS with zstd compression |
| ISO generation | xorriso |
| Native Paksa AI | Python 3, PyQt6 |
| AI text API | OpenAI Responses API over HTTPS |
| Realtime voice | OpenAI Realtime API over WebSocket |
| Local secrets | Python Keyring / desktop secret service |
| Automation | GitHub Actions |

## Repository layout

```text
.github/workflows/   CI, ISO build, update publish, Paksa AI validation
branding/            Generated logo, wallpapers, boot and installer art
config/              OS identity, package list and public update key
docs/                Maintainer guides and Paksa AI integration guide
overlay/             Files installed into the target root filesystem
packaging/           Debian package lifecycle hooks and theme generation
scripts/             Bootstrap, package install, customization, ISO and update scripts
README.md            Project overview and end-user entry point
CONTRIBUTING.md      Contribution workflow
SECURITY.md          Private security reporting policy
LICENSE              GPL-3.0 project license
```

## The two Paksa packages

### `paksa-desktop`

Persistent package containing desktop integration, themes, branding, system defaults, security configuration, Paksa OS Center and Paksa AI. It stays installed and is targeted by the signed Paksa update channel.

### `paksa-installer`

Live-session/installer package containing Calamares configuration and live-session integration. It is removed after installation; the installed OS keeps the desktop package.

## Paksa AI internal architecture

Paksa AI is a native PyQt6 application in `overlay/usr/lib/paksa-ai/paksa_ai.py`.

- GUI manages chat, settings, attachments, voice, memory, task planning, workflow approval and local OS tools.
- Responses API requests use HTTPS and bearer credentials.
- Realtime voice uses a persistent WebSocket session with PCM audio.
- OAuth uses an authorization-code flow with PKCE and token verification.
- Secrets are stored using the desktop keyring.
- Local task execution is constrained by allowlists and guarded operations.
- User-managed assistant memory is stored locally and included only as cloud-request context.
- Document extraction runs locally before selected content is attached to a cloud request.

See [Paksa AI](Paksa-AI) and the checked-in [integration guide](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/CHATGPT-INTEGRATION.md).

## Package update model

The optional update repository publishes only the Paksa desktop package. Its Release metadata is signed using the configured GPG key. The public key is embedded in the installed package and APT uses it to verify repository metadata. Ubuntu and Mozilla software continue to update from their own configured sources.

The custom repository is pinned to the Paksa desktop package rather than being allowed to replace arbitrary system packages.