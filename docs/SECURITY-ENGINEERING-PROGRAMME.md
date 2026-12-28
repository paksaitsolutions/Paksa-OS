# Paksa OS Security Engineering Programme

## Mission

Build a secure-by-default desktop operating system through measurable prevention, detection, containment, evidence preservation and recovery. Security claims must be tied to tests and target-machine evidence. No release may claim that Paksa OS is unhackable or the world's most secure operating system.

## Existing controls to preserve

The current repository already includes UFW, AppArmor, unattended upgrades, Secure Boot components, PAM lockout, kernel/sysctl/modprobe hardening, Wayland support, browser policies, Bubblewrap-based safe opening, Paksa Guard, local action approval, restricted local AI execution, event-chain verification and an optional remote Guard anchoring design.

These controls are not automatically active or effective on every installed machine. The actual boot mode, hardware, policy, package state and service status must be measured. Missing telemetry is **unknown**, never a pass.

## Threat model

| Threat actor or failure | Primary concern | Required security property |
|---|---|---|
| Remote attacker | Exploitation of network-facing services or browser content | Minimise exposed services; enforce host firewall and application confinement |
| Malicious or compromised application | Credential, file, camera, microphone or device abuse | Least privilege, sandboxing, explicit permissions and revocation |
| Ransomware or destructive malware | Rapid file modification and backup destruction | Behaviour detection, bounded containment, protected/versioned backups and tested recovery |
| Local unprivileged attacker | Privilege escalation, persistence and cross-user access | Kernel hardening, AppArmor, privilege separation and secure service units |
| Malicious administrator or root compromise | Disabling controls and rewriting local evidence | Independent signed update trust, remote evidence anchoring and recovery procedures |
| Supply-chain compromise | Malicious packages, dependencies or build artifacts | Signed repositories, reproducible/traceable builds, provenance and key separation |
| AI-assisted malicious activity | Generated scripts, attack tools or prompt-injected actions | Treat content and model output as untrusted; allowlisted actions, approvals, sandboxing and abuse detection |
| Physical attacker | Offline data theft, boot tampering or firmware compromise | Full-disk encryption, Secure Boot, firmware protections and secure recovery |
| Insider or managed-device misuse | Policy bypass and evidence deletion | Administrator-controlled policy, independent logging, access review and auditability |

## Security invariants

1. No arbitrary shell, code or model-generated command execution by Paksa AI.
2. No consequential action without an explicit, scoped approval from an authorised user.
3. Diagnostics are read-only unless a separately reviewed repair action is approved.
4. Unknown, stale, unsupported or inaccessible security status is never reported as healthy.
5. Detection must not silently destroy evidence or make irreversible changes.
6. Containment must be bounded, attributable, reversible where safe, and resistant to attacker-controlled input.
7. Guard must continue local detection and logging during network outages.
8. Private keys and credentials are never exposed to desktop AI, logs, prompts or ordinary user-readable status files.
9. Updates must preserve signature verification and fail closed on trust errors.
10. Security controls must be tested for both malicious cases and legitimate desktop workflows.

## Engineering workstreams and release gates

### S0 — Preserve and verify the current security boundary

- Add regression tests for critical systemd sandbox properties of Paksa Guard.
- Audit every capability granted to Guard against the exact operations it performs; remove capabilities only after targeted tests prove they are unnecessary.
- Verify privileged helpers, polkit rules, file ownership/modes and service identities.
- Test that user-controlled names, paths, process metadata, journal text and model output cannot become shell syntax or privileged action arguments.

### S1 — Measured security posture

Build a read-only security posture report with separate pass, warning, failed and unknown states for:
- Secure Boot and kernel lockdown where supported;
- AppArmor service and profile enforcement;
- firewall service and effective default policy;
- security update configuration and pending reboot state;
- disk encryption and swap exposure;
- Guard and event-integrity freshness;
- privileged listeners and unexpected enabled services;
- critical systemd service hardening.

Do not infer Secure Boot from installed shim packages, firewall health from a running service alone, or AppArmor enforcement from package installation. Report evidence and limitations.

### S2 — Privilege and isolation hardening

- Review all root services and helpers using a capability inventory and systemd sandbox assessment.
- Reduce capabilities and writable paths to the minimum proven by tests.
- Add or strengthen AppArmor profiles for Paksa services and high-risk desktop components.
- Keep AI document parsing, script analysis and attachments in bounded sandboxes with no unrestricted fallback.
- Add negative tests for symlink races, path traversal, unsafe temporary files, environment injection, oversized inputs and hostile IPC.

### S3 — Paksa Guard detection and response

- Maintain a documented detection matrix, expected telemetry, false-positive cases and known blind spots.
- Add tests for process identity reuse, PID races, namespace boundaries and attacker-controlled process metadata.
- Ensure containment targets the exact verified process identity and cannot be redirected by a reused PID or stale record.
- Preserve evidence before containment and provide a clear explanation and user decision trail.
- Never execute commands or payloads received from a detected process or remote collector.

### S4 — Supply-chain and update trust

- Verify repository pinning, package signatures, signing-key separation and key-rotation procedures.
- Produce build provenance and signed release artifacts; verify them in a clean client.
- Test downgrade, rollback, interrupted update and compromised-repository scenarios.
- Keep release signing private keys outside source control and ordinary build workers.

### S5 — Data protection and recovery

- Make full-disk encryption a clearly explained installation choice and verify actual encryption state.
- Protect backups from deletion or encryption by the same compromised user/session where feasible.
- Test restoration from offline and versioned backups.
- Document secure recovery, key escrow and lost-password consequences.

### S6 — Independent validation

- Run automated static analysis, dependency and package audits, unit/integration tests and VM security scenarios.
- Commission independent penetration testing and code review before making strong security claims.
- Track vulnerabilities with severity, affected versions, fix commits and regression tests.
- Publish a security limitations and known-issues register.

## Immediate work item: Guard service boundary regression

The first code change adds tests that pin the existing Guard service's critical isolation properties. It does not broaden privileges or change runtime behavior. This is intentionally a regression gate, not proof that the service is fully hardened. The current Guard capability set includes powerful process and filesystem capabilities and requires a separate operation-by-operation review before any reduction.

## Acceptance standard

A security feature is not complete merely because code exists. Completion requires:
- threat and trust-boundary analysis;
- positive and negative tests;
- compatibility tests for ordinary desktop use;
- documented failure and unknown states;
- a clean build and relevant CI passing;
- VM validation for controls that depend on boot, kernel, firmware, systemd or hardware;
- no unsupported claim of protection.



## Privileged service review: Family service

The Family service requires elevated authority for three distinct functions: applying system-wide mount restrictions to shared/user-writable folders, configuring nftables policy, and managing child account/session controls. Its existing capability boundary is explicit but broad: `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_SETUID`, `CAP_SETGID`, `CAP_DAC_OVERRIDE`, `CAP_DAC_READ_SEARCH`, `CAP_KILL`, `CAP_FOWNER` and `CAP_CHOWN`.

The first hardening change adds `NoNewPrivileges=yes`, kernel module/tunable and control-group protection, clock/hostname protection, namespace and SUID/SGID restrictions, and personality locking. It deliberately does not add `ProtectSystem=strict` or `PrivateTmp`: the service writes administrator-owned settings under `/etc` and applies mount restrictions to shared folders such as `/tmp`. Enabling either without a complete writable-path and mount-namespace redesign could break enforcement or make it apply to the wrong filesystem view.

Regression tests pin both the new restrictions and the intentional compatibility boundaries. This is a bounded hardening improvement, not a capability reduction. Further reduction requires splitting the service into narrower privileged helpers and proving each helper's inputs, outputs, identity checks and failure behavior.


## Signed company-console order validation

The company endpoint agent now validates the entire signed order payload before applying any field. It checks the target device identity, positive integer sequence number, boolean isolation switch, bounded policy text, bounded action list, unique fixed-format action identifiers, integer expiries and the explicit `update`/`lock` action allowlist. Base64 input and Ed25519 key/signature sizes are checked before verification; oversized payloads and malformed signed JSON are rejected. This protects the privileged agent from malformed or unexpectedly structured data even when it arrives through the authenticated console channel.

This does not add user prompts to routine company-managed actions: valid, authorised signed orders continue to work. It also does not change the existing policy or network-isolation semantics. Regression tests cover malformed payloads, wrong device identity, type confusion, unapproved actions, duplicate identifiers and size limits.


## Privileged policy file input hardening

The company policy loader now opens policy files with no-follow semantics, verifies the opened file descriptor refers to a regular file, enforces root ownership and non-group/world-writable permissions for the live policy, and bounds input to 256 KiB before parsing. This avoids symlink substitution, special-file blocking and unbounded parser input. Invalid UTF-8 and file access errors are reported as policy validation failures; previously applied settings remain in place under the existing failure path.

The change does not alter the policy options or require additional user interaction. The company console and local administrator continue to use the same policy format. Regression tests cover valid input, symlinks, directories/FIFOs, oversized input and invalid UTF-8.


## Encrypted user backup password strength

New encrypted backup repositories now require at least 12 characters, with the desktop recommending a unique multi-word passphrase. Existing repositories retain the previous eight-character minimum when reopening them, preserving access to backups already in use. The GUI validates the appropriate minimum before enabling the action, so the requirement is clear before the user starts.

The backup format, encryption, daily automation, ransomware-change warning and retention behavior are unchanged. This is a password-strength improvement, not a substitute for keeping the recovery password safe: Paksa OS cannot recover a lost restic repository password.


## Ransomware decoy removal and replacement detection

Paksa Guard's periodic decoy discovery now compares previously watched decoy paths with their current filesystem state. It raises a user-scoped warning when a previously watched decoy disappears or its inode changes because the file was replaced. A replacement is re-armed for fanotify monitoring. Alerts are deduplicated for the same path during the Guard process lifetime.

This is deliberately an alert-only signal: a periodic filesystem comparison cannot reliably attribute the change to a process, so Guard does not freeze a guessed process. Existing high-confidence fanotify-based containment for direct decoy modification remains unchanged. Regression tests cover missing, replaced and repeated-missing decoys.

## Privileged service review: Paksa Guard capability inventory

Guard remains a single root-owned service because its live detection and response loop currently combines filesystem permission monitoring, cross-user process inspection, process containment and durable evidence publication. The present capability set is not reduced in this change: each grant has a concrete operation in the current implementation.

| Capability | Current operation requiring review | Evidence in Guard |
|---|---|---|
| `CAP_SYS_ADMIN` | Fanotify permission-event monitoring for protected decoy files | `fanotify_init` and `fanotify_mark` in the decoy monitor |
| `CAP_SYS_PTRACE` | Inspecting other users' process metadata and file descriptors for detection and attribution | Reads under `/proc/<pid>`, including `exe`, `fd`, `stat`, and `cgroup` |
| `CAP_DAC_READ_SEARCH` | Reading protected system and user security state across account boundaries | Snapshots include root-owned SSH, PAM, sudo and service configuration paths |
| `CAP_KILL` | Stopping and resuming a verified process identity during containment and user resolution | `pidfd_send_signal` with `SIGSTOP` / `SIGCONT` |
| `CAP_CHOWN` | Publishing per-user Guard alert projections with the correct owner | `atomic_write(..., owner=...)` calls `os.fchown` |

The capability mapping is based on source-level operations and Linux permission semantics; it is not a claim that each capability has been validated on every supported kernel or deployment. Runtime validation must still confirm the service starts, fanotify monitoring is active, cross-user detection works, containment is correctly identity-pinned, and per-user projections remain readable only by their intended users.

**Decision:** retain the current five-capability boundary for now. Removing any one without a helper redesign could silently disable ransomware monitoring, cross-user detection, process containment or user alert delivery. In particular, the Guard's `CAP_SYS_ADMIN` use is a high-value privilege concentration: the next design step is to isolate fanotify monitoring behind a narrowly specified helper or broker, not to remove the capability from the existing process and hope that monitoring continues.

**Privilege-separation requirements:** any future helper must accept only bounded, typed requests; independently validate file identity and process start-time anchors; expose no arbitrary path, signal or command interface; preserve event evidence before containment; and fail safely without leaving a process frozen when durable logging fails. The parent Guard must not be able to turn helper access into arbitrary privileged operations. Tests must cover malformed requests, stale/recycled PIDs, symlink/path substitution, helper crash, unavailable fanotify, logging failure and normal desktop file access.
