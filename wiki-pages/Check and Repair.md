# Check and Repair

Finds out why something doesn't work, and repairs what it can. Open **Paksa OS Center → Repair**. It checks twelve parts of the computer, says in plain words what is wrong, and has a button for each problem that it can repair.

After a repair it checks that part again and tells you whether it helped. A check only reads, and it starts only when you ask for it.

## Or just ask

Paksa AI does the same checks. Ask it in your own words, without an account:

- “My printer doesn't work”
- “Why is my internet slow?”
- “Check my battery”
- “Check my computer”

## What can be checked and repaired

| Part | It finds | It can repair |
|---|---|---|
| Internet and Wi-Fi | Weak signal, no address, router, name lookup or provider trouble, VPN | Switch Wi-Fi and networking on, connect again |
| Printer | Paper jam, empty tray or ink, unreachable or stopped printer | Start the print service, turn a stopped printer on. Waiting pages are kept |
| Scanner | Connected, but not usable | Opens the set-up |
| Bluetooth | Service off, blocked or switched off adapter | Switch it on, connect a device that you paired before |
| Sound | Muted, wrong speaker or microphone, sound service not running | Restart sound |
| Screens | Not detected or disabled screens, graphics driver | Opens the screen settings |
| Battery | Worn battery, doesn't charge, power mode | Nothing to repair, but it explains what to do |
| Start-up | Failed services, slow start, errors in the list of disks | Start what did not start |
| Disks | Health, full disk, large and double files | Clean up |
| Speed | What uses processor and memory | Advice, and shortcuts to what you can close |
| Software | Interrupted or broken updates | Finish an interrupted update |
| Drivers | Devices without a driver, drivers that Ubuntu offers | Shows them. You decide what to install |

All checks with every detail are in **Daily jobs**, under **Check a part**. **Copy report** copies the result for whoever helps you. Read it before you send it on.

## What it never does

- It doesn't change anything without your click. Repairs of the system ask for the administrator password.
- It doesn't download drivers from websites, change firmware, or delete print jobs and Bluetooth devices.
- It doesn't record sound or pictures, read your documents or save Wi-Fi passwords.
- It doesn't send the results anywhere.

If a check can't read something, it says so. “Unavailable” doesn't mean “broken”, and a clean result doesn't prove that the hardware is fine.

## When the computer doesn't start

Start from your Paksa OS USB stick and choose **Repair an existing computer** in the Center. It looks at the disks without changing them, and tells you in which order to save your files and repair the system.

**Center → Settings → Backup and recovery** has the other tools: restore points, a recovery USB stick, start-up repair, and a guided reset that first makes sure that you have a backup.

For step-by-step help with one problem, see [Troubleshooting](Troubleshooting).
