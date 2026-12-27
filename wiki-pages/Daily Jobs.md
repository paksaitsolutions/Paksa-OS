# Daily Jobs

Daily Jobs is a built-in desktop utility for recurring personal computer chores. It runs in the user's session and keeps a local history of what it did.

**Every job is off by default.** Users choose which jobs to enable and can change their options at any time.

![Daily Jobs](images/daily-jobs.png)

The pages are in the panel at the side, in three groups:

- **Every day:** Jobs, Automations, Reminders and History. The first page shows how many jobs and automations are on, the next reminder and what was done last. Every job has a switch.
- **This computer:** Performance, Storage Analyzer and Maintenance.
- **Check a part:** network, printer and Bluetooth, sound, screens, hardware, battery, start-up and software.

A check starts when you choose **Check now**, and only reads. It first says in plain words what is wrong, with a button that repairs it where one is possible. All details follow below, and **Copy report** copies them, for example for whoever helps you. After a repair, the part is checked again. In a small window the panel shows only the icons, and **Ctrl+Tab** goes to the next page.

## Available jobs

### Sort Downloads

Once a day, Paksa OS can move recognized, finished files from the user's Downloads folder into type-based folders such as Documents, Pictures, Videos and music, Archives and Installers.

- Users choose an age threshold.
- Hidden files, folders, symbolic links and files that appear to still be downloading are skipped.
- Existing destination names are not overwritten; a free name is selected.
- Each batch of moves is recorded in History and can be undone if the original and destination paths are still available.

### Move old downloads to Trash

Once a day, move files older than the selected age to the desktop Trash. This is not permanent deletion. Users can restore items through the normal desktop Trash interface.

The job checks the Downloads folder and the known type folders created by sorting. It skips hidden entries, folders, symbolic links and unfinished files.

### Make PDFs

Place supported files in the **Make PDF** folder under Documents. The job can convert supported text documents, spreadsheets, presentations and pictures into PDF files.

- Conversion runs using Bubblewrap isolation with separate namespaces, dropped capabilities, no network and restricted file access.
- Macros are disabled in the LibreOffice conversion settings.
- Text in pictures is recognized, so it can be searched and copied. See [PDF tools](Desktop-and-Applications#pdf-tools).
- The original file is kept.
- Successful conversions are placed alongside the source in the Make PDF folder.
- Failed or unsupported files are moved to a **Could not convert** folder for review.

The feature is not a guarantee that every file format, encrypted document or malformed file can be converted. Review the resulting PDF before sharing it.

### Weekly report

Generate a DOCX report covering the previous seven days, including:
- Security checks needing attention.
- Non-notice Paksa Guard events.
- Package updates recorded in APT history.
- Daily Jobs activity.
- Available disk space.

The report is saved in a Reports folder under Documents. It is a convenience summary, not a formal audit or incident report.

### Reminders

Create one-time, daily, weekday or selected-weekday reminders. Notifications are delivered in the user's desktop session. If the computer was off at the scheduled time, the service can deliver a reminder up to 12 hours late.


## Storage and cache maintenance

The page **Maintenance** cleans old caches. Its optional daily cache job is **off by default** and can also be run manually after a preview. The age threshold is user-selectable (7, 14, 30, 60 or 90 days).

Only old regular files in four explicitly allowlisted user cache directories are eligible: thumbnails, fontconfig, Mesa shader cache and Vulkan cache. The scan skips symlinks, non-regular files, lock/database sidecar files and files newer than the selected threshold. It is bounded to 5,000 files and 2 GiB per scan. Before removal, the app re-scans and checks device, inode and modification time so changed files are skipped. It never scans personal documents, Downloads, browser profiles, arbitrary directories or system temporary folders.

System temporary directories remain under systemd-tmpfiles policy. Package archive cleanup remains under APT maintenance policy. Daily Jobs does not run autoremove, uninstall packages, clear browser profiles, delete logs or change startup services. Clearing caches can cause applications to rebuild them and may temporarily increase CPU or disk activity; it is not presented as a guaranteed CPU-speed improvement.

Paksa AI can open this app with the explicit command **open maintenance**. The AI does not directly delete cache files or run the cleanup job; the user reviews and controls it in the Maintenance interface.


## Performance monitor

The **Performance** tab provides read-only live telemetry from Linux procfs and filesystem metadata:

The page measures only while you can see it.

- Overall CPU utilization, sampled every two seconds.
- Physical memory use, available memory and swap use.
- Home filesystem capacity and available space.
- Aggregate disk read/write throughput (loop, RAM and zram devices are excluded).
- A short list of processes ranked by sampled CPU use, with resident memory and PID.
- Enabled desktop autostart entries from system and user XDG autostart directories.
- Running system and user systemd services, fetched only when the user requests a refresh.

The monitor does not terminate, signal, reprioritize or disable processes, applications or services. It does not inspect process arguments for decision-making, execute desktop autostart entries, or require root privileges. Process CPU values are approximate interval samples and may be zero during the first sample. Service lists can be unavailable when systemd is not running or the relevant user session is not accessible.

Use the readings to identify resource pressure before deciding what to change. High memory use can be normal because Linux uses spare RAM for cache; available memory and swap activity provide more useful context than memory percentage alone. High disk I/O or CPU usage is a measurement, not proof that a process is unnecessary or malicious.



## Storage Analyzer

The Storage Analyzer lets the user choose a folder and performs a read-only scan for the largest regular files and exact duplicate files. Duplicate candidates are verified using SHA-256 rather than file names alone. It skips symbolic links, limits scans to 10,000 files and 12 directory levels, and hashes only files up to 64 MiB to keep the scan bounded. The scan is started manually and does not run in the background.

It does not delete, move, rename or modify files. Review each path yourself before freeing space. Files with the same content may still be intentionally stored in different locations, and large files may be important backups or project assets.

## Performance Advisor

The Performance Advisor translates the current sample into conservative suggestions:

- Low available RAM, heavy swap occupancy and low home-filesystem free space are flagged separately.
- Processes with unusually high sampled CPU use or a large resident-memory footprint are identified by process name and PID.
- A clear result means only that the current snapshot did not cross the advisory thresholds; it is not a complete health or security assessment.

Recommendations are informational. The advisor does not terminate processes, change priorities, disable startup entries, stop services, or delete files. A single CPU sample is not evidence of sustained load, and normal Linux memory caching should not be treated as a fault. Review the process and workload before making any change.

## History and undo

The History tab displays recent job activity. The history is bounded to the latest 300 entries. Sorting records file moves and supports undo. Undo may be incomplete if a file was moved, renamed or a conflicting path was created after the original job.

Files moved to Trash are restored using desktop Trash, not the sort undo mechanism.

## Where settings are stored

- User preferences: `$XDG_CONFIG_HOME/paksa/jobs.json`, or `~/.config/paksa/jobs.json`.
- Job state and history: `$XDG_STATE_HOME/paksa/`, or `~/.local/state/paksa/`.

The user service is managed by systemd in the desktop session. If all jobs/reminders are off, the service can exit instead of polling continuously.

## Safe-use recommendations

1. Enable one job at a time and inspect its behavior.
2. Start with a conservative age threshold.
3. Keep backups for important files.
4. Review the PDF output before distributing it.
5. Check History after automatic sorting or cleanup.
6. Remember that Trash is recoverable only while the items remain there.

Daily Jobs is intentionally a small, transparent automation tool. It does not overwrite existing files or permanently delete old downloads as part of its normal cleanup flow.

## Network Diagnostics

Network Diagnostics runs bounded, user-triggered, read-only checks of active NetworkManager devices, the IPv4 default gateway, DNS resolution for example.com, and a verified TLS handshake to Cloudflare's public DNS endpoint at 1.1.1.1:443. It distinguishes gateway, DNS and external TLS failures and provides cautious troubleshooting guidance. A successful probe confirms only that specific path; it does not guarantee that every website, VPN or application is reachable. Firewalls, proxies, captive portals and network policy can affect results.

The tool does not change network configuration, restart NetworkManager, scan ports, collect credentials or send application data. It is not a continuous monitor. The DNS query and external TLS handshake occur only after the user selects Check now.


## Hardware Diagnostics

Hardware Diagnostics is a manual, read-only check in Daily Jobs. It reports CPU model and logical core count, memory capacity and availability, battery charge and estimated wear when firmware exposes design/full-capacity values, hardware temperature sensors, and disk SMART overall-health status when smartmontools and device permissions permit. SMART queries use health-only read operations; no self-tests or stress tests are started.

A missing battery is normal on desktops. Missing temperature sensors, SMART support or permissions are reported as unavailable, not as a hardware failure. Generic temperature and battery-wear thresholds are advisory; consult the device manufacturer for model-specific limits. This utility does not write to disks, change firmware settings, or modify power/thermal policies.


## Device Doctor

Device Doctor checks printer and Bluetooth problems from a single page in Daily Jobs. For printing it checks the CUPS service and scheduler, configured printer queues, pending jobs and printer connection discovery. For Bluetooth it checks the system service, adapter visibility, radio power/block state and paired devices.

If the print or Bluetooth service is inactive, Device Doctor offers the button **Start printing** or **Start Bluetooth**. The user must approve the action and authenticate as an administrator. It then reruns diagnostics to verify the result. It does not clear print queues, delete jobs, remove pairings, install third-party drivers, unblock radios or change device power automatically. When a printer or Bluetooth adapter is not detected, it provides hardware, cable, radio and desktop-settings checks rather than claiming a software repair will fix it.


### Printer queue recovery and driverless detection

Device Doctor identifies CUPS queues explicitly reported as disabled and lets the user choose one to re-enable. The action requires administrator authentication, validates the queue name again in the privileged helper, and preserves pending jobs. It also checks whether CUPS advertises an IPP Everywhere/driverless model. When driverless support is not confirmed, it explains that network printers should be checked for IPP Everywhere/AirPrint support. This is diagnostic guidance, not a claim that every printer model is supported or that a driver has been installed.


### Bluetooth radio recovery

Device Doctor distinguishes an inactive Bluetooth service, a software rfkill block and an adapter that is powered off. It can offer a separate, administrator-approved action to start the service, remove only the software radio block, or power on a detected adapter. It never overrides a physical hardware switch, removes pairings, initiates pairing or changes device trust. If rfkill state cannot be read, it does not offer a radio-state repair.


## Connectivity Assistant

Connectivity Assistant extends Network Diagnostics with a focused view of Wi-Fi and Ethernet interface states and active VPN/WireGuard tunnel presence. It reads only NetworkManager's active connection type and device fields; it does not read saved connection profiles, passwords, private keys or VPN credentials. The report combines link state with the existing gateway, DNS and verified TLS probes, then gives cautious next-step guidance for disconnected wireless/wired links and active VPN tunnels.

All checks are manually started, bounded and read-only. No network service is restarted, no connection is disconnected, no VPN is disabled, and no DNS, route, firewall or adapter settings are changed. An inactive VPN is informational and is not treated as a fault.


### Approved Wi-Fi recovery

Connectivity Assistant can identify three narrowly defined switch states and offer separate, administrator-approved repairs: remove a **software** Wi-Fi rfkill block, turn on NetworkManager's Wi-Fi radio, or re-enable NetworkManager networking. It never offers to clear a physical hardware/firmware block, and unknown or incomplete radio status is not actionable. After an approved request, it reruns the read-only diagnostics and displays the observed state. These repairs do not choose a Wi-Fi network, change saved profiles, reveal credentials, or promise internet access; the user may still need to select the correct network or resolve router/ISP issues.


## Battery and Power Diagnostics

The **Battery & Power** tab checks battery charge, estimated full-charge health compared with design capacity, charge cycles and temperature when the kernel exposes them. It also checks external power, active power profile and CPU frequency governor. It reports common low-health, low-charge and adapter/charging mismatches with targeted guidance. No battery is normal on many desktop systems.

All checks are read-only. Paksa does not modify firmware, charging thresholds, power profiles, CPU governors or thermal controls. Battery health is an estimate and may be unavailable or uncalibrated on some hardware.


## Software and Package Diagnostics

The **Software Diagnostics** tab performs read-only checks of unfinished dpkg operations, APT dependency consistency, configured repository definitions and a simulated dependency repair using local package indexes. It reports whether a simulation proposes installs, configuration changes or removals; proposed removals receive a clear warning. It does not run a real repair, download packages, alter repository configuration or display repository URLs and credentials. The **Open Discover Software Center** button hands package management to KDE Discover for user-reviewed actions.

## Automations: when this happens, do that

Automations are the user's own rules. Open **Daily jobs → Automations**, choose a ready-made one, build one from lists, or describe it in plain words. Paksa AI understands the same sentences and asks before it creates a rule.

Examples:

- "When a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices by year"
- "When I connect a USB drive, back up my files"
- "Every weekday at 9:00 open my mail"
- "When the battery is below 20%, save power"

What a rule can and cannot do:

- It has no commands or scripts, and opens only apps that belong to the system.
- It works only in the home folder. Hidden folders and links that lead out of the home folder are refused.
- It never replaces a file. Moved files can be put back in History.
- It counts from the moment it is made or changed: files that were already there are left alone.
- If a file cannot be checked for viruses, the user is told so, and the following steps are not done.
- If the computer was off at the planned time, backups, sorting and check-ups follow up to 12 hours later. A message, an app or a screen lock follows at most half an hour later.

## Bulk File Renamer

Open **Daily jobs → Bulk File Renamer** to rename a group of files in one folder. Choose a folder, then optionally replace text in filenames, add a prefix or suffix, or add sequential numbers. File extensions are preserved unless the user explicitly selects **Include file extensions in text replacement**.

The tool is preview-first: it lists every old and new name before the user confirms. It only handles regular files directly inside the chosen folder (no recursive traversal), skips folders and symbolic links, limits each operation to 500 files, rejects duplicate or occupied destinations, and checks that each source file has not changed since preview. It never runs shell commands or overwrites an existing destination. The last operation can be undone if the renamed files are still unchanged and their original names remain available.


## Storage Analyzer report export

After a folder scan, choose **Export CSV report** to save a spreadsheet-friendly summary of the selected folder, file count, total bytes, skipped entries and scan truncation status, plus the largest files and exact duplicate groups found. Reports are created as new files only; an existing destination is never overwritten. The scan remains read-only and the report contains local file paths, so review it before sharing.
