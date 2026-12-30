#!/bin/bash
# Turns plain Ubuntu + KDE into our own system: branding, theme, defaults, installer.
source "$(dirname "$0")/lib.sh"
mount_fs

say "Installing our own packages"
# Everything of ours is in packages, so installed computers can get updates to it.
debs=$(mktemp -d "$FS/tmp/paksa-debs.XXXXXX")
"$ROOT/scripts/package.sh" "$debs"
local_packages=()
for deb in "$debs"/*.deb; do
  [ -f "$deb" ] || { echo "No Paksa packages were built." >&2; exit 1; }
  local_packages+=("${deb#"$FS"}")
done
# Use the shared APT wrapper for DNS refresh, proxy forwarding and retries,
# including any dependencies needed by our locally built Debian packages.
in_fs apt-get install -y -q --no-install-recommends --reinstall --allow-downgrades -o Dpkg::Options::=--force-confnew -o Dpkg::Options::=--force-confmiss "${local_packages[@]}"
rm -r -- "${debs:?}"
# Install packages that register APT index-update hooks only after the complete
# Ubuntu and Mozilla indexes were refreshed in scripts/25-browser.sh.
mapfile -t post_index_pkgs < <(sed 's/#.*//' "$ROOT/config/post-index-packages.list" | awk 'NF{print $1}')
if ((${#post_index_pkgs[@]})); then
  say "Installing post-index package hooks"
  in_fs apt-get install -y -q --no-install-recommends "${post_index_pkgs[@]}"
fi
# Only for the live session. This file is part of the casper package, so it can't be in ours.
printf 'export USERNAME="live"\nexport USERFULLNAME="Live session"\nexport HOST="%s"\nexport BUILD_SYSTEM="Ubuntu"\nexport FLAVOUR="%s"\n' "$OS_ID" "$OS_ID" > "$FS/etc/casper.conf"

say "Opening every app of ours once"
in_fs python3 -c "import pypdf, openpyxl, docx"   # only loaded when Paksa AI reads a document
install -m755 "$ROOT"/scripts/{try-apps.sh,check-layouts.py} "$FS/root/"
install -m644 "$ROOT/tests/test_usability_journeys.py" "$FS/root/"
in_fs /root/try-apps.sh "$OS_ID"
rm "$FS"/root/{try-apps.sh,check-layouts.py,test_usability_journeys.py}

say "System identity"
# Drop Ubuntu's help links and news from the console login message.
for f in 10-help-text 50-motd-news; do [ ! -e "$FS/etc/update-motd.d/$f" ] || chmod -x "$FS/etc/update-motd.d/$f"; done
echo "$OS_NAME $OS_VERSION \\n \\l" > "$FS/etc/issue"
echo "$OS_ID" > "$FS/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 %s\n::1 ip6-localhost ip6-loopback\n' "$OS_ID" > "$FS/etc/hosts"

say "Services and languages"
sed -i 's/^# *en_US.UTF-8/en_US.UTF-8/' "$FS/etc/locale.gen"; in_fs locale-gen >/dev/null
echo 'LANG=en_US.UTF-8' > "$FS/etc/default/locale"
in_fs systemctl enable sddm NetworkManager bluetooth cups systemd-resolved
# Re-reading the whole ISO on every live start is slow; the download has a checksum instead.
in_fs systemctl disable casper-md5check.service
in_fs systemctl set-default graphical.target
[ -e "$FS/usr/share/wayland-sessions/plasma.desktop" ] || { echo "The desktop session is missing" >&2; exit 1; }
sed -i 's/^ENABLED=no/ENABLED=yes/' "$FS/etc/ufw/ufw.conf"   # firewall on, incoming blocked
for f in preauth authfail; do grep -q "pam_faillock.so $f" "$FS/etc/pam.d/common-auth" || { echo "Login lockout was not set up" >&2; exit 1; }; done
if [ -x "$ROOT/config/custom.sh" ]; then
  say "Your own changes"
  install -m755 "$ROOT/config/custom.sh" "$FS/root/custom.sh"; in_fs /root/custom.sh; rm "$FS/root/custom.sh"
fi
say "Building boot files"
in_fs update-initramfs -u -k all
