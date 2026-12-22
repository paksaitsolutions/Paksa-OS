#!/bin/bash
# Turns plain Ubuntu + KDE into our own system: branding, theme, defaults, installer.
source "$(dirname "$0")/lib.sh"
mount_fs
"$ROOT/branding/make-art.sh"
ART="$ROOT/branding/out"

say "Copying settings"
tmp="$WORK/overlay-$(date +%s)"; mkdir "$tmp"; cp -a "$ROOT/overlay/." "$tmp/"
find "$tmp" -depth -name '*@OS_ID@*' | while read -r p; do mv "$p" "$(dirname "$p")/$(basename "$p" | sed "s/@OS_ID@/$OS_ID/g")"; done
find "$tmp" -type f -exec sed -i -e "s|@OS_NAME@|$OS_NAME|g; s|@OS_ID@|$OS_ID|g; s|@OS_ID_CAP@|${OS_ID^}|g; s|@OS_VERSION@|$OS_VERSION|g" \
  -e "s|@OS_CODENAME@|$OS_CODENAME|g; s|@OS_URL@|$OS_URL|g; s|@ACCENT@|$ACCENT|g" {} +
cp -r --preserve=mode "$tmp/." "$FS/"; rm -r "${tmp:?}"

say "Validating Paksa AI runtime"
PYTHONPYCACHEPREFIX="$WORK/pycache" python3 -m py_compile "$FS/usr/lib/paksa-ai/paksa_ai.py"
in_fs python3 -c "import PyQt6, keyring, pypdf, websocket; print(\"Paksa AI dependencies OK\")"
chmod 600 "$FS"/etc/netplan/*.yaml

say "Installing artwork"
install -d "$FS/usr/share/$OS_ID"
install -m644 "$ART/logo.svg" "$ART/grub.png" "$FS/usr/share/$OS_ID/"
install -Dm644 "$ART/logo.svg" "$FS/usr/share/icons/hicolor/scalable/apps/$OS_ID.svg"
for v in light dark; do
  install -Dm644 "$ART/wallpaper-$v.jpg" "$FS/usr/share/wallpapers/$OS_ID-$v/contents/images/3840x2160.jpg"
  convert "$ART/wallpaper-$v.jpg" -resize 500x "$FS/usr/share/wallpapers/$OS_ID-$v/contents/screenshot.jpg"
  L="$FS/usr/share/plasma/look-and-feel/org.$OS_ID.$v/contents"
  install -Dm644 "$ART/watermark.png" "$L/splash/images/watermark.png"
  install -d "$L/previews"; convert "$ART/wallpaper-$v.jpg" -resize 600x "$L/previews/preview.png"
done
install -m644 "$ART/welcome.png" "$FS/etc/calamares/branding/$OS_ID/welcome.png"
install -m644 "$ART/logo-256.png" "$FS/etc/calamares/branding/$OS_ID/logo.png"

say "Colour schemes"
# KDE only finds schemes whose file name starts with a capital letter.
python3 - "$FS" "${OS_ID^}" "$OS_NAME" "$ACCENT" <<'P'
import sys
fs, oid, name, accent = sys.argv[1:]
acc = ",".join(str(int(accent[i:i+2], 16)) for i in (1, 3, 5))
for v in ("Light", "Dark"):
    sect, out = "", []
    for line in open(f"{fs}/usr/share/color-schemes/Breeze{v}.colors", encoding="utf-8"):
        if line.startswith("["): sect = line.strip()
        k = line.split("=")[0]
        if k in ("DecorationFocus", "DecorationHover"): line = f"{k}={acc}\n"
        elif sect == "[Colors:Selection]" and k == "BackgroundNormal": line = f"{k}={acc}\n"
        elif k.startswith("Name["): continue
        elif k == "Name": line = f"Name={name} {v}\n"
        elif k == "ColorScheme": line = f"ColorScheme={oid}{v}\n"
        out.append(line)
    open(f"{fs}/usr/share/color-schemes/{oid}{v}.colors", "w", encoding="utf-8").writelines(out)
P

say "Login screen and boot splash"
T="$FS/usr/share/sddm/themes"; mkdir -p "$T/$OS_ID"; cp -rLf "$T/breeze/." "$T/$OS_ID/"
install -m644 "$ART/wallpaper-dark.jpg" "$T/$OS_ID/background.jpg"
printf '[General]\ntype=image\nbackground=background.jpg\nshowlogo=hidden\n' > "$T/$OS_ID/theme.conf.user"
sed -i "s/^Name=.*/Name=$OS_NAME/; /^Name\[/d; s/^Theme-Id=.*/Theme-Id=$OS_ID/" "$T/$OS_ID/metadata.desktop"
P="$FS/usr/share/plymouth/themes"
cp "$P"/spinner/*.png "$P/$OS_ID/"
install -m644 "$ART/watermark.png" "$P/$OS_ID/watermark.png"
in_fs update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth "/usr/share/plymouth/themes/$OS_ID/$OS_ID.plymouth" 200
in_fs update-alternatives --set default.plymouth "/usr/share/plymouth/themes/$OS_ID/$OS_ID.plymouth"

say "System identity"
# Diverted so base-files updates cannot overwrite it. ID stays "ubuntu" because
# third-party installers and driver tools check it to pick the right packages.
for f in /usr/lib/os-release /etc/lsb-release; do
  [ -e "$FS$f.ubuntu" ] || { cp "$FS$f" "$FS$f.ubuntu"; in_fs dpkg-divert --local --no-rename --divert "$f.ubuntu" --add "$f"; }
done
cat > "$FS/usr/lib/os-release" <<R
PRETTY_NAME="$OS_NAME $OS_VERSION"
NAME="$OS_NAME"
VERSION="$OS_VERSION ($OS_CODENAME)"
VERSION_ID="$SUITE_VERSION"
VERSION_CODENAME=$SUITE
UBUNTU_CODENAME=$SUITE
ID=ubuntu
ID_LIKE=debian
VARIANT_ID=$OS_ID
HOME_URL="$OS_URL"
LOGO=$OS_ID
R
cat > "$FS/etc/lsb-release" <<R
DISTRIB_ID=Ubuntu
DISTRIB_RELEASE=$SUITE_VERSION
DISTRIB_CODENAME=$SUITE
DISTRIB_DESCRIPTION="$OS_NAME $OS_VERSION"
R
# Drop Ubuntu's help links and news from the console login message.
for f in 10-help-text 50-motd-news; do [ ! -e "$FS/etc/update-motd.d/$f" ] || chmod -x "$FS/etc/update-motd.d/$f"; done
echo "$OS_NAME $OS_VERSION \\n \\l" > "$FS/etc/issue"
echo "$OS_ID" > "$FS/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 %s\n::1 ip6-localhost ip6-loopback\n' "$OS_ID" > "$FS/etc/hosts"

say "Services and languages"
sed -i 's/^# *en_US.UTF-8/en_US.UTF-8/' "$FS/etc/locale.gen"; in_fs locale-gen >/dev/null
echo 'LANG=en_US.UTF-8' > "$FS/etc/default/locale"
in_fs systemctl enable "$OS_ID-app-store.timer" clamav-freshclam-once.timer sddm NetworkManager bluetooth cups systemd-resolved
# Re-reading the whole ISO on every live start is slow; the download has a checksum instead.
in_fs systemctl disable casper-md5check.service
in_fs systemctl set-default graphical.target
[ -e "$FS/usr/share/wayland-sessions/plasma.desktop" ] || { echo "The desktop session is missing" >&2; exit 1; }
sed -i 's/^ENABLED=no/ENABLED=yes/' "$FS/etc/ufw/ufw.conf"   # firewall on, incoming blocked
in_fs pam-auth-update --package   # lock accounts for a while after repeated wrong passwords
for f in preauth authfail; do grep -q "pam_faillock.so $f" "$FS/etc/pam.d/common-auth" || { echo "Login lockout was not set up" >&2; exit 1; }; done
if [ -x "$ROOT/config/custom.sh" ]; then
  say "Your own changes"
  install -m755 "$ROOT/config/custom.sh" "$FS/root/custom.sh"; in_fs /root/custom.sh; rm "$FS/root/custom.sh"
fi
say "Building boot files"
in_fs update-initramfs -u -k all
