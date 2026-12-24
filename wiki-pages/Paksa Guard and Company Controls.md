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

Guard writes events to `/var/lib/@OS_ID@-guard/events.jsonl` with restricted permissions. Each line contains a checksum of the preceding line. The checker verifies the retained chain and its durable local head checkpoint, including loss of the tail after checkpointing:

```bash
sudo /usr/libexec/paksa-guard --check-log
```

The service also emits events to the system journal. The active file rotates at approximately 4 MiB; up to three sealed archives are retained under normal conditions. Retention is deferred when older evidence is needed for an unresolved containment decision in the current boot. The pruning boundary and the last durable head are recorded separately in root-owned checkpoint files. A legacy log has no historical head until the first upgraded monitoring start or append. While a company collector (remote anchoring) still has to receive events, up to 16 archives are kept.

If the log is damaged or was changed, Guard keeps the old files in a `damaged-…` folder next to it, records a critical event and goes on with a new log. Event numbers continue.

Keep the printed `event-id:SHA-256` checkpoint in an independently secured system. Before the checkpoint is pruned, pass it back to verify the retained chain against that independently stored value:

```bash
sudo /usr/libexec/paksa-guard --check-log --expect EVENT_ID:HASH
```

The local chain and checkpoints are tamper-evident against ordinary edits but cannot protect against a privileged attacker rewriting all local evidence. A crash between writing an event and updating its head can leave an uncheckpointed suffix. Central forwarding and externally retained checkpoints are recommended. A freeze decision can only signal a matching process from the same recorded boot; older pre-upgrade records without boot identity require administrative review.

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
| `SecurityLevel` | `standard`, or `strict` for the [rules after the CIS Benchmark](#security-rules-after-the-cis-benchmark) |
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

If validation fails, the previously applied settings remain. If an application step fails, the service reports failure and attempts to restore the previous configuration, including the strict rules. A camera that is in use does not count as a failure: it is blocked after a restart. An incomplete rollback is reported explicitly; administrators must confirm effective settings. Log-sender service activity does not prove that a remote collector received the events. The policy validator also refuses USB storage blocking if the OS is running from USB storage or a memory card.

## Security rules after the CIS Benchmark

The [CIS Benchmark](https://www.cisecurity.org/benchmark/ubuntu_linux) is a list of security settings that many banks and auditors use. We compared Paksa OS with version 1.0.0 for Ubuntu 26.04, level 1, workstation. The check was done with OpenSCAP and the rules of [ComplianceAsCode](https://github.com/ComplianceAsCode/content), which its authors still call a draft.

**This is our own check. Paksa OS is not certified by CIS, and an auditor has to judge your own computers.**

| Level 1, workstation | Met | Not met | Doesn't apply |
|---|---|---|---|
| Paksa OS before this work | 269 | 96 | 28 |
| Paksa OS now, for everyone | 304 | 63 | 26 |
| With `SecurityLevel = strict` | 354 | 13 | 26 |

These are single checks on a running system in a virtual machine; one rule of the benchmark can have several. About 40 checks of services and of the rights of every file were done separately and are not in the table. Of those on level 1, only the one for the rsyslog service is not met. "Now, for everyone" leaves out what only a company needs, such as passwords that expire.

**What everyone gets.** Rarely used file systems and network protocols are off, crashed programs leave no memory contents on the disk, package sources without a valid signature are refused, the time comes from a source that proves who it is, logs are kept after a restart, and only administrators can read the system's scheduled jobs.

**What `SecurityLevel = strict` adds.** These rules get in the way at home, so a company switches them on, in the policy file or in the console:

- Passwords have at least 14 characters with upper and lower case, a number and a sign. The last 24 can't be used again. They change every year: the computer asks for a new one at the login. Someone whose password is already older gets two weeks.
- An account is locked for 15 minutes after 4 wrong passwords (usually 5 minutes after 8). An account without a password can't log in.
- The screen locks after 15 minutes, unless `ScreenLockMinutes` says otherwise. An unused terminal logs out after 15 minutes.
- Nobody becomes administrator with `su`, only with `sudo`. Only administrators schedule jobs with `cron` and `at`. Daily Jobs still work.
- New files can't be read by other people on the computer. No program starts from `/tmp` or `/dev/shm`.
- The computer passes no network traffic on: **no hotspot, and no network for virtual machines and containers.** Traffic with an impossible sender is dropped and recorded.
- The startup menu is locked with a password that nobody knows, so nobody can change how the computer starts. An administrator can set their own in Center → Security → Startup menu, for repairs. Otherwise, repair a computer that no longer starts from the installation USB stick.
- Guard records these changes as notices and not as attacks. Other changes at the same moment still raise the alarm.
- Text consoles show a warning that activity may be monitored.

The password rules are for local accounts; the domain decides for company accounts. What happens at the login when a domain password has expired is not tested yet.

Restart the computer after changing it. `standard` puts everything back. Try it on a few computers first, and make sure that you know the password of an administrator account.

**What we don't follow, and why**

| Rule | Reason |
|---|---|
| Package sources over HTTPS (1.2.1.10) | Ubuntu's servers are used over HTTP. Every package list is signed and checked |
| AIDE (6.3.1) | Paksa Guard compares the system's files with their packages every day |
| rsyslog (6.1.1.1.3, 6.1.2) | Logs stay in the system journal, and `SendLogsTo` sends them on encrypted |
| rsync not installed (2.1.13) | The backup needs it. Its network service is off |
| Time servers (2.3.3.1) | The check looks for them in another file. Ubuntu's own servers are set, with signed time |
| Kernel addresses (1.5.8) | Ours is stricter than the rule: hidden from administrators too |
| Some logs readable by everyone (6.1.3.1) | They list installed packages and the graphics card |
| Message of the day (1.6.4), dot files (7.2.10), a folder in the search path that doesn't exist (5.4.2.5) | Ubuntu's own set-up. Home folders are closed to others |

Level 2 is for places that accept that things stop working. We did not aim for it: among others, it wants separate partitions, no printing, no Bluetooth, USB storage off (use `UsbStorage`) and a complete record of system calls.

Check a computer yourself, without changing it: `sudo scripts/cis-check.sh`. The first lines of [the script](https://github.com/paksaitsolutions/Paksa-OS/blob/main/scripts/cis-check.sh) say what it needs.

## Startup menu lock

Without a lock, someone at the keyboard can change an entry of the menu that shows while the computer starts (GRUB), and become administrator without a password. **Center → Security → Startup menu → Lock** sets a password for that. This is for computers at home too.

- The computer and other systems in the menu start as before, without the password. Changing an entry and GRUB's command line need it. The user name is `admin`, and the keyboard is a US English one there.
- Recovery entries disappear from the menu, and the computer restarts instead of opening an emergency command line when it can't find its disk.
- Someone who takes the disk out, or starts another system from a USB stick, can still read an unencrypted disk. Encrypt the disk in the installer, and set a password in the computer's firmware.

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

A checkpoint of the last record is kept next to the log, so a changed or missing end shows too. Nobody else keeps that checkpoint: a clean check cannot rule out that someone with full control rewrote the log and the checkpoint together. Local event logs are not immutable against a privileged attacker. Use an independently administered log collector for stronger evidence retention.

The independent anchoring protocol is documented in [Guard remote log anchoring](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/GUARD-REMOTE-ANCHORING.md). The preview collector under `services/paksa-log-collector/` accepts bounded ordered batches over mutual TLS, validates sequence/hash continuity, stores them in SQLite and signs receipts using an Ed25519 key. Paksa OS also includes an optional endpoint sender and a separate offline receipt verifier. The verifier checks the pinned receipt signature and identity, validates the local Guard chain through the receipt event, and publishes `/var/lib/paksa-guard/remote-anchor-integrity.json` for Paksa AI's read-only security review. Sender and verifier timers are administrator-enabled only; they are not enabled by default. The status distinguishes anchored-through-receipt, pending newer events, stale, mismatch, error and unavailable. End-to-end testing against a separately deployed collector, key rotation/revocation procedures and operational alerting remain outstanding. The existing TLS syslog sender is unchanged and does not provide signed checkpoints.
