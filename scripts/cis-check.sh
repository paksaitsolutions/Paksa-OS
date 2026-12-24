#!/bin/bash
# Compares this computer with the CIS Benchmark for Ubuntu 26.04 and changes nothing:
#   sudo scripts/cis-check.sh ssg-ubuntu2604-ds.xml [1|2]
# The number is the level, 1 without one. Needs the package openscap-scanner and the rules file, which you build with
#   git clone --depth 1 https://github.com/ComplianceAsCode/content && cd content && ./build_product ubuntu2604 --datastream-only
# Those rules are a community draft, not a certificate from CIS. Each "fail" needs a look: see "Security rules after
# the CIS Benchmark" in the documentation for the ones we don't follow, and why.
set -euo pipefail
rules=${1:?"which rules file? See the top of this script"}; level=${2:-1}
[ "$(id -u)" = 0 ] || { echo "Run this with sudo." >&2; exit 1; }
command -v oscap >/dev/null || { echo "Install openscap-scanner first." >&2; exit 1; }
report=cis-report-$(date +%F).html; out=$(mktemp); trap 'rm -f "$out"' EXIT
if findmnt -no OPTIONS /tmp | grep -qw noexec; then  # oscap starts helpers from /tmp. Allow that, only as seen by this script
  [ "${own_mounts:-}" ] || { rm -f "$out"; own_mounts=1 exec unshare --mount "$0" "$@"; }
  mount -o remount,bind,exec /tmp; echo "Ignore the rule about noexec on /tmp: it is set, but not for this check."
fi
oscap xccdf eval --profile "xccdf_org.ssgproject.content_profile_cis_level${level}_workstation" --report "$report" "$rules" > "$out" || [ $? = 2 ]
awk -F'\r?\t' '$1 == "Title" {t = $2} $1 == "Result" {n[$2]++; if ($2 == "fail") print "fail  " t} END {print ""; for (r in n) print n[r], r}' "$out"
echo "All details: $report"
