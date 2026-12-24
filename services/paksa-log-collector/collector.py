#!/usr/bin/env python3
"""Minimal independently operated Paksa Guard checkpoint collector.

Run behind a firewall with TLS client authentication. The collector signs durable
receipts with an Ed25519 key that must never be installed on endpoints.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sqlite3
import ssl
import stat
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MAX_BODY = 16_000_000
MAX_EVENTS = 100
MAX_LINE = 131072
HEX64 = re.compile(r"^[0-9a-f]{64}$")
LEVELS = {"critical", "warning", "notice"}


class Reject(ValueError):
    pass


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_event(line, expected_id, previous_line):
    if not isinstance(line, str) or len(line.encode("utf-8")) > MAX_LINE:
        raise Reject("event line is missing or too large")
    raw = line.encode("utf-8") + b"\n"
    try:
        event = json.loads(line)
    except (ValueError, UnicodeError):
        raise Reject("event line is not valid JSON") from None
    if not isinstance(event, dict):
        raise Reject("event must be a JSON object")
    frozen = event.get("frozen")
    if (type(event.get("id")) is not int or event["id"] != expected_id
            or type(event.get("time")) is not int or event["time"] < 0
            or not isinstance(event.get("level"), str) or event["level"] not in LEVELS
            or not isinstance(event.get("title"), str) or len(event["title"]) > 160
            or not isinstance(event.get("text"), str) or len(event["text"]) > 700
            or (event.get("uid") is not None and (type(event["uid"]) is not int or event["uid"] < 0))
            or not isinstance(frozen, list) or len(frozen) > 1000
            or event.get("decided") not in (None, "stop", "continue")
            or event.get("previous") != digest(previous_line)):
        raise Reject(f"event {expected_id} failed schema or chain validation")
    for item in frozen:
        if (not isinstance(item, list) or len(item) != 2 or type(item[0]) is not int
                or item[0] <= 0 or not isinstance(item[1], str) or len(item[1]) > 64):
            raise Reject(f"event {expected_id} has invalid frozen-process evidence")
    return raw


class Collector:
    def __init__(self, database, signing_key, devices, collector_id):
        self.database = Path(database)
        self.database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.database.parent, 0o700)
        self.signing_key = signing_key
        self.devices = devices
        self.collector_id = collector_id
        self._initialize()

    def connect(self):
        db = sqlite3.connect(self.database, timeout=15, isolation_level=None)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def _initialize(self):
        db = self.connect()
        try:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                device TEXT NOT NULL, event_id INTEGER NOT NULL, raw_line BLOB NOT NULL,
                line_digest TEXT NOT NULL, PRIMARY KEY(device,event_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS batches (
                device TEXT NOT NULL, idempotency_key TEXT NOT NULL, first_id INTEGER NOT NULL,
                last_id INTEGER NOT NULL, last_digest TEXT NOT NULL, payload_digest TEXT NOT NULL,
                receipt TEXT NOT NULL, PRIMARY KEY(device,idempotency_key))""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(batches)")}
            if "payload_digest" not in columns:
                db.execute("ALTER TABLE batches ADD COLUMN payload_digest TEXT NOT NULL DEFAULT ''")
        finally:
            db.close()
        fd = os.open(self.database, os.O_RDONLY)
        try: os.fchmod(fd, 0o600)
        finally: os.close(fd)

    def accept(self, device, payload):
        if device not in self.devices.values():
            raise Reject("device is not enrolled")
        if not isinstance(payload, dict) or type(payload.get("version")) is not int or payload["version"] != 1:
            raise Reject("unsupported request version")
        lines = payload.get("event_lines")
        first, last = payload.get("first_event"), payload.get("last_event")
        key = payload.get("idempotency_key")
        if (not isinstance(lines, list) or not 1 <= len(lines) <= MAX_EVENTS
                or type(first) is not int or type(last) is not int
                or first < 1 or last - first + 1 != len(lines)
                or not isinstance(key, str) or not HEX64.fullmatch(key)):
            raise Reject("invalid batch bounds or idempotency key")
        expected_key = digest(f"{device}:{first}:{last}".encode())
        if key != expected_key:
            raise Reject("idempotency key does not match device and sequence range")

        batch_digest = digest(canonical({"event_lines": lines, "last_checksum": payload.get("last_checksum")}))
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            previous_batch = db.execute(
                "SELECT first_id,last_id,last_digest,payload_digest,receipt FROM batches WHERE device=? AND idempotency_key=?",
                (device, key)).fetchone()
            if previous_batch:
                if previous_batch[:4] != (first, last, payload.get("last_checksum"), batch_digest):
                    raise Reject("idempotency key was reused with different content")
                db.execute("COMMIT")
                return json.loads(previous_batch[4])

            row = db.execute("SELECT event_id,raw_line,line_digest FROM events WHERE device=? ORDER BY event_id DESC LIMIT 1", (device,)).fetchone()
            current_id, previous_line = (row[0], bytes(row[1])) if row else (0, b"")
            if first != current_id + 1:
                raise Reject(f"sequence gap or rollback: collector expects event {current_id + 1}")
            verified = []
            for offset, line in enumerate(lines):
                raw = validate_event(line, first + offset, previous_line)
                verified.append((first + offset, raw, digest(raw)))
                previous_line = raw
            final_digest = digest(previous_line)
            if payload.get("last_checksum") != final_digest:
                raise Reject("batch final checksum does not match event bytes")

            now = int(time.time())
            receipt = {
                "version": 1, "collector_id": self.collector_id, "device_id": device,
                "event_id": last, "event_digest": final_digest, "accepted_at": now,
                "receipt_id": digest(f"{device}:{first}:{last}:{final_digest}:{now}".encode()),
                "key_id": self.signing_key["key_id"],
            }
            signature = self.signing_key["private"].sign(canonical(receipt))
            receipt["signature"] = base64.b64encode(signature).decode("ascii")
            response = {"receipt": receipt}
            for event_id, raw, line_digest in verified:
                db.execute("INSERT INTO events(device,event_id,raw_line,line_digest) VALUES(?,?,?,?)",
                           (device, event_id, raw, line_digest))
            db.execute("INSERT INTO batches(device,idempotency_key,first_id,last_id,last_digest,payload_digest,receipt) VALUES(?,?,?,?,?,?,?)",
                       (device, key, first, last, final_digest, batch_digest, json.dumps(response, separators=(",", ":"))))
            db.execute("COMMIT")
            return response
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()


def load_private_key(path, key_id):
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
        raise SystemExit("receipt signing key must be a regular file with mode 0600 or stricter")
    raw = Path(path).read_bytes()
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise SystemExit("receipt signing key must be an Ed25519 private key")
    return {"key_id": key_id, "private": key}


def load_devices(path):
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise SystemExit("device enrollment file must be a root-owned regular file not writable by group or others")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise SystemExit("device enrollment file must be a non-empty fingerprint-to-device map")
    result = {}
    for fingerprint, device in data.items():
        fingerprint = fingerprint.lower().replace(":", "")
        if not HEX64.fullmatch(fingerprint) or not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", device):
            raise SystemExit("invalid device enrollment entry")
        if fingerprint in result:
            raise SystemExit("duplicate certificate fingerprint")
        result[fingerprint] = device
    return result


def make_handler(collector, fingerprint_map):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PaksaLogCollector/1"
        sys_version = ""

        def log_message(self, fmt, *args):
            # Avoid logging request bodies or certificate material.
            print("collector:", fmt % args, flush=True)

        def do_POST(self):
            if self.path != "/v1/events":
                self.send_error(404)
                return
            self.connection.settimeout(15)
            cert = self.connection.getpeercert(binary_form=True)
            if not cert:
                self.send_error(401)
                return
            fingerprint = hashlib.sha256(cert).hexdigest()
            device = fingerprint_map.get(fingerprint)
            if not device:
                self.send_error(403)
                return
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or not 1 <= int(length) <= MAX_BODY:
                self.send_error(413)
                return
            try:
                payload = json.loads(self.rfile.read(int(length)))
                response = collector.accept(device, payload)
                body = json.dumps(response, separators=(",", ":")).encode()
                self.send_response(200)
            except (Reject, ValueError, UnicodeError) as error:
                body = json.dumps({"error": str(error)[:240]}).encode()
                self.send_response(409)
            except Exception:
                body = b'{"error":"collector internal error"}'
                self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listen", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--database", required=True)
    parser.add_argument("--server-cert", required=True)
    parser.add_argument("--server-key", required=True)
    parser.add_argument("--client-ca", required=True)
    parser.add_argument("--devices", required=True)
    parser.add_argument("--receipt-key", required=True)
    parser.add_argument("--receipt-key-id", required=True)
    parser.add_argument("--collector-id", required=True)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", args.collector_id):
        parser.error("invalid port or collector ID")
    devices = load_devices(args.devices)
    key = load_private_key(args.receipt_key, args.receipt_key_id)
    collector = Collector(args.database, key, devices, args.collector_id)
    server = HTTPServer((args.listen, args.port), make_handler(collector, devices))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(args.server_cert, args.server_key)
    context.load_verify_locations(args.client_ca)
    context.verify_mode = ssl.CERT_REQUIRED
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print(f"Paksa Log Collector {args.collector_id} listening on {args.listen}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
