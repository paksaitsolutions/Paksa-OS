# Security and Privacy

Paksa OS combines Ubuntu security foundations with Paksa-specific controls. Security is layered: no single setting, scanner or monitoring service can guarantee that a computer is safe.

## Security layers

| Layer | Purpose |
|---|---|
| UFW | Host firewall enabled during customization, with incoming traffic blocked by default |
| AppArmor | Mandatory access control for supported applications and services |
| Unattended upgrades | Installs configured security updates |
| Secure Boot support | Includes signed shim/GRUB boot components; firmware and key enrollment still matter |
| Wayland | Provides stronger application isolation than legacy X11 in supported workflows |
| Firefox policies | Applies browser security/privacy defaults; Firefox is installed from Mozilla's signed repository with source pinning |
| PAM lockout | Includes lockout configuration after repeated incorrect passwords |
| Kernel/sysctl/modprobe settings | Applies additional system hardening and restricts selected legacy drivers/features |
| ClamAV | On-demand file/folder scanning with signature updates |
| Open safely | Uses Bubblewrap isolation for supported documents and images, restricting network and access to unrelated files |
| Metadata cleaning | Uses MAT2 to create a cleaned copy of selected files |
| Paksa Guard | Watches selected attack indicators and can freeze certain suspicious process groups |
| Company policy | Applies supported organization-defined device, camera, website, cloud-AI and screen-lock settings |
| TLS event forwarding | Can forward selected journal events to a company log collector over TLS |

Some features are optional or hardware-dependent. Check the actual machine and current policy.

## Paksa Guard

Paksa Guard is a local system service. Current source checks include:
- Changes to planted decoy files that may indicate ransomware-like behavior.
- Shells connected to non-local TCP sockets.
- Executables running from selected unusual temporary or memory-backed locations.
- Changes to selected system persistence, authentication, SSH, package-source and user autostart locations.
- Repeated failed authentication events.
- New administrator accounts.
- Previously enabled firewall, AppArmor or automatic update protections becoming disabled.

For selected high-confidence behavior, Guard can freeze a process group and show an event in Paksa OS Center. The user can stop the process or allow it to continue. A warning is not proof of malware; legitimate administrative and development tools can create unusual signals.

Guard is not a complete EDR suite. It does not claim comprehensive behavioral coverage, threat-intelligence correlation, automatic remediation or protection against every exploit.

### Event integrity

Guard writes local events to a restricted JSONL file. Each event contains a checksum of the previous line, making later modification or deletion detectable by the checker. Events are also written to the system journal.

This is a tamper-evident local chain, not a signed audit ledger. A privileged attacker who can rewrite both state and verification context may defeat local evidence. For higher assurance, forward events to an independently administered log server.

## Company controls

The administrator can configure `/etc/paksa/policy.conf` using the example in `/usr/share/paksa/policy.example.conf`. Supported controls include USB storage allow/read-only/block, USB device blocking while locked, camera off, website blocking, online AI domain blocking, screen-lock timeout and selected journal forwarding over TLS.

The policy file must be owned by root and not writable by group or others. Invalid policy is rejected; previously applied settings remain. Domain blocking through the hosts file is not a substitute for DNS, proxy or firewall enforcement at network level.

## Paksa AI safeguards

- Local OS operations use explicit handlers and allowlists; arbitrary shell execution is not provided.
- Supported state-changing actions require one-time approval.
- File tools are limited to the user's home folder and reject symbolic links and recursive deletion.
- Moves and renames require confirmation; files sent to Trash are not permanently deleted by the assistant.
- Workflows contain only allowlisted application launches and require preview/approval.
- Screenshot and selected-window context require explicit user approval.
- Task planning and checklists do not execute actions.
- Credentials are stored in a secure desktop keyring, not ordinary settings.

These are application-level safeguards. They are not a real-time malware detector for arbitrary AI-generated code or processes. Treat attached content as untrusted.

## Privacy and network behavior

The project does not add general Paksa analytics telemetry by default. Normal operating-system traffic still occurs for package repositories, browser use and user-requested services.

If an administrator configures company event forwarding, the selected system journal events are sent to the configured server using syslog over TLS (RFC 5425). Optional client certificates support mutual TLS. The company controls the destination and retention policy.

When cloud AI is used, the user's submitted text and approved attachments are sent to the selected OpenAI service. Paksa AI memory notes are included only as context in cloud requests. Review provider terms before sharing personal, business or regulated data.

## Recommended operating practice

1. Keep security updates enabled and review update failures.
2. Use unique passwords and secure the recovery path.
3. Enable disk encryption where supported and appropriate.
4. Keep offline or versioned backups and test restoration.
5. Review Guard alerts; do not blindly stop or continue a frozen program.
6. Forward important events to an independently controlled log server for managed devices.
7. Keep update-signing keys offline and tightly controlled.
8. Install software from trusted repositories and publishers.
9. Do not store credentials in Paksa AI memory.
10. Test security features in a disposable VM before deployment.

## Vulnerability reporting

Do not publish exploitable vulnerabilities in public issues. Use GitHub's private **Security → Report a vulnerability** feature. Include affected version, reproducible steps and impact. See [SECURITY.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md).

## Guard event-log verification

Paksa Guard performs a scheduled, local check of event structure and hash links. Paksa AI can read the root-owned status file through a read-only interface and does not need root privileges. The check distinguishes mismatch, unavailable, stale and internally consistent results. Internal consistency is not proof of tamper-proof integrity: the final event is not independently anchored, and privileged attackers can alter local logs. For higher assurance, forward events to an independently administered log collector.

A stronger design is specified in [Guard remote log anchoring](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/GUARD-REMOTE-ANCHORING.md). A preview standalone collector now exists under `services/paksa-log-collector/`, with mTLS, sequence validation, SQLite persistence and Ed25519-signed receipts. An optional endpoint sender and separate offline receipt verifier are included. The verifier checks the pinned signature and local event chain through the signed checkpoint and publishes a bounded root-owned status file for Paksa AI. The sender and verifier timers require explicit administrator enablement. Real deployment testing, key rotation/revocation and operational alerting remain outstanding. Existing syslog-over-TLS forwarding does not provide signed checkpoint receipts.


## Security engineering programme

Paksa OS security work is tracked in the [Security Engineering Programme](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/SECURITY-ENGINEERING-PROGRAMME.md). It defines the threat model, security invariants, engineering workstreams and release acceptance gates. The first regression tests preserve the existing Guard service isolation boundary; they do not certify the service or replace a capability-by-capability security review.


## Installer account password policy

New installations configure Calamares to require a minimum of 12 characters and apply libpwquality dictionary, repeated-character and sequence checks. The installer does not expose a weak-password bypass. This policy governs the account password entered during installation; it does not prove that an existing account has a strong password or replace multi-factor authentication. Use a unique passphrase and protect recovery credentials.
