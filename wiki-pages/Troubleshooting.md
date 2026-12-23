# Troubleshooting

This page collects common problems implied by the repository build scripts and end-user guides. Hardware-specific issues may require a report with device model and logs.

## Black screen or graphics problem

1. Reboot to the USB/VM boot menu.
2. Choose **Try or install Paksa OS (safe graphics)**.
3. If the issue remains, record GPU model, firmware mode and whether it occurs in live mode or after installation.
4. Open an issue with those details, after removing personal information from logs.

## ISO does not boot

- Re-download the artifact.
- Verify its SHA-256 checksum.
- Verify its GitHub build attestation.
- Confirm the USB writer completed successfully.
- Try another USB port/device.
- Check whether the machine uses UEFI or legacy BIOS and whether Secure Boot settings are compatible.

## Build fails

Run source checks:

```bash
scripts/check.sh
```

For package availability checks:

```bash
scripts/check.sh --packages
```

Common causes include insufficient disk space, missing dependencies, unavailable package mirrors, network/DNS/proxy problems, host GRUB/shim path differences, and interrupted builds leaving mounted filesystems under `build/rootfs`.

The build scripts use mounts and chroot operations; inspect the failed step before deleting the build directory. Do not unmount arbitrary system filesystems.

## VM does not start

Check that QEMU and OVMF are installed. The helper expects `/usr/share/ovmf/OVMF.fd`; package distributions may use a different path. Confirm the ISO in `output/` exists.

## Wi-Fi, Bluetooth or sound problem

- Check that hardware is recognized by the kernel.
- Confirm the correct firmware package is installed.
- Check NetworkManager, Bluetooth and PipeWire service status.
- Provide the adapter/device model and relevant logs when reporting.

## Fingerprint sign-in

Fingerprint authentication is disabled by default. Register a finger in **System Settings → Users**, then run:

```bash
sudo pam-auth-update --enable fprintd
```

A compatible sensor and driver are required.

## Paksa AI cannot store credentials

Unlock KDE Wallet or configure a Secret Service-compatible keyring, then restart Paksa AI. The application intentionally refuses to persist credentials when a secure keyring backend is unavailable.

## Paksa AI cloud request fails

Check connectivity, model access, project billing, API key permissions, or ChatGPT account eligibility. ChatGPT Free website access is distinct from the eligible plan-sharing flow used by the native assistant.

## Paksa AI voice or screen capture does not work

Check audio device selection and session permissions. The microphone starts only after the user begins a voice workflow. Wayland can restrict screen capture; use the supported explicit capture flow and inspect the preview before attaching.

## Package update does not appear

- Confirm the ISO was built after the public update key was committed.
- Check that `config/update-key.asc` was present when the package was built.
- Confirm GitHub Pages deployment completed.
- Check the APT source and signed repository metadata.
- Run `sudo apt update` and inspect signature or version errors.

## Report a bug

Open an issue with the exact action, expected/actual result, Paksa OS version, hardware model, firmware mode, VM/physical status, live/installed status, and relevant logs with secrets removed.

For security vulnerabilities, use private reporting rather than a public issue.