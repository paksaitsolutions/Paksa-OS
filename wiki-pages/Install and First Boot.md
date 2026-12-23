# Install and First Boot

## Create a bootable USB drive

1. Download the ISO and verify it using [Download and Verify](Download-and-Verify).
2. Use [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie) to write the image to a USB drive.
3. Confirm the target drive carefully. Writing the ISO erases the selected USB drive.
4. Safely eject the drive when writing completes.

## Boot the live session

1. Connect the USB drive to the target computer.
2. Open the machine's one-time boot menu or firmware boot selector.
3. Select the USB device.
4. Choose **Try or install Paksa OS**.
5. If graphics initialization fails, reboot and choose **safe graphics**.

The live environment is intended for testing without installing to the internal disk. Avoid starting the installer until important data is backed up.

## Install

1. From the live desktop, launch **Install Paksa OS**.
2. Follow the Calamares steps.
3. Confirm keyboard, locale, user, disk and bootloader selections.
4. Read the partitioning summary carefully before committing changes.
5. Allow the installer to finish and reboot as instructed.
6. Remove the USB drive when the system has shut down or the firmware asks for it.

The installer package is designed for the live session and is removed after installation. The persistent desktop features remain in `paksa-desktop`.

## Full-disk encryption

The project README lists full-disk encryption as an installer option. Availability and exact options depend on the current Calamares configuration and detected disk layout. Review the installer screens on the exact build.

## First login

- Open Paksa OS Center and review its suggestions.
- Open System Settings to configure display, keyboard, users, network and power preferences.
- Connect Wi-Fi or Ethernet.
- Check for system updates through user-facing software/update tools.
- Launch Paksa AI to use local help or configure an optional cloud connection.
- Set up backups before storing important data.

## Fingerprint sign-in

Fingerprint sign-in is off by default. Register a finger in **System Settings → Users**, then run:

```bash
sudo pam-auth-update --enable fprintd
```

A compatible sensor and driver are required.