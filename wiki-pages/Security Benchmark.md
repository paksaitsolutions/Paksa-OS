# Security Benchmark

How Paksa OS compares with the CIS Benchmark, a list of security settings that many banks and auditors use, and what the strict level changes.

We compared Paksa OS with version 1.0.0 of the [CIS Benchmark](https://www.cisecurity.org/benchmark/ubuntu_linux) for Ubuntu 26.04, level 1, workstation. The check was done with OpenSCAP and the rules of [ComplianceAsCode](https://github.com/ComplianceAsCode/content), which its authors still call a draft.

**This is our own check. Paksa OS is not certified by CIS, and an auditor has to judge your own computers.**

| Level 1, workstation | Met | Not met | Doesn't apply |
|---|---|---|---|
| Paksa OS before this work | 269 | 96 | 28 |
| Paksa OS now, for everyone | 304 | 63 | 26 |
| With `SecurityLevel = strict` | 354 | 13 | 26 |

These are single checks on a running system in a virtual machine; one rule of the benchmark can have several. About 40 checks of services and of the rights of every file were done separately and are not in the table. Of those on level 1, only the one for the rsyslog service is not met. "Now, for everyone" leaves out what only a company needs, such as passwords that expire.

## What everyone gets

Rarely used file systems and network protocols are off, crashed programs leave no memory contents on the disk, package sources without a valid signature are refused, the time comes from a source that proves who it is, logs are kept after a restart, and only administrators can read the system's scheduled jobs.

## What strict adds

These rules get in the way at home, so a company switches them on, with `SecurityLevel = strict` in the [policy file](Company-Controls#company-policy-file) or in the console:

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

Restart the computer after changing the level. `standard` puts everything back. Try it on a few computers first, and make sure that you know the password of an administrator account.

## What we don't follow, and why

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

## Check a computer yourself

This changes nothing: `sudo scripts/cis-check.sh`. The first lines of [the script](https://github.com/paksaitsolutions/Paksa-OS/blob/main/scripts/cis-check.sh) say what it needs.
