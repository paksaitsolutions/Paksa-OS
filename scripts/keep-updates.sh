#!/bin/bash
# Copies the updates that are already online into a new build of the website, so changing a page never removes them:
#   scripts/keep-updates.sh WEBSITE_FOLDER
# Needs no key: everything is checked against config/update-key.asc and copied unchanged. Needs gpg, gpgv and curl.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; source "$ROOT/config/os.conf"
site="$(cd "$1" && pwd)"; tmp=$(mktemp -d); trap 'rm -rf "${tmp:?}"' EXIT
fetch() { mkdir -p "$(dirname "$tmp/$1")"; curl -sSL --retry 3 -o "$tmp/$1" -w '%{http_code}' "$UPDATES_URL/${1//+/%2B}?$(date +%s)"; }
need() { local c; c=$(fetch "$1"); [ "$c" = 200 ] || { echo "Could not read $1 (HTTP $c)." >&2; exit 1; }; }
code=$(fetch dists/stable/InRelease)
if [ "$code" = 404 ]; then echo "No updates are published yet."; exit 0; fi
[ "$code" = 200 ] || { echo "Could not read the published updates (HTTP $code)." >&2; exit 1; }
gpg --batch --quiet --dearmor < "$ROOT/config/update-key.asc" > "$tmp/key.gpg"
gpgv --quiet --keyring "$tmp/key.gpg" --output "$tmp/signed" "$tmp/dists/stable/InRelease"
list=main/binary-amd64/Packages
for f in Release Release.gpg "$list" "$list.gz"; do need "dists/stable/$f"; done
gpgv --quiet --keyring "$tmp/key.gpg" "$tmp/dists/stable/Release.gpg" "$tmp/dists/stable/Release"
check() { [ "$(sha256sum < "$tmp/$2" | cut -d' ' -f1)" = "$1" ] || { echo "$2 does not match its signed checksum." >&2; exit 1; }; }
for f in "$list" "$list.gz"; do check "$(awk -v f="$f" '/^SHA256:/{s=1;next} /^[^ ]/{s=0} s&&$3==f{print $1}' "$tmp/signed")" "dists/stable/$f"; done
while read -r file sum; do need "$file"; check "$sum" "$file"; done < <(awk '$1=="Filename:"{f=$2} $1=="SHA256:"{print f, $2}' "$tmp/dists/stable/$list")
cp -r "$tmp/dists" "$tmp/pool" "$site/"; cp "$ROOT/config/update-key.asc" "$site/"
echo "Kept $(awk '$1=="Version:"{print $2}' "$tmp/dists/stable/$list")"
