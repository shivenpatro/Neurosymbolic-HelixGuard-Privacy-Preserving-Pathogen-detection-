"""CKKS scoring of a versioned multi-head linear bundle (primary + bootstrap heads) for HelixGuard v2.

One encrypted, client-standardized 768-vector is sent.  The public-context-only server evaluates every head
(one plaintext dot product + bias each) and returns one encrypted logit per head.  The client decrypts all of
them, applies calibration and head-disagreement summaries.  Plaintext head weights remain server-side; this
protects the representation and scores under an honest-but-curious model, not the head from the server.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import tenseal as ts

from .ckks_client import CKKSClient
from .protocol import (
    DIMENSION, ProtocolError, decode_bytes, encode_bytes, make_error_response, receive_message, send_message,
    sha256_hex,
)

ROOT = Path(__file__).resolve().parents[3]
BUNDLE_PROTOCOL = "helixguard-ckks-bundle-v2"
BUNDLE_REQUEST_SCHEMA = "helixguard-ckks-bundle-request-v2"
BUNDLE_RESPONSE_SCHEMA = "helixguard-ckks-bundle-response-v2"
DATA_CLASSIFICATION = "BIOLOGICAL_DNABERT_S_REPRESENTATION"
HEAD_COUNT = 21
MAX_ENCRYPTED_BYTES = 4 * 1024 * 1024
TOLERANCE = 1e-3

REQUEST_KEYS = {"schema_version", "protocol_version", "request_id", "context_id", "bundle_version", "dimension",
                "data_classification", "public_context_b64", "encrypted_vector_b64"}
RESPONSE_KEYS = {"schema_version", "protocol_version", "request_id", "context_id", "bundle_version", "dimension",
                 "data_classification", "execution_status", "encrypted_logits_b64", "head_count", "timing_ms",
                 "server_context_has_secret_key", "server_decryption_attempt", "server_process_id", "error"}


def load_bundle(directory: Path, *, version: str) -> dict[str, Any]:
    """Load the head bundle from head files: primary_head.npz (standardized-space weights) and bootstrap_heads.npz."""
    primary = np.load(directory / "primary_head.npz")
    boot = np.load(directory / "bootstrap_heads.npz")
    weights = np.vstack([primary["weight"].reshape(1, -1), boot["weights"]]).astype(np.float64)
    biases = np.concatenate([[float(primary["bias"])], boot["biases"].astype(np.float64)])
    if weights.shape != (HEAD_COUNT, DIMENSION) or biases.shape != (HEAD_COUNT,):
        raise ProtocolError("MALFORMED_HEAD_BUNDLE", f"bundle must contain {HEAD_COUNT} heads of dimension {DIMENSION}")
    if not (np.isfinite(weights).all() and np.isfinite(biases).all()):
        raise ProtocolError("MALFORMED_HEAD_BUNDLE", "bundle contains non-finite values")
    digest = hashlib.sha256(weights.astype("<f8").tobytes() + biases.astype("<f8").tobytes()).hexdigest()
    return {"version": version, "weights": weights, "biases": biases, "mean": primary["mean"].astype(np.float64),
            "scale": primary["scale"].astype(np.float64), "sha256": digest}


def _validate_request(payload: Any, bundle_version: str) -> tuple[bytes, bytes]:
    if not isinstance(payload, dict) or set(payload) != REQUEST_KEYS:
        raise ProtocolError("INVALID_REQUEST_SCHEMA", "request fields do not match the fixed schema")
    if payload["schema_version"] != BUNDLE_REQUEST_SCHEMA or payload["protocol_version"] != BUNDLE_PROTOCOL:
        raise ProtocolError("PROTOCOL_VERSION_MISMATCH", "unsupported request protocol or schema")
    try:
        uuid.UUID(str(payload["request_id"]))
    except ValueError as exc:
        raise ProtocolError("INVALID_REQUEST_ID", "request_id must be a UUID") from exc
    if payload["bundle_version"] != bundle_version:
        raise ProtocolError("HEAD_IDENTITY_MISMATCH", "unsupported head-bundle version")
    if payload["dimension"] != DIMENSION or payload["data_classification"] != DATA_CLASSIFICATION:
        raise ProtocolError("DATA_CLASSIFICATION_MISMATCH", "dimension or data classification is not permitted")
    context = decode_bytes(payload["public_context_b64"], field="public_context_b64", maximum=48 * 1024 * 1024)
    vector = decode_bytes(payload["encrypted_vector_b64"], field="encrypted_vector_b64", maximum=MAX_ENCRYPTED_BYTES)
    if sha256_hex(context) != payload["context_id"]:
        raise ProtocolError("CONTEXT_ID_MISMATCH", "public context does not match context_id")
    return context, vector


def evaluate_bundle_request(payload: Any, bundle: dict[str, Any]) -> dict[str, Any]:
    context_bytes, vector_bytes = _validate_request(payload, bundle["version"])
    try:
        public_context = ts.context_from(context_bytes)
    except Exception as exc:
        raise ProtocolError("INVALID_PUBLIC_CONTEXT", "public context could not be deserialized") from exc
    if public_context.has_secret_key():
        raise ProtocolError("SERVER_CONTEXT_CONTAINS_SECRET_KEY", "server context unexpectedly contains a secret key")
    if not public_context.has_public_key() or not public_context.has_galois_keys():
        raise ProtocolError("MISSING_EVALUATION_KEYS", "server context lacks required public/evaluation keys")
    try:
        encrypted = ts.ckks_vector_from(public_context, vector_bytes)
    except Exception as exc:
        raise ProtocolError("INVALID_CIPHERTEXT", "encrypted vector could not be deserialized") from exc
    if encrypted.size() != DIMENSION:
        raise ProtocolError("DIMENSION_MISMATCH", "ciphertext dimension mismatch")
    try:
        encrypted.decrypt()
    except Exception:
        attempt = "REJECTED_NO_SECRET_KEY"
    else:
        raise ProtocolError("SERVER_DECRYPTION_BOUNDARY_FAILED", "server context unexpectedly decrypted the request")
    started = time.perf_counter()
    try:
        outputs = [(encrypted.dot(bundle["weights"][i].tolist()) + float(bundle["biases"][i])).serialize()
                   for i in range(HEAD_COUNT)]
    except Exception as exc:
        raise ProtocolError("EVALUATION_FAILED", "encrypted linear evaluation failed") from exc
    return {
        "schema_version": BUNDLE_RESPONSE_SCHEMA, "protocol_version": BUNDLE_PROTOCOL,
        "request_id": payload["request_id"], "context_id": payload["context_id"],
        "bundle_version": bundle["version"], "dimension": DIMENSION, "data_classification": DATA_CLASSIFICATION,
        "execution_status": "ENCRYPTED_RESULT_AVAILABLE", "encrypted_logits_b64": [encode_bytes(o) for o in outputs],
        "head_count": HEAD_COUNT, "timing_ms": {"encrypted_evaluation": (time.perf_counter() - started) * 1000},
        "server_context_has_secret_key": False, "server_decryption_attempt": attempt,
        "server_process_id": os.getpid(), "error": None,
    }


def validate_bundle_response(response: Any, request: dict[str, Any]) -> list[bytes]:
    if not isinstance(response, dict) or set(response) != RESPONSE_KEYS:
        raise ProtocolError("INVALID_RESPONSE_SCHEMA", "response fields do not match the fixed schema")
    if response["schema_version"] != BUNDLE_RESPONSE_SCHEMA or response["protocol_version"] != BUNDLE_PROTOCOL:
        raise ProtocolError("PROTOCOL_VERSION_MISMATCH", "unsupported response protocol or schema")
    if response["execution_status"] != "ENCRYPTED_RESULT_AVAILABLE":
        error = response.get("error") or {}
        raise ProtocolError(str(error.get("code", "EVALUATION_FAILED")), str(error.get("message", "evaluation failed")))
    for key in ("request_id", "context_id", "bundle_version", "dimension", "data_classification"):
        if response[key] != request[key]:
            raise ProtocolError("RESPONSE_IDENTITY_MISMATCH", f"response {key} does not match the request")
    if response["server_context_has_secret_key"] is not False or response["server_decryption_attempt"] != "REJECTED_NO_SECRET_KEY":
        raise ProtocolError("SERVER_DECRYPTION_BOUNDARY_FAILED", "server key boundary was not verified")
    items = response["encrypted_logits_b64"]
    if not isinstance(items, list) or len(items) != HEAD_COUNT or response["head_count"] != HEAD_COUNT:
        raise ProtocolError("INVALID_RESPONSE_SCHEMA", f"response must contain exactly {HEAD_COUNT} encrypted logits")
    return [decode_bytes(x, field="encrypted_logits_b64", maximum=MAX_ENCRYPTED_BYTES) for x in items]


class BundleClient:
    """Client wrapper: standardization, encryption, decryption (secret key never leaves this object)."""

    def __init__(self, bundle_version: str, mean: np.ndarray, scale: np.ndarray) -> None:
        self.core = CKKSClient()
        self.bundle_version = bundle_version
        self.mean, self.scale = np.asarray(mean, dtype=np.float64), np.asarray(scale, dtype=np.float64)

    def standardize(self, raw: np.ndarray) -> np.ndarray:
        raw = np.asarray(raw, dtype=np.float64)
        if raw.shape != (DIMENSION,) or not np.isfinite(raw).all():
            raise ValueError("embedding must be 768 finite values")
        return (raw - self.mean) / self.scale

    def build_request(self, raw: np.ndarray) -> tuple[dict[str, Any], np.ndarray]:
        standardized = self.standardize(raw)
        encrypted = ts.ckks_vector(self.core._context, standardized.tolist())
        payload = {
            "schema_version": BUNDLE_REQUEST_SCHEMA, "protocol_version": BUNDLE_PROTOCOL,
            "request_id": str(uuid.uuid4()), "context_id": self.core.context_id, "bundle_version": self.bundle_version,
            "dimension": DIMENSION, "data_classification": DATA_CLASSIFICATION,
            "public_context_b64": encode_bytes(self.core.public_context),
            "encrypted_vector_b64": encode_bytes(encrypted.serialize()),
        }
        return payload, standardized

    def decrypt_logits(self, response: dict[str, Any], request: dict[str, Any]) -> np.ndarray:
        values = []
        for blob in validate_bundle_response(response, request):
            decrypted = ts.ckks_vector_from(self.core._context, blob).decrypt()
            if len(decrypted) != 1 or not math.isfinite(float(decrypted[0])):
                raise ValueError("DECRYPTION_FAILED: each head output must be one finite scalar")
            values.append(float(decrypted[0]))
        return np.array(values, dtype=np.float64)


def score_through_server(raw_embedding: np.ndarray, bundle_dir: Path, *, bundle_version: str) -> dict[str, Any]:
    """End-to-end: encrypt in this process, evaluate in a separate loopback process, decrypt here."""
    bundle = load_bundle(bundle_dir, version=bundle_version)
    client = BundleClient(bundle_version, bundle["mean"], bundle["scale"])
    request, standardized = client.build_request(raw_embedding)
    plaintext = bundle["weights"] @ standardized + bundle["biases"]   # benchmark-only reference
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ROOT / "src") + (os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else "")
    server = subprocess.Popen(
        [sys.executable, "-m", "helixguard.privacy.ckks_bundle_v2", "--serve", "--bundle-dir", str(bundle_dir),
         "--bundle-version", bundle_version], cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        startup = json.loads(server.stdout.readline())
        started = time.perf_counter()
        with socket.create_connection(("127.0.0.1", int(startup["port"])), timeout=120) as connection:
            send_message(connection, request)
            response, _ = receive_message(connection)
        loopback_ms = (time.perf_counter() - started) * 1000
        server.wait(timeout=60)
    finally:
        if server.poll() is None:
            server.kill()
    decrypted = client.decrypt_logits(response, request)
    error = np.abs(decrypted - plaintext)
    return {
        "bundle_version": bundle_version, "bundle_sha256": bundle["sha256"], "head_count": HEAD_COUNT,
        "max_abs_logit_error": float(error.max()), "mean_abs_logit_error": float(error.mean()),
        "decision_agreement_all_heads": bool(np.all((decrypted >= 0) == (plaintext >= 0))),
        "within_tolerance": bool(error.max() < TOLERANCE), "decrypted_logits": decrypted.tolist(),
        "plaintext_reference_logits": plaintext.tolist(), "server_secret_key_present": response["server_context_has_secret_key"],
        "server_decryption_attempt": response["server_decryption_attempt"],
        "server_encrypted_evaluation_ms": response["timing_ms"]["encrypted_evaluation"], "loopback_ms": loopback_ms,
    }


def serve_once(directory: Path, version: str) -> None:
    import socketserver

    bundle = load_bundle(directory, version=version)

    class Handler(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            payload: Any = None
            try:
                payload, _ = receive_message(self.request)
                response = evaluate_bundle_request(payload, bundle)
            except ProtocolError as exc:
                response = make_error_response(exc, payload)
            except Exception:
                response = make_error_response(ProtocolError("EVALUATION_FAILED", "server evaluation failed"), payload)
            send_message(self.request, response)

    with socketserver.TCPServer(("127.0.0.1", 0), Handler) as server:
        print(json.dumps({"status": "READY", "port": server.server_address[1], "bundle_version": version,
                          "process_id": os.getpid()}), flush=True)
        server.handle_request()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--bundle-version")
    args = parser.parse_args()
    if args.serve:
        serve_once(args.bundle_dir, args.bundle_version)
        return 0
    parser.error("use --serve")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
