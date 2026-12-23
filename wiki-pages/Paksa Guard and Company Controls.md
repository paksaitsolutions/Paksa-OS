# Paksa Guard and Company Controls

Paksa Guard is Paksa OS's local endpoint monitoring service. Company policy integration lets an administrator apply selected device and privacy controls and optionally forward system events to a central log collector.

These features are intended to make suspicious activity more visible and give users/administrators a practical response path. They are not a claim that Paksa OS prevents every attack or replaces a complete enterprise EDR/SIEM deployment.

## Paksa Guard: what it watches

The service in `overlay/usr/libexec/@OS_ID@-guard` currently watches selected signals:

| Signal | Why it matters |
|---|---|
| Planted decoy-file activity | Malware that rapidly modifies or removes files may also touch files it has no legitimate reason to change. |
| Network-connected shell | A shell whose standard input and output are connected to a non-local TCP socket can indicate an interactive remote command channel. |
| Unusual executable location | Programs running from selected temporary or memory-backed locations can warrant investigation. |
| Authentication failures | Repeated failed login attempts may indicate password guessing. |
| Persistence and configuration changes | New startup entries, changed SSH settings, package sources, PAM/sudo/polkit rules or user autostart entries may indicate an attempt to persist or gain control. |
| New administrators | A new privileged account can gain broad control over the machine. |
| Disabled protections | Guard can alert when previously enabled firewall, AppArmor or automatic updates are turned off. |
| Package integrity | The one-shot verifier uses `dpkg --verify` to identify selected changed executable files. |

Guard learns an initial snapshot of monitored paths. Changes made during package installation/update are treated differently to reduce expected maintenance noise. Coverage is deliberately limited to selected paths and signals.

## Response: freeze, review, decide

For selected events such as decoy-file modification or a network-connected shell, Guard attempts to freeze the related process group using a stop signal. The process is paused, not automatically killed.

1. Open Paksa OS Center → **Attacks**.
2. Read the event and program details.
3. If you recognize the action and initiated it, you may allow the frozen process to continue.
4. If you do not recognize it, choose **Stop it**. This terminates the still-matching frozen processes.
5. If compromise is suspected, disconnect from the network and preserve evidence.

A process can exit before it is frozen. Some process families cannot be identified safely. A warning can be a false positive, and a malicious process can evade these focused checks. Treat alerts as security signals requiring review.

## Local event records

Guard writes events to `/var/lib/@OS_ID@-guard/events.jsonl` with restricted permissions. Each line contains a checksum of the preceding line. The checker can report a changed or missing line:

```bash
sudo /usr/libexec/paksa-guard --check-log
```

The service also emits events to the system journal. The chain is tamper-evident against ordinary later edits, but it is not a digital signature or remote immutable archive. An attacker with sufficient privilege may be able to alter local evidence. Central forwarding is recommended for managed environments.

Run a package integrity check:

```bash
sudo /usr/libexec/paksa-guard --verify
```

This uses the package manager's verification data and reports newly observed changes in selected executable paths. It is not a full filesystem integrity monitor.

## Company policy file

The example policy is installed at:

```text
/usr/share/paksa/policy.example.conf
```

Copy it to:

```text
/etc/paksa/policy.conf
```

Edit the `[Policy]` section. Supported settings include:

| Setting | Values / behavior |
|---|---|
| `Company` | Human-readable organization name |
| `UsbStorage` | `allow`, `read-only` or `block` |
| `UsbLock` | `on` to block newly connected USB devices while the screen is locked, or `user` |
| `Camera` | `allow` or `off` for the supported camera driver |
| `CloudAI` | `allow` or `block` for listed online AI service domains |
| `BlockedSites` | Comma-separated hostnames |
| `ScreenLockMinutes` | Enforced lock timeout from 1 to 60 minutes |
| `LoginGroups` | Company groups that can log in, separated by commas. People in `AdminGroup` can too. Leave out: the domain decides |
| `AdminGroup` | Company group whose members administer the computer with their own password |
| `OfflineLoginDays` | 0 to 90 days of logging in without the company network; usually 14, 0 is never |
| `SendLogsTo` | Log collector hostname with optional port; default is 6514 |
| `SendLogs` | `security` or `all` journal events |
| `LogServerCA` | Optional CA certificate path |
| `LogClientCertificate` / `LogClientKey` | Optional paired client certificate and key |

The policy file must be owned by root and not writable by group or others. Validate before applying:

```bash
sudo /usr/libexec/paksa-policy --check /etc/paksa/policy.conf
sudo systemctl restart paksa-policy.service
```

If the policy contains an error, it is rejected and the previously applied settings remain. The policy validator also refuses USB storage blocking if the OS is running from USB storage or a memory card.

## Company logins (Active Directory)

Open **Company login** on each computer, or run it from a deployment script:

```bash
sudo /usr/libexec/paksa-company-login --join <<< '{"domain": "corp.example.com", "user": "joiner", "password": "…", "computer": "branch-014"}'
```

- The computer must use the company's name server. Use an account that can only add computers, not a domain administrator.
- People log in as `name@domain`, so a company account can't be mistaken for a local one. Home folders are private and are made at the first login.
- Without `LoginGroups`, the login rights in the domain's group policies apply. If those can't be read, people are refused.
- Keep one local administrator account, for when the domain can't be reached.
- **Leave** removes the company's settings and saved passwords from the computer. Home folders stay. Delete the computer account in the domain yourself.
- Tested with Samba Active Directory. Windows Server is not tested yet. Microsoft Entra ID without a domain is not supported.

## Log forwarding

When configured, the log sender reads selected system journal events and forwards them using syslog over TLS (RFC 5425). It verifies the server certificate and supports optional client certificate authentication. The configured CA can be supplied to validate an internal log server.

The sender stores a journal cursor and retries after connection failures. It may resend a short recent window after reconnecting, so collectors should tolerate duplicate events. The organization is responsible for server security, access controls, retention, alert rules and incident response.

## Important limitations

- Website and AI domain blocking through the host's `/etc/hosts` file is a basic endpoint control. It is not a replacement for network DNS/proxy/firewall policy and can be bypassed by other resolution paths.
- USB and camera behavior depends on hardware, kernel drivers and the current boot device.
- Guard monitors selected indicators, not every process action or every file.
- Process freezing can interrupt legitimate software; investigate before making a decision.
- Local event logs are not immutable against a privileged attacker.
- Company policy is not a complete fleet management, identity management or compliance reporting system.

## Operational recommendation

Pilot Guard and policy settings on representative hardware first. Define who reviews alerts, how frozen programs are handled, where events are retained, and how false positives are escalated. For central monitoring, use a separately administered log collector and protect the signing and administration credentials.