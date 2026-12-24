# The number in the name makes this come before the company rules, so that those still win.
# Computers with up to 4 GB of memory or 2 processor cores get a lighter desktop. These are only defaults: what you choose in System Settings wins.
if [ "$(awk '/^MemTotal/{print $2}' /proc/meminfo)" -lt 4300000 ] || [ "$(nproc)" -le 2 ]; then
  export XDG_CONFIG_DIRS="/usr/share/@OS_ID@/light:${XDG_CONFIG_DIRS:-/etc/xdg}"
fi
