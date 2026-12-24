#!/bin/bash
# try-apps.sh OS_ID, inside the new system: opens every app of ours without a screen and stops the build if one crashes.
# Reading the source finds no missing names or libraries; Paksa AI once could not start for that reason.
home=$(mktemp -d); logs=$(mktemp -d); chown nobody "$home"; bad=0; n=0
try() { # name command...
  local name=$1 code; shift
  timeout -k 5 20 runuser -u nobody -- env HOME="$home" XDG_RUNTIME_DIR="$home" QT_QPA_PLATFORM=offscreen XDG_CURRENT_DESKTOP=KDE LC_ALL=C.UTF-8 dbus-run-session -- "$@" >"$logs/$name" 2>&1 </dev/null
  code=$?   # 124: still open after 20 seconds, as it should be
  if { [ $code = 124 ] || [ $code = 0 ]; } && ! grep -q "^Traceback" "$logs/$name"; then echo "opens: $name"; else echo "CRASHES: $name (exit code $code)"; tail -5 "$logs/$name"; touch "$logs/failed"; fi
}
for f in $(grep -lE "^Exec=(/usr/bin/python3 /usr/lib/)?(paksa|$1)-" /usr/share/applications/*.desktop); do
  command=$(sed -n 's/^Exec=//p' "$f" | head -1 | sed 's/ %[a-zA-Z]//g')
  try "$(basename "$f" .desktop)" $command &
  n=$((n + 1)); [ $((n % 4)) != 0 ] || wait
done
wait
[ ! -e "$logs/failed" ] || bad=1
[ $n -ge 8 ] || { echo "Only $n apps were found"; bad=1; }
rm -r "${home:?}" "${logs:?}"; exit $bad
