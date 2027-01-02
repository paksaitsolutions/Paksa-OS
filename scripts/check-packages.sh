#!/bin/bash
# Read-only verification of generated .deb payloads; never installs packages.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$ROOT/config/os.conf"
dir=${1:-"$ROOT/output/packages"}
desktop=("$dir/$OS_ID"-desktop_*_all.deb)
installer=("$dir/$OS_ID"-installer_*_all.deb)
[[ ${#desktop[@]} == 1 && -f "${desktop[0]}" && ${#installer[@]} == 1 && -f "${installer[0]}" ]]
t=$(mktemp -d); trap 'rm -rf "${t:?}"' EXIT
for kind in desktop installer; do
  case "$kind" in desktop) deb=${desktop[0]};; installer) deb=${installer[0]};; esac
  [[ "$(dpkg-deb -f "$deb" Package)" == "$OS_ID-$kind" ]]
  [[ "$(dpkg-deb -f "$deb" Architecture)" == all ]]
  dpkg-deb --extract "$deb" "$t/$kind"
  dpkg-deb --control "$deb" "$t/$kind/DEBIAN"
  # All payload paths must have resolved branding; no precompiled local Python artifacts.
  if find "$t/$kind" \( -name '*@OS_ID@*' -o -name '*.pyc' -o -name '__pycache__' \) -print -quit | grep -q .; then
    echo "Unresolved path or bytecode in $kind" >&2; exit 1
  fi
done
[[ "$(dpkg-deb -f "${desktop[0]}" Version)" == "$(dpkg-deb -f "${installer[0]}" Version)" ]]
test -x "$t/desktop/usr/libexec/$OS_ID-guard"
test -x "$t/desktop/usr/libexec/$OS_ID-policy"
test -x "$t/desktop/usr/libexec/$OS_ID-family"
test -f "$t/desktop/usr/lib/paksa-ai/attachment_reader.py"
test -f "$t/desktop/usr/lib/paksa-ai/paksa_ai.py"
test -f "$t/desktop/usr/lib/$OS_ID/documents.py"
test -f "$t/desktop/usr/lib/systemd/system/$OS_ID-guard.service"
test -x "$t/desktop/usr/libexec/$OS_ID-guard-fanotify"
test -f "$t/desktop/usr/lib/systemd/system/$OS_ID-guard-fanotify.service"
test -f "$t/installer/etc/calamares/settings.conf"
test -x "$t/installer/usr/libexec/$OS_ID-cleanup"
test ! -e "$t/desktop/etc/calamares/settings.conf"
test ! -e "$t/installer/usr/lib/paksa-ai/paksa_ai.py"
# If the optional Paksa update key is present, the generated APT source must
# use that exact keyring and may upgrade only the Paksa desktop package.
if [[ -s "$ROOT/config/update-key.asc" ]]; then
  source_file="$t/desktop/etc/apt/sources.list.d/$OS_ID.sources"
  pin_file="$t/desktop/etc/apt/preferences.d/$OS_ID"
  unattended_file="$t/desktop/etc/apt/apt.conf.d/52$OS_ID-upgrades"
  keyring="$t/desktop/usr/share/keyrings/$OS_ID-updates.asc"
  test -s "$source_file" && test -s "$pin_file" && test -s "$unattended_file" && test -s "$keyring"
  grep -Fx "Signed-By: /usr/share/keyrings/$OS_ID-updates.asc" "$source_file" >/dev/null
  grep -Fx "Package: $OS_ID-desktop" "$pin_file" >/dev/null
  grep -Fx "Pin-Priority: 500" "$pin_file" >/dev/null
  grep -Fx "Package: *" "$pin_file" >/dev/null
  grep -Fx "Pin-Priority: -1" "$pin_file" >/dev/null
  grep -F "Unattended-Upgrade::Origins-Pattern" "$unattended_file" >/dev/null
  if grep -Eiq 'trusted=yes|allow-insecure|allow-unauthenticated|AllowInsecureRepositories|AllowUnauthenticated' "$source_file" "$pin_file" "$unattended_file"; then
    echo "Insecure APT trust override in generated Paksa update configuration" >&2; exit 1
  fi
fi
for f in "$t/desktop/DEBIAN"/p*; do sh -n "$f"; done
python3 - "$t" "$OS_ID" <<'PY'
import pathlib, sys, json, re
root, os_id = pathlib.Path(sys.argv[1]), sys.argv[2]
for p in root.rglob("*"):
    if not p.is_file(): continue
    b = p.read_bytes()
    if b"\0" in b: continue
    if b"@OS_ID@" in b or b"@OS_NAME@" in b:
        raise SystemExit(f"Unresolved branding in {p.relative_to(root)}")
    if p.suffix == ".py" or (b.startswith(b"#!") and b"python" in b.splitlines()[0]):
        compile(b, str(p), "exec")
    if p.suffix == ".json": json.loads(b)
# Unit entrypoints must point at the actual executable packaged in this release.
for p in (root / "desktop/usr/lib/systemd/system").glob(f"{os_id}-*.service"):
    for entry in re.findall(r"^ExecStart=(/usr/libexec/[^\s]+)", p.read_text(), re.M):
        if not (root / "desktop" / entry.lstrip("/")).is_file():
            raise SystemExit(f"Missing service executable: {entry}")
PY
echo "Checking cross-feature usability in the extracted desktop payload"
PAKSA_USABILITY_USR="$t/desktop/usr" PAKSA_USABILITY_OS_ID="$OS_ID" PYTHONDONTWRITEBYTECODE=1 \
  python3 "$ROOT/tests/test_usability_journeys.py"
echo "Debian package payloads verified; no packages were installed."
