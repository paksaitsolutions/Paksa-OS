#!/bin/bash
# Puts a built ISO on the Releases page:  scripts/release.sh FOLDER_WITH_ISO TAG COMMIT
# GitHub refuses release files of 2 GB or more, so a larger ISO is cut into parts that people join again.
# NOTES_ONLY=1 makes the files and notes, and publishes nothing.
set -euo pipefail
source "$(dirname "$0")/../config/os.conf"
cd "$1"; tag=$2 commit=$3
isos=(*.iso); iso=${isos[0]}; [ ${#isos[@]} = 1 ] && [ -f "$iso" ] || { echo "There must be exactly one ISO in $1" >&2; exit 1; }
sha256sum -c "$iso.sha256"
sum=$(cut -d' ' -f1 "$iso.sha256"); size=$(stat -c %s "$iso"); part=${PART_SIZE:-1992294400}  # 1900 MiB
rm -f "$iso".0*
if [ "$size" -gt "$part" ]; then
  split -b "$part" -a 3 --numeric-suffixes=1 "$iso" "$iso."; files=("$iso".0*)
  [ "$(cat "${files[@]}" | sha256sum | cut -d' ' -f1)" = "$sum" ] || { echo "The parts do not make the same ISO" >&2; exit 1; }
  get="1. Download **all** of these files into one folder:
$(printf '   - `%s`\n' "${files[@]}")
2. Join them into \`$iso\`:
   - **Windows:** open the folder, type \`cmd\` in the address bar, press Enter, and run \`copy /b $(IFS=+; echo "${files[*]}") $iso\`
   - **Linux or macOS:** open a terminal in the folder and run \`cat $iso.0* > $iso\`"
  why="GitHub allows files of up to 2 GB, so the ISO ($(awk "BEGIN{printf \"%.1f\", $size/1e9}") GB) comes in ${#files[@]} parts."
else
  files=("$iso"); why=""; get="1. Download \`$iso\`.
2. There is nothing to join."
fi
cat > notes.md <<N
> **Early version.** Try it in a virtual machine or on a spare computer first, and keep a copy of your files. It has only been tested in virtual machines so far.

## Download

$why

$get
3. Check the file. The result must be exactly \`$sum\`
   - **Windows:** \`certutil -hashfile $iso SHA256\`
   - **Linux:** \`sha256sum $iso\`, **macOS:** \`shasum -a 256 $iso\`
4. Write it to a USB stick of 4 GB or more with [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie). **This erases the stick.**
5. Start the computer from the stick and choose **Try or install $OS_NAME**.

"Source code" below is added by GitHub to every release. You don't need it to use $OS_NAME.

To check that GitHub built this ISO from this project: \`gh attestation verify $iso --repo ${OS_URL#https://github.com/}\`

Built from commit [\`${commit:0:8}\`]($OS_URL/commit/$commit). Tell us how it went with the [test checklist]($UPDATES_URL/Test-on-a-Real-Computer).
N
[ -z "${NOTES_ONLY:-}" ] || exit 0
gh release create "$tag" "${files[@]}" "$iso.sha256" --repo "${OS_URL#https://github.com/}" --target "$commit" --title "$OS_NAME $OS_VERSION ($(date -u +'%-d %B %Y'))" --notes-file notes.md --latest
