#!/bin/bash
# Builds the whole operating system. Run on Ubuntu 24.04 or newer:  sudo ./build.sh
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo ./build.sh" >&2; exit 1; }
type debootstrap xorriso mksquashfs rsvg-convert convert mcopy >/dev/null 2>&1 && [ -d /usr/lib/shim ] || {
  apt-get update; apt-get install -y --no-install-recommends debootstrap squashfs-tools xorriso mtools dosfstools \
    grub-common grub-pc-bin grub-efi-amd64-signed shim-signed librsvg2-bin imagemagick fonts-inter python3 curl gpg
}
for step in scripts/[0-9]*.sh; do "$step"; done
