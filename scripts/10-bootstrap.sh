#!/bin/bash
# Creates the bare Ubuntu base system.
source "$(dirname "$0")/lib.sh"
[ -e "$WORK/.bootstrap" ] && { say "Base system already built"; exit 0; }
say "Downloading the $SUITE base system"
mkdir -p "$WORK"
debootstrap --variant=minbase --include=ca-certificates,systemd-sysv,dbus \
  --components=main,restricted,universe,multiverse "$SUITE" "$FS" "$MIRROR"
cat > "$FS/etc/apt/sources.list" <<S
deb $MIRROR $SUITE main restricted universe multiverse
deb $MIRROR $SUITE-updates main restricted universe multiverse
deb $SECURITY_MIRROR $SUITE-security main restricted universe multiverse
S
touch "$WORK/.bootstrap"
