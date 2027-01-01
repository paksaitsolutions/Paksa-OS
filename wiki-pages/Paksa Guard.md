# Paksa Guard

Paksa Guard runs in the background and watches for signs of an attack. When something looks dangerous, it freezes the program and asks you, instead of silently deciding for you.

![Attack detection and the other protections in Paksa OS Center](images/security-light.webp)

## What it watches

| Sign | Why it matters |
|---|---|
| Hidden decoy files are changed | Ransomware locks every file it finds. Nobody has a reason to touch these. |
| A command line that is controlled from the internet | This is how attackers steer a computer after they get in. |
| Programs that run from unusual places | Installed apps don't start from temporary folders. Harmful ones often do. |
| Many wrong passwords | Someone may be guessing. |
| New programs at start-up, new administrators, changed login rules | Attackers want to stay after a restart and to have full control. |
| Firewall, AppArmor or automatic updates switched off | Attackers turn protections off first. |
| System programs that no longer match their package | They may have been replaced. |

Changes during an installation or update are treated as normal maintenance, so that they don't raise false alarms.

## When Guard freezes a program

Guard pauses a program when its decoy files are touched or when a command line is controlled from outside. The program is not closed and can't do anything until you decide.

1. Open **Paksa OS Center → Attacks** and read what happened and which program it was.
2. If you don't know the program, choose **Stop it**.
3. If you started it yourself and trust it, choose **Let it continue**.
4. If you think that someone is in your computer, choose **Disconnect from the network** on the same page first, and then get help.

> **No alerts does not mean no danger.** Guard watches the signs in the table, not every program and every file. It can be wrong, and a clever attack can avoid it. Keep a backup on a drive that is not always connected.

## Startup menu lock

Without a lock, someone at the keyboard can change an entry of the menu that shows while the computer starts (GRUB), and become administrator without a password. **Center → Security → Startup menu → Lock** sets a password for that. This is for computers at home too.

- The computer and other systems in the menu start as before, without the password. Changing an entry and GRUB's command line need it. The user name is `admin`, and the keyboard is a US English one there.
- Recovery entries disappear from the menu, and the computer restarts instead of opening an emergency command line when it can't find its disk.
- Someone who takes the disk out, or starts another system from a USB stick, can still read an unencrypted disk. Encrypt the disk in the installer, and set a password in the computer's firmware.

## For administrators: the event log

Guard writes events to `/var/lib/paksa-guard/events.jsonl`, which only root can read, and to the system journal. Each line contains the checksum of the line before it, so later changes and a missing end can be noticed. The check runs about every hour by itself. To run it now:

```bash
sudo /usr/libexec/paksa-guard --check-log
```

- The file is changed for a new one at about 4 MB, and three older files are kept. Files are kept longer while a frozen program still waits for a decision, or while a company collector still has to receive events (up to 16).
- If the log is damaged or was changed, Guard keeps the old files in a folder named `damaged-…`, reports it as a critical event and goes on with a new log. Event numbers continue.
- The check prints a value in the form `event:checksum`. Keep it on another computer and compare later with `--check-log --expect EVENT:CHECKSUM`.
- The result is in `/var/lib/paksa-guard/log-integrity.json`. Paksa AI reads it when you ask it to **review guard integrity**.

This makes changes visible, but someone with full control of the computer can rewrite the log and its checkpoint together. For stronger evidence, [send events to a separate server](Company-Controls#log-forwarding).

To compare the system's programs with their packages:

```bash
sudo /usr/libexec/paksa-guard --verify
```

### Signed receipts (preview)

An optional collector can store Guard's events on another computer and sign a receipt for them, so that a rewritten log is noticed. An administrator has to switch it on. It is a preview: it has not been tested in a real company network, and replacing its keys is not solved yet. See [Guard remote log anchoring](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/GUARD-REMOTE-ANCHORING.md).
