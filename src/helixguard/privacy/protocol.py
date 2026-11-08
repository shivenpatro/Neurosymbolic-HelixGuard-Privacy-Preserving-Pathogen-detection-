"""Versioned, fail-closed wire protocol for HelixGuard CKKS linear scoring."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import socket
import struct
import uuid
from typing import Any


PROTOCOL_VERSION = "helixguard-ckks-synthetic-v1"
CAPSTONE_PROTOCOL_VERSION = "helixguard-ckks-capstone-v1"
REQUEST_SCHEMA = "helixguard-ckks-request-v1"
RESPONSE_SCHEMA = "helixguard-ckks-response-v1"
DATA_CLASSIFICATION = "SYNTHETIC_TEST_DATA"
CAPSTONE_DATA_CLASSIFICATION = "BIOLOGICAL_DNABERT_S_REPRESENTATION"
DIMENSION = 768
HEAD_VERSION = "synthetic-linear-head-v1"
MAX_MESSAGE_BYTES = 64 * 1024 * 1024
MAX_CONTEXT_BYTES = 48 * 1024 * 1024
MAX_CIPHERTEXT_BYTES = 4 * 1024 * 1024
HEX_256 = re.compile(r"^[0-9a-f]{64}$")

REQUEST_KEYS = {
    "schema_version",
    "protocol_version",
    "request_id",
    "context_id",
    "head_version",
    "dimension",
    "data_classification",
    "public_context_b64",
    "encrypted_vector_b64",
}

RESPONSE_KEYS = {
    "schema_version",
    "protocol_version",
    "request_id",
    "context_id",
    "head_version",
    "dimension",
    "data_classification",
    "execution_status",
    "encrypted_score_b64",
    "timing_ms",
    "server_context_has_secret_key",
    "server_decryption_attempt",
    "server_process_id",
    "error",
}


class ProtocolError(ValueError):
    """A public, structured protocol validation failure."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.public_message = message


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_bytes(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def decode_bytes(value: Any, *, field: str, maximum: int) -> bytes:
    if not isinstance(value, str) or not value:
        raise ProtocolError("INVALID_PAYLOAD", f"{field} must be a non-empty base64 string")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ProtocolError("INVALID_PAYLOAD", f"{field} is not valid base64") from exc
    if len(decoded) > maximum:
        raise ProtocolError("PAYLOAD_TOO_LARGE", f"{field} exceeds its size limit")
    return decoded


def _validate_identity_fields(
    payload: dict[str, Any], *, expected_head_version: str, expected_data_classification: str
) -> None:
    try:
        uuid.UUID(str(payload["request_id"]))
    except (KeyError, ValueError, AttributeError) as exc:
        raise ProtocolError("INVALID_REQUEST_ID", "request_id must be a UUID") from exc
    context_id = payload.get("context_id")
    if not isinstance(context_id, str) or HEX_256.fullmatch(context_id) is None:
        raise ProtocolError("INVALID_CONTEXT_ID", "context_id must be a lowercase SHA-256 digest")
    if payload.get("head_version") != expected_head_version:
        raise ProtocolError("HEAD_IDENTITY_MISMATCH", "unsupported classifier-head version")
    if payload.get("dimension") != DIMENSION:
        raise ProtocolError("DIMENSION_MISMATCH", f"dimension must be exactly {DIMENSION}")
    if payload.get("data_classification") != expected_data_classification:
        raise ProtocolError("DATA_CLASSIFICATION_MISMATCH", "request data classification is not permitted")


def validate_request(
    payload: Any, *, expected_protocol_version: str = PROTOCOL_VERSION,
    expected_head_version: str = HEAD_VERSION,
    expected_data_classification: str = DATA_CLASSIFICATION,
) -> tuple[bytes, bytes]:
    if not isinstance(payload, dict) or set(payload) != REQUEST_KEYS:
        raise ProtocolError("INVALID_REQUEST_SCHEMA", "request fields do not match the fixed schema")
    if payload.get("schema_version") != REQUEST_SCHEMA or payload.get("protocol_version") != expected_protocol_version:
        raise ProtocolError("PROTOCOL_VERSION_MISMATCH", "unsupported request protocol or schema")
    _validate_identity_fields(
        payload,
        expected_head_version=expected_head_version,
        expected_data_classification=expected_data_classification,
    )
    public_context = decode_bytes(payload["public_context_b64"], field="public_context_b64", maximum=MAX_CONTEXT_BYTES)
    encrypted_vector = decode_bytes(payload["encrypted_vector_b64"], field="encrypted_vector_b64", maximum=MAX_CIPHERTEXT_BYTES)
    if sha256_hex(public_context) != payload["context_id"]:
        raise ProtocolError("CONTEXT_ID_MISMATCH", "public context does not match context_id")
    return public_context, encrypted_vector


def validate_response(payload: Any, *, expected: dict[str, Any]) -> bytes:
    if not isinstance(payload, dict) or set(payload) != RESPONSE_KEYS:
        raise ProtocolError("INVALID_RESPONSE_SCHEMA", "response fields do not match the fixed schema")
    if payload.get("schema_version") != RESPONSE_SCHEMA or payload.get("protocol_version") != expected.get("protocol_version"):
        raise ProtocolError("PROTOCOL_VERSION_MISMATCH", "unsupported response protocol or schema")
    if payload.get("execution_status") != "ENCRYPTED_RESULT_AVAILABLE":
        error = payload.get("error") or {}
        raise ProtocolError(str(error.get("code", "EVALUATION_FAILED")), str(error.get("message", "encrypted evaluation failed")))
    for key in ("request_id", "context_id", "head_version", "dimension", "data_classification"):
        if payload.get(key) != expected.get(key):
            raise ProtocolError("RESPONSE_IDENTITY_MISMATCH", f"response {key} does not match the request")
    if payload.get("server_context_has_secret_key") is not False:
        raise ProtocolError("SERVER_CONTEXT_CONTAINS_SECRET_KEY", "server reported a secret-bearing context")
    if payload.get("server_decryption_attempt") != "REJECTED_NO_SECRET_KEY":
        raise ProtocolError("SERVER_DECRYPTION_BOUNDARY_FAILED", "server decryption boundary was not verified")
    if payload.get("error") is not None:
        raise ProtocolError("INVALID_RESPONSE_SCHEMA", "successful response must not contain an error")
    timing = payload.get("timing_ms")
    if not isinstance(timing, dict) or not isinstance(timing.get("encrypted_evaluation"), (int, float)):
        raise ProtocolError("INVALID_RESPONSE_SCHEMA", "response timing metadata is invalid")
    return decode_bytes(payload["encrypted_score_b64"], field="encrypted_score_b64", maximum=MAX_CIPHERTEXT_BYTES)


def make_error_response(error: ProtocolError, request: Any = None) -> dict[str, Any]:
    source = request if isinstance(request, dict) else {}
    return {
        "schema_version": RESPONSE_SCHEMA,
        "protocol_version": source.get("protocol_version", PROTOCOL_VERSION),
        "request_id": source.get("request_id"),
        "context_id": source.get("context_id"),
        "head_version": source.get("head_version"),
        "dimension": source.get("dimension"),
        "data_classification": source.get("data_classification", DATA_CLASSIFICATION),
        "execution_status": "ERROR",
        "encrypted_score_b64": None,
        "timing_ms": {},
        "server_context_has_secret_key": None,
        "server_decryption_attempt": "NOT_PERFORMED",
        "server_process_id": None,
        "error": {"code": error.code, "message": error.public_message},
    }


def serialize_message(payload: dict[str, Any]) -> bytes:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_MESSAGE_BYTES:
        raise ProtocolError("PAYLOAD_TOO_LARGE", "serialized message exceeds the protocol limit")
    return encoded


def send_message(sock: socket.socket, payload: dict[str, Any]) -> int:
    encoded = serialize_message(payload)
    sock.sendall(struct.pack("!Q", len(encoded)) + encoded)
    return len(encoded)


def _receive_exact(sock: socket.socket, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        chunk = sock.recv(min(remaining, 1024 * 1024))
        if not chunk:
            raise ProtocolError("TRUNCATED_MESSAGE", "connection closed before the message completed")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def receive_message(sock: socket.socket) -> tuple[dict[str, Any], int]:
    header = _receive_exact(sock, 8)
    (size,) = struct.unpack("!Q", header)
    if size <= 0 or size > MAX_MESSAGE_BYTES:
        raise ProtocolError("PAYLOAD_TOO_LARGE", "invalid framed message size")
    encoded = _receive_exact(sock, size)
    try:
        payload = json.loads(encoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("INVALID_JSON", "message is not valid UTF-8 JSON") from exc
    if not isinstance(payload, dict):
        raise ProtocolError("INVALID_JSON", "message root must be an object")
    return payload, size
