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
# Run the same navigation journeys against the installed Ubuntu/Qt payload,
# as an unprivileged disposable user, before the filesystem is compressed.
# The suite mocks native launches, diagnostic probes and recovery operations.
if install -m644 /root/test_usability_journeys.py "$home/"; then
  if timeout -k 5 90 runuser -u nobody -- env HOME="$home" XDG_RUNTIME_DIR="$home" QT_QPA_PLATFORM=offscreen \
       XDG_CURRENT_DESKTOP=KDE LC_ALL=C.UTF-8 PAKSA_REQUIRE_QT=1 PAKSA_USABILITY_USR=/usr \
       PAKSA_USABILITY_OS_ID="$1" PYTHONDONTWRITEBYTECODE=1 dbus-run-session -- \
       python3 "$home/test_usability_journeys.py" >"$logs/usability" 2>&1 </dev/null; then
    echo "Installed-payload usability journeys passed"
  else
    echo "Installed-payload usability journeys failed"; bad=1
  fi
  cat "$logs/usability"
else
  echo "Usability journey suite is missing"; bad=1
fi
# Cut-off text and windows larger than the screen are only reported: a few pixels must not stop a build.
layout() { # name program
  local limit=110 code
  [ "$1" != center ] || limit=240
  timeout -k 5 "$limit" runuser -u nobody -- env HOME="$home" XDG_RUNTIME_DIR="$home" XDG_CURRENT_DESKTOP=KDE LC_ALL=C.UTF-8 dbus-run-session -- python3 "$home/check-layouts.py" "$1" "$2" 2>&1 </dev/null |
    sed -n 's/^LAYOUT:/::warning::Layout:/p; /layouts looked at/p; /^[A-Za-z]*Error/p'
  code=${PIPESTATUS[0]}
  [ "$code" = 0 ] || echo "::warning::Layout review for $1 exited $code; inspect its reported issues (not a runtime usability pass)."
}
if [ -e /root/check-layouts.py ]; then
  install -m644 /root/check-layouts.py "$home/"; n2=0
  for p in /usr/lib/paksa-ai/paksa_ai.py /usr/bin/"$1"-{center,jobs,family,safe-banking,console,company-login,pdf,backup} /usr/libexec/"$1"-{boot-menu,new-password}; do
    name=$(basename "$p" .py); name=${name#"$1"-}; [ "$name" != paksa_ai ] || name=ai
    layout "$name" "$p" & n2=$((n2 + 1)); [ $((n2 % 4)) != 0 ] || wait
  done
  wait
fi
[ $n -ge 8 ] || { echo "Only $n apps were found"; bad=1; }
rm -r "${home:?}" "${logs:?}"; exit $bad
