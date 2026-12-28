# Shared by every build step.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/config/os.conf"
[[ "$OS_ID" =~ ^[a-z][a-z0-9]*$ ]] || { echo "OS_ID in config/os.conf must be lowercase letters and digits only." >&2; exit 1; }
WORK="${WORK:-$ROOT/build}"
FS="$WORK/rootfs"
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
[ "$(id -u)" = 0 ] || { echo "Run this as root (sudo)." >&2; exit 1; }
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
unmount_fs() {
  local m
  for m in dev/pts dev proc sys run; do
    mountpoint -q "$FS/$m" && umount -l "$FS/$m" || true
  done
}
mount_fs() {
  mountpoint -q "$FS/proc" || mount -t proc proc "$FS/proc"
  mountpoint -q "$FS/sys" || mount -t sysfs sys "$FS/sys"
  mountpoint -q "$FS/dev" || mount --bind /dev "$FS/dev"
  mountpoint -q "$FS/dev/pts" || mount --bind /dev/pts "$FS/dev/pts"
  mountpoint -q "$FS/run" || mount -t tmpfs tmpfs "$FS/run"
  trap unmount_fs EXIT
  # systemd-resolved turns this into a link to a service that does not run here, and then no name can be looked up. 40-iso.sh puts the link back.
  refresh_build_dns
}
# Use the runner's actual resolver list when systemd-resolved exposes it.
# This is temporary build-only data; 40-iso.sh restores the target's normal resolver.
refresh_build_dns() {
  local host_resolver=/etc/resolv.conf upstream=/run/systemd/resolve/resolv.conf
  if grep -Eq '^nameserver[[:space:]]+127\.0\.0\.5[34]([[:space:]]|$)' "$host_resolver" &&
     [ -s "$upstream" ] && grep -Eq '^nameserver[[:space:]]+' "$upstream"; then
    host_resolver="$upstream"
  fi
  rm -f "$FS/etc/resolv.conf"
  cp -L "$host_resolver" "$FS/etc/resolv.conf"
}

in_fs() {
  # systemd-resolved's package upgrade can replace the file partway through the build.
  if [ "${1:-}" = apt-get ]; then
    refresh_build_dns
    shift
    set -- apt-get -o Acquire::Retries=3 -o APT::Update::Error-Mode=any "$@"
  fi
  chroot "$FS" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 \
    "http_proxy=${http_proxy:-${HTTP_PROXY:-}}" "https_proxy=${https_proxy:-${HTTPS_PROXY:-}}" \
    "no_proxy=${no_proxy:-${NO_PROXY:-}}" "$@"
}
