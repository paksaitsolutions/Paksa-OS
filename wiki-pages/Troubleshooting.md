# Troubleshooting

Use this guide to collect useful evidence before reporting an issue. Hardware and firmware problems may require testing on the actual target device.

## Something does not work: start here

Open **Paksa OS Center → Repair**. It checks internet, printer, sound, disk, software and more, and shows a repair button next to each problem that it can repair. The search box at the top of Center finds every setting and tool.

## Black screen or graphics issue

1. Reboot to the ISO boot menu.
2. Select **Try or install Paksa OS (safe graphics)**.
3. Record GPU model, firmware mode and whether the issue occurs in live mode or after installation.
4. Test a current graphics driver only in a controlled environment.

## ISO does not boot

- Download the artifact again.
- Verify its SHA-256 checksum.
- Verify its GitHub build provenance.
- Recreate the USB media with a trusted writer.
- Check UEFI/legacy boot mode and Secure Boot configuration.
- Try another USB port or drive.

## Build fails

Run the checks first:

```bash
scripts/check.sh
scripts/check.sh --packages
```

Common causes include insufficient disk space, package mirror/network failure, missing build tools, unavailable package names, host GRUB/shim path differences and interrupted mounts under `build/rootfs`.

Inspect the failed step before cleaning the build directory. Build scripts use mount and chroot operations; do not unmount arbitrary system filesystems.

## QEMU/OVMF does not start

Check QEMU and OVMF installation. The helper expects `/usr/share/ovmf/OVMF.fd`; adjust the path if your distribution stores firmware elsewhere. Confirm the ISO exists under `output/`.

## Computer overheating or fan problem

Ask Paksa AI to check cooling and temperature. It reads available Linux temperature sensors and fan fault telemetry without changing cooling controls or running stress tests.

- Keep air vents unobstructed; use a laptop on a hard, flat surface.
- Reduce demanding workloads and close applications you do not need.
- Power down before cleaning external vents. Follow the manufacturer's cleaning guidance.
- A fan reporting zero RPM may be using a normal fan-stop mode; compare temperature and firmware status.
- If temperatures remain very high, the computer shuts down unexpectedly, or a fan reports a fault, stop demanding workloads and arrange service. Never open a power supply.

Sensor availability and thresholds vary by hardware. Missing telemetry is not proof of a cooling failure, and these readings are not a substitute for manufacturer diagnostics.

## USB device or phone not detected

Ask Paksa AI to check USB devices. It distinguishes unavailable inventory, no external device reported, a device with no active USB configuration, and a device blocked by USB authorization policy.

- Use a known data-capable cable; charge-only cables cannot transfer data.
- Connect directly to the computer rather than through an unpowered hub or dock.
- Try another port and select the phone's file-transfer mode when prompted.
- If a work or school policy blocks USB devices, contact the administrator. Do not bypass authorization controls.
- A USB interface without a bound kernel driver is not automatically faulty; some devices use user-space drivers. Check the exact model against signed distribution packages or manufacturer Linux support.

Paksa only reads USB metadata. It does not authorize devices, load drivers, change permissions or install firmware.

## Webcam or camera not detected

Open **Paksa OS Center → Repair** and ask Paksa AI to check the camera. The check distinguishes unavailable inventory, no reported camera node, a missing device node and restricted current-user access. If the camera is visible but an app cannot use it:

- Open the physical privacy shutter and check the camera function key.
- Check camera enablement in BIOS/UEFI and the USB cable/port for external cameras.
- Review the application's camera permission and desktop privacy controls.
- Close other video-call applications that may already be using the camera.
- Use only signed distribution or manufacturer drivers.

A visible device node does not prove that image capture works. Privacy: Paksa only reads camera metadata and access permissions. It never opens the camera, activates its indicator, captures images or records video.

## Wi-Fi, Bluetooth, audio or display problems

- Check whether the device is detected.
- Confirm firmware and driver availability.
- Check NetworkManager, Bluetooth and PipeWire service state.
- Test suspend/resume and external displays.
- Include the adapter or device model and relevant sanitized logs in a report.

## Paksa Guard alert or frozen process

A Guard warning is an indicator, not a definitive malware verdict. Open Paksa OS Center → **Attacks**, inspect the event title and program, and decide whether you recognize the activity.

If the program is unknown or the event suggests a remote shell or ransomware-like behavior, do not casually allow it to continue. Disconnect from the network if compromise is suspected and seek trusted incident-response help. Preserve the event log and relevant system journal entries.

For diagnostic checks:

```bash
sudo /usr/libexec/paksa-guard --check-log
sudo /usr/libexec/paksa-guard --verify
```

The installed command name follows `OS_ID`.

## Company policy not applied

- Confirm the file is `/etc/paksa/policy.conf`.
- Ensure it is owned by root and not writable by group or others.
- Validate with `sudo /usr/libexec/paksa-policy --check /etc/paksa/policy.conf`.
- Inspect the system journal for policy service errors.
- A malformed policy is rejected; previously applied settings remain.

Do not enable USB storage blocking on a system booted from USB storage. The policy validator rejects that configuration.

## Company log forwarding fails

Check server hostname, port, CA trust and optional client certificate/key pairing. The sender verifies the server certificate and retries after connection failures. Inspect the system journal for the Paksa log-sender service. Do not disable TLS verification to work around certificate errors.

## Daily Jobs

- **No work runs:** confirm that the specific job is enabled in Daily Jobs.
- **Downloads not sorted:** check that the XDG Downloads folder exists and that the files are recognized, finished files older than the configured threshold.
- **PDF conversion fails:** check source file validity, file type and whether Bubblewrap/LibreOffice are installed. Originals are moved to the "Could not convert" folder when conversion fails.
- **Undo cannot restore a file:** the file may have been moved, renamed or replaced since the job ran. Resolve the path conflict manually.
- **Reminder missing:** check date/time and user-session notifications. Missed reminders are bounded to a 12-hour late-delivery window.

## Paksa AI

- **Local command unavailable:** type `help` and confirm the intended `paksa-desktop` package.
- **Credential storage fails:** unlock KDE Wallet or configure a Secret Service-compatible keyring.
- **Cloud request fails:** check connectivity, model permissions, account eligibility and API project billing.
- **Document extraction is empty:** verify the file format and, for PDF, selectable text.
- **Selected-window capture unavailable:** the portal/backend must support user-selected window capture. It intentionally does not fall back to full-screen capture.
- **Voice does not hear you:** check in Sound settings that the right microphone is chosen and not muted. If it writes the wrong language, choose yours under **Voice → Language I speak**. If words are wrong, install **Exact** under **Voice → Install or change the private voice**.

## Mail, media or other apps are missing after installation

They are not on the ISO and come over the internet. Open Paksa OS Center: it shows **Some apps are not here yet** until they are installed. Connect to the internet and choose **Download now**. To see why it doesn't work:

```bash
journalctl -u paksa-get-apps
```

## Report a bug

Include exact steps, expected and actual behavior, Paksa OS version, hardware model, firmware mode, VM/physical status, live/installed status and sanitized logs. Never include passwords, API keys, private signing keys or personal documents.

For vulnerabilities, use private reporting rather than a public issue.


## Printer
### Printer fault explanations

Device Doctor reads CUPS queue status and reason text to identify common conditions such as paper jams, empty paper trays, open covers, low or empty ink/toner, unreachable printers, and driver/backend failures. Paksa AI presents only recognised fault categories and bounded guidance; it does not execute printer-driver commands or clear a jam. A stopped queue can still offer the existing explicit re-enable action, while other faults open printer settings for user review.
 Setup Assistant

Open Daily Jobs → Device Doctor, choose **Check now**, and then **Add a printer** when CUPS is ready. The assistant opens the packaged system-config-printer application; it does not add queues, fetch drivers or alter firewall settings itself.

- **USB:** power on the printer, connect its USB cable and choose the discovered USB device.
- **Network:** connect the printer and computer to the same trusted local network. Prefer IPP Everywhere/AirPrint when offered; secure IPP is preferred when the printer supports it.
- **Driver selection:** use a driverless option where possible. Otherwise select the exact model from Ubuntu's signed package sources or the manufacturer's official support site. Do not run driver installers from untrusted websites.
- **Verification:** print a test page, then return to Device Doctor and rerun diagnostics.

If CUPS is inactive, start the print service with the explicit administrator-approved action first. Paksa never deletes queued print jobs during setup.


## Scanner Setup Assistant

Open Daily Jobs → Device Doctor and choose **Check now**. The report now includes SANE scanner discovery and a **Set up a scanner** action.

- **USB scanner:** connect the powered-on device directly. Device Doctor distinguishes a USB device visible to the hardware probe from a scanner that SANE can actually use.
- **Network scanner:** connect the scanner and computer to the same trusted local network. Driverless eSCL/AirScan discovery is preferred when supported.
- **Driver support:** use a SANE backend from Ubuntu's signed repositories or the manufacturer's official support site. Avoid third-party driver scripts.
- **Scan test:** open Skanlite, select the device, preview one page and save a test scan.

Diagnostics only enumerate scanner discovery information. Paksa does not read, scan or upload documents.


### Scanner detection results

Paksa AI distinguishes a scanner that SANE can use from USB scanner hardware that is visible but has no usable SANE device entry. It also reports when scanner discovery tools are unavailable or fail, rather than incorrectly claiming that no scanner is connected. When USB hardware is detected, check power and cabling and use a supported SANE backend from Ubuntu's signed repositories or the manufacturer's official Linux support. These checks do not install drivers or access scanned documents.

## Keyboard, mouse or touchpad not responding

Ask Paksa AI to **check my keyboard** or **check my mouse**. The local check reads Linux input-device names, driver links and device-node access metadata; it never reads keystrokes, pointer movement or touch events.

- **Device not listed:** check its power, batteries, USB cable/receiver, Bluetooth connection and physical switches.
- **Listed but node missing:** reconnect it and inspect its driver and USB/Bluetooth status in Hardware Diagnostics.
- **Access restricted:** review desktop session policy. Do not apply broad permission changes to input devices.
- **Laptop touchpad:** check its hardware function key, firmware setting and KDE touchpad settings.

A listed device does not prove that its keys or buttons physically work; this check verifies operating-system visibility, not user input.

## USB flash drive or external storage not opening

Ask Paksa AI to **check my USB drive** or open **Hardware Diagnostics → Removable Storage**. Paksa distinguishes a drive that is not detected, detected but not mounted, read-only, or reporting no filesystem.

- **Not detected:** reconnect directly, try another port/cable, and check USB diagnostics.
- **Detected but not mounted:** select it in the file manager. If mounting fails, inspect the filesystem and system logs before attempting repair.
- **Read-only:** check a physical lock switch and system/device write-protection policy. Back up readable files.
- **No filesystem reported:** do not format a drive that may contain important data. Seek recovery help before making changes.

Paksa's check is read-only. It does not mount, format, repair, eject or modify removable storage, and it does not assume an unrecognised filesystem means the drive is empty.

## USB device and driver diagnostics

Open **Hardware Diagnostics** and choose **Run hardware and USB diagnostics**. Paksa lists USB vendor/product IDs, readable device names, interface types and currently bound kernel drivers. Where the system can resolve a module alias, possible module names are shown as suggestions.

An unbound interface is not automatically a missing driver: many scanners, printers and other USB devices communicate through user-space drivers. Check the exact device model and use Ubuntu's signed packages or the manufacturer's official support instructions. Paksa does not automatically load kernel modules, change device permissions or install firmware.


## Bluetooth pairing and connection help

Open **Paksa OS Center → Device Doctor**, run diagnostics, then choose **Pair or connect a Bluetooth device**. The assistant checks whether the Bluetooth service and controller are available, whether the radio is powered or blocked, and whether the adapter reports itself discoverable or pairable.

Put your accessory into its own pairing mode, open KDE Bluetooth Settings, select the exact device, and verify any PIN/passkey on both devices. Accept only a request you initiated for a device you recognize. For an already paired device, choose Connect in settings. If it will not connect, check its charge, distance and whether it is still connected to another host.

Paksa does not automatically pair, trust, connect, disconnect or remove devices. Hardware radio blocks must be cleared with the physical switch or firmware controls; Paksa cannot override them.


## Weak or unstable Wi-Fi signal

In Paksa OS Center → Network Diagnostics, run the one-time diagnostics and review Wi-Fi Link Quality. Paksa reads the current connection's signal strength, frequency and transmit rate from the active interface. It does not scan for nearby networks or collect saved Wi-Fi passwords.

- **Excellent/good:** signal is generally healthy; investigate DNS, router, VPN or upstream connectivity if websites still fail.
- **Fair/weak:** move closer to the access point, reduce walls and interference, or try another supported band/location.
- **Disconnected/unavailable:** check the Wi-Fi radio, airplane-mode switch, adapter and Network Settings.

Signal strength is a local snapshot, not a guarantee of internet speed. Network congestion, access-point load and interference can still affect performance.


## Network fault isolation and recovery

Network Diagnostics now checks whether connected interfaces have a global IPv4/IPv6 address and combines that evidence with radio state, default route, DNS and verified TLS. The report identifies the most likely failure point and recommends a targeted next step:

- **No link:** check Wi-Fi association or Ethernet cable.
- **No global address:** reconnect from KDE Network Settings; if persistent, check router DHCP or ask the network administrator. This is an address-assignment symptom, not proof that DHCP alone is at fault.
- **No default route:** review router and gateway assignment.
- **DNS failure with TLS success:** review the resolver while preserving managed-network/VPN DNS policy.
- **DNS works but TLS fails:** check captive portal, proxy, firewall policy, VPN restrictions or ISP availability.

A failed ping alone is not treated as proof of router failure. Paksa does not blindly reset networking, change static IP settings, disable VPN/firewall protections or replace DNS configuration.


## Printer reports a queue or hardware error

Open **Paksa OS Center → Device Doctor** and run diagnostics. Paksa now recognizes common CUPS queue reasons such as paper jams, empty trays, open covers, low/empty toner or ink, unreachable printers and print-filter/backend failures. It provides a specific next step without echoing arbitrary printer-supplied reason text.

- Clear jams and load paper according to the printer panel/manual.
- Check cover/door status and consumables.
- For an unreachable network printer, check power, cable, same-network connectivity and its configured address.
- For filter/backend errors, review the trusted distribution driver/backend and CUPS logs; do not run random driver installers.
- Re-enable a disabled queue only after correcting the underlying condition. Existing queued jobs are preserved.


## No sound, missing microphone or Bluetooth audio trouble

Open **Paksa OS Center → Audio Diagnostics** and run the check. It inspects PipeWire, PipeWire Pulse and WirePlumber user-session services, available output/input devices, default routes and mute/volume state. It does not record or listen to audio.

- **No output:** check speaker/headphone power, cable, HDMI/USB connection and selected output profile.
- **No microphone:** check the microphone connection, physical mute switch, privacy controls and input profile.
- **Muted/zero volume:** unmute and raise the default output in Sound Settings.
- **Bluetooth audio:** check headset connection and select the intended playback or call profile.
- **Audio services unavailable:** save active work, then use Restart Audio Services. This restarts only your user-session PipeWire/WirePlumber services and may interrupt calls, recordings and playback. Run diagnostics again afterwards.

If only one application is affected, check its own output device, volume, browser-tab mute and audio permissions.


## Black screen, external monitor or incorrect resolution

Open **Paksa OS Center → Display Diagnostics**. Paksa checks the KDE monitor layout (or X11 outputs when available), connected/disabled displays, active resolution and refresh rate, and PCI graphics-driver binding.

- **Monitor not detected:** check monitor power/input, reseat HDMI/DisplayPort/USB-C, reconnect the dock and try another port or cable.
- **Connected but disabled:** open Display Configuration and enable the intended display.
- **Black screen or flicker:** verify the monitor input and cable, then select a supported resolution and refresh rate in KDE Display Configuration.
- **GPU driver not bound:** check Ubuntu-supported signed drivers for the exact GPU and Secure Boot state. Do not run third-party driver scripts.
- **Only one application is affected:** check that application's graphics and rendering settings.

A missing display-query utility is reported as unavailable, not as proof of hardware failure. Paksa does not change resolution, refresh rate, drivers, Secure Boot or boot parameters automatically.


## Slow boot, failed services or startup applications

Open **Paksa OS Center → Startup Diagnostics**. Paksa checks system and user-session failed units, measured systemd boot time, slow startup units, `/etc/fstab` validation, common bootloader assets and enabled desktop autostart entries.

- **Failed system service or mount:** review the named unit and its dependencies before changing anything. Do not blindly restart or disable core services.
- **Failed user service:** check the related application and whether it is expected to start at login.
- **Mount-table validation issue:** compare `/etc/fstab` UUIDs and mount points with actual disks. Preserve a recovery path before editing.
- **Slow boot:** use timing as a clue, then inspect the boot critical chain. A slow unit is not automatically the cause.
- **Bootloader concern:** Paksa inventories common GRUB/systemd-boot assets only. It does not verify bootloader integrity or repair EFI/GRUB entries.

The checks are read-only. Paksa does not restart or disable services, edit mount configuration, change boot order or modify bootloader files. Raw journal messages and filesystem configuration contents are not displayed or sent to cloud AI.


## Battery drains quickly, will not charge or power profile seems wrong

Open **Daily Jobs → Battery & Power**. Review current charge, estimated full-charge capacity relative to design capacity, charge cycles when exposed, adapter status and active power profile.

- **Low estimated battery health:** back up work and arrange a battery health assessment. The estimate comes from kernel-reported capacity and is not a calibrated laboratory test.
- **Adapter detected but battery discharges:** check adapter rating, cable and port. Review any vendor charging limit or smart-charging feature; this reading alone does not prove a fault.
- **Battery not charging while plugged in:** some systems intentionally pause charging at a configured threshold.
- **Short runtime:** consider Balanced or Power Saver mode when running on battery.
- **No battery detected:** normal on desktop computers; some devices do not expose battery telemetry through Linux.

Paksa only reads hardware and power-policy status. It does not alter firmware, charging limits, power profiles, CPU governors or thermal controls.


## Applications fail to install, update or open after an update

1. Open **Daily Jobs → Software Diagnostics**.
2. Run the read-only checks and review dpkg state, APT dependency consistency and the simulated repair summary.
3. If another package operation is running, let it finish and repeat the check.
4. If repository signatures or metadata are reported as invalid, do not disable signature verification. Verify the configured Ubuntu or publisher repository and its signing key.
5. Open **Discover Software Center** to inspect and approve any package changes. Review proposed removals carefully before confirming.
6. If the filesystem is full, free space before attempting package recovery.

The diagnostic never performs package installation, removal, upgrade or configuration. Its simulation uses local package indexes and does not establish that repositories are currently reachable.


## Connect an already-paired Bluetooth device

In **Paksa OS Center → Repair** or **Daily Jobs → Device Doctor**, run the Bluetooth check. If Bluetooth is on and no paired device is connected, Paksa can offer a **Connect** action for devices that BlueZ already reports as paired. Choose it only for a device you recognize and have powered on nearby. Paksa asks BlueZ to connect to that exact paired address, then reruns diagnostics; it does not pair, trust, or remove devices. If the device is not already paired, use KDE Bluetooth Settings and verify the pairing request on both devices.


## USB printer detected but not installable

Open **Daily Jobs → Device Doctor** and run the printer check. If Linux exposes a USB printer-class interface but CUPS reports no usable USB connection, check printer power and the USB cable, reconnect it, and run the check again. If the connection appears but no queue exists, add the printer in System Settings → Printers; prefer driverless IPP when supported. Use only drivers from trusted distribution repositories or the printer manufacturer. Paksa distinguishes missing diagnostic data from a confirmed hardware or driver fault and does not install drivers automatically.


## Laptop will not sleep, wakes immediately or has suspend trouble

Ask Paksa AI to **check sleep and wake**. The read-only check reports kernel-supported sleep states, available suspend memory modes and the number of active systemd inhibitors. It does not expose inhibitor application details or terminate applications.

- **An inhibitor is reported:** save your work and close applications that may be preventing automatic sleep. Some media, backup, remote-session and presentation applications intentionally inhibit sleep.
- **No sleep states are reported:** check BIOS/UEFI power settings, firmware updates and whether the system is running in a virtual machine. Some hardware does not expose suspend support.
- **Sleep is supported but resume still fails:** this inventory cannot test the actual suspend/resume cycle. Check firmware and kernel updates, then collect a focused system journal report after reproducing the issue.
- **Black screen after waking:** check graphics-driver support and external dock/monitor behavior; avoid forcing repeated hard power-offs when data may be writing.

Paksa does not force suspend, change lid-close behavior, alter sleep modes, terminate inhibitors or modify firmware settings. A supported sleep state does not guarantee that the device's firmware and drivers can resume correctly.


## Computer crashes, restarts unexpectedly or shows a blue screen

Ask Paksa AI to **check crashes and unexpected restarts**. It examines the previous boot's kernel journal for recognised signatures of memory exhaustion, CPU watchdog lockups, critical thermal events, graphics-driver faults and filesystem/storage I/O errors.

- **Memory exhaustion:** close unusually memory-heavy workloads and check available RAM and swap.
- **Watchdog or lockup:** install supported kernel and firmware updates; investigate recurring hardware instability.
- **Thermal event:** check vents, fans and cooling diagnostics.
- **Graphics fault:** check the GPU model, supported driver and recent graphics updates.
- **Filesystem or storage error:** back up important data promptly and use trusted offline disk diagnostics before attempting repair.

Paksa classifies recognised signatures locally and does not display raw journal messages. Missing journal history is reported as unavailable, not as proof that no crash occurred. Application crashes and sudden power loss may leave no useful kernel record. The check does not repair filesystems, change drivers or restart services.


## Applications keep crashing or closing unexpectedly

Ask Paksa AI to **check application crashes**. The local check reads recent systemd-coredump metadata from the last seven days and groups records by a sanitised application name. It does not retrieve, inspect, upload or expose core-dump contents, process command lines, user IDs or environment variables.

- **An application appears repeatedly:** update it from Ubuntu's signed repositories or the publisher's official source, temporarily review recently added extensions, and check application-specific logs.
- **History unavailable:** the coredump utility or service may be missing, disabled or inaccessible. This is not evidence that applications are stable.
- **No records found:** some applications close without producing a core dump, so absence of records does not prove that no crash occurred.

Paksa does not delete core dumps, change dump retention, restart applications or modify systemd-coredump settings.


## An application will not open or its launcher does nothing

Ask Paksa AI to **check my app won't open**. The local launcher check inspects visible desktop application entries and verifies whether their declared executable or TryExec target can be found. It does not run application commands.

- **Missing executable:** reinstall or repair the application using Discover or the publisher's trusted Linux package source.
- **Launcher inventory unavailable:** application directories could not be inspected; this is not proof that the application is missing.
- **No missing target found:** the launcher metadata looks plausible, but this does not test application startup, dependencies, permissions or runtime crashes.

Paksa skips hidden and non-application desktop entries. It does not modify launchers, install packages, change permissions or execute application code.


## Incorrect system time or certificate errors

Ask Paksa AI to **check my computer time**. It reads the systemd-reported network time configuration and synchronisation state.

- **Synchronisation disabled:** review Date & Time settings. Managed devices may have administrator-controlled time policy.
- **Not synchronised:** check internet connectivity and the configured time service, then run the check again.
- **Status unavailable:** the system time-status interface could not be queried; this is not proof that the clock is wrong.
- **HTTPS or login errors:** an incorrect clock can make certificates appear expired or not yet valid. Correct the time using trusted system settings before bypassing certificate warnings.

The check does not set the clock, change the timezone, enable NTP, contact arbitrary time servers or override managed-device policy. A reported synchronised state is not an independent external validation of the clock.

## Disk space is available but new files cannot be created

Ask Paksa AI to **check my disk**. A filesystem can run out of file entries (inodes) even while it still has free gigabytes. This can prevent new files, updates or application data from being created.

- **Almost no free inodes:** use Storage Analyzer to identify directories with unusually large numbers of small files.
- **Low inode headroom:** review cache, temporary and application-data directories before making changes.
- **Do not delete system files or application data blindly.** Back up important data and identify what owns the files before cleanup.

Paksa checks inode availability on the root filesystem only. Filesystems that do not expose inode counts are reported as unavailable; the check does not delete files or modify storage.

## Review Flatpak application permissions

Ask Paksa AI to **check app permissions**. The local audit inspects up to 40 installed Flatpak applications and flags broad permission categories such as host/home filesystem access, all device classes, or D-Bus access. These permissions can be legitimate for an application's function; a finding is a prompt to review, not proof of malicious behavior.

Open **System Settings → App Permissions** to review the application and its publisher. Do not revoke permissions blindly, because an app may stop working. If Flatpak or its metadata cannot be queried, Paksa reports the result as unavailable rather than declaring the applications safe.

The audit uses read-only Flatpak list and permission-inspection commands. It does not install, remove, launch, sandbox, or change permissions for applications. It does not inspect non-Flatpak applications and is not a complete security audit.
