# Troubleshooting

Find your problem, and try the steps in order. Most of them start at the same place: **[Paksa OS Center → Repair](Check-and-Repair)**.

## Starting and installing

### The USB stick doesn't start

1. Check the [fingerprint of the download](Download-and-Verify#check-the-file), and write the stick again.
2. Try another USB port, without a hub, and another stick.
3. Look in the computer's boot menu for the stick. If there are two entries, choose the one with UEFI.

### The screen stays black or shows garbage

1. Restart and choose **Try or install Paksa OS (safe graphics)**.
2. After installing, look in **Center → Hardware drivers** for a driver for your graphics card.
3. Check the cable and the input of the monitor, and try another port.

### The start is slow, or something fails at the start

Open **Center → Repair**, or **Daily jobs → Startup Diagnostics**. It names what failed and what took long. Remove apps that you don't need at the start in **System Settings → Autostart**.

### Mail, media or other apps are missing

They are not on the ISO and come over the internet. The Center shows **Some apps are not here yet** until they are installed. Connect to the internet and choose **Download now**. To see why it doesn't work:

```bash
journalctl -u paksa-get-apps
```

## Internet, Wi-Fi and Bluetooth

### No internet

Run **Center → Repair**. It tests one thing after the other and tells you where it stops:

| It says | Do this |
|---|---|
| No connection | Check airplane mode, the Wi-Fi switch or the cable |
| No address | Connect again. If that doesn't help, restart the router |
| Names can't be looked up | Turn off a VPN or “Block dangerous sites” for a moment, to see if they are the cause |
| Names work, but pages don't open | Hotels and airports often want you to log in first. Open any page in Firefox |

### The Wi-Fi is weak

Go closer to the router, and away from walls and microwave ovens. If the signal is good but pages are slow, the problem is further away, at the router or the provider.

### A Bluetooth device doesn't connect

1. Charge it, and put it into pairing mode.
2. Open **System Settings → Bluetooth** and choose **Add**. Compare the number if it shows one.
3. If you paired it before, **Center → Repair** has a **Connect** button.

It may still be connected to your phone. Switch Bluetooth off there for a moment.

## Sound, camera and screen

### No sound

1. Check the volume, mute, and the cable or Bluetooth connection.
2. Click the speaker at the bottom right and choose the right output.
3. Run **Center → Repair** and choose **Restart sound**. Calls and music stop for a moment.

If only one app is silent, look at the volume inside that app.

### The microphone doesn't hear you

Look for a mute switch on the headset or laptop. Then choose the right microphone in **System Settings → Sound** and speak: the bar there should move.

### The camera doesn't work

1. Open its cover, and try the camera key of the laptop.
2. Look in **Center → Security** whether the camera is switched off. A company can switch it off too.
3. Close other video apps. Only one can use the camera at a time.

### A second screen stays dark

Press Windows key + P and choose how to use it. If it isn't listed, check its input, cable and dock, and try another port.

## Printer and scanner

### Add a printer

Most printers need no driver. Turn it on, connect it with USB or to the same network, and open **System Settings → Printers → Add**. If there are several entries for it, choose the one with **IPP** or **driverless**. Then print a test page.

### The printer doesn't print

**Center → Repair** shows the reason, such as a paper jam, an empty tray, an open cover or a printer that can't be reached. Solve that first, and then choose the button that turns the printer on again. Waiting pages are kept.

If it needs a driver, use the one that Ubuntu offers or the maker's own website. Don't run driver installers from other websites.

### The scanner isn't found

Connect it directly with USB, or to the same network, and open **Skanlite**. Newer network scanners work without a driver (eSCL or AirScan).

## Keyboard, USB and storage

### Keyboard, mouse or touchpad doesn't react

Check batteries, receiver and cable, and try another port. Many laptops have a key that switches the touchpad off. If you connected it while the screen was locked and **Block USB devices while locked** is on, connect it again after you log in.

### A USB drive doesn't open

| What you see | What it means |
|---|---|
| It doesn't show up | Try another port or cable. Charging cables can't transfer files |
| It shows up, but doesn't open | Click it in Dolphin. If you get an error, save important files with professional help before you repair anything |
| You can't write on it | Look for a small lock switch. A company can also set USB drives to read-only |
| It asks to be formatted | **Don't.** Formatting erases everything. It may be a drive from another system |

### A phone isn't found

Unlock it, and choose **File transfer** on the phone. Use a cable that came with a phone, and not one only for charging.

### The disk is full

**Center → Speed** cleans up safely. **Daily jobs → Storage Analyzer** finds large and double files. If files can't be saved although space is free, the disk has too many small files: ask Paksa AI to **check my disk**.

## Power

### The battery is empty fast, or doesn't charge

Open **Daily jobs → Battery & Power**. It shows how much of its original capacity the battery still has. Many laptops stop charging at 80% on purpose, to make the battery last longer. For more time, choose **Save power**.

### It doesn't sleep, or doesn't wake up

Ask Paksa AI to **check sleep and wake**. Players, video calls and backups can keep the computer awake. If it doesn't wake up, install the updates, also for the firmware in Discover.

### It gets hot, or the fan is loud

Keep the openings free, and use a laptop on a hard surface. **Daily jobs → Performance** shows what keeps the computer busy. If it switches off by itself, have the cooling checked.

## Apps and updates

### An app doesn't open or closes by itself

Ask Paksa AI to **check my app won't open** or **check application crashes**. Then update the app in Discover, or install it again.

### Updates fail

Open **Center → Repair**. It can finish an interrupted update. If it says that a signature is wrong, don't switch the check off: it may be the sign of a fake source.

### The computer freezes or restarts

Ask Paksa AI to **check crashes and unexpected restarts**. It looks for too little memory, heat, graphics and disk errors. If it names the disk, **back up your files now**.

### Websites say that the certificate is wrong

Check the date and time first. If they are right, don't continue to that website.

## Security

### Guard froze a program

Open **Center → Attacks** and read what happened. If you don't know the program, choose **Stop it**. See [When Guard freezes a program](Paksa-Guard#when-guard-freezes-a-program).

### I think someone is in my computer

1. Choose **Disconnect from the network** in **Center → Attacks**.
2. Don't enter any passwords on this computer.
3. Change your important passwords, above all for mail and your bank, on *another* device.
4. Get help from someone you trust, or from your IT department. Don't delete anything before that, because it can be evidence.

### Safe Banking doesn't open

It names the reason: a remote-control program is running, the screen is being shared, or Guard waits for your decision. If someone on the phone asked you to install such a program, hang up.

## Paksa AI and Daily Jobs

| Problem | Do this |
|---|---|
| Private AI can't be installed | It needs enough memory and disk space. See the [sizes](Paksa-AI#private-ai) |
| The online AI can't be connected | Unlock KDE Wallet, check the internet, and check your account with OpenAI |
| Words are wrong when you speak | Choose your language, and install **Exact** in the **Voice** menu |
| Speak to type doesn't write | Click in the text first. Then press Windows key + H |
| A job does nothing | Look whether its switch is on, and what it says in **History** |
| A file couldn't be converted to PDF | It is in **Documents/Make PDF/Could not convert** |
| A reminder didn't come | The computer was off for more than 12 hours after the time |

## For companies

### The policy isn't applied

```bash
sudo /usr/libexec/paksa-policy --check /etc/paksa/policy.conf
journalctl -u paksa-policy
```

The file must belong to root, and nobody else may change it. If there is a mistake in it, the earlier settings stay. USB storage can't be blocked on a system that runs from USB storage.

### Events don't arrive at the log server

Check its name, port and certificate, and the optional client certificate and key. Don't switch off the check of the certificate.

## Building Paksa OS

Run `scripts/check.sh` and `scripts/check.sh --packages` first. Common causes are too little disk space, a network error or missing build tools. For `./run-vm.sh`, QEMU and the file `/usr/share/ovmf/OVMF.fd` must be there. See [Build from Source](Build-from-Source).

## Report a problem

[Open a report](https://github.com/paksaitsolutions/Paksa-OS/issues) and write:

- what you did, what you expected and what happened;
- the version or date of Paksa OS, and the brand and model of the computer;
- whether it runs from the stick, installed or in a virtual machine.

Reports are public. Leave out names, passwords, serial numbers and private paths. If you found a way to break into the system, use [private reporting](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md) instead.
