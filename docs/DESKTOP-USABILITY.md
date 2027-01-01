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

## Phase 5 follow-up: Secure Startup Repair

Existing Startup Diagnostics already inventories failed system and user units, startup timing, timers, mounts and bootloader assets. The existing broad failed-service repair reset all failed state and attempted to restart every failed service. Replace that broad action with a selected-service workflow accessible from Center Settings, search, Recovery Center and Daily Jobs → Startup Diagnostics. It reuses the existing collector and distinguishes reported failures from missing evidence.

Only enabled, failed printing (CUPS), Bluetooth and automatic time synchronization services are eligible. The user selects one entry and explicitly confirms; the existing administrator authorization is required, and the privileged helper independently checks the exact allowlist, installed-session status, enablement and failed state. It starts only the selected unit and verifies active state; normal systemd dependencies may start. The interface refreshes diagnostics after every request, including failure or cancellation. It never resets the global failed state, changes unit enablement, unmasks services or edits bootloader, EFI, mounts, encrypted volumes or Paksa security policies. Unavailable diagnostics and unsupported units require individual investigation. A live session displays guidance only; this is not offline or unbootable-system repair.

Automated tests use mocked diagnostics, authorization, and a fake systemctl command to check the request and privileged boundaries, with offscreen Qt tests for selection, confirmation, cancel, refresh and live mode. In a disposable installed VM, test each supported service with actual administrator authorization and denial; confirm enabled failed versus disabled, masked and already-active behavior; confirm security services and boot configuration are unaffected. Validate live BIOS/UEFI recovery separately. Offline repair and system rollback remain future work.

## Phase 5.4: guided offline system recovery

The existing image includes Calamares/casper, supported filesystem tools, KDE Partition Manager, encryption support, and live/installed startup guidance. Secure Startup Repair intentionally handles only selected enabled failed services of the installed running system. The missing capability was an offline-oriented workflow from the live desktop to review storage context before attempting recovery.

Open the live Paksa welcome screen → **Repair an existing computer**, or Center → Settings → Backup and recovery → **Guided Offline Recovery** (also searchable and available from Recovery Center). In an installed session, the guide routes to existing verified recovery media preparation instead of inspecting active system disks. In the live session, a bounded background lsblk inventory reviews disk and partition names, sizes, known filesystem categories, reported mount state, removable/read-only flags, simple parent links, recognized EFI partition-type markers, and current live-session UEFI visibility. It distinguishes reported live media (including sibling partitions), mounted devices, encrypted/layered devices, possible Linux filesystems, and unknown topology or filesystem. No labels, UUIDs, serials, raw mount paths or diagnostic stderr are retained or exported. The view can be refreshed; selecting a record shows local, backup-first guidance.

These are limited observations: no installed operating system, root filesystem, physical disk health, encryption credentials, filesystem integrity or bootloader validity is identified. Mounted state and device topology may be incomplete or change; the live media identification heuristic may miss indirect/ISO-chain boot layouts. An absence of markers is not proof that a device is unmounted, unused or safe to repair. No mounting, unlocking, raw-device reads/writes, filesystem checks, chroot, GRUB/EFI edits, package operations, or automatic recovery is performed. No new privileged helper or authorization rule is introduced.

The guide offers an explicitly confirmed, untargeted handoff to the already installed KDE Partition Manager in the live session (when inventory includes a record not marked live). Native authentication and device policies still apply; the tool may change or erase disks, so verify the exact device, backup and recovery plan first. The guide does not pass a device or operation to it. The live welcome screen no longer promises that nothing can change before installation.

Automated tests cover bounded JSON parsing, exact live-session gate, fixed read-only command, unavailable/empty distinction, parent disk and live marker propagation, encrypted/EFI/mounted/unknown states, privacy, malformed input, navigation, and graphical refresh/selection/cancel/hand-off. On disposable VMs, boot live BIOS/UEFI media, test internal ext4/btrfs/xfs disks, encrypted and multiple disks, indirect USB media, mounted partitions and inaccessible lsblk; confirm native handoff never chooses a device and no target changes. Physical recovery, restore checks, unbootable installation identity and authenticated offline repair remain separate future work.

## Phase 5.5: secure system reset and rollback

The existing encrypted Restic Backup app already creates/restores personal-file versions; Timeshift already offers system snapshots through its native launcher. The trusted live image already contains Calamares, with explicit partitioning and installation summary steps, and Guided Offline Recovery. A second privileged restore/partition engine would duplicate these tools and could destroy data or undo security settings. The new Center → Settings → Backup and recovery → **Secure System Reset and Rollback** (also searchable and available from Recovery Center) coordinates them instead.

In the installed session the guide reuses the existing bounded personal-backup history and Timeshift schedule readers. A recorded backup or configured schedule does not prove the existence, integrity or restorability of a backup or snapshot; manual snapshots can exist even when scheduling is off. Open Backup to check a separate external copy and test a restore. Prepare verified recovery media if a reinstall is necessary. For rollback, explicitly acknowledge a tested backup, administrator authorization and recovery credentials, verify snapshot/target/exclusions in the native tool, type ROLLBACK and confirm the native handoff; Timeshift itself handles snapshot selection, authority and restore. It may restore older system files and security configuration. No rollback is automatically run, and the guide cannot certify a preserved-home-files restore.

In a verified casper live session the guide offers offline disk review and the existing Calamares launcher only after separate backup/tested restore, ownership or explicit authorization, recovery media/keys, target verification and data-loss acknowledgements; type REINSTALL and confirm a separate handoff. This is guided reinstallation, not a factory reset or a keep-my-files installation. Calamares chooses no target in the Paksa guide; its normal partitioning, encryption, user and installation confirmation remain authoritative. Never erase an organization-managed system without its administrator's approved plan.

Read local management markers by existence only (policy configuration/status, company login, console); block guided rollback/reinstall planning in an installed session if any checked marker exists or is inaccessible. A local live-session management marker or unknown state blocks installer handoff too; live-session data cannot establish the offline target's ownership or management. The route rechecks session, local markers, fixed native tool availability, checklist and typed word after the final confirmation. These are guide-level guardrails, not a replacement for native authorization or an OS-wide management policy. Existing native tools/authorization are unchanged. No hidden or automatic destructive command, disk/snapshot selection, policy modification, credential access or cloud transfer is introduced.

After recovery verify normal startup, encryption and Secure Boot, personal files and sample backup restore; review Guard, firewall, app protection and updates, and reinstall security updates. A managed device requires administrator verification of policy/enrollment. The guide intentionally cannot guarantee a successful rollback or reinstall. Automated tests exercise session and management gates, unavailable tools, fixed native routes, confirmation, cancellation and refresh, including a marker change between review and handoff. Before release, on disposable VMs with recoverable disks, exercise actual Timeshift creation and restore, live Calamares partition review/cancel and reinstall with backup recovery, native authorization, dual-boot/encryption, security state after rollback and managed-device policy. No destructive VM or real hardware recovery has been run in these unit tests.

## Phase 6: Paksa Intelligent AI System Assistant

Paksa AI already includes local and private-model assistance, optional cloud chat, asynchronous Check my computer diagnostics, application launch and desktop action approvals, file tools, workflows, knowledge selection, voice and Guard review. Phase 6 adds a deterministic, offline system guide that connects these features to the newer device, update, display, storage and recovery screens without duplicating their collectors or introducing a second repair engine.

Select **System assistant** on the Paksa AI home screen or type `system assistant`. Choose an explicit topic (for example `help with drivers`, `help with updates`, `help with accessibility` or `help with rollback`). Common explicit how-to questions such as `how do I update my computer` and `how do I roll back my system` also select the corresponding local guide. Each guide explains the existing tool, its limitations and a fixed launch request. The existing local check-up offers up to two optional relevant guide suggestions; it does not infer additional faults or initiate repairs. Guidance performs no inspection, has no provider or model requirement and is recorded with the existing local-only conversation marker (excluded from subsequent cloud chat history). As with other local replies, optional local conversation saving follows the existing preference.

Type the suggested `open ...` command to review a launch approval. The new eight fixed argument vectors open only a Center Settings section, Center security/startup review screen or a named Daily Jobs diagnostic page. Cancelling approval does not launch anything. An accepted launch is a request, not proof that the screen opened or a repair succeeded. Native tools still enforce their own live-session, management-policy and administrative authorization checks. No package install, firmware update, security-policy change, file deletion, reset or rollback is performed by the assistant; no new privileged helper or model-generated command execution is introduced. General questions that are not recognized remain in the existing chat flow.

Automated tests validate all guide aliases and launch routes against the existing Center and Daily Jobs targets, exact request matching, approval and cancellation, missing-tool and process-launch failure, guide suggestions, local history isolation, and preservation of earlier chat/diagnostic behavior. On a disposable installed VM and live ISO, open each guide without configuring an AI provider, review and decline each launch, then approve and confirm the correct native screen. Check the route with Center already open, inspect local-only saved history and cloud history filtering, test keyboard navigation and screen-reader labels at multiple resolutions, and confirm that recovery retains all previous guardrails. These are remaining interactive verification steps, not evidence of an actual VM run.

## Phase 7: Paksa Desktop and File Explorer Enhancements

Dolphin already supplies file and folder operations, tabs, split view, Places, previews, search, Trash, removable storage access and Paksa's existing safety/PDF context actions. Plasma already supplies the taskbar, launcher, pinned apps, window snapping, native desktop customization and accessibility controls. Paksa also already includes Storage Analyzer, Bulk File Renamer and local AI file-name search. Phase 7 intentionally preserves these implementations rather than introducing a separate file manager or a replacement desktop.

Open **Paksa Center → Settings → Files and storage → File Explorer Quick Access**, the **Quick Access** tile on the Home page, the Center taskbar/app-menu action, or search for Quick Access. The new dialog shows seven personal-folder locations (Home, Desktop, Documents, Downloads, Pictures, Music, Videos) reported by Qt's native standard-directory resolver. It supports localized and relocated XDG folders, indicates unavailable locations and folders mapped to Home, and rechecks the selected location before launching Dolphin. If the reported location changes, review it and choose again. Select **Refresh locations** to read the current configured locations without inspecting file contents. The hub does not enumerate files, create directories, mount devices, or prove the path exists or is accessible; Dolphin handles normal access and errors. A live session shows its own folders, not those of any installed system.

Exact Center searches such as `Downloads`, `Documents folder` or `open Desktop` resolve a fixed folder key at launch time and open the configured local file URL in Dolphin. Arbitrary paths and compound commands are not interpreted as these shortcuts. Quick Access also hands off to the existing Trash, Storage Analyzer and Bulk File Renamer; the native tools retain their normal controls and policies. The Desktop Guide covers the default Paksa launcher, taskbar pins, snapping, window navigation and native keyboard shortcut/display controls; it does not change the user's panel or shortcut configuration.

Paksa AI uses the same configured-folder resolver for explicit requests such as `open my Downloads`, including `open my Home`. It now requires the existing local action approval before opening a personal folder, without saving the actual resolved path to the action audit or sending it to a cloud provider. The request is a native Dolphin handoff, not proof of a successful open. Say `open file quick access` for the approval-gated hub. No new privilege, shell action, automatic cleanup, file deletion, permission change, disk mount or indexing service has been introduced.

Verification: test bounded folder keys and encoding, localized and relocated paths, Home redirection, missing tools and paths, exact search shortcuts, already-running Center routing, native handoff, AI approval/cancellation and local-only history. Offscreen Qt tests cover the dialog, changed configurations, selection and cancel, and a real Qt configuration lookup in a temporary home. In a disposable installed VM, create non-sensitive test folders with spaces and localized names, verify actual Dolphin launches, test a relocated folder and missing/removable storage, open Trash and restore a sample file, check tab/split views and native safety menus, test launcher/search and the Desktop Guide on both themes and at multiple scaling settings. Repeat in the live session and verify restrictions on a managed device. These interactive checks remain release gates; automated source tests and ISO structure verification do not establish full desktop usability.

## Phase 8: Comprehensive usability verification

The earlier phases already have focused backend, offscreen widget, package and
ISO structure tests. Phase 8 adds cross-feature navigation journeys against
source, the extracted Debian payload, and the installed ISO filesystem. Exact
Settings labels now resolve to their own displayed actions in Center search,
with no alternative action for unavailable or installed-only settings.
The expanded advisory layout check exercises the newer Center dialogs in
the existing screen/font profiles using safe fixtures. See
[Usability verification](USABILITY-VERIFICATION.md) for the automated gates,
interactive acceptance matrix and evidence requirements. Actual BIOS/UEFI
boot, installed/live desktop, accessibility, backup/restore, managed policy,
and real hardware verification remain distinctly tracked rather than inferred
from successful offscreen or build checks.

## Phase 9: Release candidate and real hardware validation

The dedicated artifact-only candidate workflow extends the existing ISO
checks with BIOS and UEFI QEMU screen captures and a candidate-bound
validation template. The existing VM launcher now supports verified,
separate BIOS/UEFI tests and fresh offline sessions; persistent installations
can boot again without the ISO. See [Release candidate and hardware
validation](RELEASE-CANDIDATE.md). Firmware captures require human visual
review, and physical, installer, Secure Boot, security, recovery and
accessibility outcomes must be actually observed. No public release is
authorized by these checks alone.

## Phase 10: Easier everyday Settings discovery

Center now exposes existing native controls for wallpaper, text size, night light,
keyboard and typing layouts, mouse, touchpad, region/language, date/time and
Flatpak app permissions directly in categorized Settings. The full KDE settings
window is also reachable through Help and assistance. These targets reuse the
existing Center search catalogue, not new privileged tools. A local, clearable
Settings filter matches plain words and familiar aliases (for example, trackpad,
Urdu typing, timezone, background picture). Category and live-session restrictions
remain in effect; filtering or pressing Enter never launches a tool. Direct
navigation resets the filter, and a no-match message explains how to recover.
Native KDE authentication and authorization remain unchanged. Physical device
behavior, available language packs and actual native module interactions require
interactive testing on the candidate.

### Phase 11 — Favorite settings

Pin individual Center settings with **Pin**, remove them with **Unpin**, and
open **Favorite settings** from Home or choose **Favorites** in Settings.
Favorites use the existing category grouping, local filter and native Open
actions. They are stored per user in Center's existing QSettings preferences,
not in cloud storage; only exact known setting labels are retained. Unknown
or malformed entries are ignored. A renamed setting may need to be pinned
again. Installed-only options remain hidden during a live session; missing
native tools cannot be opened. Pinning never launches a tool or changes a
system setting. File Explorer Quick Access and KDE application pins remain
separate features.

### Phase 12 — Application status and native management

Center differentiates installed, not installed, needs attention, and unavailable
local package state. These are read-only dpkg results, not repository availability
or compatibility claims. Filter by status, category, and keyword, or Refresh status
after changing software in Discover. Manage, Find, and Review open Discover's
native search; transaction confirmation, progress, errors, permissions and
package operations remain in the native tools. Software diagnostics opens the
existing read-only diagnostic page to investigate interrupted or broken installations.
The catalogue still describes only the allowlisted recommended applications; it is
not a complete installed-app inventory or security certification.

### Phase 13 — Resumable first steps and migration guidance

The existing installed-session First steps window includes eight optional
review items with direct routes to device, language, appearance, file, app,
update, privacy and backup tools. Marking a step Reviewed is entirely manual and
saved per user; it is not a claim of successful configuration. Opening a tool
does not change the review marker. The separate protection and backup cards
continue to reflect the actual results received from existing diagnostics.
Migration guidance uses verified backups and the existing File Explorer, keeping
originals intact. No file copying, partition mounting, credential import,
Windows executable migration, data erasure or new privileged mechanism is
performed by this guide. The installer and existing setup marker are unchanged.

### Phase 14 — Phone integration and file sharing

Center's Home, Settings → Network and devices and global search now open the
same review screen rather than immediately requesting a firewall change.
KDE Connect continues to handle pairing, file transfer, device management,
clipboard and notification plugins. The guide explains trusted-network pairing,
plugin permissions, incoming files and safe troubleshooting; no phone is
contacted, paired or unpaired, and no files are transferred by the guide.
Explicit Allow/Revoke actions use the existing administrator-authorized helper
with a default-No confirmation and completion feedback. The marker only
records Paksa's permission request; it does not prove active firewall rules,
reachability or pairing. Revocation does not remove pairing and other rules
may still be present. Native firewall settings and network diagnostics remain
available. No new network exception, protocol or privileged operation is added.


## Phase 15 — accessibility and Urdu discovery

Existing KDE font, scaling, keyboard, locale, shortcut and accessibility controls remain authoritative. The new Center Settings guide opens those controls and the existing Paksa display controls, with local English/Urdu guidance and right-to-left layout inside the guide only. Selecting a guide language never changes system settings or starts a native tool. Fixed Urdu aliases support exact global search and Settings filtering, including Arabic keyboard variants; unavailable and installed-only routes retain existing guards. The guide is not a complete desktop translation or evidence of screen-reader compatibility.

Verification: exercise local alias normalization and route availability, explicit Qt search and guide actions, and both guide languages at every existing layout matrix size. Native Urdu input and locale packages, actual Orca speech/navigation, right-to-left human review, hardware and Secure Boot require separate validation.


## Phase 16 — Software compatibility and application migration

Audit: the existing Home/search Windows-app shortcut already linked to Bottles through AppStream; Discover and Flatpak were packaged, the base/optional manifest contained native alternatives, and First Steps already guided backup-first file copying. Neither Wine nor Bottles was in the base/optional manifest. Preserve these existing mechanisms.

The compatibility guide now connects Home, Settings, Search and First Steps to reviewed native alternatives with their limitations, native launchers and Discover search. The fixed Bottles listing is explicitly opened on request; no Windows executable is opened or imported. A bounded local read-only inventory checks PATH and exact Flatpak application IDs only, never executes Wine or Bottles, and cannot establish compatibility. The migration checklist is self-reviewed, not persisted or evidence of successful migration. Existing package/security policy is unchanged.

Verification: source and installed Qt use fixed routes, missing-tool and live-session states, explicit user action, and 12 additional layout measurements for guide and inventory. Real Windows applications/versions, licenses, file formats, macros, plug-ins, actual Flatpak installation, hardware and human migration remain separate validation.


## Phase 17 — Performance and gaming readiness

Audit: Daily Jobs already monitors resource usage and startup, Center Speed controls existing supported power profiles, battery/display diagnostics and Device Manager already inspect the hardware, and the manifest already contains GameMode and Mesa Vulkan drivers. No duplicate tuning service is introduced. The new guide provides a read-only readiness snapshot from existing memory, power and GPU probes, bounded thermal-zone readings, and PATH visibility for game launchers. It links to existing power, performance, driver, display, application compatibility and Discover routes. No process termination, overclocking, automatic power changes, game launch, or package installation is performed. The readings are not performance benchmarks, temperature-safety verdicts or compatibility promises.

UEFI capture remediation: earlier six-minute TCG screenshots sometimes showed a black transition rather than the live desktop. Extend exact-candidate screenshots to 30, 120, 360, 600 and 900 seconds, record machine/memory/vCPU and capture schedule in capture.json, and allow enough workflow time. This improves observation, not the firmware itself; desktop evidence still requires visual review and the exact ISO digest. Hardware, native game/anti-cheat performance, thermal sensor interpretation, Secure Boot and interactive validation remain outstanding.


## Phase 18 — Security and privacy review

Audit: existing Paksa Guard, UFW, AppArmor, Secure Boot, unattended updates, ClamAV, optional DNS filtering, phone/USB/camera controls, Flatpak permissions, isolated banking and Paksa AI security checks remain authoritative. A new read-only review hub in Center Settings, Security and search presents the latest available Center results and fixed review routes. It never changes policy or starts a scan/provider automatically.

Center now distinguishes unavailable firewall/service/firmware checks from confirmed inactive states, and does not offer privileged repair when the state is unconfirmed. AppArmor service presence is not profile verification; DNS configuration is not proof of effective filtering. Missing/malformed/partial Guard feeds are not shown as all-clear; valid events retain existing review/approval actions and event text is plain. No change to privilege boundaries or enforcement. These changes are not a penetration test or full privacy/security certification. Real managed/unmanaged security policy, actual firewall, DNS, hardware, alert handling and human validation remain separate.


## Phase 19 — Network and Connectivity Center

Center → Settings → Network and connectivity (also searchable) offers a local-only snapshot of networking, radio blocks, Wi-Fi/Ethernet connection counts and VPN presence. Existing bounded NetworkManager and rfkill reads do not scan nearby networks, display profile names, contact external servers, change connections or establish internet reachability. Unknown is displayed when local reads are unavailable. Explicit shortcuts open native network settings, quick controls, Daily Jobs Network Diagnostics, System Settings for proxy and sharing, phone integration and privacy review. Full diagnostics may make external probes. VPN presence is not proof of protection; hotspot support, metered data, proxy settings and actual connectivity require hardware and network-policy validation. Live settings may not persist. Regression coverage includes local-only calls, redacted state, missing data, fixed navigation and responsive initial/result layouts.



## Phase 20 — Printing and Scanning Center

Center → Settings → Printing and scanning (also searchable) organizes printer setup, queue review, document scanning, PDF tools, Device Doctor and network connectivity into one task chooser. It retains native printer setup, CUPS, SANE/AirScan, Skanlite and existing approved Device Doctor fixes. A user-requested local readiness check reads only CUPS service state and launcher presence; it does not discover devices, inspect queues or documents, print, scan, restart services or change settings. Queue review remains in native printer settings; Device Doctor is available for explicit discovery and diagnostics. A running service does not establish hardware readiness. Native print test, scanner preview, network printer setup and driver compatibility require actual device validation. Live session settings or saved scans may not persist. Regression tests cover fixed navigation, missing launchers, explicit local checks and responsive initial/result layouts.


## Phase 21 — Storage and Backup Center

Center → Settings → Files and storage → Storage and backup (also searchable) provides a user-requested current-filesystem capacity overview for root and home, with explicit low-space guidance and unavailable states. The locations may share a filesystem and their sizes must not be added together. This is not disk health or a test of backup integrity. The guide uses existing Storage Analyzer, Trash, File Explorer Quick Access, encrypted Backup, Timeshift and Recovery Center tools. Backup and snapshots remain disabled in live media; live capacity may describe temporary volumes. No automatic directory/device scan, deletion, cleanup, mounting, backup or restore occurs. The flow emphasizes independent backups and real restore tests, with regression and responsive layout coverage.


## Phase 22 — Battery and Sleep Overview

Center → Settings → Battery and sleep overview (also searchable) reuses the existing power and sleep diagnostics on explicit request. It reports available charger, power profile, battery charge and reported full/design capacity estimates, kernel sleep states and reported blockers without exposing device or app identifiers or changing settings. Fixed shortcuts open native power settings, Battery & Power diagnostics, display controls and performance guidance. Missing readings remain unknown; an advertised sleep state is not proof of successful suspend/resume, and estimates are not a battery safety or runtime certification. Includes local model, Qt navigation, and responsive initial/result layout regressions.


## Phase 23 — Audio and Meeting Readiness Center

Center → Settings → Audio and meeting readiness (also searchable) reuses the existing bounded audio diagnostics on explicit request. It reports the audio-control service, counts of input/output devices, default route presence, and available volume/mute readings without showing device identifiers. It never records, plays sound, probes cameras, joins a meeting or changes settings. The fixed routes open native sound and Bluetooth settings, Audio Diagnostics, Flatpak permissions, privacy and network reviews. A mute flag or device listing does not prove privacy, working hardware or call quality. Native playback, microphone tests, camera access and real meeting quality require user and hardware validation. Includes model, Qt navigation and responsive initial/result layout regressions.

## Phase 24 — Projectors and Multiple Screens

Audit: native KDE arrangement and scaling, existing Paksa brightness and accessibility controls, and bounded Display Diagnostics already exist. The new Settings workflow reuses the collector on explicit request, reports connected/active/inactive counts and bounded active output modes without connector or GPU identifiers, qualifies the X11 fallback in non-X11 sessions, and links to native arrangement, existing diagnostic and readability controls, notifications and audio readiness. No display modes, privacy settings or screen sharing are changed. Physical visible image, mirroring, scaling, projector privacy, docking and HDMI audio remain human/hardware checks. Model, Qt navigation and initial/result layout regressions cover the added workflow.

## Phase 25 — Software Update and Maintenance Center

Audit: Discover already performs package transactions, Center offers security update settings, confirmed restart scheduling and reminders, Daily Jobs provides no-download APT/dpkg checks and repair simulation, and Recovery Center provides guided recovery. New Settings workflow reads the current restart marker, effective APT periodic configuration and bounded current APT history only on request. It reports latest transaction and upgrade dates/end/error markers without package names, commands, usernames, raw log content or other identifiers. A recorded end is not proof of successful installation; history may be rotated or unreadable, an absent end may mean in-progress work, configured intervals do not prove timers ran, and the restart marker is not comprehensive update evidence. Native Discover remains authoritative. Existing diagnostics, storage, security, confirmed restart, reminders and recovery controls are reached via fixed routes; installed-only update/restart routes are disabled on live media. No repository refresh, signature bypass, package changes, lock removal or restart is performed by this guide. Model, Qt journeys and responsive initial/result layouts are covered. Real installed upgrade, interruption, authentication denial, repaired dependency, restart/readback and recovery validation remain manual.

## Phase 26 — System Health and Diagnostics Center

Audit: Center security/speed checks, Paksa AI Check and Repair and Daily Jobs diagnostic pages already provide detailed findings. The new Settings → Help and assistance overview summarizes ten selected cached checks using fixed, redacted status labels and next-step hints, includes age and refresh-in-progress status, and allows explicit copying of a plain-text report. Refresh invokes existing Center checks; opening the guide starts no new diagnostic, scan or repair. Missing results are not an all-clear, and informational readings are not a health guarantee. Fixed routes open existing native troubleshooting and recovery workflows; live-session reports describe live media only. Hardware fault isolation, real diagnostic/repair workflows and human validation remain outstanding.

ISO versioning: a single direct Build ISO workflow in build.yml allocates versions (the separate caller failed before starting a build and was retired), including full regression, installed Qt/layouts, checksum, candidate manifest, attestation, BIOS/UEFI captures and optional explicitly requested main-only release. Build ISO runs 1–30 predate the accepted version sequence; run 30 was superseded because the historical counter was higher than initially observed. Run 31 allocates 2.0.1, run 39 allocates 2.0.9, run 40 allocates 3.0.0, etc. Failed/cancelled runs consume numbers; reruns retain the original number. All build steps, package branding, manifest and boot jobs use the same validated version. The previous release-candidate trigger is retired on this branch only; in-flight historical candidates retain their 1.0 evidence. No release is published by push or default manual dispatch. Local builds default to 2.0.1; CI is the unique numbered sequence.

## Phase 27 — Accounts and Identity Management Center

Center → Settings → Accounts and security → Accounts and identity overview (also searchable) consolidates the existing KDE Users and screen-locking controls, Family, Company login, privacy and recovery guidance. On explicit request the overview reports current process type, local sudo group membership and the presence of company, policy and family configuration records. It never reads those records, lists people, collects account identifiers or credentials, queries a domain, or changes permissions, passwords or membership. Missing or inaccessible records do not establish account or policy state; group membership is not administrator authorization. From live media, account-changing destinations remain disabled and readings describe only the live session. Native authorization remains unchanged. Real local, family and managed account sign-in, lock/unlock and recovery require authorized human validation.
