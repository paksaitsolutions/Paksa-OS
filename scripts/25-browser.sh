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
gpg --show-keys --with-colons "$key" | grep -q "^fpr:*$want:" || { rm "$key"; echo "Mozilla signing key does not match, stopping." >&2; exit 1; }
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
if [ -n "${SSL_CERT_FILE:-}" ]; then   # building behind a proxy with its own certificate
  cp "$SSL_CERT_FILE" "$FS/run/build-ca.crt"; opts=(-o Acquire::https::CAInfo=/run/build-ca.crt)
fi
# Only the Mozilla source is refreshed here. The Ubuntu indexes were
# refreshed by scripts/20-packages.sh and must not be coupled to this step.
# Keep full APT output so repository/signature errors are visible in CI logs.
if ! in_fs apt-get "${opts[@]}" \
  -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/mozilla.sources \
  -o Dir::Etc::sourceparts=- \
  -o APT::Update::Error-Mode=any \
  update; then
  echo "Mozilla Firefox repository refresh failed; see the APT diagnostic above." >&2
  exit 1
fi
# Never silently fall back to Ubuntu's transitional Snap package when Mozilla is unreachable.
candidate=$(in_fs apt-cache policy firefox | awk '$1 == "Candidate:" {print $2; exit}')
case "$candidate" in ""|"(none)"|*snap*) echo "Mozilla Firefox package unavailable; check repository DNS/connectivity and key." >&2; exit 1 ;; esac
in_fs apt-get "${opts[@]}" install -y -q --no-install-recommends firefox
in_fs apt-cache policy firefox | sed -n '1,8p'
