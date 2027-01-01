# Backup

Copies your files to a USB drive once a day, encrypted, and keeps older versions. So a mistake, a broken disk or ransomware can't take your only copy.

## Start

1. Connect a USB drive and open **Backup**.
2. Choose a password. **Write it down:** nobody can recover it.
3. Try **Get files back** once, so that you know how it works.

From now on your home folder is copied once a day whenever the drive is connected.

## What it does for you

- **Older versions stay** for up to two years.
- **It notices ransomware.** If most files change at once, or after a serious alert from [Paksa Guard](Paksa-Guard), old versions are not removed for 60 days. While Guard holds a suspicious program, no backup runs.
- **Get files back** shows each day as a folder. Copy what you need from it.
- **Your files are not locked in.** Backup uses [restic](https://restic.net), so you can restore them on another Linux, Windows or Mac computer with the same password.

## Good to know

- Unplug the drive when you don't need it. Malware that runs as you could damage a drive that stays connected.
- Caches, the Trash and installed Flatpak apps are not included. Opened Vaults are only included in their locked form.
- To go back to an earlier state of the *system*, for example after a bad update, use **Timeshift**. It has to be set up once, and is not a copy of your files.
- To start the backup when you connect the drive, choose the ready-made automation [Back up when I connect my drive](Daily-Jobs#automations-when-this-happens-do-that).
