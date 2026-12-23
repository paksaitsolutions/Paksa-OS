#!/bin/bash
# Makes the signed update website:  UPDATE_SIGNING_KEY=... scripts/publish-updates.sh PACKAGES_FOLDER WEBSITE_FOLDER
# Used by .github/workflows/updates.yml. Needs gpg, curl and apt-utils.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; source "$ROOT/config/os.conf"
debs="$(cd "$1" && pwd)"; site="$2"; public="$ROOT/config/update-key.asc"
stop() { echo "$*" >&2; exit 1; }
[ -s "$public" ] || stop "config/update-key.asc is missing. Run scripts/make-update-key.sh and commit it first."
[ -n "${UPDATE_SIGNING_KEY:-}" ] || stop "The secret UPDATE_SIGNING_KEY is missing. See docs/UPDATES.md."
home=$(mktemp -d); trap 'gpgconf --homedir "${home:?}" --kill all 2>/dev/null || true; rm -rf "${home:?}"' EXIT
chmod 700 "$home"; g=(gpg --homedir "$home" --batch --quiet)
"${g[@]}" --import <<< "$UPDATE_SIGNING_KEY"; unset UPDATE_SIGNING_KEY
fpr() { awk -F: '$1=="fpr"{print $10; exit}'; }
key=$("${g[@]}" --with-colons --list-secret-keys | fpr)
[ -n "$key" ] && [ "$key" = "$(gpg --homedir "$home" --batch --show-keys --with-colons "$public" | fpr)" ] || stop "The secret key does not belong to config/update-key.asc, so installed computers would refuse these updates."

# Only the desktop package: the installer removes itself after installation.
files=("$debs/$OS_ID"-desktop_*_all.deb); [ ${#files[@]} = 1 ] && [ -f "${files[0]}" ] || stop "Expected exactly one $OS_ID-desktop package in $debs."
new=$(dpkg-deb -f "${files[0]}" Version)
live=$(mktemp "$home/live.XXXX")
code=$(curl -sSL --retry 3 -o "$live" -w '%{http_code}' "$UPDATES_URL/dists/stable/main/binary-amd64/Packages")
case "$code" in
  200) old=$(awk '$1=="Version:"{print $2; exit}' "$live"); dpkg --compare-versions "$new" gt "$old" || stop "Version $new is not newer than the published $old.";;
  404) echo "Nothing is published yet.";;
  *) stop "Could not read the published version (HTTP $code).";;
esac

mkdir -p "$site/pool" "$site/dists/stable/main/binary-amd64"; cd "$site"
cp "${files[0]}" pool/; cp "$public" update-key.asc
apt-ftparchive packages pool > dists/stable/main/binary-amd64/Packages
gzip -9nk dists/stable/main/binary-amd64/Packages
rel=$(apt-ftparchive -o APT::FTPArchive::Release::Origin="$OS_NAME" -o APT::FTPArchive::Release::Label="$OS_NAME" \
  -o APT::FTPArchive::Release::Suite=stable -o APT::FTPArchive::Release::Codename=stable \
  -o APT::FTPArchive::Release::Architectures=amd64 -o APT::FTPArchive::Release::Components=main release dists/stable)
printf '%s\n' "$rel" > dists/stable/Release
"${g[@]}" --local-user "$key" --digest-algo SHA512 --clearsign -o dists/stable/InRelease dists/stable/Release
"${g[@]}" --local-user "$key" --digest-algo SHA512 --armor --detach-sign -o dists/stable/Release.gpg dists/stable/Release
[ -e index.html ] || printf '<!doctype html><meta charset="utf-8"><title>%s updates</title><p>Updates for <a href="%s">%s</a>. Installed computers get them automatically.</p>\n' "$OS_NAME" "$OS_URL" "$OS_NAME" > index.html
echo "Ready to publish $OS_ID-desktop $new, signed with $key"
