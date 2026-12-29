# Paksa desktop usability — audit and verification

This change keeps Ubuntu 26.04 LTS, KDE Plasma, Qt, Paksa branding, existing security defaults and privileged helper policy. It intentionally uses native KDE components rather than copying Windows or replacing tested software with a second implementation.

| Area | Existing foundation | Branch change / limits |
| --- | --- | --- |
| Desktop | Paksa light/dark Plasma layouts, bottom panel, launcher, pinned apps, system tray, keyboard navigation | Retained; settings and first-use routes make personalization easier. No new compositor or standalone shell. |
| Files | Dolphin with tabs, previews, search, contextual actions | File Explorer, Trash and Storage Analyzer grouped in Settings. Native operations remain Dolphin. |
| Settings | KDE System Settings, Center search, security/speed/repair | Categorized Center Settings tab, launch entry and direct routes. Quick controls now operate Wi-Fi and audio directly; advanced settings remain native. |
| App Store | Discover and curated catalog | Search/filter recommended apps, full store and update shortcuts. Discovery and install/removal are native. |
| Devices | Existing Device Doctor, Repair and KDE/Ubuntu tools | Network, Bluetooth, printer/scanner, sound and additional-driver entry points, plus a read-only device overview. Not a universal automatic driver installer. |
| Updates | Ubuntu security updates and Discover | Reboot-required status, manual reminder and confirmed system-wide restart scheduling/cancellation via native systemd policy. No forced or silent restart. |
| Recovery | Backups, Timeshift, Repair | Grouped entry points, installed-only backup/restore controls; no claim of full bare-metal recovery. |
| Notifications | Plasma notifications, quick settings, Paksa Guard alerts | Notification settings route; native tray remains the notification centre. |
| AI | Paksa AI local/cloud and existing approval boundaries | Discoverable from Settings; no expansion of privileges or universal cross-app automation. |
| Welcome | Existing first-login security, backup and phone setup | Direct first-step links to device settings, personalization and app store. |

## Verification gates

* Run the repository regression suite before building. The new desktop-experience tests cover route validation, action allowlist, live restrictions, reboot messaging, launchers, mock navigation and source integration.
* Build a non-release ISO. The build's chroot smoke checks launch installed graphical applications offscreen and measure layouts. Verify ISO checksums, BIOS/UEFI structure, artifact and provenance.
* In a disposable VM, boot the ISO in BIOS and UEFI, complete installation with a fresh account, sign out and in, and verify the first steps window opens once and can be reopened.
* Open the launcher by Meta; search and launch applications and settings, open pinned Dolphin, and create/rename/copy/move/delete/restore a sample file. Verify tabs, preview, search and keyboard navigation.
* Open Paksa Center Settings and select every category. Exercise each action and confirm the correct native page. Test direct launcher actions while Center is already running. Verify no false success when a tool is missing.
* In Discover, search an app, install, launch, update and uninstall a harmless test app; cancel an authentication prompt and confirm no change. Verify curated results and no-match state.
* Test network, Bluetooth, printer/scanner, audio and display with supported real devices where possible; verify repair workflows and approval/cancel behaviour. VM hardware coverage alone is not sufficient.
* Verify update check, reboot-required message, restart reminder and no unexpected reboot; verify backup and restore on disposable data, with live-session controls absent.
* Test tray and do-not-disturb, notifications, AI local help and the AI confirmation boundary, and fresh-account welcome. Check 100% and fractional scaling, light/dark appearance, keyboard focus and screen reader.
* Record actual results with environment, ISO checksum and timestamps. Do not merge until CI passes and interactive verification is complete. These manual checks are a checklist, not evidence of successful execution.

## Remaining product work

A fully integrated settings backend for all native modules, richer driver/hardware coverage, bare-metal recovery, expanded cross-application AI, and comprehensive accessibility and on-device usability validation remain separate milestones. Phase 2 adds confirmed delayed restart scheduling with cancellation and manual rescheduling. Avoid advertising them as complete.

## Phase 2: integrated controls

Open Center → Settings → Network and devices → Quick controls to read and change Wi-Fi radio state, speaker volume (0–100%) and mute directly. NetworkManager and WirePlumber perform the actual operations. Reads have bounded timeouts; controls become unavailable when a service or audio sink is missing. Disabling Wi-Fi requires confirmation and all changes are read back. About this computer reports model, architecture, logical processors, memory, root filesystem capacity and kernel without accessing serial numbers, account identifiers or network addresses.

In an installed system, Center → Settings → Updates and restart → Schedule a restart offers 15, 30, 60 and 120 minute delays. It reads the actual system-wide systemd plan before offering actions, requires explicit confirmation, rechecks before changing, and reads back the result. It never offers immediate reboot or forces a reboot through an inhibitor. A current power-off or unknown schedule is not overwritten. Cancel a shown restart and select a new delay to postpone it. The native schedule affects all sessions; save your work first. The UI does not bypass systemd or Polkit. The native OS is the final authority, and an external administrator changing a schedule concurrently can still race the status checks. Scheduling is intentionally disabled in a live session.

The backend unit tests and headless Qt tests cover unavailable services, invalid input, explicit consent and cancellation, status races, readback failure, bounded subprocess execution, live-session restrictions and device data. They use simulated status/mutation results and do not actually restart the machine, disable its Wi-Fi, or change its volume. In a disposable installed VM, test the full native flow including authentication denial, scheduled restart, cancellation, rescheduling and coexistence with other logged-in users; try audio with a real sink and Wi-Fi on supported hardware. Manual hardware and accessibility testing remains mandatory before declaring these controls production-ready.

Remaining milestones: full system-wide accessibility and display controls, broader hardware detection and driver recommendations, graphical bare-metal recovery, cross-application AI and complete interactive verification. Phase 3 adds color and brightness controls and native accessibility routes.

## Phase 3: display and accessibility controls

Open Center → Settings → Desktop and appearance → Display and accessibility. The color selector applies the generated Paksa Light or Dark KDE color scheme through Plasma's native color-only tool; it does not apply a global theme or reset taskbar layouts. Readback comes from KDE's current configuration. The dialog shows logical screen sizes and device pixel ratios reported by Qt.

The brightness control detects only the kernel backlight class through brightnessctl. Choose the desired detected backlight and set 10–100%; the requested percentage is rounded to a real supported hardware step and never requests zero. Before mutation the device and its maximum are checked again, and actual brightness is read back. Missing devices, malformed status, unsupported monitors, permission errors and failed readback are handled without privilege escalation. External monitor DDC/CI, HDR and night-light controls remain native or future milestones.

Start Orca or open its preferences directly. Native controls for text fonts, overall display scaling and additional accessibility features are exposed in the same dialog; these do not yet implement all settings inside Paksa Center. A successful tool launch does not prove the screen reader is speaking. Native KDE resolution/scaling controls retain their preview/recovery behavior. No new package dependencies, services or privileged authorization rules are introduced.

Automated backend and offscreen Qt tests cover the color allowlist, malformed/missing results, backlight/LED isolation, rounding and minimum brightness, device disappearance, failed mutations, readback and accessibility launch result. The tests mock native system changes. On a real installed system, manually test both Paksa palettes without resetting layout, each controllable backlight, external displays, resolution and scaling rollback, screen reader speech and keyboard navigation including at high scale. Do not claim these hardware and accessibility checks have passed until actually performed.

## Phase 4: Intelligent Device Manager — audit before implementation

Existing capabilities reviewed: Hardware Diagnostics already inventories PCI controllers, active drivers and candidate modules; USB devices/interfaces, authorization and driver binding; cameras, audio, inputs, fans, battery/power, memory, storage and Thunderbolt. Display Diagnostics identifies GPU/monitor evidence; Network and Audio Diagnostics examine their native services. Device Doctor handles CUPS queues, printer/scan discovery, Bluetooth radio/adapter and paired device state with evidence-based recovery; the recovery layer separates unavailable data from faults. Paksa AI's check-up already routes many symptoms to these diagnostics. Ubuntu driver tooling, software-properties-qt and fwupd are already packaged. No duplicate drivers, collectors, installer or privileged helper are introduced.

The actual gap was a single driver/firmware review from Settings. Intelligent Device Manager uses existing PCI/USB collectors (USB alias resolution remains in Hardware Diagnostics), reads Ubuntu's driver tool candidates, checks recommended-package installation state with dpkg-query and shows local firmware names, versions and update-capability when provided by fwupd. It explicitly does not infer faults from unbound interfaces, report firmware update availability from inventory, claim a recommendation is a trusted source, install packages, load kernel modules, refresh firmware metadata or flash firmware. Device IDs, GUIDs, serial fields and raw native stderr are excluded from the firmware report. Existing Hardware Diagnostics, Device Doctor and native Additional Drivers are available as next steps.

Open Center → Settings → Network and devices → Intelligent Device Manager, or search for it. The Daily Jobs page uses the existing read-only diagnostic report and private export workflow.

Verification: new parser/collection tests cover allowlisted native commands, module-binding summary, unavailable vs empty results, firmware privacy, package status and integration. Test real Ubuntu driver output for graphics/Wi-Fi, hardware without proprietary drivers, offline and missing tooling, actual firmware and native Additional Drivers; verify Secure Boot and device policy remain intact. Automatic driver installation, firmware update selection/flash, hardware-specific recovery and full device event monitoring remain out of scope until tested on suitable hardware.

## Phase 5: graphical Recovery Center — first increment

Center → Settings → Backup and recovery → Recovery Center (also searchable) consolidates local readiness evidence and guided links to the existing backup, Timeshift, Software Diagnostics, Startup Diagnostics, Check and repair, and Discover update controls. It reuses the installed package/startup diagnostic collectors rather than reimplementing repairs. It distinguishes unavailable information from reported problems and recorded/configured states.

The personal backup summary reads only bounded local metadata; no backup keys, repository credentials, drive identifiers, filenames, or raw diagnostic errors are shown. A recorded backup is not proof that the external repository can be restored; practice restoring a disposable file. Timeshift schedule settings do not prove that snapshots exist. Package and startup checks are read-only, including the existing no-download APT simulation. Free space and restart-marker results are observations, not an overall recovery certification. Checks run in a background worker and can be refreshed; the dialog remains open until the current bounded check finishes. The live-session page explains that it cannot inspect an offline installation and offers no installed-system recovery actions.

Verification gates: unit tests exercise missing, invalid, oversized and nonregular metadata, stale/failed/partial backup records, unavailable and problematic diagnostics, live-mode restrictions, privacy and Settings/search wiring. Offscreen Qt tests exercise the asynchronous view, retry and native hand-off; use the full non-release ISO workflow for Qt and packaging coverage. In a disposable installed VM, test backup with and without media, restore a sample file, review existing and missing snapshots, simulate a failed service/package problem safely, verify recovery routes, test live mode and inspect native authentication. No new privileged helper, package mutation, reset, automatic rollback, offline boot repair, USB writer, or security-policy override is implemented. Those advanced recovery features require separate design, authenticated execution and destructive-operation test gates.


## Phase 5 follow-up: recovery media

Open Center → Settings → Backup and recovery → Create recovery USB, search for it, or open it from the Recovery Center. Select a downloaded Paksa ISO, paste the 64 hexadecimal SHA-256 characters from its trusted release checksum and verify offline. The checker reads bounded regular files only, rejects symlinks and special files, recognizes an ISO9660 primary descriptor, computes SHA-256 incrementally in a cancellable background worker, and invalidates the result if the file changes or the selection is edited. It never reads or writes a raw device. A descriptor and checksum match do not prove authenticity, hybrid boot structure, or functionality; verify release provenance separately.

After verification, explicitly confirm a handoff to KDE ISO Image Writer. The writer is an Ubuntu 26.04 archive package added to the existing post-install download list to avoid enlarging the ISO. The native tool handles the actual image and drive selection, writing and authorization. Select the exact same verified image again, confirm the correct USB drive, and back up its contents first. Paksa does not claim that the writer completed a write or that the image will boot. The handoff requires an unchanged file, an installed writer, an installed system and no applied USB block/read-only policy; checks repeat immediately before launch. The existing native OS policies and authentication remain authoritative. This screen cannot authorize offline repairs, reset a system or bypass drive encryption. No independent privileged writer or new authorization rule is introduced.

Verify on a disposable installed VM and removable USB: checksum success, mismatch, cancellation, changed/replaced image, writer missing, policy restrictions, authorization denial, correct device selection and successful writing. Boot the resulting USB in BIOS and UEFI before relying on it. No physical device was written in the automated tests.
