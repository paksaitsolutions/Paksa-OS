# Paksa Guard: independent remote log anchoring

## Status

**Protocol specification, standalone collector preview, and optional endpoint sender preview implemented; local receipt status integration and end-to-end deployment validation remain outstanding.** The current Paksa Guard log checker verifies the local event schema and internal SHA-256 links. The existing company log sender forwards selected system-journal messages using syslog over TLS (RFC 5425), with optional mutual TLS. It does not receive authenticated acknowledgements, persist Guard chain checkpoints, or prove that the remote collector retained a complete sequence. Do not describe the current configuration as remote anchoring.

This specification defines the next protocol boundary. It is deliberately separate from ordinary company syslog forwarding so existing deployments and collectors continue to work unchanged.

## Security objective

Make a separately administered collector retain independently verifiable checkpoints of the Paksa Guard event chain. A later local check should be able to detect:
- edits to any event covered by a previously acknowledged checkpoint;
- deletion or truncation of the local log below an acknowledged sequence;
- replacement of the local chain with a different chain;
- a device that has stopped successfully anchoring events, once the last receipt becomes stale.

The collector is a second evidence location, not a guarantee that the endpoint is uncompromised. If an attacker controls the endpoint before an event is emitted, the event may never exist to anchor. If the collector or its signing key is compromised, its receipts may be forged. Those limitations must be visible in status and documentation.

## Trust boundaries

1. **Endpoint Guard (root):** creates ordered events and maintains the local hash chain.
2. **Anchor sender (restricted system service):** reads only the Guard event stream needed for anchoring, authenticates to the configured collector, submits batches and verifies receipts. It must not execute collector-provided commands.
3. **Collector (separately administered):** authenticates the endpoint, validates sequence continuity and hash links, durably stores accepted events/checkpoints, and signs receipts.
4. **Paksa AI (unprivileged):** reads a small root-owned status projection only. It never receives client private keys, collector signing keys, or unrestricted collector credentials.

The collector must be administered separately from the endpoint. A service on the same machine or a local root-owned file is not an independent anchor.

## Protocol contract

The remote-anchor transport is a new HTTPS API; it is not an extension inferred from RFC 5425 syslog framing.

### Device identity

- Each managed endpoint receives a unique client certificate and private key through the existing company provisioning process or a dedicated enrollment flow.
- The collector authenticates the client certificate and maps its fingerprint to a stable device identity and policy.
- Private keys remain on the endpoint, root-readable only, and are delivered to the sender through systemd credentials.
- Paksa AI and desktop processes must never read or transmit the private key.
- A device may be revoked centrally. Revocation and certificate rotation must fail closed for new anchor writes while preserving local Guard operation.

### Event batches

The sender submits a bounded batch containing:
- protocol version;
- stable device identifier (derived/confirmed by the collector, not trusted solely from request JSON);
- first and last event sequence numbers;
- the exact canonical event records, including each event's id and previous digest;
- SHA-256 digest of the final canonical event line, including its newline;
- an idempotency key derived from device identity and sequence range.

The collector validates event schemas, canonical serialization, sequence continuity, each previous-record digest, batch bounds, and continuity with its last accepted checkpoint. Repeated submissions of an already accepted batch must be idempotent. A gap, conflicting duplicate, rollback, or invalid link is rejected and creates a collector-side security record.

The sender must never skip a rejected sequence to make progress. It reports the last accepted sequence and a clear gap/rejection state.

### Durable signed receipt

After durable storage, the collector returns a receipt containing:
- protocol version and collector identity;
- device identity;
- highest contiguous accepted event ID;
- SHA-256 digest of that exact event line;
- collector acceptance timestamp;
- unique receipt ID;
- signing-key ID and digital signature over a canonical encoding of all receipt fields.

The collector signs with an asymmetric key held only by the collector. Endpoints pin the collector's receipt-verification public key independently of the TLS CA configuration. TLS protects transport; the receipt signature permits later offline verification and prevents a local TLS proxy or changed CA bundle from silently manufacturing a receipt.

The endpoint accepts a receipt only after validating its signature, expected collector identity, device identity, monotonic sequence, digest format, timestamp bounds and protocol version. It persists the receipt atomically. The collector must retain its own accepted events and receipts in storage with access controls and backup/retention policies independent of the endpoint.

### Local verification

The scheduled Guard checker should compare the local chain with the latest valid receipt:
- local event at the receipt sequence must exist and hash to the receipt digest;
- local sequence must not be shorter than the acknowledged sequence;
- the local chain through that sequence must validate;
- later local events may remain unanchored until the next accepted batch.

Status vocabulary must distinguish at least:
- **anchored:** local chain matches a valid, current receipt through its sequence;
- **pending:** valid local events exist beyond the last receipt;
- **stale:** no sufficiently recent receipt;
- **unavailable:** no valid receipt or collector configuration;
- **mismatch:** local history conflicts with a receipt;
- **rejected:** collector refused a batch due to a gap or conflict;
- **error:** verification could not complete.

A receipt is evidence only through its stated sequence. Never label unacknowledged tail events as remotely anchored. A stale receipt may still prove the integrity of its historical prefix, but it does not prove current logging is healthy.

## Availability and privacy

- Guard continues detecting and writing local events when the network or collector is unavailable.
- Anchor retries use bounded exponential backoff and never block the Guard detection loop.
- Local logs remain available; offline periods are explicitly shown as pending/stale, not silently passed.
- The anchor stream contains Guard security events only. It must not include user documents, browser history, prompts, clipboard contents, screenshots, or unrelated journal messages.
- Existing company syslog forwarding remains independently configurable and unchanged.
- Collector retention, access, alerting, deletion and legal policy are controlled by the organization. The endpoint must not claim immutable/WORM retention unless the collector deployment actually enforces it.

## Required tests before enabling

1. valid receipt signature and correct pinned key;
2. invalid signature, wrong key ID, wrong collector/device identity;
3. replayed receipt and sequence rollback;
4. altered local event before and at the checkpoint;
5. deleted/truncated local log below the checkpoint;
6. missing, duplicated, reordered and conflicting batches;
7. duplicate batch retry after lost acknowledgement;
8. collector outage, DNS/TLS failure, certificate expiry and revocation;
9. crash between remote durable commit and local receipt persistence;
10. crash-safe atomic status/receipt updates and restrictive permissions;
11. bounded batch sizes, malformed JSON and hostile collector responses;
12. explicit pending/stale status while preserving local Guard operation.

## Rollout gates

1. Implement and test the collector service and API contract independently.
2. Add a dedicated endpoint sender and receipt verifier; do not overload the existing syslog sender.
3. Add a read-only receipt status projection for Paksa AI.
4. Test with a separately administered collector, including outage and replay scenarios.
5. Document certificate enrollment, key rotation, revocation, retention, and operational ownership.
6. Enable only when the administrator explicitly configures a compatible collector. No telemetry or Paksa-hosted endpoint is enabled by default.

## Current implementation boundary

The repository contains a preview standalone collector at `services/paksa-log-collector/`, an optional endpoint sender at `overlay/usr/libexec/@OS_ID@-guard-anchor`, and a separate offline receipt verifier at `overlay/usr/libexec/@OS_ID@-guard-anchor-check`. The collector requires mutual TLS, explicit certificate-fingerprint enrollment, validates bounded ordered batches, stores events and receipts transactionally in SQLite, and signs receipts with an Ed25519 key held by the collector. The sender is packaged with a sandboxed oneshot service and timer template, but is not enabled by default. When explicitly provisioned, it reads only the Guard event log, sends contiguous batches over mTLS, verifies receipts against a pinned Ed25519 public key and configured key ID, checks the prior receipt digest against the local event at that sequence, and persists receipts atomically.

The offline verifier validates the stored receipt signature and collector/device/key identity, checks the complete local event chain through the acknowledged sequence, detects a shortened or altered prefix, and publishes a bounded root-owned status file at `/var/lib/paksa-guard/remote-anchor-integrity.json`. Its sandboxed service and 15-minute timer are optional and not enabled by default. Paksa AI reads this file using its existing read-only security review; it never receives private keys or invokes the privileged verifier. Status distinguishes anchored-through-receipt, pending newer events, stale receipts, unavailable configuration, mismatches and verification errors. The verifier does not contact the collector and cannot prove anything beyond the exact receipt sequence.

Guard splits its log into sealed archives. The sender and the verifier read all retained parts, starting from the root-owned retention boundary (`base.json`). While anchoring is configured, Guard keeps events until a receipt covers them, up to 16 archives. If the local log was damaged or changed and Guard had to start a new one, the chain no longer continues from the last receipt: sending stops and the verifier reports a mismatch. This is intended. An administrator should first look at the `damaged-…` folder and the event Guard recorded, and then enroll the device again.

Tests cover sender receipt signatures, wrong collector/key identity, sequence rollback, local chain validation, checkpoint-prefix mismatch, local truncation and malformed event records. An automated test sends batches from the sender to the collector over mutual TLS with generated certificates and checks the stored receipt. The sender and verifier have not yet been tested against a separately deployed collector with real TLS credentials. Key rotation/revocation procedures and operational alerting remain outstanding. The existing company syslog sender remains unchanged.
