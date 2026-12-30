# Phase 9: Release candidate and real hardware validation

## Existing functionality retained

Paksa already builds a hybrid BIOS/UEFI ISO, checks its SHA-256 and required
boot structures, uploads the artifact, attests its provenance, tests the
packages and installed filesystem, supplies QEMU/OVMF launching, a desktop
benchmark and a real-computer checklist. Phase 8 adds cross-feature navigation
and the [usability acceptance matrix](USABILITY-VERIFICATION.md). Phase 9
does not redesign the OS, change security policy, or install drivers or
firmware on a test computer. Ubuntu, KDE Plasma and Paksa Guard remain intact.

There was no actual firmware-specific launch evidence attached to each
candidate, no separate safe UEFI variable store or BIOS test disk in the VM
launcher, and no structured way to distinguish reported passes from items
not run and bind observations to an exact ISO.

## Candidate workflow (not a public release)

The `Release candidate verification` workflow builds on a dedicated test
branch only. It runs the complete automated regression and installed-payload
checks, verifies the checksum and BIOS/UEFI metadata, and creates:

* `iso`: the tested ISO, its checksum, its existing build provenance, and
  `rc/candidate.json` with the exact workflow commit, ISO digest and size.
* `rc/validation-template.json`: a 26-case **empty** validation report, with
  all statuses `not_run`.
* `boot-evidence-bios` and `boot-evidence-uefi`: bounded, offline QEMU runs
  from the actual verified ISO, with PNG screen captures at 30, 120 and
  360 seconds, monitor event labels, emulator/serial logs and capture metadata.
  No OS install disk, networking, physical disk, host device or USB passthrough
  is attached. The UEFI run has a fresh copy of its firmware variable store.

The QEMU jobs fail on an invalid artifact, unexpected emulator exit,
unavailable firmware, capture error or timeout. A successful capture means
the emulator stayed running and screen evidence was collected. It does **not**
mean that the live desktop loaded, that installation works, that Secure Boot
is enabled, or that a real machine passed. A black screen, GRUB prompt or
error screen can still produce a valid PNG. Inspect the final images and
logs and repeat with an interactive VM to validate user-visible behavior.
No kernel/initrd is substituted; the CD-ROM firmware path is exercised.
The serial file can be empty because the normal boot menu selects graphical
output. These jobs have no release step or repository contents-write permission.

## Reproducible interactive VM tests

Install QEMU/OVMF on an authorized Linux test host; never attach a physical
disk. From a checkout with the exact verified ISO and checksum in `output/`:

```sh
# Safe, isolated live tests that discard their temporary test disk on exit
./run-vm.sh --bios --fresh --offline
./run-vm.sh --uefi --fresh --offline

# Install to separate persistent disposable test disks; then test boot without the ISO
./run-vm.sh --bios --offline
./run-vm.sh --bios --installed --offline
./run-vm.sh --uefi --offline
./run-vm.sh --uefi --installed --offline
```

The existing default UEFI disk `output/test-disk.qcow2` is retained; BIOS uses
`output/test-disk-bios.qcow2`. Persistent UEFI variables reside in a matching
private test file; fresh sessions discard variables and disk when QEMU exits.
Use fresh sessions to avoid accidentally reusing old test data. The launcher
refuses device nodes, symlinked disks, hard-linked disks and qcow2 backing or
external data files. It checks the ISO checksum and uses read-only media.
Networking remains ordinary user-mode NAT by default for the original
interactive launcher; use `--offline` for an isolated session. KVM is chosen
when accessible, otherwise software emulation is used; force `--acceleration
tcg` if KVM fails. Secure Boot is a separate physical or explicitly configured
firmware test, not inferred from UEFI.

Review each live desktop and install only to the disposable virtual disk.
After installation, reboot without the ISO, log in, open Center/Dolphin,
verify encryption if selected, and review Guard, firewall, updates and backup.
Use snapshots or separate fixture disks for recovery experiments; never
simulate a destructive recovery on a production host. Apply the detailed
Phase 8 acceptance matrix. The existing `scripts/benchmark-desktop.py`
is for measured idle telemetry on a settled actual Paksa desktop, not the
CI host or a boot-firmware screenshot.

## Real machine test and evidence

Use a spare, authorized test machine with independently verified backups.
Verify the artifact checksum **and** provenance using the build workflow
and the existing attestation instructions. Boot trusted media only; live
mode is not a guarantee that the machine's disks cannot be written.
Do not mount, unlock, repartition, flash or erase a production disk. Install
only after explicit approval on disposable storage; unplug unrelated drives.

Use the same candidate for all evidence. Complete the included validation
template across the exact candidate, using authorized VM and hardware
observations. A physical device is needed for Secure Boot status, real
graphics/network/audio, battery/suspend, peripherals and display tests;
VMs and offscreen widgets cannot establish those results. Where a device
is not fitted, record optional `not_applicable` with the reason rather than
marking it passed. Required items cannot be marked not applicable.
Follow policy and native authorization for recovery and managed systems;
do not perform destructive operations solely to fill out a template.

For each case set status to one of `pass`, `fail`, `blocked`, `not_run`,
or (optional only) `not_applicable`. For recorded cases include a sanitized
environment/model/mode, UTC ISO-8601 timestamp and actual observed result.
Use a representative spare computer and other suitable devices if needed.
Do not capture credentials, serial numbers, identifiers, personal paths,
personal files, raw logs or private screenshots. Keep private evidence local.
A public issue is optional and requires review/redaction; the existing issue
form now distinguishes failure, untested cases and firmware configuration.

```sh
# Copy the template before recording results; never edit the manifest
cp output/rc/validation-template.json output/rc/my-results.json
# Edit my-results.json with actual observations, then validate completeness
python3 scripts/rc_validation.py review --candidate output/rc/candidate.json --report output/rc/my-results.json
```

The review tool refuses missing/changed case definitions, inconsistent
commit/hash/size, duplicates, invalid statuses or evidence fields. It
returns nonzero when required or applicable cases have not passed, or a
reported case failed/was blocked. An optional not-applicable case does not
count as a pass. Even when the report is complete, a human must review its
truth, coverage, relevant build/boot evidence and security implications.
It never certifies a device, merges a PR, changes a release, uploads hardware
data, or publishes anything. A passed automated ISO is not a public-release
authorization.
