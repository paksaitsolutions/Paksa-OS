#!/bin/bash
# Creates the key that signs Paksa OS updates. Run it once, on your own computer:  scripts/make-update-key.sh
# Anyone with the private key can change every installed computer, so never commit, email or paste it into a chat.
set -euo pipefail
cd "$(dirname "$0")/.."; source config/os.conf
public=config/update-key.asc; dir="$HOME/$OS_ID-update-key"; private="$dir/private-key.asc"
for f in "$public" "$private"; do [ ! -e "$f" ] || { echo "$f already exists. Installed computers trust the current key, so it was not replaced." >&2; exit 1; }; done
command -v gpg >/dev/null || { echo "gpg is missing. Install GnuPG, or on Windows run this in Git Bash." >&2; exit 1; }
umask 077; mkdir -p "$dir"
home=$(mktemp -d); trap 'gpgconf --homedir "${home:?}" --kill all 2>/dev/null || true; rm -rf "${home:?}"' EXIT
gpg --homedir "$home" --batch --quiet --pinentry-mode loopback --passphrase '' --quick-gen-key "$OS_NAME updates" ed25519 sign never
gpg --homedir "$home" --batch --quiet --pinentry-mode loopback --passphrase '' --armor --export-secret-keys > "$private"
gpg --homedir "$home" --batch --quiet --armor --export > "$public"; chmod 644 "$public"
cat <<M

Done.
  PRIVATE key: $private
    Put its whole content in the GitHub secret UPDATE_SIGNING_KEY, and keep a copy offline, such as on a USB stick.
    If you lose it, installed computers can no longer get $OS_NAME updates.
  Public key:  $public
    Commit this one. It is not secret.
M
