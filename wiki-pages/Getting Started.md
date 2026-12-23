# Getting Started

This guide takes you from checking the project to running Paksa OS for the first time.

## 1. Check the hardware

Review [System Requirements](System-Requirements). For a first test, use a virtual machine with 4 GB RAM, four virtual CPUs, and a 40 GB virtual disk. A VM is the safest way to evaluate a development ISO.

## 2. Obtain a build

Use [Download and Verify](Download-and-Verify). The repository defines a GitHub Actions workflow called **Build ISO** that produces an `iso` artifact when a run completes successfully. A release artifact does not exist merely because a workflow is defined.

## 3. Boot it safely

Attach the ISO to a VM or write it to a USB drive. Boot using the normal menu entry. If graphics fail, restart and select **Try or install Paksa OS (safe graphics)**.

The live session lets you inspect the desktop without intentionally installing the OS to the computer's internal disk.

## 4. Explore the desktop

Look at the taskbar, application launcher, system tray, desktop settings, and Paksa OS Center. The Center provides shortcuts for common setup tasks and security/performance checks.

Open **Paksa AI** from the application launcher to try its local help mode. The local mode works without an API key or internet connection for its supported OS operations.

## 5. Install only after testing

Back up important data before installation. Launch **Install Paksa OS** from the live desktop and follow the Calamares installer. Disk partitioning and installation can overwrite data. Read each disk and bootloader choice carefully.

## 6. Continue with the guides

- [Paksa AI](Paksa-AI)
- [Security and Privacy](Security-and-Privacy)
- [Build from Source](Build-from-Source)
- [Troubleshooting](Troubleshooting)

## Development-version caution

The README describes version 1.0 as early development. Expect incomplete polish, hardware-specific issues, and changes between builds. Test the exact ISO you intend to deploy.