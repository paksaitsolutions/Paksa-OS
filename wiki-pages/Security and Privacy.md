# Security and Privacy

Paksa OS applies security-focused system defaults. These controls reduce common risks but do not make any operating system invulnerable.

## Security controls described by the project

| Control | Purpose / scope |
|---|---|
| UFW firewall | Enabled in the customization step, with incoming traffic blocked by default |
| AppArmor | Mandatory access-control framework for supported profiles/services |
| Automatic updates | Uses unattended-upgrades for relevant updates |
| Secure Boot support | Includes signed shim/GRUB boot components; firmware and platform configuration still matter |
| Wayland | Provides application isolation boundaries compared with legacy X11; X11 apps can have weaker isolation |
| Firefox hardening | Firefox installed from Mozilla's signed repository, with source pinning |
| Login lockout | PAM configuration includes lockout after repeated incorrect passwords |
| Kernel/network defaults | Additional hardening sysctl and kernel settings are shipped in the overlay |
| ClamAV | On-demand file/folder scanning and updated signatures |
| Safe open | Opens selected files in a restricted environment, as described by the README |
| Metadata cleaning | Creates a metadata-cleaned copy using MAT2 tooling |
| USB lock | Optional USB-device blocking while the session is locked |
| Camera control | Provides a control to disable supported USB and most built-in cameras |
| Thunderbolt control | KDE Thunderbolt controls can authorize devices |
| Wi-Fi privacy | Uses per-network randomized hardware addresses |
| Full-disk encryption | Installer README describes an encryption option; verify it in the exact installer build |

Some protections are optional or depend on hardware, packages, desktop session, and user settings. The Security check is a status report, not a substitute for an audit.

## Paksa AI security boundaries

- Local OS tasks use an allowlist; Paksa AI does not execute arbitrary shell commands.
- File tools are constrained to the home directory and reject symbolic links and recursive deletion.
- Moves and renames require confirmation.
- Saved workflows are limited to allowlisted application launches, previewed and approved before execution.
- Task plans and checklist entries do not execute actions.
- Screenshot capture requires explicit approval and attachment to a subsequent user message.
- The local security posture dialog is read-only.
- API keys and OAuth tokens are stored in a secure desktop keyring rather than plain Qt settings.

These controls do not remove the need to review prompts and inspect what is shared.

## Data and network behavior

The README states that Paksa OS adds no telemetry of its own. The OS and its applications still use network services for updates, repositories, browsing, OpenAI access, and other user-requested features.

When cloud AI is enabled, user messages and selected attachments are sent to the configured OpenAI service. User-managed memory notes are included as context in cloud requests. Chat export happens only when explicitly requested, and conversation history is not automatically persisted by Paksa AI.

Read the applicable service terms and privacy policies before sending organization or personal data.

## Practical security checklist

1. Install updates from trusted sources.
2. Use a strong, unique login password.
3. Enable full-disk encryption during installation when appropriate and supported.
4. Keep backups and test restoration.
5. Review firewall, AppArmor and Secure Boot status.
6. Avoid unknown scripts and untrusted packages.
7. Do not store credentials in Paksa AI memory.
8. Verify downloaded ISO provenance.
9. Keep the update-signing private key offline and tightly controlled.

## Report a vulnerability

Do not publish exploitable vulnerabilities in public issues. Use the repository's **Security → Report a vulnerability** feature and include reproducible steps, impact and affected version. See [SECURITY.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md).