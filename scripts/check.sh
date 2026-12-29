#!/bin/bash
# Quick checks for mistakes in the source. Needs no root and takes seconds.
# With --packages it also checks that every package exists in the Ubuntu release that config/os.conf names.
cd "$(dirname "$0")/.." || exit 1
bad=0; fail() { echo "FAILED: $*"; bad=1; }
for f in build.sh run-vm.sh scripts/*.sh branding/*.sh; do bash -n "$f" || fail "$f"; done
if command -v shellcheck >/dev/null; then shellcheck -S warning -s bash -e SC1090,SC1091,SC2034,SC2154,SC2164 build.sh run-vm.sh scripts/*.sh branding/*.sh || fail shellcheck; else echo "shellcheck is not installed: skipped"; fi
python3 - <<'P' || bad=1
import ast, json, pathlib, re, sys, xml.dom.minidom
try: import yaml
except ImportError: yaml = None; print("python3-yaml is not installed: YAML files skipped")
bad = 0
for p in sorted(pathlib.Path("overlay").rglob("*")) + sorted(pathlib.Path(".github").rglob("*.yml")):
    if p.is_symlink() or not p.is_file(): continue
    raw = p.read_bytes()
    if b"\0" in raw: continue
    text = re.sub(r"@[A-Z_]+@", "placeholder", raw.decode("utf-8", "replace")); first = text.split("\n", 1)[0]
    try:
        if p.suffix == ".py" or (first.startswith("#!") and "python" in first): ast.parse(text)
        elif p.suffix == ".json": json.loads(text)
        elif p.suffix in (".svg", ".policy", ".xml"): xml.dom.minidom.parseString(raw)
        elif yaml and (p.suffix in (".yml", ".yaml", ".desc") or ("calamares" in p.parts and p.suffix == ".conf")): list(yaml.safe_load_all(text))
        elif p.suffix == ".desktop" and "[Desktop Entry]" not in text: raise ValueError("no [Desktop Entry] section")
    except Exception as e: print(f"FAILED: {p}: {e}"); bad = 1
manifests = ("config/packages.list", "config/download.list", "config/optional-applications.list", "config/post-index-packages.list")
owners = {}
for manifest in manifests:
    for line in open(manifest, encoding="utf-8"):
        name = line.split("#", 1)[0].strip().split()
        if not name:
            continue
        package = name[0]
        if package in owners:
            print(f"FAILED: {package} is listed in both {owners[package]} and {manifest}")
            bad = 1
        else:
            owners[package] = manifest
sys.exit(bad)
P
while IFS= read -r f; do sh -n "$f" || fail "$f"; done < <(grep -rlE '^#! ?/bin/sh' overlay packaging)
! grep -rl --exclude-dir={.git,build,output} -e "BEGIN PGP PRIVATE KEY" . | grep -v "^./scripts/check.sh$" || fail "a private key is in the source. Remove it and make a new one"
if python3 -c "import markdown" 2>/dev/null; then t=$(mktemp -d); scripts/build-site.py "$t" >"$t/log" || { cat "$t/log"; fail website; }; rm -r "${t:?}"; else echo "python3-markdown is not installed: website skipped"; fi
grep -nF '\\n' tests/*.py && fail "a test uses \\\\n where the real program prints a new line"
python3 - <<'P' || fail "a window or file would show \\n instead of a new line"
import ast, glob, os, sys   # a text with \\n in the source, other than one for re, sed or printf
bad = 0
for f in glob.glob("overlay/usr/bin/*") + glob.glob("overlay/usr/lib/*/*.py"):
    if not os.path.isfile(f): continue
    text = open(f, encoding="utf-8").read()
    if not (f.endswith(".py") or "python3" in text.split("\n")[0]): continue
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("write", "setText", "setPlainText", "information", "warning", "critical", "question", "append"):
            for c in ast.walk(n):
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and "\\n" in c.value: print(f"{f}:{c.lineno}"); bad = 1
sys.exit(bad)
P
if python3 -c "import pyflakes" 2>/dev/null; then
  # Names that don't exist: Python only notices them when that line runs, so an app may not even open
  python3 - <<'P' || fail "undefined names"
import ast, pathlib, re, sys
from pyflakes import checker, messages
bad = 0
for p in sorted(q for top in ("overlay", "services", "tests") for q in pathlib.Path(top).rglob("*")):
    if p.is_symlink() or not p.is_file(): continue
    raw = p.read_bytes(); first = raw.split(b"\n", 1)[0]
    if p.suffix != ".py" and not (first.startswith(b"#!") and b"python" in first): continue
    for m in checker.Checker(ast.parse(re.sub(r"@[A-Z_]+@", "placeholder", raw.decode())), str(p)).messages:
        if isinstance(m, (messages.UndefinedName, messages.UndefinedLocal, messages.MultiValueRepeatedKeyLiteral)): print(f"FAILED: {m}"); bad = 1
sys.exit(bad)
P
else echo "python3-pyflakes is not installed: undefined names skipped"; fi
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v || fail "regression tests"
if [ "${1:-}" = --packages ]; then
  source config/os.conf
  list=$(cat config/packages.list config/download.list config/optional-applications.list config/post-index-packages.list | sed 's/#.*//' | awk 'NF{print $1}' | sort -u)
  found=$(set -o pipefail; for part in "$SUITE"{,-updates}/{main,restricted,universe,multiverse}; do
    curl -fsSL --retry 3 --connect-timeout 20 "$MIRROR/dists/$part/binary-amd64/Packages.gz" | gzip -dc | awk '/^Package: /{print $2}' || exit 1
  done | sort -u) || fail "one or more package indexes could not be downloaded or parsed"
  [ -n "$found" ] || fail "could not download the package list for $SUITE"
  for p in $(comm -23 <(echo "$list") <(echo "$found")); do fail "package $p does not exist"; done
fi
[ $bad = 0 ] && echo "All checks passed"
exit $bad
