#!/bin/bash
# Installs Firefox from Mozilla's own package server, so it updates with the rest of the system.
source "$(dirname "$0")/lib.sh"
mount_fs
say "Installing Firefox"
key="$FS/etc/apt/keyrings/packages.mozilla.org.asc"
install -d -m 755 "$(dirname "$key")"
curl -fsSL --retry 3 --connect-timeout 20 https://packages.mozilla.org/apt/repo-signing-key.gpg -o "$key"
# Published by Mozilla: https://support.mozilla.org/kb/install-firefox-linux
want=35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3
fingerprint=$(gpg --show-keys --with-colons "$key" | awk -F: '$1 == "fpr" {print toupper($10); exit}')
[ "$fingerprint" = "$want" ] || { rm "$key"; echo "Mozilla signing key does not match, stopping." >&2; exit 1; }
cat > "$FS/etc/apt/sources.list.d/mozilla.sources" <<'P'
Types: deb
URIs: https://packages.mozilla.org/apt
Suites: mozilla
Components: main
Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc
P
# Firefox and its languages only: this source must never replace a system package.
cat > "$FS/etc/apt/preferences.d/mozilla" <<'P'
Package: firefox*
Pin: origin packages.mozilla.org
Pin-Priority: 1000

Package: *
Pin: origin packages.mozilla.org
Pin-Priority: -1
P
cat > "$FS/etc/apt/apt.conf.d/52mozilla-upgrades" <<'P'
Unattended-Upgrade::Origins-Pattern { "site=packages.mozilla.org"; };
P
opts=()
if [ -n "${SSL_CERT_FILE:-}" ]; then
  cp "$SSL_CERT_FILE" "$FS/run/build-ca.crt"
  opts=(-o Acquire::https::CAInfo=/run/build-ca.crt)
fi
# Refresh every configured source. A partial source refresh can remove Ubuntu
# command-index data needed by APT's package-maintenance hooks.
if ! in_fs apt-get "${opts[@]}" update; then
  echo "APT repository refresh failed; review the complete APT diagnostics above." >&2
  exit 1
fi

policy=$(in_fs apt-cache policy firefox)
printf '%s\n' "$policy" | sed -n '1,18p'
candidate=$(awk '$1 == "Candidate:" {print $2; exit}' <<<"$policy")
case "$candidate" in
  ""|"(none)") echo "Mozilla Firefox package unavailable; refusing an Ubuntu Snap transition package." >&2; exit 1 ;;
esac
# apt-cache policy prints the pin priority on one line and its repository
# URI on the following indented line. Validate the pair as one stanza instead
# of assuming both fields share a line.
if ! awk '
  /^[[:space:]]*([0-9]+)[[:space:]]/ { priority = $1; next }
  /^[[:space:]]+([0-9]+)[[:space:]]/ { priority = $1; next }
  /https:\/\/packages\.mozilla\.org\/apt mozilla\/main/ {
    if (priority == "1000") found = 1
    priority = ""
  }
  END { exit !found }
' <<<"$policy"; then
  echo "Firefox is not pinned to the authenticated Mozilla repository; refusing installation." >&2
  exit 1
fi
in_fs apt-get "${opts[@]}" install -y -q --no-install-recommends --allow-downgrades firefox
