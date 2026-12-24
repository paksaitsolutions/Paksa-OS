#!/bin/bash
# Installs everything in config/packages.list.
source "$(dirname "$0")/lib.sh"
mount_fs
say "Preparing package manager"
# Keep services from starting while we build.
printf '#!/bin/sh\nexit 101\n' > "$FS/usr/sbin/policy-rc.d"; chmod +x "$FS/usr/sbin/policy-rc.d"
install -Dm644 "$ROOT/overlay/etc/dpkg/dpkg.cfg.d/@OS_ID@-firmware" "$FS/etc/dpkg/dpkg.cfg.d/$OS_ID-firmware"
echo force-unsafe-io > "$FS/etc/dpkg/dpkg.cfg.d/build-speed"
# Ubuntu's Firefox package is only a pointer to Snap, which this OS does not use.
cat > "$FS/etc/apt/preferences.d/no-snap" <<'P'
Package: snapd
Pin: release *
Pin-Priority: -10
P
echo "keyboard-configuration keyboard-configuration/layoutcode string us
sddm shared/default-x-display-manager select sddm" | in_fs debconf-set-selections || true
rm -f "$FS/etc/apt/sources.list.d/$OS_ID.sources"   # when building again: our own package comes from this folder
in_fs apt-get update -q
in_fs apt-get -y -q dist-upgrade
mapfile -t pkgs < <(sed 's/#.*//' "$ROOT/config/packages.list" | awk 'NF{print $1}')
say "Installing ${#pkgs[@]} packages plus their dependencies"
in_fs apt-get install -y -q --no-install-recommends "${pkgs[@]}"
