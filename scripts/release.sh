#!/bin/bash
# Puts a built ISO on the Releases page:  scripts/release.sh FOLDER_WITH_ISO TAG COMMIT
# NOTES_ONLY=1 writes the notes, and publishes nothing.
set -euo pipefail
source "$(dirname "$0")/../config/os.conf"
cd "$1"; tag=$2 commit=$3
isos=(*.iso); iso=${isos[0]}; [ ${#isos[@]} = 1 ] && [ -f "$iso" ] || { echo "There must be exactly one ISO in $1" >&2; exit 1; }
sha256sum -c "$iso.sha256"
sum=$(cut -d' ' -f1 "$iso.sha256"); size=$(stat -c %s "$iso")
[ "$size" -lt "${LIMIT:-2147483648}" ] || { echo "GitHub does not accept files of 2 GB or more. Move big apps from config/packages.list to config/download.list" >&2; exit 1; }
cat > notes.md <<N
> **Early version.** Try it in a virtual machine or on a spare computer first, and keep a copy of your files. It has only been tested in virtual machines so far.

## Download

1. Download [\`$iso\`]($OS_URL/releases/download/$tag/$iso) ($(awk "BEGIN{printf \"%.1f\", $size/1e9}") GB).
2. Check the file. The result must be exactly \`$sum\`
   - **Windows:** \`certutil -hashfile $iso SHA256\`
   - **Linux:** \`sha256sum $iso\`, **macOS:** \`shasum -a 256 $iso\`
3. Write it to a USB stick of 4 GB or more with [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie). **This erases the stick.**
4. Start the computer from the stick and choose **Try or install $OS_NAME**.

Connect to the internet when you install: the installer then downloads the other apps, such as mail and media. Without internet the system installs too, and the apps come by themselves later.

"Source code" below is added by GitHub to every release. You don't need it to use $OS_NAME.

To check that GitHub built this ISO from this project: \`gh attestation verify $iso --repo ${OS_URL#https://github.com/}\`

Built from commit [\`${commit:0:8}\`]($OS_URL/commit/$commit). Tell us how it went with the [test checklist]($UPDATES_URL/Test-on-a-Real-Computer).
N
[ -z "${NOTES_ONLY:-}" ] || exit 0
gh release create "$tag" "$iso" "$iso.sha256" --repo "${OS_URL#https://github.com/}" --target "$commit" --title "$OS_NAME $OS_VERSION ($(date -u +'%-d %B %Y'))" --notes-file notes.md --latest
