# Paksa desktop usability — audit and verification

This change keeps Ubuntu 26.04 LTS, KDE Plasma, Qt, Paksa branding, existing security defaults and privileged helper policy. It intentionally uses native KDE components rather than copying Windows or replacing tested software with a second implementation.

| Area | Existing foundation | Branch change / limits |
| --- | --- | --- |
| Desktop | Paksa light/dark Plasma layouts, bottom panel, launcher, pinned apps, system tray, keyboard navigation | Retained; settings and first-use routes make personalization easier. No new compositor or standalone shell. |
| Files | Dolphin with tabs, previews, search, contextual actions | File Explorer, Trash and Storage Analyzer grouped in Settings. Native operations remain Dolphin. |
| Settings | KDE System Settings, Center search, security/speed/repair | New categorized Center Settings tab, launch entry and direct routes; controls open native modules rather than duplicating them. |
| App Store | Discover and curated catalog | Search/filter recommended apps, full store and update shortcuts. Discovery and install/removal are native. |
| Devices | Existing Device Doctor, Repair and KDE/Ubuntu tools | Network, Bluetooth, printer/scanner, sound and additional-driver entry points. Not a universal automatic driver installer. |
| Updates | Ubuntu security updates and Discover | Reboot-required status and reminder entry point. No unattended forced reboot or automatic restart scheduler. |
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

A fully integrated settings backend, actual scheduled restart (with consent and deferral), richer driver/hardware coverage, bare-metal recovery, expanded cross-application AI, and comprehensive accessibility and on-device usability validation remain separate milestones. Avoid advertising them as complete.
