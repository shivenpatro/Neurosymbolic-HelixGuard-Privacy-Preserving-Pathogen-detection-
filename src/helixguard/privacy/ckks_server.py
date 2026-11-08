"""Public-context-only CKKS evaluator and one-shot local-loopback server."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import socketserver
import time
from dataclasses import dataclass
from typing import Any

import tenseal as ts
import numpy as np

from .protocol import (
    DATA_CLASSIFICATION,
    DIMENSION,
    HEAD_VERSION,
    PROTOCOL_VERSION,
    RESPONSE_SCHEMA,
    ProtocolError,
    encode_bytes,
    make_error_response,
    receive_message,
    send_message,
    validate_request,
)


SYNTHETIC_HEAD_SEED = 20261107


@dataclass(frozen=True)
class SyntheticLinearHead:
    version: str
    weights: tuple[float, ...]
    bias: float

    @classmethod
    def create(cls) -> "SyntheticLinearHead":
        generator = random.Random(SYNTHETIC_HEAD_SEED)
        weights = tuple(generator.uniform(-0.08, 0.08) for _ in range(DIMENSION))
        return cls(version=HEAD_VERSION, weights=weights, bias=0.03125)


def evaluate_encrypted_request(
    payload: dict[str, Any], *, head: SyntheticLinearHead | None = None,
    expected_protocol_version: str = PROTOCOL_VERSION,
    expected_data_classification: str = DATA_CLASSIFICATION,
) -> dict[str, Any]:
    selected_head = head or SyntheticLinearHead.create()
    public_context_bytes, ciphertext_bytes = validate_request(
        payload,
        expected_protocol_version=expected_protocol_version,
        expected_head_version=selected_head.version,
        expected_data_classification=expected_data_classification,
    )
    if len(selected_head.weights) != DIMENSION or not math.isfinite(selected_head.bias):
        raise ProtocolError("HEAD_IDENTITY_MISMATCH", "server head does not match the request")
    try:
        public_context = ts.context_from(public_context_bytes)
    except Exception as exc:
        raise ProtocolError("INVALID_PUBLIC_CONTEXT", "public context could not be deserialized") from exc
    if public_context.has_secret_key():
        raise ProtocolError("SERVER_CONTEXT_CONTAINS_SECRET_KEY", "server context unexpectedly contains a secret key")
    if not public_context.has_public_key() or not public_context.has_galois_keys():
        raise ProtocolError("MISSING_EVALUATION_KEYS", "server context lacks required public/evaluation keys")
    try:
        encrypted_vector = ts.ckks_vector_from(public_context, ciphertext_bytes)
    except Exception as exc:
        raise ProtocolError("INVALID_CIPHERTEXT", "encrypted vector could not be deserialized") from exc
    if encrypted_vector.size() != DIMENSION:
        raise ProtocolError("DIMENSION_MISMATCH", "ciphertext packed dimension does not match the declared dimension")
    try:
        encrypted_vector.decrypt()
    except Exception:
        decryption_attempt = "REJECTED_NO_SECRET_KEY"
    else:
        raise ProtocolError("SERVER_DECRYPTION_BOUNDARY_FAILED", "server context unexpectedly decrypted the request")
    started = time.perf_counter()
    try:
        encrypted_score = encrypted_vector.dot(list(selected_head.weights)) + selected_head.bias
        serialized_score = encrypted_score.serialize()
    except Exception as exc:
        raise ProtocolError("EVALUATION_FAILED", "encrypted linear evaluation failed") from exc
    evaluation_ms = (time.perf_counter() - started) * 1000
    return {
        "schema_version": RESPONSE_SCHEMA,
        "protocol_version": payload["protocol_version"],
        "request_id": payload["request_id"],
        "context_id": payload["context_id"],
        "head_version": selected_head.version,
        "dimension": DIMENSION,
        "data_classification": payload["data_classification"],
        "execution_status": "ENCRYPTED_RESULT_AVAILABLE",
        "encrypted_score_b64": encode_bytes(serialized_score),
        "timing_ms": {"encrypted_evaluation": evaluation_ms},
        "server_context_has_secret_key": False,
        "server_decryption_attempt": decryption_attempt,
        "server_process_id": os.getpid(),
        "error": None,
    }


class _OneShotHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        payload: Any = None
        try:
            payload, _ = receive_message(self.request)
            response = evaluate_encrypted_request(
                payload,
                head=self.server.head,
                expected_protocol_version=self.server.protocol_version,
                expected_data_classification=self.server.data_classification,
            )
        except ProtocolError as exc:
            response = make_error_response(exc, payload)
        except Exception:
            response = make_error_response(ProtocolError("EVALUATION_FAILED", "server evaluation failed"), payload)
        send_message(self.request, response)


class _LoopbackServer(socketserver.TCPServer):
    allow_reuse_address = False

    def __init__(self, address: tuple[str, int], *, head: SyntheticLinearHead,
                 protocol_version: str, data_classification: str) -> None:
        self.head = head
        self.protocol_version = protocol_version
        self.data_classification = data_classification
        super().__init__(address, _OneShotHandler)


def serve_once(
    port: int, *, head: SyntheticLinearHead | None = None,
    protocol_version: str = PROTOCOL_VERSION,
    data_classification: str = DATA_CLASSIFICATION,
) -> None:
    selected_head = head or SyntheticLinearHead.create()
    with _LoopbackServer(
        ("127.0.0.1", port), head=selected_head,
        protocol_version=protocol_version, data_classification=data_classification,
    ) as server:
        startup = {
            "status": "READY",
            "host": "127.0.0.1",
            "port": server.server_address[1],
            "process_id": os.getpid(),
            "protocol_version": protocol_version,
            "head_version": selected_head.version,
            "data_classification": data_classification,
        }
        print(json.dumps(startup, sort_keys=True), flush=True)
        server.handle_request()


def main() -> int:
    parser = argparse.ArgumentParser(description="One-shot CKKS loopback linear evaluator")
    parser.add_argument("--port", type=int, default=0, help="loopback port; zero selects an ephemeral port")
    parser.add_argument("--head-artifact", type=str)
    parser.add_argument("--head-version", default=HEAD_VERSION)
    parser.add_argument("--protocol-version", default=PROTOCOL_VERSION)
    parser.add_argument("--data-classification", default=DATA_CLASSIFICATION)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    head = None
    if args.head_artifact:
        try:
            values = np.load(args.head_artifact, allow_pickle=False)
        except (OSError, ValueError) as exc:
            parser.error(f"cannot load head artifact: {exc}")
        if values.ndim != 1 or len(values) != DIMENSION + 1 or not np.isfinite(values).all():
            parser.error(f"head artifact must contain exactly {DIMENSION + 1} finite values")
        if args.head_version == HEAD_VERSION or args.protocol_version == PROTOCOL_VERSION:
            parser.error("a non-synthetic head requires explicit head and protocol versions")
        head = SyntheticLinearHead(
            version=args.head_version,
            weights=tuple(float(value) for value in values[:-1]),
            bias=float(values[-1]),
        )
    serve_once(
        args.port, head=head, protocol_version=args.protocol_version,
        data_classification=args.data_classification,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
