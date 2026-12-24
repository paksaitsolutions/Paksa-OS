# Paksa Log Collector (preview)

A separately deployed service for receiving Paksa Guard event batches and returning signed integrity checkpoints. This is a preview implementation, not yet integrated with Paksa OS endpoints or the existing company syslog sender.

## Security model

- HTTPS with mandatory mutual TLS. The server validates client certificates against a dedicated client CA.
- Enrollment is an explicit SHA-256 certificate-fingerprint-to-device-ID allowlist.
- Each accepted batch is sequence-checked and validated against the prior event's exact line bytes.
- Events and signed receipts are committed in one SQLite transaction before a success response is returned.
- Receipts are signed with an Ed25519 private key held only by the collector. Endpoints must pin the corresponding public key independently.
- Duplicate retries with the same idempotency key return the original receipt. Gaps, conflicting retries, invalid chains and un-enrolled devices are rejected.
- The service exposes only `POST /v1/events`; it has no remote command, file retrieval, or endpoint-control API.

The collector's database, TLS CA, enrollment list and receipt-signing key must be administered separately from the endpoints. Use encrypted backups and access-controlled retention for the database. This service does not itself provide WORM storage or protect against compromise of the collector host.

## Requirements

Python 3.10+ and `cryptography`. On Ubuntu, use the distro package `python3-cryptography` or a dedicated virtual environment with:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

## Provisioning outline

1. Create a dedicated service account and a private state directory.
2. Issue a server TLS certificate whose SAN matches the DNS name clients use.
3. Create a dedicated client CA and issue one client certificate per endpoint. Keep endpoint private keys unique.
4. On the collector, generate an Ed25519 receipt-signing key. Keep it separate from TLS keys and never copy its private half to endpoints:

```sh
python3 - <<'PY'
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
key = Ed25519PrivateKey.generate()
with open("receipt-key.pem", "wb") as f:
    f.write(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
with open("receipt-public.pem", "wb") as f:
    f.write(key.public_key().public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo))
PY
chmod 600 receipt-key.pem
```

5. Enroll each client certificate by its SHA-256 fingerprint (hex, with or without colons) in a root-controlled JSON file:

```json
{
  "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef": "branch-014"
}
```

6. Run the service with paths to the server certificate/key, client CA, enrollment file, receipt private key, database and a stable collector ID:

```sh
python3 collector.py \
  --listen 0.0.0.0 --port 8443 \
  --database /var/lib/paksa-log-collector/events.sqlite3 \
  --server-cert /etc/paksa-log-collector/server.crt \
  --server-key /etc/paksa-log-collector/server.key \
  --client-ca /etc/paksa-log-collector/client-ca.crt \
  --devices /etc/paksa-log-collector/devices.json \
  --receipt-key /etc/paksa-log-collector/receipt-key.pem \
  --receipt-key-id collector-key-2026-01 \
  --collector-id company-primary
```

Place the service behind network controls, expose only the configured TLS port, monitor process health and disk capacity, and back up the database. Restrict access to the enrollment file and all private keys. Rotate certificates and receipt keys with an overlap period and a documented trust-key update process.

## API request

`POST /v1/events` requires a client certificate enrolled by fingerprint. JSON body:

```json
{
  "version": 1,
  "first_event": 1,
  "last_event": 2,
  "event_lines": ["<exact JSON event line 1>", "<exact JSON event line 2>"],
  "last_checksum": "<sha256 of final exact event line including newline>",
  "idempotency_key": "<sha256 of device:first:last>"
}
```

The event lines must preserve the exact JSON bytes (apart from the JSON transport escaping) written by Guard. The first event's `previous` field is SHA-256 of the empty byte string. Each following event's `previous` field is SHA-256 of the preceding exact line including its newline.

A successful response contains a signed receipt with collector/device IDs, highest contiguous event ID, digest, acceptance timestamp, receipt ID, signing key ID and Ed25519 signature. HTTP 409 indicates a rejected sequence, chain or request. HTTP 401/403 indicates missing or un-enrolled client identity.

## Endpoint sender preview

The repository now includes an optional endpoint sender at `overlay/usr/libexec/@OS_ID@-guard-anchor`, a sandboxed oneshot service, and a timer template. The sender is separate from Guard detection and company syslog forwarding. It reads only `/var/lib/paksa-guard/events.jsonl`, submits contiguous batches, verifies the Ed25519 receipt against an administrator-provisioned public key and configured key ID, checks the prior receipt digest against the corresponding local event, and atomically stores the newest receipt.

The sender is **not enabled by default**. An administrator must create `/etc/paksa-guard/credentials/` (root-owned, mode 0700), provision `client-ca.pem`, `client-cert.pem`, `client-key.pem`, and `receipt-public.pem`, copy `endpoint-config.example.json` to `/etc/paksa-guard/remote-anchor.json`, set the real HTTPS URL, collector ID, enrolled device ID, pinned `receipt_key_id`, and `enabled: true`, then explicitly enable `@OS_ID@-guard-anchor.timer`. Keep the client private key root-only (0600) and the config root-owned and not group/other writable.

The systemd service uses systemd credentials, has no Linux capabilities, a read-only system filesystem, restricted network address families and write access only to Guard state. Network, DNS, TLS, collector rejection or credential errors fail the sender run; they do not stop or delay Guard detection or local event logging. The timer retries on its next scheduled activation. No collector response is executed as a command.

A separate local verifier is now included at `overlay/usr/libexec/@OS_ID@-guard-anchor-check`. It verifies the stored receipt signature and pinned collector/device/key identity, checks the complete local Guard event chain through the acknowledged event, detects truncation or prefix mismatch, and publishes a bounded root-owned status file at `/var/lib/paksa-guard/remote-anchor-integrity.json`. Its sandboxed oneshot service and 15-minute timer are also optional and are not enabled by default. Paksa AI reads this status through its existing read-only security review and never receives keys or invokes the verifier.

After provisioning the sender as above, an administrator may explicitly enable both timers:
`systemctl enable --now @OS_ID@-guard-anchor.timer @OS_ID@-guard-anchor-check.timer`.
The checker runs offline and does not contact the collector. It reports **anchored** only through the exact signed receipt event, **pending** when newer local events exist, **stale** when the last receipt is old, and **mismatch/error/unavailable** for their respective failure conditions.

This remains a preview, not a completed remote-anchoring rollout. End-to-end mTLS deployment tests against a separately administered collector, key rotation/revocation procedures and operational alerting remain outstanding. Existing company syslog-over-TLS forwarding is unchanged and is not signed remote anchoring.
