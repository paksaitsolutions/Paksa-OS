"""Read-only APT and dpkg health checks for Paksa OS."""
import os
import re
import shutil
import subprocess

TIMEOUT = 20
OUTPUT_LIMIT = 16000


def _run(args, timeout=TIMEOUT):
    """Run only a fixed package-manager inspection command; never invoke a shell."""
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                check=False, env={**os.environ, "LC_ALL": "C"},
                                stdin=subprocess.DEVNULL)
        return {"returncode": result.returncode,
                "stdout": result.stdout[:OUTPUT_LIMIT],
                "stderr": result.stderr[:OUTPUT_LIMIT]}
    except FileNotFoundError:
        return {"returncode": None, "stdout": "", "stderr": "tool unavailable"}
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "inspection timed out"}
    except OSError:
        return {"returncode": None, "stdout": "", "stderr": "inspection unavailable"}


def _source_inventory(root="/etc/apt/sources.list.d", legacy="/etc/apt/sources.list"):
    """Count source definition files without displaying URLs or credentials."""
    count = 0
    try:
        info = os.lstat(legacy)
        if os.path.isfile(legacy) and not os.path.islink(legacy) and info.st_size <= 1024 * 1024:
            with open(legacy, encoding="utf-8", errors="replace") as stream:
                if any(line.strip() and not line.lstrip().startswith("#") for line in stream):
                    count += 1
    except OSError:
        pass
    try:
        for name in os.listdir(root)[:256]:
            if not (name.endswith(".list") or name.endswith(".sources")):
                continue
            path = os.path.join(root, name)
            try:
                info = os.lstat(path)
                if os.path.isfile(path) and not os.path.islink(path) and info.st_size <= 1024 * 1024:
                    with open(path, encoding="utf-8", errors="replace") as stream:
                        if any(line.strip() and not line.lstrip().startswith("#") for line in stream):
                            count += 1
            except OSError:
                continue
    except OSError:
        pass
    return count


def _classify(text):
    value = (text or "").lower()
    rules = (
        (("dpkg was interrupted", "run 'dpkg --configure -a'", "run dpkg --configure -a"),
         "interrupted", "A previous package configuration was interrupted. Review the package-manager recovery guidance before continuing."),
        (("unmet dependencies", "dependency problems", "held broken packages", "depends:", "broken packages"),
         "dependencies", "APT reports dependency problems. Review the proposed repair in a package manager before applying changes."),
        (("could not get lock", "unable to acquire the dpkg frontend lock", "could not open lock file"),
         "lock", "Another package-management task may be running, or the current user cannot inspect its lock state. Wait and retry."),
        (("permission denied", "are you root"), "permissions",
         "The package manager could not read all required state with the current permissions. Run diagnostics from the affected desktop session and use the normal administrator prompt only when needed."),
        (("no space left on device",), "disk_space",
         "The filesystem may be out of space. Check free disk space before attempting package recovery."),
        (("temporary failure resolving", "could not resolve", "failed to fetch", "connection timed out", "network is unreachable"),
         "network", "A repository or network connection appears unavailable. Check connectivity, DNS, proxy settings and repository status."),
        (("hash sum mismatch", "does not have a release file", "the repository is not signed", "signatures couldn't be verified", "signature verification failed"),
         "repository", "APT reported repository metadata or signature trouble. Do not bypass signature checks; verify the configured repository and signing key."),
        (("unable to locate package", "no installation candidate"),
         "package_unavailable", "A requested package is not available in the current local package indexes. Check repository configuration and index freshness."),
    )
    for phrases, code, detail in rules:
        if any(phrase in value for phrase in phrases):
            return code, detail
    return None, None


def collect_package_health():
    """Inspect dpkg state and simulate APT dependency repair without changing packages."""
    dpkg = _run(["dpkg", "--audit"])
    apt = _run(["apt-get", "-o", "Debug::NoLocking=1", "-o",
                "APT::Get::List-Cleanup=0", "--no-download", "check"])
    simulation = _run(["apt-get", "-s", "-f", "install", "--no-download",
                       "-o", "Debug::NoLocking=1", "-o", "APT::Get::List-Cleanup=0"])
    audit_text = (dpkg.get("stdout", "") + "\n" + dpkg.get("stderr", "")).strip()
    apt_text = (apt.get("stdout", "") + "\n" + apt.get("stderr", "")).strip()
    sim_text = (simulation.get("stdout", "") + "\n" + simulation.get("stderr", "")).strip()
    proposals = {"install": 0, "remove": 0, "configure": 0}
    for line in sim_text.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] in ("Inst", "Remv", "Conf"):
            proposals[{"Inst": "install", "Remv": "remove", "Conf": "configure"}[fields[0]]] += 1
    return {
        "dpkg_available": dpkg["returncode"] is not None,
        "dpkg_audit_findings": bool(audit_text),
        "apt_check_returncode": apt["returncode"],
        "simulation_returncode": simulation["returncode"],
        "simulation_proposals": proposals,
        "source_definitions": _source_inventory(),
        "dpkg_error": _classify(audit_text)[0] if audit_text else None,
        "apt_error": _classify(apt_text)[0] if apt_text else None,
        "simulation_error": _classify(sim_text)[0] if sim_text else None,
        "dpkg_detail": _classify(audit_text)[1] if audit_text else None,
        "apt_detail": _classify(apt_text)[1] if apt_text else None,
        "simulation_detail": _classify(sim_text)[1] if sim_text else None,
    }


def diagnose_package_health(result):
    result = result if isinstance(result, dict) else {}
    findings = []
    if not result.get("dpkg_available"):
        findings.append({"level": "warning", "title": "dpkg inspection is unavailable",
                         "detail": "The dpkg tool could not be run. Check that the base Ubuntu package-management tools are installed."})
    elif result.get("dpkg_audit_findings"):
        detail = result.get("dpkg_detail") or "dpkg reports packages in an incomplete or inconsistent state. Review package status before making changes."
        findings.append({"level": "warning", "title": "dpkg reports unfinished package operations", "detail": detail})
    else:
        findings.append({"level": "success", "title": "No unfinished dpkg operations detected",
                         "detail": "dpkg --audit did not report unpacked or partially configured packages."})
    if result.get("apt_check_returncode") == 0:
        findings.append({"level": "success", "title": "APT dependency check passed",
                         "detail": "The local package database passed APT's dependency consistency check."})
    elif result.get("apt_check_returncode") is None:
        findings.append({"level": "warning", "title": "APT dependency check could not complete",
                         "detail": result.get("apt_detail") or "APT could not complete the read-only dependency check. Check whether another package task is active and retry."})
    else:
        findings.append({"level": "warning", "title": "APT dependency check reported a problem",
                         "detail": result.get("apt_detail") or "APT returned a dependency-check error. Review package-manager output and repository state before attempting recovery."})
    if result.get("simulation_returncode") == 0:
        proposals = result.get("simulation_proposals", {})
        removals = proposals.get("remove", 0) if isinstance(proposals, dict) else 0
        installs = proposals.get("install", 0) if isinstance(proposals, dict) else 0
        configures = proposals.get("configure", 0) if isinstance(proposals, dict) else 0
        if removals:
            findings.append({"level": "warning", "title": "Repair simulation proposes package removals",
                             "detail": "The simulation proposes removing {0} package(s), installing {1} and configuring {2}. Do not approve a repair until every proposed removal is understood.".format(removals, installs, configures)})
        elif installs or configures:
            findings.append({"level": "notice", "title": "APT has a simulated repair proposal",
                             "detail": "The no-change simulation proposes installing {0} package(s) and configuring {1}. Review the proposal in Discover or another trusted package manager; Paksa has not applied it.".format(installs, configures)})
        else:
            findings.append({"level": "success", "title": "No dependency repair is currently proposed",
                             "detail": "APT's no-download repair simulation did not propose package changes."})
    else:
        findings.append({"level": "notice", "title": "APT repair simulation was unavailable or inconclusive",
                         "detail": result.get("simulation_detail") or "The no-download simulation did not complete. This may reflect unavailable package indexes or another package-management task."})
    sources = result.get("source_definitions")
    if isinstance(sources, int):
        if sources:
            findings.append({"level": "info", "title": "Repository definitions detected",
                             "detail": "{0} active source definition file(s) or legacy source list were found. This check does not validate repository reachability or signatures.".format(sources)})
        else:
            findings.append({"level": "notice", "title": "No active APT source definitions detected",
                             "detail": "Check repository configuration before expecting new packages or updates to be available."})
    return findings[:12]


def format_package_health(result):
    result = result if isinstance(result, dict) else {}
    lines = ["PAKSA OS — SOFTWARE AND PACKAGE HEALTH", "", "READ-ONLY PACKAGE DATABASE CHECKS"]
    for item in diagnose_package_health(result):
        lines.append("  [{0}] {1}".format(item["level"].upper(), item["title"]))
        lines.append("    " + item["detail"])
    lines += ["", "REPAIR SIMULATION",
              "  Install proposals: {0}".format(result.get("simulation_proposals", {}).get("install", "unknown")),
              "  Configure proposals: {0}".format(result.get("simulation_proposals", {}).get("configure", "unknown")),
              "  Removal proposals: {0}".format(result.get("simulation_proposals", {}).get("remove", "unknown")),
              "", "SAFETY",
              "  No package was installed, removed, upgraded, downloaded or configured by this diagnostic.",
              "  APT dependency checks and the repair simulation use the local package indexes only.",
              "  Repository URLs, credentials, raw package-manager output and personal paths are not displayed.",
              "  A simulation is advisory. Review every proposed change in Discover before approving a repair."]
    return "\n".join(lines)
