# Paksa OS usability verification

Phase 8 extends existing regression, package inspection, app-opening, layout,
and ISO checksum/boot-structure checks. It does not replace the desktop, native
file manager, authorization system, or recovery engines. An offscreen widget
test is not an actual boot, native application launch, visual accessibility
review, hardware compatibility check, or proof of data recovery.

## Automated evidence for each candidate

1. **Source**: run the full regression suite (including Qt), the directed
   navigation journeys, syntax/static checks, and the AI tests.
2. **Extracted Debian payload**: run the same journeys after branding/path
   substitution and package extraction, without installing anything on the
   CI host. Confirm that each Paksa executable, Daily Jobs destination,
   desktop action, dialog module and AI guide target is present.
3. **Installed ISO build filesystem**: after the Paksa packages are installed,
   run the journeys again against the actual installed Ubuntu/Qt payload as
   the disposable unprivileged test account with an isolated home. No native
   tool launch, system mutation, cloud provider or recovery operation is
   performed by the journeys. Any suite error, timeout or missing Qt dependency
   fails the build. The existing app-opening smoke tests still run.
4. **Layout review (required)**: the existing offscreen layout checker reviews
   Center, its original pages and the newer Quick Controls, About this
   computer, Display and accessibility, Restart Schedule, Recovery Center,
   Startup Repair, Offline Recovery, Reset and Rollback, Recovery USB, Quick
   Access and Desktop Guide dialogs. It uses fixed or initial-state fixtures
   for potentially active controls, includes live/installed variants of the
   recovery/file dialogs, and measures the existing six screen/font profiles.
   Clipped text, squeezed controls, oversized windows, timeouts, missing scans,
   and openings that fail block the build. Each installed application must report
   a nonempty scan with zero problems.
5. **ISO artifact**: verify checksum, the 2 GB size limit, bootable BIOS and
   UEFI El Torito entries, required Casper/EFI/GRUB paths, artifact upload
   and build provenance. This is structural verification, not a boot test.

Commands in a disposable checkout on Linux with the dependencies from the
Checks workflow:

```sh
PAKSA_REQUIRE_QT=1 QT_QPA_PLATFORM=offscreen python3 tests/test_usability_journeys.py
PAKSA_REQUIRE_QT=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
scripts/check.sh --packages
scripts/package.sh
PAKSA_REQUIRE_QT=1 QT_QPA_PLATFORM=offscreen scripts/check-packages.sh
scripts/verify-iso.sh  # after the actual image has been built
```

Exact displayed Settings labels now use the Settings route directory itself
rather than an approximate match in the global catalogue. The same action is
offered whether opened from Settings or searched by its exact label. If a
tool is missing or is installed-session-only, the exact result explicitly
explains its unavailability and has no Open action; Enter cannot open a
different suggested action instead. General fuzzy search and exact configured
folder shortcuts still work. In particular, a restart reminder must never
open the system restart scheduler in its place.

## Interactive release acceptance matrix

Use the exact verified candidate and disposable virtual disks. Disconnect
physical disks and removable devices from the VM. Never run rollback,
reinstallation, image-writing or destructive storage operations against a
production machine or the host. Begin with a snapshot of the test VM and
known test data (including an independent, tested backup). Use the existing
`run-vm.sh` for a UEFI VM where QEMU/OVMF are available; separately configure
a BIOS VM. Verify each boot path; record which firmware was actually tested.
Check both an installed Paksa system and a live session, and separate
unmanaged from authorized organization-managed test installations.

| Journey | Acceptance criteria | Environment |
| --- | --- | --- |
| Boot, login and first use | Live desktop reaches Plasma, install a disposable disk, boot installed system, create a test account, first steps and Center open, review/unreview checklist items and reopen after relogin, verify migration guidance with disposable backed-up sample data, repeat login | BIOS and UEFI VMs; Secure Boot separately on supported equipment |
| Desktop and Explorer | Launcher and pinned native apps work, taskbar and window snapping, tabs/split view, Places, previews, Trash restore; relocated/localized folder opens correct URL; missing tool/folder is understandable | Live and installed; both themes |
| Settings, search and notifications | Each category/desktop action, exact label and ordinary query reach expected place; pin/unpin with keyboard and pointer, reopen Favorites after relogin, verify separate accounts and live restrictions; no unintended action when Enter/cancel; Do Not Disturb and native settings remain usable | Live and installed; keyboard only as well as pointer |
| Apps, updates, restart | Discover loads, review install/remove/update on test app; restart reminder does not schedule a restart; schedule/cancel a test VM restart with explicit consent; unavailable/offline states clear | Installed VM; connected and offline |
| Display and accessibility | 1024x600, 1280x720, 1366x768, portrait, 1920x1080 and enlarged text; light/dark; tab/focus order; screen-reader speech; supported brightness/readback and resolution confirmation/revert | VM plus real display/backlight and assistive technology |
| Devices | Wi-Fi, Bluetooth, audio, camera, display, printer, scanner, input, USB; recommended drivers and firmware inventory reflect real hardware; missing tools and offline state honest | Supported real hardware; VM for basic virtual devices |
| Backup and recovery | Restore fixture file from independent backup; snapshot restore in disposable VM; verify image/checksum, cancel image writer; inspect live disks; cancel native installer; explicitly test authorized reinstall on sacrificial disk | Disposable VM and dedicated reversible test media |
| Startup repair and safeguards | Failed test service, unsupported service, cancel, denied authorization, managed restrictions; legitimate selected retry and readback; never modify boot/security blindly | Installed unmanaged and managed VM; live restrictions |
| Paksa AI | Local guide needs no AI account; agree/decline launch; native destination matches, no misleading success claims; local-only history excludes sensitive paths; optional provider stays separate | Live and installed; offline and configured test provider |
| Security after change/recovery | Guard, firewall, app isolation, update policy, administrator restrictions, encryption/Secure Boot, backup and enrollment checked again after restore/reinstall | Installed VM and hardware as applicable |
| Performance/stability | Record startup, application launch, idle memory and responsiveness; suspend/resume; repeated open/close and session activation; no crash or unexpected background service | Low-resource VM and representative real devices |

Record an actual result for every row and variant, not just a planned test:
candidate commit SHA, ISO SHA-256, workflow/artifact URLs, firmware, VM or
hardware model, OS/session mode, locale, theme, resolution/scaling, expected
and observed result, pass/fail/blocked/not run, test date, tester and sanitized
evidence. Do not record personal data, private paths, credentials or sensitive
device identifiers. Keep failures open and rerun affected checks after fixes.

No physical device or interactive VM test is implied by a successful
automated gate. A public release requires human/integration verification
appropriate to the claimed hardware, recovery and usability support.
- Phone integration: on a trusted network with a representative physical phone, verify opening the guide makes no change; cancel and explicitly authorize Allow/Revoke; review actual firewall state, pair/unpair in KDE Connect, transfer disposable files both ways, test clipboard and notifications with non-sensitive data, revoke plugins and verify behavior. Exercise denied authorization, missing native app, offline/isolated network and managed policy. Do not equate a permission marker or VM screenshot with successful pairing.
