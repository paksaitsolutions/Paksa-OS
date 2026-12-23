# Desktop settings that a company has fixed come before all others.
if [ -e /var/lib/@OS_ID@/policy/xdg/kscreenlockerrc ]; then
  export XDG_CONFIG_DIRS="/var/lib/@OS_ID@/policy/xdg:${XDG_CONFIG_DIRS:-/etc/xdg}"
fi
