#!/usr/bin/env python3
"""End-to-end mTLS sender -> collector -> signed receipt -> local verifier test."""
import datetime
import hashlib
import importlib.util
import json
import os
import ssl
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).parents[3]
sys.path.insert(0, str(ROOT / "services" / "paksa-log-collector"))
from collector import Collector, make_handler

def load_script(name, filename):
    module = type(sys)(name)
    source = ROOT / "overlay" / "usr" / "libexec" / filename
    exec(compile(source.read_text(encoding="utf-8"), str(source), "exec"), module.__dict__)
    return module

SENDER = load_script("integration_sender", "@OS_ID@-guard-anchor")
VERIFIER = load_script("integration_verifier", "@OS_ID@-guard-anchor-check")


def issue_certificate(ca_key, ca_name, common_name, *, is_ca=False, server=False):
    key = Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(name).issuer_name(ca_name)
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(now - datetime.timedelta(minutes=1))
               .not_valid_after(now + datetime.timedelta(days=2))
               .add_extension(x509.BasicConstraints(ca=is_ca, path_length=0 if is_ca else None), critical=True)
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
               .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
               .add_extension(x509.KeyUsage(digital_signature=not is_ca, content_commitment=False, key_encipherment=False, data_encipherment=False,
                    key_agreement=False, key_cert_sign=is_ca, crl_sign=is_ca, encipher_only=False, decipher_only=False), critical=True))
    if server:
        builder = builder.add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(__import__("ipaddress").ip_address("127.0.0.1"))]),
            critical=False)
        builder = builder.add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    elif not is_ca:
        builder = builder.add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
    cert = builder.sign(ca_key, algorithm=None)
    return key, cert


def write_key(path, key):
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    os.chmod(path, 0o600)


def write_cert(path, cert):
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    os.chmod(path, 0o600)


class MTLSIntegrationTests(unittest.TestCase):
    def test_sender_collector_receipt_and_offline_verifier(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ca_key = Ed25519PrivateKey.generate()
            ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Paksa test CA")])
            ca_cert = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
                .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1))
                .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2))
                .add_extension(x509.BasicConstraints(ca=True, path_length=1), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
                .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False, data_encipherment=False,
                    key_agreement=False, key_cert_sign=True, crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
                .sign(ca_key, algorithm=None))
            server_key, server_cert = issue_certificate(ca_key, ca_name, "localhost", server=True)
            client_key, client_cert = issue_certificate(ca_key, ca_name, "paksa-test-device")
            receipt_key = Ed25519PrivateKey.generate()

            ca_path, server_cert_path, server_key_path = root / "ca.pem", root / "server.pem", root / "server-key.pem"
            client_cert_path, client_key_path = root / "client.pem", root / "client-key.pem"
            receipt_public_path = root / "receipt-public.pem"
            write_cert(ca_path, ca_cert)
            write_cert(server_cert_path, server_cert)
            write_key(server_key_path, server_key)
            write_cert(client_cert_path, client_cert)
            write_key(client_key_path, client_key)
            receipt_public_path.write_bytes(receipt_key.public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
            os.chmod(receipt_public_path, 0o600)

            fingerprint = hashlib.sha256(client_cert.public_bytes(serialization.Encoding.DER)).hexdigest()
            collector = Collector(root / "collector" / "events.sqlite3",
                {"key_id": "integration-key-1", "private": receipt_key},
                {fingerprint: "integration-device"}, "integration-collector")
            original_accept = collector.accept
            def traced_accept(device, payload):
                try:
                    return original_accept(device, payload)
                except Exception as error:
                    print(f"collector rejection detail: {type(error).__name__}: {error}", flush=True)
                    raise
            collector.accept = traced_accept
            server = HTTPServer(("127.0.0.1", 0), make_handler(collector, {fingerprint: "integration-device"}))
            server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_context.minimum_version = ssl.TLSVersion.TLSv1_2
            server_context.load_cert_chain(str(server_cert_path), str(server_key_path))
            server_context.load_verify_locations(str(ca_path))
            server_context.verify_mode = ssl.CERT_REQUIRED
            server.socket = server_context.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                state = root / "endpoint-state"
                state.mkdir(mode=0o700)
                event = {"id": 1, "time": 1700000001, "level": "notice",
                         "title": "Synthetic integration event", "text": "No real security data",
                         "uid": None, "frozen": [], "decided": None,
                         "previous": hashlib.sha256(b"").hexdigest()}
                line = json.dumps(event, ensure_ascii=True, separators=(",", ":")).encode() + b"\n"
                log_path = state / "events.jsonl"
                log_path.write_bytes(line)
                os.chmod(log_path, 0o600)
                # The test's files belong to whoever runs it, not to root.
                secure_read = SENDER.secure_read
                SENDER.secure_read = lambda path, owner=os.getuid(), **limits: secure_read(path, owner, **limits)
                SENDER.STATE = str(state)
                SENDER.LOG = str(log_path)
                SENDER.RECEIPT = str(state / "remote-anchor-receipt.json")
                config = {"url": f"https://localhost:{server.server_port}/v1/events",
                          "collector_id": "integration-collector", "device_id": "integration-device",
                          "receipt_key_id": "integration-key-1"}
                credentials = {"client_ca": str(ca_path), "client_cert": str(client_cert_path),
                               "client_key": str(client_key_path), "receipt_public_key": str(receipt_public_path)}

                self.assertIsNone(SENDER.read_receipt(SENDER.RECEIPT))  # a new device has none yet
                accepted = SENDER.submit(config, [line], 0, credentials)
                self.assertEqual(accepted["event_id"], 1)
                stored = json.loads(Path(SENDER.RECEIPT).read_text(encoding="utf-8"))
                public_key = SENDER.load_public_key(str(receipt_public_path))
                fields = VERIFIER.verify_receipt(stored, public_key, config)
                VERIFIER.LOG = str(log_path)
                self.assertEqual(VERIFIER.verify_local(fields, expected_owner=os.getuid()), 1)

                # A second batch continues from the first receipt.
                second = json.dumps({**event, "id": 2, "previous": hashlib.sha256(line).hexdigest()}).encode() + b"\n"
                log_path.write_bytes(line + second)
                batch = SENDER.read_batch(1, fields["event_digest"], expected_owner=os.getuid())
                self.assertEqual(SENDER.submit(config, batch, 1, credentials)["event_id"], 2)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
