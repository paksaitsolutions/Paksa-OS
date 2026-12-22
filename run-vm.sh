#!/bin/bash
# Try the ISO in a virtual machine:  ./run-vm.sh   (needs: sudo apt install qemu-system-x86 ovmf)
cd "$(dirname "$0")"; source config/os.conf
[ -f output/test-disk.qcow2 ] || qemu-img create -f qcow2 output/test-disk.qcow2 40G
kvm=(); [ -w /dev/kvm ] && kvm=(-enable-kvm -cpu host)
exec qemu-system-x86_64 "${kvm[@]}" -m 4G -smp 4 -vga virtio -usb -device usb-tablet \
  -nic user,model=virtio -bios /usr/share/ovmf/OVMF.fd \
  -drive file=output/test-disk.qcow2,if=virtio -cdrom "output/$OS_ID-$OS_VERSION-amd64.iso"
