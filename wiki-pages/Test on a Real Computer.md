# Test on a Real Computer

This checklist takes about an hour. Print it, tick what works, and write down what doesn't. One tested computer tells us more than many tests in a virtual machine.

> **Use a spare, authorized computer.** Installing can erase the entire disk. Verify an independent backup first and disconnect unrelated drives. The live-session steps below are intended to be non-destructive, but live mode can access storage; do not mount, unlock, partition or write to production disks.

## 1. Start from the USB stick

You need a spare stick of 4 GB or more. See [Download and Verify](Download-and-Verify). Write down the exact release/candidate commit and verified ISO SHA-256. Check the build provenance as well as the checksum.

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | On supported UEFI hardware, leave **Secure Boot on** and start from the stick. Record BIOS/UEFI and the actual Secure Boot state. | The start menu appears without an error; a BIOS or ordinary UEFI boot is not a Secure Boot test |
| ☐ | Choose **Try or install Paksa OS** | The desktop appears. If not, try **safe graphics** and write that down |

## 2. Try the hardware before installing

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | Look at the screen | It is sharp, has the right size and doesn't flicker |
| ☐ | Connect to Wi-Fi and open a website | The page loads |
| ☐ | Play a sound, then change it with the volume keys | You hear it, and it changes |
| ☐ | Use the touchpad: move, click, scroll with two fingers | All of it works |
| ☐ | Try the camera and microphone, if there are any | You see and hear yourself |
| ☐ | Connect a second screen, if you have one | A picture appears on it |

Also check display scaling, return to the desktop after sleep, and the existing Device Manager's driver/firmware inventory. Do not flash firmware or change drivers simply to test inventory. Record missing peripherals as not applicable, not as passed. Stop here if Wi-Fi, the screen or the keyboard doesn't work.

## 3. Install

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | Open **Install Paksa OS** and choose the right disk and **Encrypt system** | The summary shows the disk that you meant |
| ☐ | Stay connected to the internet while it installs. Write down how many minutes it takes | It downloads your apps and finishes without an error |
| ☐ | Finish, restart and remove the stick | It asks for the disk password, then shows the login |
| ☐ | Log in | The desktop and the **First steps** window appear |

## 4. Daily use

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | Close the lid or choose Sleep, wait a minute, wake it up | The screen is locked, and Wi-Fi and sound work again |
| ☐ | Restart twice | It starts every time. Write down how many seconds it takes |
| ☐ | Print a page, and connect a Bluetooth device, if you have them | Both work |
| ☐ | Look for **VLC** and **Evolution** in the start menu | Both are there |
| ☐ | Open a Word or Excel file, change it and save it | It looks right |
| ☐ | Use it on battery for half an hour, if it is a laptop | The battery level drops slowly, and the fan stays quiet |

## 5. Protection

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | Open **Paksa OS Center** and choose **Protect me** or **Show me** | It says "Your protections are on" |
| ☐ | Open **Backup** with a second USB drive, then **Get files back** | You can open a file from the backup |
| ☐ | Lock the screen and type a wrong password twice, then the right one | Only the right one opens it |
| ☐ | Use it normally for a day, then look under **Attacks** in the Center | Write down every alert that was not a real attack |

## 6. Tell us

[Report your result](https://github.com/paksaitsolutions/Paksa-OS/issues/new?template=computer-test.yml), also when everything worked. Include the brand and model of the computer, and the file name or date of the release.

Reports are public. Record which checks passed, failed, were blocked or were not run. Include the ISO SHA-256 and exact candidate commit, firmware and live/installed test mode. Leave out names, passwords, serial numbers, Wi-Fi names, private paths and raw diagnostic logs. See [candidate validation and private evidence guidance](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/RELEASE-CANDIDATE.md). If you found a way to break into the system, don't report it there: follow the [security policy](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md).
