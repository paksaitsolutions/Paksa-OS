# Paksa Guard fanotify privilege-separation design

Status: **shadow observer implemented; privilege separation not complete**. The new service has its own fanotify group and a bounded `CAP_SYS_ADMIN` capability set. It always allows permission events and reports metadata to journald. The original Guard remains authoritative and retains its existing capability set. No authenticated parent/helper IPC, event-decision integration, or parent capability removal has been performed.

## Objective

Move the fanotify decoy-file permission monitor out of the monolithic Guard process so the main Guard service no longer needs `CAP_SYS_ADMIN`. Preserve the existing ransomware signal, event attribution, evidence-before-containment ordering, and ordinary file-open behavior.

This design is not permission to remove a capability before the helper, integration tests, package checks, and VM validation are complete.

## Current behavior and trust boundary

The current `Decoys` class initializes fanotify with `FAN_CLASS_CONTENT`-style permission events and marks decoy files for open-permission, modify, and close-write events. The process that owns the fanotify descriptor must answer permission events by writing the allow/deny response to that descriptor. The same process currently reads event metadata, associates an event with a process identity, correlates activity, and can invoke containment.

Consequently, moving only `fanotify_init` to another process is insufficient. The helper must own the fanotify descriptor and the complete permission-response lifecycle. The parent must never receive a raw fanotify descriptor or an interface that can be repurposed as arbitrary privileged file access.

## Proposed process split

### Guard parent

Retains the existing detection policy, process attribution, evidence log, user-facing event projection, and identity-pinned containment. It should eventually lose `CAP_SYS_ADMIN`; its other capabilities remain separately justified by the existing source audit.

The parent communicates with the helper over a root-owned AF_UNIX socket. It receives bounded event metadata and returns a narrowly typed verdict associated with one outstanding event.

### Fanotify broker helper

A separate root-owned executable/service owns fanotify and inotify descriptors. Its only privileged job is to discover and mark the fixed Guard decoy filenames in eligible user home directories, receive kernel events, and return a kernel permission response.

The intended decision broker must use a dedicated systemd service and a private AF_UNIX socket with filesystem permissions plus peer-credential verification. The current shadow observer deliberately does not expose a socket or accept decisions. The helper should have only the capabilities proven necessary by tests; expected initial candidates are `CAP_SYS_ADMIN` and, only if directory traversal of protected home directories requires it, `CAP_DAC_READ_SEARCH`. It must not receive `CAP_SYS_PTRACE`, `CAP_KILL`, or `CAP_CHOWN`.

The helper must not execute commands, accept caller-supplied arbitrary paths, choose process signals, or write Guard's authoritative event log.

## IPC contract

Use a versioned, length-prefixed, bounded message format. Reject unknown versions, unknown fields where strict parsing is practical, invalid types, oversized frames, duplicate or stale event identifiers, and unexpected peer credentials.

An event notification may contain only:
- protocol version and monotonically increasing event identifier;
- event mask from a fixed allowlist;
- kernel-reported PID and UID;
- bounded file identity metadata (device, inode, and a sanitized display path);
- a monotonic deadline and event class.

A verdict may contain only:
- the matching event identifier;
- one enum: `ALLOW` or `DENY`.

No request may contain a shell command, arbitrary signal, arbitrary file descriptor number, or caller-selected filesystem path. The helper derives the kernel response from its own outstanding-event table; it never trusts an FD number or PID supplied in a verdict.

The helper verifies the peer with `SO_PEERCRED`, enforces a small maximum frame size and outstanding-event count, and rejects replies after the event deadline. Event identifiers are unguessable or monotonically unique within a helper lifetime and are never reused while outstanding.

## Permission-event and failure semantics

- The helper must keep ownership of each kernel event FD and issue exactly one kernel response for every permission event.
- The parent must durably record a high-confidence detection before asking the helper to deny an operation or before initiating process containment.
- The helper must use a short, measured response deadline. If the parent is unavailable, crashes, or does not answer before the deadline, the initial compatibility policy is **fail open** for the file operation, record a helper-local rate-limited health diagnostic, and continue monitoring. This avoids freezing normal desktop file access due to a Guard IPC outage. Such an event is an explicit degraded-security state, not a healthy status.
- If the helper itself cannot initialize fanotify or loses its monitor, it must publish an observable failed state and systemd must restart it with bounded restart behavior. Guard must display monitoring as unavailable rather than silently claiming protection.
- Queue saturation must not block the desktop indefinitely. It must produce a visible degraded state and a deterministic response for every pending kernel event.
- No process may remain frozen if durable evidence publication fails. Existing Guard containment rollback behavior remains authoritative.

## Decoy discovery and path safety

The helper must not accept arbitrary paths from the parent. It should derive eligible home directories from the system account database and accept only the two fixed decoy basenames already defined by Guard. It must reject symlinked home-directory components and symlink/non-regular decoy targets, verify expected ownership, and bind each mark to the opened file's identity. Replacements require a fresh identity check and re-mark. Home-directory and decoy enumeration must be bounded.

If the chosen implementation cannot safely traverse user homes with the helper's reduced capability set, document the exact permission requirement and retain only the minimum additional capability needed. Do not silently fall back to unrestricted paths.

## Systemd and packaging requirements

- Dedicated helper unit with explicit `CapabilityBoundingSet`, `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=read-only`, `RestrictAddressFamilies=AF_UNIX`, resource limits, and no network access.
- Prefer a systemd-managed runtime directory rather than helper-created parent paths. The helper unit should declare `RuntimeDirectory=@OS_ID@-guard-fanotify`, `RuntimeDirectoryMode=0700`, and `UMask=0077`; systemd then owns creation and cleanup of the private directory.
- Bind only a fixed socket basename directly inside that runtime directory, set the socket mode to `0600`, and verify directory/socket ownership and modes before accepting clients. The protocol validator opens the directory with `O_DIRECTORY|O_NOFOLLOW`, inspects it with `fstat`, and inspects the socket relative to that directory FD without following symlinks.
- Do not unlink an existing socket by pathname during startup or shutdown. If a stale endpoint exists, fail closed and let the service manager/operator resolve it; any future cleanup routine must pin and verify the socket inode through the trusted directory FD before removal.
- The isolated protocol module now provides an open-directory-FD validator and a listener binder. The binder requires an absolute, already-existing, root-owned `0700` runtime directory; rejects an existing socket basename without replacing it; binds an AF_UNIX stream socket under a restrictive umask; verifies the resulting socket ownership and `0600` mode through the directory FD; and returns the directory FD plus `(device, inode)` identity to the caller. Closing the listener deliberately does not unlink the pathname: systemd owns runtime-directory cleanup. The current shadow observer now initializes a separate fanotify group, marks only the two fixed decoy basenames in account-owned home directories (home plus one child-directory level), validates metadata, and immediately allows permission events. This is active shadow monitoring only; the existing Guard remains authoritative.
- The protocol module also provides bounded-time connection acceptance with AF_UNIX stream and `SO_PEERCRED` verification, plus a verdict receiver that accepts only a versioned verdict frame and consumes the matching outstanding event exactly once before its deadline. These remain transport primitives only; the shadow observer does not yet use them and no live Guard decision integration exists.
- Socket directory and socket are root-owned and not accessible to ordinary users; verify mode and ownership at startup.
- Helper executable and unit are installed in the desktop package and checked by `scripts/check-packages.sh`.
- Guard parent loses `CAP_SYS_ADMIN` only after integration and VM tests prove monitoring and user file access continue to work.
- The helper must have no shell or command-execution path and no network address families.

## Required tests before implementation can be considered complete

1. Protocol parser rejects oversized, truncated, malformed, unknown-version, wrong-type, duplicate-ID, stale-ID, and unknown-verdict messages.
2. A non-root peer and a process with the wrong UID cannot submit verdicts.
3. A verdict for one event cannot answer another event; every event receives exactly one response.
4. Parent crash, helper crash, socket disconnect, timeout, queue saturation, and restart do not leave file operations blocked.
5. Symlinked home components, symlink decoys, replaced inodes, non-regular files, path traversal attempts, and forged path metadata cannot redirect marks.
6. Fanotify unavailable/denied states are visible as degraded protection and never reported as active.
7. Legitimate open, save, copy, rename, delete, and application startup flows remain responsive.
8. A confirmed ransomware event is durably logged before the deny verdict and before containment; log failure cannot leave a process frozen.
9. Capability tests demonstrate the helper does not possess process-inspection, process-kill, or ownership-change capabilities and the parent no longer has `CAP_SYS_ADMIN`.
10. Clean package build, package payload verification, full CI, and VM runtime validation pass on supported kernels.

## Rollout sequence

1. Implement and unit-test the standalone protocol and helper in isolation; do not change the current Guard path.
2. Add a shadow mode in which the helper reports events while the existing monitor remains authoritative; compare event identity and coverage.
3. Enable helper-mediated permission responses behind an explicit build-time/service configuration gate and test all failure modes.
4. Validate on supported VM/kernel combinations and confirm user workflows.
5. Only then remove `CAP_SYS_ADMIN` from the parent and update the capability regression tests.
6. Retain a rollback path to the current monitor until release validation is complete.

## Non-goals

This helper is not a general privileged file broker, process manager, command runner, or user-facing policy engine. It does not replace Guard's event chain, process identity checks, AppArmor, systemd sandboxing, or independent security validation.

- The protocol module now includes a bounded event-notification sender: it validates and encodes the event, registers its monotonic deadline in the bounded outstanding-event table before writing, and uses the framed stream transport. A failed write leaves the ID pending for explicit expiry; callers must not reuse event IDs. This remains an isolated transport primitive, not a running broker or fanotify integration.

- A deadline-bound exchange primitive now combines event registration, framed notification, and verdict reception. It derives a finite socket timeout from the event's monotonic deadline, restores the connection's previous timeout, verifies the returned event ID before consuming any pending event, and discards the current request on transport/protocol failure. The caller remains responsible for applying the broker's documented fail-open kernel response; this helper does not own fanotify descriptors or write kernel permission responses.

- A bounded, thread-safe permission-response ledger now models broker-owned permission events independently of IPC IDs. It accepts only increasing IDs, rejects queue overflow, converts late decisions to ALLOW, and removes each event before invoking the kernel-response adapter so duplicate callers cannot write twice. Expiry attempts an ALLOW response for every expired event even if one adapter call fails. This is a lifecycle primitive only; it does not itself hold fanotify event FDs or call write(2).
- **Kernel response failure recovery:** the broker adapter must treat a failed or ambiguous permission-response write as a fatal fanotify-group health failure, stop accepting new permission work, and close every descriptor referring to that notification group. The Linux fanotify manual specifies that closing all group descriptors releases outstanding permission events as allowed. The broker must then report monitoring unavailable and restart under bounded systemd policy; it must not retry an ambiguous response or continue claiming protection. This behavior still requires kernel/VM integration tests.

- Queue saturation now has an explicit ledger operation: it consumes the monotonically increasing event ID and immediately calls the response adapter with ALLOW rather than enqueueing or waiting. A failed saturation response is non-retryable and must trigger the fanotify-group failure recovery above. This prevents the in-memory pending queue limit from turning into a desktop I/O stall; kernel-level behavior still needs VM validation.

- Verdict reception now recomputes the remaining monotonic budget before every stream read, including each fragment of the length header and body. This closes a timeout-extension gap where repeated short reads could otherwise reset a per-call socket timeout and exceed the permission deadline. A fragmented response that runs past the deadline is rejected and the request is discarded; the broker must then apply the documented fail-open kernel response.


## Implemented shadow rollout (Phase 1)

The separate `@OS_ID@-guard-fanotify` service is now installed with a dedicated
fanotify group. It is limited to `CAP_SYS_ADMIN` (fanotify marking) and `CAP_DAC_READ_SEARCH` (traversing protected home directories without write access); it has no process-inspection,
process-kill, ownership-change, network or command-execution interface. The
service traverses account-owned home directories without following symlink
components, inspects only the two fixed decoy basenames in the home directory
and one child-directory level, and bounds account, directory and mark counts.

Every `FAN_OPEN_PERM` event is answered with `FAN_ALLOW` immediately. The
observer emits only event type and kernel-derived PID/UID/device/inode metadata
to journald, with per-event-key rate limiting. Queue overflow or an ambiguous
permission-response write terminates the observer; closing the fanotify group
lets the kernel release pending permission events rather than leaving desktop
I/O blocked. Systemd restarts it with a bounded start rate.

The main Guard unit `Wants=` and orders itself after the observer, but does not
require it; a shadow-service failure cannot prevent the existing Guard from
starting. The main Guard capability set is intentionally unchanged. This phase
is not a privilege reduction and does not yet make shadow events authoritative,
visible in Center, or eligible for containment. It provides a separate runtime
fanotify path and testable least-privilege boundary before IPC integration.

Required next gates: run the observer on supported kernels; inspect journal
coverage and queue-overflow behavior; compare event identity/coverage with the
existing Guard; then implement the authenticated bounded IPC exchange and
persist-before-deny decision path. Do not remove `CAP_SYS_ADMIN` from the parent
until those gates and ordinary desktop I/O tests pass.
