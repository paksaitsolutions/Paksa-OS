# Getting Started

This guide helps you evaluate Paksa OS safely, understand its main components, and decide whether to install it.

## 1. Start with a virtual machine

For a first evaluation, use 4 GB RAM, four virtual CPUs and a 40 GB virtual disk. This is a practical test profile, not a formal performance guarantee. Virtual machines reduce the risk of changing your physical computer's disk or boot configuration.

See [System Requirements](System-Requirements).

## 2. Obtain and verify an ISO

The repository defines a manual GitHub Actions workflow named **Build ISO**. Run it on the intended branch and download the `iso` artifact after a successful build.

Verify the checksum and GitHub build provenance before booting. Follow [Download and Verify](Download-and-Verify).

## 3. Boot the live session

Attach the ISO to your VM or write it to a USB drive. Select **Try or install Paksa OS**. The live session lets you explore the desktop without intentionally installing to the internal disk.

If graphics initialization fails, reboot and select **safe graphics**.

## 4. Explore the core experience

- Open the application launcher and explore the KDE Plasma desktop.
- Open **Paksa OS Center** and review Security, Speed and Attacks.
- Open **Paksa AI** and type `help` to see available local commands.
- Open **Daily Jobs** to review optional chores. Jobs are off until enabled.
- Review the security status and understand what is local, optional or administrator-controlled.

## 5. Understand the security model

Paksa Guard monitors selected local signals and may freeze certain suspicious process groups. Review any alert carefully. A frozen program is not automatically confirmed malware; the user must decide whether to stop it or allow it to continue.

Company policy features are optional and require an administrator-configured policy file. See [Paksa Guard and Company Controls](Paksa-Guard-and-Company-Controls).

## 6. Configure Paksa AI only if needed

Local OS help does not require an API key, ChatGPT account or internet connection. Cloud AI is optional and requires a supported ChatGPT sign-in or your own OpenAI API key. API-key usage is billed separately by OpenAI.

Do not attach confidential material unless your organization's policy permits it.

## 7. Install only after testing

Back up important data. Launch **Install Paksa OS** and carefully review the Calamares disk, partition and bootloader selections. Installation can overwrite data.

## Development-version caution

Version 1.0 is marked early development. Test the exact build on the hardware and firmware configuration you plan to use. Report reproducible issues with logs after removing personal data and credentials.