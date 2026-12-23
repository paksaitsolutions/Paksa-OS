# System Requirements

The following requirements are published in the repository README. Hardware compatibility depends on firmware, graphics, Wi-Fi, audio, and peripheral drivers, so test the live environment on the actual target model.

| Resource | Minimum | Recommended |
|---|---:|---:|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB RAM | 4 GB or more |
| Storage | 20 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI |

For video editing, the README recommends 8 GB RAM.

## Virtual-machine test profile

The repository's `run-vm.sh` creates a 40 GB QCOW2 disk if needed and starts QEMU with 4 GB RAM, 4 virtual CPUs, Virtio display and disk, user-mode networking, and OVMF UEFI firmware.

Install QEMU and OVMF on a supported Linux host, build the ISO, and run:

```bash
./run-vm.sh
```

The script expects `/usr/share/ovmf/OVMF.fd`. Adjust this path if your host distribution stores the firmware elsewhere.

## Compatibility notes

- The ISO targets amd64.
- The package list includes common Intel/AMD firmware and drivers, but this does not guarantee support for every laptop, GPU, Wi-Fi adapter, printer, scanner, or fingerprint reader.
- Secure Boot support is included in the boot chain; actual behavior depends on firmware and platform configuration.
- Fingerprint sign-in is disabled by default. See [Install and First Boot](Install-and-First-Boot).
- Wayland is included, but screen capture and legacy applications can be affected by desktop-session restrictions.