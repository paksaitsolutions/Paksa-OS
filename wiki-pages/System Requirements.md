# System Requirements

Paksa OS runs on most 64-bit PCs and laptops with an Intel or AMD processor, also on older ones.

| | Minimum | Recommended |
|---|---|---|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB | 4 GB or more |
| Disk | 20 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI, with Secure Boot |
| USB stick for installing | 4 GB | 4 GB |

These values are guidance, and not a promise for every device. It doesn't run on computers with an ARM processor, such as newer Macs.

## Old and small computers

They get a lighter desktop by themselves: with up to 4 GB of memory or two processor cores, see-through blur is off and animations are shorter. You can change both in System Settings. On every computer:

- unused memory is compressed instead of written to a slow disk;
- the desktop keeps its own share of memory and goes first when the processor is busy;
- updates work quietly in the background;
- if memory really runs out, one app is closed instead of the whole computer hanging.

With 2 GB, open only a few apps and browser tabs at a time.

## More for some tasks

| Task | Memory | Free disk space |
|---|---|---|
| Private AI, Light | 6 GB | 1.3 GB |
| Private AI, Standard | 8 GB, better 12 GB | 2.7 GB |
| Private AI, Strong | 16 GB and a fast processor | 5.7 GB |
| Editing video | 8 GB or more | depends on your videos |

## Will my hardware work?

Common Intel, AMD and NVIDIA graphics, Wi-Fi, Bluetooth, printers and scanners are supported by Ubuntu, which Paksa OS is built on. Some devices need an extra driver: **Center → Hardware drivers** shows them. Fingerprint login needs a supported reader and is off until you turn it on.

The only way to be sure is to [try it from a USB stick](Test-on-a-Real-Computer) before you install.

## Virtual machine

Use 4 GB of memory, 4 virtual processors, a 40 GB disk and UEFI firmware. If you build Paksa OS yourself on Linux, `./run-vm.sh` starts the result in QEMU with these settings.
