# Install and First Boot

Installing takes a USB stick and, on most computers, less than an hour. You choose the disk, and nothing is erased before you confirm.

> **Back up first.** Installing can erase the whole disk. Keep a copy of your files on another drive, and disconnect that drive before you start.

## 1. Start from the USB stick

1. [Download Paksa OS](Download-and-Verify) and write it to a USB stick.
2. Connect the stick and restart the computer. Open its boot menu, often with F12, F10, F9 or Esc, and choose the stick.
3. Choose **Try or install Paksa OS**. If the screen stays black, restart and choose **safe graphics**.

Try Wi-Fi, sound, screen and touchpad now. If something important doesn't work, don't install yet.

## 2. Install

Connect to the internet first, if you can. Then the installer also downloads mail, media and other apps. Without internet they come after the first start.

1. Open **Install Paksa OS** on the desktop.
2. Choose the language, place and keyboard.
3. Choose the disk. You can use the whole disk or, if there is room, install next to another system. **Look twice at the name and size of the disk.**
4. Choose **Encrypt system** and a password, especially on a laptop. Then nobody can read your files if it is lost or stolen. Nobody can recover that password either, so write it down and keep it somewhere safe.
5. Create your account. The password needs at least 12 characters, and easy ones are refused. A short sentence is easy to remember.
6. Read the summary, and confirm only if it is right.
7. Restart when it is done, and remove the stick.

## 3. The first login

The window **First steps** opens by itself:

- **Protect me** switches on the protections that are still off, with one password.
- **Backup:** choose a USB drive and a password, and write the password down. Then try **Get files back** once.
- Your phone, and accounts for children, if you like.

Then connect to Wi-Fi, test sound and Bluetooth, and let the updates install. Until the background download is done, the Center shows **Some apps are not here yet**.

## Log in with a fingerprint

This is off until you turn it on, and needs a supported reader. Register your finger in **System Settings → Users**, and then run:

```bash
sudo pam-auth-update --enable fprintd
```

Your password keeps working.

## Keep Windows

Installing next to Windows is possible if there is enough free space. In Windows, turn off **fast startup** and, if you use it, save the BitLocker recovery key first. Changing partitions is always a risk, so a backup matters even more here. We have not tested this on many computers yet.

## Computers of a company

An administrator can set rules for USB sticks, camera, websites and more, and connect the computer to the company's console. See [Company Controls](Company-Controls). The Center shows that the company looks after the computer.
