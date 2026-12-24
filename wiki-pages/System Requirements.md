# System Requirements

The repository README publishes the following baseline. These are project guidance values, not a guarantee that every device or workload will perform well.

| Resource | Minimum | Recommended for evaluation |
|---|---:|---:|
| Processor | 64-bit Intel or AMD | 4 cores |
| Memory | 2 GB RAM | 4 GB or more |
| Storage | 20 GB | 40 GB or more |
| Firmware | BIOS or UEFI | UEFI |

## Old and small computers

Older and smaller computers get a lighter desktop by themselves: with up to 4 GB of memory or two processor cores, see-through blur is off and animations are shorter. You can change both in System Settings. On every computer, unused memory is compressed instead of written to a slow disk, the desktop keeps its own share of memory and goes first when the processor is busy, updates work quietly in the background, and if memory really runs out, one app is closed instead of the whole computer hanging. With 2 GB, open only a few apps and browser tabs at a time.

## More demanding work

For video editing, use at least 8 GB RAM. More memory is recommended for multitasking, virtual machines, large documents and AI-assisted workflows.

## Virtual machine profile

The repository's `run-vm.sh` helper uses QEMU with:

- 4 GB RAM and 4 virtual CPUs.
- A 40 GB QCOW2 virtual disk.
- Virtio display and disk.
- User-mode networking.
- OVMF UEFI firmware.
- The ISO produced in the repository's `output/` directory.

Install QEMU and OVMF on a supported Linux host, build the ISO, and run:

```bash
./run-vm.sh
```

The helper expects `/usr/share/ovmf/OVMF.fd`. Adjust the script if your host distribution stores OVMF elsewhere.

## Hardware compatibility

- The ISO targets amd64.
- The package manifest includes common Intel/AMD firmware and drivers, but hardware support depends on the exact device and firmware.
- Test Wi-Fi, Bluetooth, audio, graphics acceleration, suspend/resume, printers, scanners, cameras and external displays in the live session.
- Secure Boot support is included in the boot chain; actual behavior depends on firmware settings and platform key enrollment.
- Fingerprint sign-in is disabled by default and requires a compatible reader.
- Wayland provides desktop isolation benefits, but screen-capture and legacy application behavior can vary by session.

## Paksa Guard and system overhead

Paksa Guard is a resident service that inspects selected process, filesystem, journal and system-configuration signals. Daily Jobs runs in the user's session only when configured work is due. Paksa AI cloud features are on-demand. Actual CPU, memory and disk overhead should be measured on target hardware; do not infer production sizing from a VM alone.

## Before installation

1. Verify the ISO checksum and provenance.
2. Confirm the target disk and boot mode.
3. Test all critical hardware in the live session.
4. Back up the computer.
5. Confirm encryption and partition options on the exact installer build.