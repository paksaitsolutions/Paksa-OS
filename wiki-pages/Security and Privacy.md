# Security and Privacy

Paksa OS applies security-focused system defaults. These controls reduce common risks but do not make any operating system invulnerable.

## Security controls described by the project

| Control | Purpose / scope |
|---|---|
| Paksa Guard | Watches for signs of an attack on this computer and freezes the clearest ones, see below |
| Office defaults | LibreOffice blocks unsigned macros and warns about hidden information before a document is shared or signed |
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

## Paksa Guard: attack detection

Paksa Guard is a service on the computer itself. It has no network access and sends nothing anywhere. Open **Paksa OS Center > Attacks** to see what it noticed.

| Sign | What Guard does |
|---|---|
| A program changes hidden decoy files, as ransomware does | Freezes the program and asks you to stop it or let it continue |
| A command line is connected directly to another computer | Freezes it and asks you |
| Many wrong passwords in 10 minutes | Tells you |
| A new administrator, a new remote login key, or changed administrator rules | Tells you |
| A new program that starts with the computer or when you log in | Tells you |
| The firewall, AppArmor or automatic updates were turned off | Tells you |
| A program runs from a temporary folder or from memory only | Tells you |
| Installed programs no longer match their packages (checked weekly) | Tells you |

The decoy files are called `.000-accounts.xlsx` and `.zzz-payroll.docx`. They are hidden, tiny and safe to ignore or delete.

**For administrators:** events are in the journal (`journalctl -u paksa-guard`) and in `/var/lib/paksa-guard/events.jsonl`. Each line holds a checksum of the line before. `sudo /usr/libexec/paksa-guard --check-log` finds changed or removed lines and prints the last checksum. An attacker with full control could rewrite the whole log, so send events to another computer if you need proof.

**Limits:** Guard recognises common behaviour, not every attack. Ransomware can lock some files before it reaches a decoy. Keep backups on a disk that is not always connected. Guard is not a certified security product and does not replace a company's monitoring or an independent audit.

## Company settings

Administrators can manage a computer with one file. Copy `/usr/share/paksa/policy.example.conf` to `/etc/paksa/policy.conf`, change it and save. It applies at once and again at every start, so any tool that can copy a file can manage many computers.

| Setting | What it does |
|---|---|
| `UsbStorage` | `read-only`: files can be opened but not copied out. `block`: USB storage and memory cards don't work. Both also block file transfer from phones and cameras |
| `UsbLock` | Blocks every new USB device while the screen is locked |
| `Camera` | Turns off USB cameras and most built-in ones |
| `CloudAI` | Blocks online AI services, including the cloud part of Paksa AI. Its local help keeps working |
| `BlockedSites` | Blocks more sites by name |
| `ScreenLockMinutes` | Locks the screen after this time. People can't change it in the settings |
| `SendLogsTo`, `SendLogs` | Sends security events, or the whole journal, to a log server: syslog over TLS (RFC 5425) |

- Check a file first: `sudo /usr/libexec/paksa-policy --check FILE`. If the file has a mistake, the settings from before stay and Paksa OS Center shows a warning.
- People see in **Paksa OS Center > Security** that the computer is managed, and what is set.
- Give people a **Standard** account. Someone with administrator rights can change all of this.
- The log server's certificate is always checked. While the server can't be reached, events wait on the computer. After a lost connection a few lines can arrive twice.
- Site blocking works by name on the computer. It does not cover a company proxy, other AI services or someone who knows how to go around it, so also block sites in the company's firewall or proxy.
- USB rules apply to devices connected after the change.
- Company logins (Active Directory, LDAP) are not part of this file yet.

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