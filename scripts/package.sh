#!/bin/bash
# Turns overlay/ and the artwork into two packages, without root:  scripts/package.sh [folder]
#   OS_ID-desktop    theme, defaults, security settings, Center, Paksa AI. Stays installed and can be updated.
#   OS_ID-installer  the installer and live session. Removed after installation.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$ROOT/config/os.conf"
[[ "$OS_ID" =~ ^[a-z][a-z0-9]*$ ]] || { echo "OS_ID in config/os.conf must be lowercase letters and digits only." >&2; exit 1; }
OUT="${1:-$ROOT/output/packages}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
# The version is the time of the last commit, so every change on main is newer than the one before.
stamp=$(TZ=UTC git -c safe.directory='*' -C "$ROOT" log -1 --format=%cd --date=format-local:%Y%m%d%H%M%S 2>/dev/null || date -u +%Y%m%d%H%M%S)
VERSION="$OS_VERSION+$stamp"
"$ROOT/branding/make-art.sh"; ART="$ROOT/branding/out"
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT; D="$T/desktop"; I="$T/installer"

cp -a "$ROOT/overlay" "$D"; mkdir -p "$I/DEBIAN" "$D/DEBIAN"
find "$D" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$D" -type f -name "*.py[co]" -delete
install -m755 "$ROOT/packaging/theme.sh" "$D/usr/libexec/@OS_ID@-theme"
for f in preinst postinst prerm postrm; do install -m755 "$ROOT/packaging/desktop.$f" "$D/DEBIAN/$f"; done
install -m644 "$ROOT/packaging/desktop.triggers" "$D/DEBIAN/triggers"
for f in etc/calamares usr/share/initramfs-tools usr/share/applications/@OS_ID@-installer.desktop usr/libexec/@OS_ID@-cleanup; do
  mkdir -p "$I/$(dirname "$f")"; mv "$D/$f" "$I/$f"
done
cat > "$D/usr/lib/os-release" <<R
PRETTY_NAME="$OS_NAME $OS_VERSION"
NAME="$OS_NAME"
VERSION="$OS_VERSION ($OS_CODENAME)"
VERSION_ID="$SUITE_VERSION"
VERSION_CODENAME=$SUITE
UBUNTU_CODENAME=$SUITE
# "ubuntu" because third-party installers and driver tools check it to pick the right packages.
ID=ubuntu
ID_LIKE=debian
VARIANT_ID=$OS_ID
HOME_URL="$OS_URL"
LOGO=$OS_ID
R
cat > "$D/etc/lsb-release" <<R
DISTRIB_ID=Ubuntu
DISTRIB_RELEASE=$SUITE_VERSION
DISTRIB_CODENAME=$SUITE
DISTRIB_DESCRIPTION="$OS_NAME $OS_VERSION"
R
# Updates to our own package. Off until there is a key to check them with.
if [ -s "$ROOT/config/update-key.asc" ]; then
  host=${UPDATES_URL#*://}; host=${host%%/*}; host=${host%%:*}
  install -Dm644 "$ROOT/config/update-key.asc" "$D/usr/share/keyrings/$OS_ID-updates.asc"
  mkdir -p "$D"/etc/apt/{sources.list.d,preferences.d,apt.conf.d}
  printf 'Types: deb\nURIs: %s\nSuites: stable\nComponents: main\nArchitectures: amd64\nSigned-By: /usr/share/keyrings/%s-updates.asc\n' "$UPDATES_URL" "$OS_ID" > "$D/etc/apt/sources.list.d/$OS_ID.sources"
  # Our own package only: this source must never replace a system package.
  printf 'Package: %s-desktop\nPin: origin %s\nPin-Priority: 500\n\nPackage: *\nPin: origin %s\nPin-Priority: -1\n' "$OS_ID" "$host" "$host" > "$D/etc/apt/preferences.d/$OS_ID"
  printf 'Unattended-Upgrade::Origins-Pattern { "site=%s"; };\n' "$host" > "$D/etc/apt/apt.conf.d/52$OS_ID-upgrades"
fi
find "$T" -depth -name '*@OS_ID@*' | while read -r p; do mv "$p" "$(dirname "$p")/$(basename "$p" | sed "s/@OS_ID@/$OS_ID/g")"; done
find "$T" -type f -exec sed -i -e "s|@OS_NAME@|$OS_NAME|g; s|@OS_ID@|$OS_ID|g; s|@OS_ID_CAP@|${OS_ID^}|g; s|@OS_VERSION@|$OS_VERSION|g" \
  -e "s|@OS_CODENAME@|$OS_CODENAME|g; s|@OS_URL@|$OS_URL|g; s|@ACCENT@|$ACCENT|g" {} +

# Artwork
S="$D/usr/share/$OS_ID"; install -d "$S"
install -m644 "$ROOT/config/download.list" "$S/download-apps.list"
install -m644 "$ROOT"/config/optional-applications.{json,list} "$S/"   # the Applications page of the Center
install -m644 "$ART"/{logo.svg,grub.png,watermark.png,wallpaper-dark.jpg} "$S/"
install -Dm644 "$ART/logo.svg" "$D/usr/share/icons/hicolor/scalable/apps/$OS_ID.svg"
for v in light dark; do
  install -Dm644 "$ART/wallpaper-$v.jpg" "$D/usr/share/wallpapers/$OS_ID-$v/contents/images/3840x2160.jpg"
  # Smaller ones too: a small screen then doesn't have to load and shrink the big one at every login
  for size in 1920x1080 1366x768; do convert "$ART/wallpaper-$v.jpg" -resize "$size!" -quality 92 "$D/usr/share/wallpapers/$OS_ID-$v/contents/images/$size.jpg"; done
  convert "$ART/wallpaper-$v.jpg" -resize 500x "$D/usr/share/wallpapers/$OS_ID-$v/contents/screenshot.jpg"
  L="$D/usr/share/plasma/look-and-feel/org.$OS_ID.$v/contents"
  install -Dm644 "$ART/watermark.png" "$L/splash/images/watermark.png"
  install -d "$L/previews"; convert "$ART/wallpaper-$v.jpg" -resize 600x "$L/previews/preview.png"
done
install -m644 "$ART/welcome.png" "$I/etc/calamares/branding/$OS_ID/welcome.png"
install -m644 "$ART/logo-256.png" "$I/etc/calamares/branding/$OS_ID/logo.png"

chmod -R u=rwX,go=rX "$T"; chmod 600 "$D"/etc/netplan/*.yaml; chmod 440 "$D"/etc/sudoers.d/*
mkdir -p "$D/etc/$OS_ID"  # for policy.conf
chmod 755 "$D"/DEBIAN/p* "$D"/usr/bin/* "$D"/usr/libexec/* "$I"/usr/libexec/* "$I"/usr/share/initramfs-tools/scripts/casper-bottom/*
pack() {
  local dir=$1 name=$2 depends=$3 about=$4 later=${5:-}
  (cd "$dir" && find etc -type f ! -name lsb-release | sed 's|^|/|' | sort > DEBIAN/conffiles)
  cat > "$dir/DEBIAN/control" <<C
Package: $name
Version: $VERSION
Architecture: all
Maintainer: $OS_NAME <$OS_URL>
Homepage: $OS_URL
Section: misc
Priority: optional
Installed-Size: $(du -sk "$dir" | cut -f1)
Depends: $depends
Recommends: $later
Description: $about
C
  dpkg-deb --root-owner-group -Zxz -b "$dir" "$OUT/${name}_${VERSION}_all.deb"
}
pack "$D" "$OS_ID-desktop" "python3-pyqt6, python3-keyring, python3-pypdf, publicsuffix, python3-pikepdf, ghostscript, poppler-utils, libnss3-tools, python3-openpyxl, python3-docx, python3-websocket, python3-jwt, python3-cryptography, libnotify-bin, brightnessctl, bubblewrap, file, kdialog, python3-gi, gir1.2-glib-2.0, plasma-desktop, breeze, sddm-theme-breeze, plymouth-theme-spinner, papirus-icon-theme, polkitd, restic, libespeak-ng1, alsa-utils, pipewire-alsa, fuse3, udisks2, ufw, nftables, dnsmasq-base, chrony, libpam-modules, libpam-runtime, libpam-pwquality, initramfs-tools, systemd-zram-generator, clamav-freshclam" \
  "$OS_NAME desktop, defaults and tools" \
  "ocrmypdf, tesseract-ocr-eng, tesseract-ocr-osd, llama.cpp-tools, whisper.cpp, libonnxruntime1.23"   # not on the ISO: see config/download.list
pack "$I" "$OS_ID-installer" "$OS_ID-desktop, calamares, casper" "$OS_NAME installer and live session"
