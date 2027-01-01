# Test on a Real Computer

This checklist takes about an hour. Print it, tick what works, and write down what doesn't. One tested computer tells us more than many tests in a virtual machine.

> **Use a spare computer that you may test with.** Installing can erase the whole disk. Make a backup first, and disconnect other drives. The steps before the installation don't change the disk, as long as you don't open or change the drives yourself.

## 1. Start from the USB stick

You need a spare stick of 4 GB or more. See [Download and Verify](Download-and-Verify). Write down the name of the release and the fingerprint (SHA-256) of the ISO.

| ☐ | Do this | It works if |
|---|---|---|
| ☐ | Leave **Secure Boot on** and start from the stick. Write down whether the computer uses BIOS or UEFI, and whether Secure Boot is really on. | The start menu appears without an error |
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

If you don't have a device, write “not tested”. Stop here if Wi-Fi, the screen or the keyboard doesn't work.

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

Say for each step whether it worked, failed or was not tested. Reports are public: leave out names, passwords, serial numbers, Wi-Fi names, private paths and raw logs. Maintainers find more in [RELEASE-CANDIDATE.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/RELEASE-CANDIDATE.md). If you found a way to break into the system, don't report it there: follow the [security policy](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md).
