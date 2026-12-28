#!/bin/bash
# Verify the produced artifact before upload. This does not replace boot/installer tests.
set -euo pipefail
cd "$(dirname "$0")/.."
source config/os.conf
cd output
iso="$OS_ID-$OS_VERSION-amd64.iso"
[[ -s "$iso" && -s "$iso.sha256" ]] || { echo "ISO or checksum missing" >&2; exit 1; }
[[ $(stat -c %s "$iso") -lt 2000000000 ]] || { echo "ISO exceeds 2 GB" >&2; exit 1; }
read -r expected name extra < "$iso.sha256"
[[ "$expected" =~ ^[a-fA-F0-9]{64}$ && "$name" == "$iso" && -z "$extra" ]] ||
  { echo "Invalid checksum manifest" >&2; exit 1; }
actual=$(sha256sum -- "$iso"); [[ "${actual%% *}" == "${expected,,}" ]] ||
  { echo "ISO SHA-256 mismatch" >&2; exit 1; }
echo "SHA-256: ${actual%% *}"
boot=$(xorriso -indev "$iso" -report_el_torito plain 2>&1)
printf '%s\n' "$boot"
for platform in BIOS UEFI; do
  grep -Eq "El Torito boot img[[:space:]]*:[[:space:]]*[0-9]+[[:space:]]+${platform}[[:space:]]+y" <<< "$boot" ||
    { echo "Missing bootable $platform image" >&2; exit 1; }
done
check_files() {
  local directory=$1 listing file; shift
  listing=$(xorriso -indev "$iso" -ls "$directory" 2>&1)
  for file; do
    # xorriso quotes names in its listing; accept exact standalone filenames.
    grep -Eq "(^|[[:space:]'])${file}([[:space:]']|$)" <<< "$listing" ||
      { echo "Missing $directory/$file" >&2; exit 1; }
  done
}
check_files /casper 'filesystem\.squashfs' vmlinuz initrd 'filesystem\.manifest'
check_files /EFI/BOOT 'BOOTX64\.EFI' 'grubx64\.efi'
check_files /boot/grub 'grub\.cfg' 'bios\.img'
echo "ISO checksum and BIOS/UEFI boot structure verified. Boot and installation still require runtime tests."
