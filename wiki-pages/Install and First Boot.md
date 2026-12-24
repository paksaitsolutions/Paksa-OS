# Install and First Boot

## Prepare installation media

1. [Download the ISO](Download-and-Verify) and check it.
2. Verify its checksum and GitHub provenance.
3. Use [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie) to write the ISO to a USB drive.
4. Confirm the target USB device. Writing the image erases the selected drive.
5. Safely eject the USB drive when writing completes.

## Boot the live environment

1. Connect the USB drive.
2. Open the computer's one-time boot menu.
3. Select the USB device.
4. Choose **Try or install Paksa OS**.
5. If graphics initialization fails, reboot and choose **safe graphics**.

The live session is intended for evaluation without installing to the internal disk. Do not start the installer until you are ready to make disk changes.

## Install with Calamares

Connect to the internet first, if you can. The installer then also downloads mail, media and other apps. Without internet they come after the first start.

1. Open **Install Paksa OS** from the live desktop.
2. Select language, locale and keyboard options.
3. Create the user account and review the machine identity settings.
4. Carefully inspect the storage and partitioning choices.
5. Review the bootloader target and installation summary.
6. Confirm only when the target disk and planned changes are correct.
7. Complete installation and reboot as instructed.

**Warning:** partitioning and installation can destroy existing data. Maintain a verified backup before proceeding.

The live installer package is designed for the live session and is removed after installation. Persistent desktop integration is provided by `paksa-desktop`.

## Encryption

The project README describes full-disk encryption as an installer option. The actual option depends on the Calamares configuration and detected disk layout. Confirm the choices displayed by the exact ISO; do not assume every machine exposes the same options.

## First login checklist

- Open Paksa OS Center. The **First steps** window helps with protections, a backup, a phone and accounts for children. Then review Security, Speed and Attacks.
- Confirm firewall, AppArmor and automatic update status.
- Connect to Wi-Fi or Ethernet and test audio, Bluetooth and display.
- Open Daily Jobs and enable only the chores you want.
- Open Paksa AI and test local commands before configuring cloud access.
- Open **Backup**, choose a USB drive and a password, and write the password down. Then try **Get files back** once.
- Install available updates from trusted repositories.

## Fingerprint authentication

Fingerprint sign-in is disabled by default. Register a fingerprint in **System Settings → Users**, then enable the PAM integration:

```bash
sudo pam-auth-update --enable fprintd
```

A supported sensor and driver are required. Keep a password-based recovery method available.

## Company-managed computers

If the computer is managed by an organization, the administrator may configure a policy file under `/etc/paksa/policy.conf`. It can enforce supported device, camera, screen-lock, website and cloud-AI restrictions and optionally forward system events. Review the organization's policy before using the device.