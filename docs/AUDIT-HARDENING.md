# Audit remediation and verification

The security changes are designed to retain existing desktop features, local AI command approvals, package identity and installer separation. This is a development hardening change, not an OS security certification.

## Developer checks

On a supported Ubuntu build host:

```bash
sudo apt-get install shellcheck python3-yaml python3-markdown librsvg2-bin imagemagick fonts-inter python3-pypdf python3-openpyxl python3-docx
scripts/check.sh --packages
scripts/package.sh
scripts/check-packages.sh
```

The rootless regression tests use temporary files, synthetic logs and mocked service/process responses. They do not manipulate host users, devices, processes, network policy or accounts. The package verifier extracts both Debian packages without installing them. It checks branding, package identities, matching versions, executable/service paths, installer separation and Python compilation.

## Compatibility and migration

- Guard retains event IDs and reads legacy chains and decision records. A prior checkpoint cannot be retroactively inferred from old logs; records missing boot identity cannot safely target a process after upgrade. Resolve or review existing frozen programs before upgrading, preferably in a disposable VM first.
- Retention uses sealed segments and a root-owned pruning boundary. Active-boot unresolved containment records can delay pruning. Store checkpoints separately for independent verification. Neither local storage nor this hash chain provides protection from an attacker with sufficient privilege to rewrite all local evidence.
- Policy application now fails on critical command errors and attempts rollback. Verify the effective device state and remote log delivery after a failed or successful policy change. A running forwarding service is not a remote delivery receipt.
- Family restrictions block direct execution from selected writable folders; they are not comprehensive application allowlisting or a substitute for network-side filtering. Shared temporary folder restrictions affect all users. Stronger execution control needs a separately designed confinement policy and compatibility testing.
- AI Office/PDF text parsing requires a working Bubblewrap sandbox; there is no unrestricted fallback. Supported text formats are unchanged. Enforced file, archive and resource limits may reject an unusually complex document. OCR remains a separate PDF Tools feature.
- PDF status parsing is conservative, and signed document verification should be tested against the target distribution's Poppler version and trust store.

## Required release gates on a disposable Paksa OS VM

1. Build the ISO using the documented Ubuntu build host with at least 30 GB of free space. Verify its SHA-256 and workflow attestation.
2. Boot BIOS and UEFI, including Secure Boot enabled; start installer, test a fresh encrypted and unencrypted installation, reboot.
3. Apply the newly built desktop package to an existing test installation. Verify upgraded service health, previous settings, and clean package removal in a disposable clone.
4. Verify Guard starts, reads/writes real evidence, projects alerts, handles benign decoy modifications, and accurately logs containment decisions. Exercise receipt of a separately stored checkpoint, rotation, and recovery from an interrupted append.
5. Test company USB and camera policy on target hardware, valid and invalid configuration, service failures, rollback and log delivery with a TLS collector. Test SSSD join, policy changes, offline login and leave on a test domain.
6. Test parent/child accounts, web filters, existing and new sessions, login lockout, shared-folder mount restrictions, permitted apps, removal/rollback and account creation failure.
7. Test actual sandboxed CSV, TSV, DOCX, XLSX, PPTX, ODF and PDF attachments on KDE; verify approved local controls, valid/invalid cloud credentials, history, active task context, voice and UI responsiveness.
8. Test file sorting, collisions, undo, PDF signing/verification, encryption, OCR, and restoration. Test legitimate workflows on removable filesystems.
9. Publish updates only after these gates pass; verify the signed update in a test client and test update rollback/recovery.

Rootless checks are necessary but not sufficient for release. Do not claim boot, installation, hardware, sandbox or live security-service validation based solely on the regression suite.
