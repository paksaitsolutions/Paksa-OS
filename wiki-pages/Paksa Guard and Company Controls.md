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

## Company console

One computer of the IT department becomes the console. It needs a fixed name or IP address, and it should always be on. The other computers connect to it on TCP port 7443, which the set-up opens in its firewall.

**How it is protected**

- The service that the network can reach only collects reports and hands out orders. It has its own user without rights, and does not have the key that signs orders. If someone breaks into it, they can read and falsify reports, and hold orders back, but they can't change a computer.
- Orders are signed (Ed25519) for one computer with a number that only goes up. Forged, changed, repeated and older orders are refused. The key is encrypted with the console's passphrase, which is asked for each order. Someone with administrator rights on the console computer while a passphrase is typed can still steal it, so use that computer for nothing else.
- Each computer accepts only the certificate whose fingerprint was in the connection code, and has a secret of its own. The console stores only the secret's hash.
- A connection code works for a limited number of days and computers, and only lets a computer ask to join. Settings are given after someone accepts it.
- An order can only set the known policy settings, cut off or reconnect the network, install updates, or lock screens. Running commands and reading files is deliberately not possible.

**Cutting a computer off** blocks all network traffic except the console, DHCP and what the network needs to work. Programs keep running, and nothing is deleted. It holds after a restart. People see a message. It takes effect at the computer's next report, within about a minute. Software that already has administrator rights on the attacked computer could remove the block; the agent puts it back only while it runs. A computer that reaches the console only through a VPN can’t be connected again from the console: an administrator has to end its connection on the computer itself. For serious cases, also disconnect the computer at the network switch.

**Keep in mind**

- Back up `/var/lib/paksa-console` and keep the passphrase safe. Without them, every computer has to be connected again.
- Settings from the console replace `/etc/paksa/policy.conf`. An existing file is kept as `policy.conf.before-console`.
- A report comes from the computer itself, so a computer that was broken into can lie. Someone with administrator rights can stop the reports, and the console then shows “No report”.
- Only one computer is the console. There is no web page, no separate accounts for IT staff, and no record of which of them gave an order.
- Tested between two virtual machines, and with a pretend list of 1,000 computers. Not tested yet with many real computers, or across a restart of an installed computer that is cut off.

## Log forwarding

When configured, the log sender reads selected system journal events and forwards them using syslog over TLS (RFC 5425). It verifies the server certificate and supports optional client certificate authentication. The configured CA can be supplied to validate an internal log server.

The sender stores a journal cursor and retries after connection failures. It may resend a short recent window after reconnecting, so collectors should tolerate duplicate events. The organization is responsible for server security, access controls, retention, alert rules and incident response.

## Important limitations

- Website and AI domain blocking through the host's `/etc/hosts` file is a basic endpoint control. It is not a replacement for network DNS/proxy/firewall policy and can be bypassed by other resolution paths.
- USB and camera behavior depends on hardware, kernel drivers and the current boot device.
- Guard monitors selected indicators, not every process action or every file.
- Process freezing can interrupt legitimate software; investigate before making a decision.
- Local event logs are not immutable against a privileged attacker.
- Company policy and the company console are not a complete fleet management, identity management or compliance reporting system.

## Operational recommendation

Pilot Guard and policy settings on representative hardware first. Define who reviews alerts, how frozen programs are handled, where events are retained, and how false positives are escalated. For central monitoring, use a separately administered log collector and protect the signing and administration credentials.

## Scheduled event-log checks

Paksa Guard's `--check-log` command validates event structure and the previous-record hash links. The desktop package schedules this check shortly after boot and approximately hourly. Its result is published as `/var/lib/@OS_ID@-guard/log-integrity.json`, a root-owned read-only status file that Paksa AI can inspect without privileged execution. A mismatch is an integrity warning; missing or stale results are not passes.

The current event format does not keep an independently protected checksum of the final record. A clean check therefore confirms internal link consistency only; it cannot rule out a final-record edit or tail truncation. Local event logs are not immutable against a privileged attacker. Use an independently administered log collector for stronger evidence retention.

The proposed independent anchoring protocol is documented in [Guard remote log anchoring](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/GUARD-REMOTE-ANCHORING.md). It requires a separate HTTPS collector, durable event acceptance and signed checkpoints; the existing TLS syslog sender is not sufficient. The standalone preview collector is now implemented under `services/paksa-log-collector/`: it accepts bounded ordered batches over mutual TLS, validates sequence/hash continuity, stores them in SQLite and signs receipts using an Ed25519 key. It is not yet integrated with endpoint Guard services; endpoint batch delivery, pinned public-key distribution, local receipt verification and end-to-end deployment tests remain outstanding. The existing syslog sender is unchanged.
