# Performance and first-use verification

This branch targets perceived responsiveness without weakening encryption, Secure Boot, firewall, AppArmor, Paksa Guard, updates, hardware support, or accessibility. It does not claim to outperform every operating system.

* The live menu waits five seconds instead of eight; its safe-graphics entry remains accessible. Installed GRUB settings are unchanged.
* The offline installer queues extra apps for the installed system rather than waiting on network downloads. A low-priority, metered-aware background service begins after boot; "Download now" is still available in Center.
* Center shows the window before checking services. Network and download status checks run via time-bounded asynchronous processes; a missing status never enables a network toggle. The app catalogue queries package status in one batch. Files, settings, speed/startup, web and app installation have obvious entry points. Center is pinned in both default Plasma themes.
* Package retrieval uses the host resolver during build, retries transient acquisition failures and rejects stale indexes rather than silently falling back to the Snap Firefox stub; signed package sources and trust checks remain intact.
* ISO generation retains the size ceiling, zstd live filesystem and both boot paths. CI checks the checksum and BIOS/UEFI boot metadata before upload; provenance follows upload. These are not proof that the system actually boots.

## Measure rather than assume

On the same physical machine (same firmware, disk, RAM, power mode and workload), record three to five independent cold boots and five warm runs on the current stable Paksa release and candidate. If comparing Windows or another distribution, use equivalent hardware, a supported fully updated installation and the same application versions and workload.

1. Boot to an interactive desktop, timing from power-on to usable taskbar and a successful file-manager launch with a stopwatch. Report median and slowest results. Record firmware, full OS boot and login separately.
2. After three minutes idle, with the same app/download/update state, run `python3 scripts/benchmark-desktop.py --label candidate > candidate.json`. Compare idle memory, median CPU, and systemd boot time; the latter is not an interactive desktop timing. This tool only reads local counters, makes no network requests, and does not identify the machine.
3. Time cold and warm launches of browser, file manager, editor and office suite until an interactive window appears; open the same files and webpages. Report median, not the best run. Record first-run downloads separately.
4. Time installation with and without internet; verify the desktop opens immediately after reboot and additional apps eventually appear, with retry on failure, while Firefox, keyboard, accessibility, networking, sound, printing and graphics still work.
5. Check 2-core/4-GB and 4-core/8-GB machines, both HDD and SSD where possible. Test copying files during updates, suspend/resume, multimedia, the light/dark desktop and security controls. Include BIOS, UEFI, Secure Boot and encrypted installation.

Example engineering goals, not results: installed cold boot to usable desktop in 20 seconds on a modern SSD, idle RAM below 1.5 GiB on a clean 4-GB system, and typical cold file-manager launch under 1.5 seconds. Compare the actual median to the previous release and other OSes; investigate regressions above 10% and document exceptions.

For release, verify SHA-256 and GitHub provenance for the exact ISO commit, run the disposable-VM and physical-machine checks in the audit documentation, and keep the PR unmerged if any gate is incomplete.
