#!/bin/bash
# Try a verified ISO in a disposable VM (sudo apt install qemu-system-x86 qemu-utils ovmf).
# Default remains a persistent UEFI test disk. See --help for BIOS, fresh/offline and installed boot.
set -euo pipefail
cd "$(dirname "$0")"; source config/os.conf
exec python3 scripts/rc_vm.py interactive --iso "output/$OS_ID-$OS_VERSION-amd64.iso" "$@"
