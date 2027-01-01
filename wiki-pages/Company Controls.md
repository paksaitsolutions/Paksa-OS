# Company Controls

Everything an IT department needs to look after Paksa OS computers: one policy file, logins with the company account, a console for all computers, and logs that go to your own server. Each part works without the others. For an overview, see [Paksa OS for Business](Business).

| You want to | Use |
|---|---|
| Set the same rules on every computer | [Policy file](#company-policy-file) |
| Let staff log in with their company account | [Company logins](#company-logins-active-directory) |
| See and manage all computers in one window | [Company console](#company-console) |
| Collect security events centrally | [Log forwarding](#log-forwarding) |
| Apply stricter rules for passwords, logins and the network | [Security benchmark](Security-Benchmark) |

> Try every setting on a few computers first. Decide who reviews alerts, how frozen programs are handled and where events are kept.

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
| `SecurityLevel` | `standard`, or `strict` for the [rules after the CIS Benchmark](Security-Benchmark) |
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

## Limits you should know

- Blocking websites and AI services through the computer's own hosts file is a basic control. Use your DNS, proxy or firewall as well, because there are other ways to look up an address.
- USB and camera rules depend on the hardware, its driver and the device the computer started from.
- The policy and the console don't replace full fleet management, identity management or compliance reporting.
- Keep the log server under separate administration, and protect the signing and administrator passwords.
