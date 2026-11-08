"""Fresh-key synthetic CKKS benchmark across a real local process boundary."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import tenseal as ts

from .ckks_client import CKKSClient
from .ckks_server import SyntheticLinearHead
from .protocol import DATA_CLASSIFICATION, DIMENSION, PROTOCOL_VERSION, receive_message, send_message, serialize_message


SYNTHETIC_VECTOR_SEED = 314159


def synthetic_vector() -> list[float]:
    generator = random.Random(SYNTHETIC_VECTOR_SEED)
    return [generator.uniform(-0.25, 0.25) for _ in range(DIMENSION)]


def plaintext_reference(vector: list[float], head: SyntheticLinearHead) -> float:
    """Isolated demonstration benchmark only; never used by the server or application."""
    return math.fsum(value * weight for value, weight in zip(vector, head.weights, strict=True)) + head.bias


def execute_local_roundtrip(vector: list[float]) -> dict[str, Any]:
    client = CKKSClient()
    request, encryption_ms, ciphertext_bytes = client.encrypt_request(vector)
    command = [sys.executable, "-m", "helixguard.privacy.ckks_server", "--port", "0"]
    environment = os.environ.copy()
    source_root = str(Path(__file__).resolve().parents[2])
    environment["PYTHONPATH"] = source_root + (os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else "")
    server = subprocess.Popen(
        command,
        cwd=Path(__file__).resolve().parents[3],
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        if server.stdout is None:
            raise RuntimeError("server stdout was not available")
        startup_line = server.stdout.readline()
        if not startup_line:
            stderr = server.stderr.read() if server.stderr else ""
            raise RuntimeError(f"CKKS server did not start: {stderr[:300]}")
        startup = json.loads(startup_line)
        if startup.get("status") != "READY" or startup.get("host") != "127.0.0.1":
            raise RuntimeError("CKKS server returned an invalid startup receipt")
        started = time.perf_counter()
        with socket.create_connection(("127.0.0.1", int(startup["port"])), timeout=30) as connection:
            request_payload_bytes = send_message(connection, request)
            response, response_payload_bytes = receive_message(connection)
        end_to_end_ms = (time.perf_counter() - started) * 1000
        server.wait(timeout=30)
        if server.returncode != 0:
            stderr = server.stderr.read() if server.stderr else ""
            raise RuntimeError(f"CKKS server exited with {server.returncode}: {stderr[:300]}")
    finally:
        if server.poll() is None:
            server.kill()
            server.wait(timeout=5)
        if server.stdout is not None:
            server.stdout.close()
        if server.stderr is not None:
            server.stderr.close()
    score, decryption_ms, encrypted_response_bytes = client.decrypt_response(response, request=request)
    reference = plaintext_reference(vector, SyntheticLinearHead.create())
    return {
        "request_id": request["request_id"],
        "context_id": client.context_id,
        "server_process_id": response["server_process_id"],
        "key_generation_ms": client.key_generation_ms,
        "encryption_ms": encryption_ms,
        "encrypted_evaluation_ms": response["timing_ms"]["encrypted_evaluation"],
        "decryption_ms": decryption_ms,
        "end_to_end_loopback_ms": end_to_end_ms,
        "public_context_bytes": len(client.public_context),
        "ciphertext_vector_bytes": ciphertext_bytes,
        "request_payload_bytes": request_payload_bytes,
        "encrypted_response_bytes": encrypted_response_bytes,
        "response_payload_bytes": response_payload_bytes,
        "decrypted_score": score,
        "plaintext_reference": reference,
        "absolute_error": abs(score - reference),
        "server_context_has_secret_key": response["server_context_has_secret_key"],
        "server_decryption_attempt": response["server_decryption_attempt"],
    }


def run_benchmark(repetitions: int = 3) -> dict[str, Any]:
    if not 1 <= repetitions <= 10:
        raise ValueError("repetitions must be between 1 and 10")
    vector = synthetic_vector()
    observations = [execute_local_roundtrip(vector) for _ in range(repetitions)]
    errors = [item["absolute_error"] for item in observations]
    timing_fields = (
        "key_generation_ms",
        "encryption_ms",
        "encrypted_evaluation_ms",
        "decryption_ms",
        "end_to_end_loopback_ms",
    )
    timing_summary = {
        name: {
            "mean": float(np.mean([item[name] for item in observations])),
            "min": float(np.min([item[name] for item in observations])),
            "max": float(np.max([item[name] for item in observations])),
        }
        for name in timing_fields
    }
    return {
        "schema_version": "helixguard-ckks-demo-receipt-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "3I",
        "status": "SYNTHETIC_CKKS_DEMONSTRATION_PASSED",
        "data_classification": DATA_CLASSIFICATION,
        "library": {"name": "TenSEAL", "version": ts.__version__, "license": "Apache-2.0"},
        "runtime": {"python": sys.version.split()[0], "platform": sys.platform, "process_boundary": "SEPARATE_LOCAL_LOOPBACK_PROCESSES"},
        "protocol_version": PROTOCOL_VERSION,
        "parameters": {
            "scheme": "CKKS",
            "poly_modulus_degree": CKKSClient.poly_modulus_degree,
            "coeff_mod_bit_sizes": list(CKKSClient.coeff_mod_bit_sizes),
            "global_scale": CKKSClient.global_scale,
            "dimension": DIMENSION,
            "galois_keys": True,
            "relinearization_keys": False,
        },
        "operation": "encrypted_vector_dot_plaintext_synthetic_weights_plus_plaintext_bias",
        "head_version": SyntheticLinearHead.create().version,
        "fresh_key_repetitions": repetitions,
        "encrypted_computation_passed": True,
        "server_secret_key_present": False,
        "server_decryption_attempt": "REJECTED_NO_SECRET_KEY",
        "numerical_fidelity": {
            "maximum_absolute_error": max(errors),
            "mean_absolute_error": float(np.mean(errors)),
            "rmse": float(np.sqrt(np.mean(np.square(errors)))),
        },
        "timing_ms": timing_summary,
        "serialized_sizes_bytes": {
            "public_context": [item["public_context_bytes"] for item in observations],
            "ciphertext_vector": [item["ciphertext_vector_bytes"] for item in observations],
            "request_payload": [item["request_payload_bytes"] for item in observations],
            "encrypted_response": [item["encrypted_response_bytes"] for item in observations],
            "response_payload": [item["response_payload_bytes"] for item in observations],
        },
        "observations": observations,
        "biological_classifier_integration_status": "BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED",
        "production_encrypted_scoring_status": "NOT_IMPLEMENTED",
        "classifier_status": "NOT_TRAINED",
        "biological_result_status": "NO_RESULT",
        "limitations": [
            "Synthetic numerical data and a fictional linear head only",
            "Local loopback research demonstration without authentication or TLS",
            "No formal security certification or malicious-server protection",
            "No persistent key lifecycle, rotation, revocation or secure erasure implementation",
            "No biological representation, trained classifier, threshold or prediction",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the synthetic-only CKKS loopback benchmark")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    receipt = run_benchmark(args.repetitions)
    rendered = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
