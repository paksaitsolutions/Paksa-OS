#!/bin/bash
# Packs the system into a bootable ISO (BIOS, UEFI and Secure Boot; DVD or USB stick).
# FAST=1 compresses less: quicker build, bigger file. Good while testing.
source "$(dirname "$0")/lib.sh"
ISO="$WORK/iso"; OUT="$ROOT/output"; mkdir -p "$ISO"/{casper,boot/grub/fonts,EFI/BOOT,.disk} "$OUT"

say "Cleaning up"
unmount_fs
rm -f "$FS/usr/sbin/policy-rc.d" "$FS/etc/dpkg/dpkg.cfg.d/build-speed" "$FS/etc/machine-id" "$FS/var/lib/dbus/machine-id"
: > "$FS/etc/machine-id"                                   # each machine makes its own
ln -sf ../run/systemd/resolve/stub-resolv.conf "$FS/etc/resolv.conf"
find "$FS/var/cache/apt/archives" -name '*.deb' -delete
find "$FS/var/lib/apt/lists" "$FS/var/log" "$FS/tmp" "$FS/var/tmp" -mindepth 1 -type f -delete
rm -f "$FS"/etc/ssh/ssh_host_* "$FS/var/lib/systemd/random-seed"

# Tell systemd that its lists are up to date, so the first start doesn't build them again.
chroot "$FS" ldconfig; touch -r "$FS/usr" "$FS/etc/.updated" "$FS/var/.updated"

# Leaving out firmware must not break what stays: without it the screen of a computer with an NVIDIA card can stay black.
broken=$(find "$FS/usr/lib/firmware/nvidia" -xtype l); [ -z "$broken" ] || { echo "ERROR: firmware links to a file that was left out: $broken" >&2; exit 1; }

say "Compressing the system"
# zstd is slightly bigger than xz, but starts and installs much faster
if [ "${FAST:-0}" = 1 ]; then comp=(-comp zstd -Xcompression-level 3); else comp=(-comp zstd -b 1M -Xcompression-level 19); fi
# Leave out the contents, not the folders, of the runtime directories. The installer copies the initrd from the ISO.
mksquashfs "$FS" "$ISO/casper/filesystem.squashfs" -noappend -no-progress -wildcards "${comp[@]}" \
  -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'boot/initrd.img-*' | tail -3
kver=$(ls "$FS/lib/modules" | sort -V | tail -1)
cp "$FS/boot/vmlinuz-$kver" "$ISO/casper/vmlinuz"; cp "$FS/boot/initrd.img-$kver" "$ISO/casper/initrd"
chroot "$FS" dpkg-query -W --showformat='${Package} ${Version}\n' > "$ISO/casper/filesystem.manifest"
du -sx --block-size=1 "$FS" | cut -f1 > "$ISO/casper/filesystem.size"
echo "$OS_NAME $OS_VERSION \"$OS_CODENAME\" - Release amd64 ($(date +%Y%m%d))" > "$ISO/.disk/info"

say "Building the boot menu"
cp "$ROOT/branding/out/grub.png" "$ISO/boot/grub/background.png"
cp /usr/share/grub/unicode.pf2 "$ISO/boot/grub/fonts/"
cat > "$ISO/boot/grub/grub.cfg" <<G
set timeout=8
set default=0
loadfont /boot/grub/fonts/unicode.pf2
set gfxmode=auto
if [ "\$grub_platform" = "pc" ]; then
  insmod all_video
  insmod gfxterm
  insmod png
fi
terminal_output gfxterm
background_image /boot/grub/background.png
set color_normal=light-gray/black
set color_highlight=white/dark-gray
set menu_color_normal=light-gray/black
set menu_color_highlight=black/light-gray
menuentry "Try or install $OS_NAME" {
  linux /casper/vmlinuz boot=casper quiet splash slab_nomerge page_alloc.shuffle=1 vsyscall=none apparmor=1 security=apparmor ---
  initrd /casper/initrd
}
menuentry "Try or install $OS_NAME (safe graphics)" {
  linux /casper/vmlinuz boot=casper nomodeset ---
  initrd /casper/initrd
}
if [ "\$grub_platform" = "efi" ]; then
menuentry "Firmware settings" { fwsetup }
fi
menuentry "Restart" { reboot }
G
cp /usr/lib/shim/shimx64.efi.signed "$ISO/EFI/BOOT/BOOTX64.EFI"
cp /usr/lib/shim/mmx64.efi "$ISO/EFI/BOOT/mmx64.efi"
cp /usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed "$ISO/EFI/BOOT/grubx64.efi"
truncate -s 0 "$WORK/efi.img"; truncate -s 8M "$WORK/efi.img"; mkfs.vfat -F 12 "$WORK/efi.img" >/dev/null
mmd -i "$WORK/efi.img" ::EFI ::EFI/BOOT; mcopy -i "$WORK/efi.img" "$ISO"/EFI/BOOT/* ::EFI/BOOT/
cp -r /usr/lib/grub/i386-pc "$ISO/boot/grub/"
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$ISO/boot/grub/bios.img" biosdisk iso9660 part_gpt part_msdos normal configfile search

say "Writing the ISO"
(cd "$ISO" && find . -type f ! -name md5sum.txt ! -name bios.img -print0 | sort -z | xargs -0 md5sum > md5sum.txt)
vol=$(echo "${OS_NAME^^}" | tr -c 'A-Z0-9\n' _ | cut -c1-32)
file="$OUT/$OS_ID-$OS_VERSION-amd64.iso"
xorriso -as mkisofs -quiet -r -J -joliet-long -iso-level 3 -V "$vol" -o "$file" \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img -partition_offset 16 --mbr-force-bootable \
  -append_partition 2 28732ac11ff8d211ba4b00a0c93ec93b "$WORK/efi.img" -appended_part_as_gpt \
  -iso_mbr_part_type a2a0d0ebe5b9334487c068b6b72699c7 \
  -c /boot.catalog -b /boot/grub/bios.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot "$ISO"
(cd "$OUT" && sha256sum "$(basename "$file")" > "$(basename "$file").sha256")
ls -lh "$file"
[ "$(stat -c %s "$file")" -lt 2000000000 ] || { echo "ERROR: this is 2 GB or more. Move big apps from config/packages.list to config/download.list" >&2; exit 1; }
