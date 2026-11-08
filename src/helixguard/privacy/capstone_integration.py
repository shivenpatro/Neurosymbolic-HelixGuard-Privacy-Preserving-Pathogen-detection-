"""Actual fitted-head CKKS integration over one development representation."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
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
from .protocol import (
    CAPSTONE_DATA_CLASSIFICATION,
    CAPSTONE_PROTOCOL_VERSION,
    receive_message,
    send_message,
)


ROOT = Path(__file__).resolve().parents[3]
HEAD_VERSION = "capstone-dnabert-s-logistic-v1"
TRAINING_DIR = ROOT / "outputs/capstone_experiment_v1"
FEATURE_DIR = ROOT / "data/features/capstone_v1/development_dnabert_s_w16"
OUTPUT = ROOT / "data/reports/capstone_ckks_integration_receipt.json"


class IntegrationError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise IntegrationError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"missing artifact: {path.relative_to(ROOT)}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON root must be an object: {path.relative_to(ROOT)}")
    return value


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, value))))


def fitted_artifacts() -> dict[str, Any]:
    """Load and integrity-check the immutable fitted head and normalizer."""
    training_path = TRAINING_DIR / "training_receipt.json"
    training = read_json(training_path)
    require(training.get("status") == "DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED",
            "training receipt is not development-clean")
    weights_path = TRAINING_DIR / "dnabert_s_logistic_weights.npy"
    normalization_path = TRAINING_DIR / "dnabert_s_logistic_normalization.npy"
    artifact = training["dnabert_artifact"]
    require(digest(weights_path) == artifact["weights_sha256"], "head artifact hash mismatch")
    require(digest(normalization_path) == artifact["normalization_sha256"],
            "normalization artifact hash mismatch")
    head = np.load(weights_path, allow_pickle=False)
    normalization = np.load(normalization_path, allow_pickle=False)
    require(normalization.shape == (2, 768) and head.shape == (769,)
            and np.isfinite(normalization).all() and np.isfinite(head).all(),
            "fitted scoring artifacts have invalid dimensions or values")
    return {
        "training_path": training_path,
        "training": training,
        "weights_path": weights_path,
        "normalization_path": normalization_path,
        "artifact": artifact,
        "head": head,
        "normalization": normalization,
    }


def score_feature_vector(
    vector: np.ndarray,
    *,
    record_id: str,
    accession: str | None = None,
) -> dict[str, Any]:
    """Evaluate any frozen v1 raw feature vector through the genuine CKKS service.

    Normalization and key custody remain client-side.  The separate loopback
    process receives only the public/evaluation context and ciphertext.
    """
    raw = np.asarray(vector, dtype=np.float32)
    require(raw.shape == (768,) and np.isfinite(raw).all(),
            "feature vector must contain exactly 768 finite float32 values")
    loaded = fitted_artifacts()
    normalization = loaded["normalization"]
    head = loaded["head"]
    artifact = loaded["artifact"]
    standardized = ((raw - normalization[0]) / normalization[1]).astype(np.float64)
    require(np.isfinite(standardized).all(), "standardized representation contains non-finite values")
    plaintext_logit = float(standardized @ head[:-1].astype(np.float64) + float(head[-1]))
    client = CKKSClient()
    request, encryption_ms, ciphertext_bytes = client.encrypt_request(
        standardized.tolist(), protocol_version=CAPSTONE_PROTOCOL_VERSION,
        head_version=HEAD_VERSION, data_classification=CAPSTONE_DATA_CLASSIFICATION,
    )
    command = [
        sys.executable, "-m", "helixguard.privacy.ckks_server", "--port", "0",
        "--head-artifact", str(loaded["weights_path"]), "--head-version", HEAD_VERSION,
        "--protocol-version", CAPSTONE_PROTOCOL_VERSION,
        "--data-classification", CAPSTONE_DATA_CLASSIFICATION,
    ]
    environment = os.environ.copy()
    source_root = str(ROOT / "src")
    environment["PYTHONPATH"] = source_root + (
        os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else ""
    )
    server = subprocess.Popen(
        command, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    request_bytes = response_bytes = 0
    response: dict[str, Any]
    loopback_ms = 0.0
    try:
        require(server.stdout is not None, "server stdout unavailable")
        startup_line = server.stdout.readline()
        if not startup_line:
            stderr = server.stderr.read() if server.stderr else ""
            raise IntegrationError(f"CKKS server did not start: {stderr[:300]}")
        startup = json.loads(startup_line)
        require(startup.get("status") == "READY" and startup.get("head_version") == HEAD_VERSION
                and startup.get("protocol_version") == CAPSTONE_PROTOCOL_VERSION,
                "CKKS server identity mismatch")
        started = time.perf_counter()
        with socket.create_connection(("127.0.0.1", int(startup["port"])), timeout=30) as connection:
            request_bytes = send_message(connection, request)
            response, response_bytes = receive_message(connection)
        loopback_ms = (time.perf_counter() - started) * 1000
        server.wait(timeout=30)
        if server.returncode != 0:
            stderr = server.stderr.read() if server.stderr else ""
            raise IntegrationError(f"CKKS server failed: {stderr[:300]}")
    finally:
        if server.poll() is None:
            server.kill()
            server.wait(timeout=5)
        if server.stdout is not None:
            server.stdout.close()
        if server.stderr is not None:
            server.stderr.close()
    decrypted_logit, decryption_ms, encrypted_response_bytes = client.decrypt_response(response, request=request)
    absolute_error = abs(decrypted_logit - plaintext_logit)
    require(absolute_error < 1e-3, f"CKKS fidelity exceeded tolerance: {absolute_error}")
    threshold = float(artifact["selected"]["threshold"])
    plain_probability = _sigmoid(plaintext_logit)
    encrypted_probability = _sigmoid(decrypted_logit)
    receipt = {
        "schema_version": "helixguard-capstone-ckks-vector-score-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED",
        "record": {"record_id": record_id, "accession": accession},
        "protocol_version": CAPSTONE_PROTOCOL_VERSION,
        "parameter_id": "ckks-p8192-b60-40-40-60-scale2p40-v1",
        "head_version": HEAD_VERSION,
        "head_sha256": digest(loaded["weights_path"]),
        "normalization_sha256": digest(loaded["normalization_path"]),
        "raw_vector_sha256": hashlib.sha256(raw.astype("<f4").tobytes()).hexdigest(),
        "standardized_vector_sha256": hashlib.sha256(standardized.astype("<f8").tobytes()).hexdigest(),
        "dimension": 768,
        "plaintext_logit": plaintext_logit,
        "ckks_decrypted_logit": decrypted_logit,
        "absolute_error": absolute_error,
        "plaintext_probability": plain_probability,
        "ckks_probability": encrypted_probability,
        "threshold": threshold,
        "prediction_agreement": (plain_probability >= threshold) == (encrypted_probability >= threshold),
        "process_boundary": "SEPARATE_LOCAL_LOOPBACK_PROCESSES",
        "server_process_id": response["server_process_id"],
        "client_process_id": os.getpid(),
        "server_secret_key_present": response["server_context_has_secret_key"],
        "server_decryption_attempt": response["server_decryption_attempt"],
        "timing_ms": {
            "key_generation": client.key_generation_ms, "encryption": encryption_ms,
            "encrypted_evaluation": response["timing_ms"]["encrypted_evaluation"],
            "decryption": decryption_ms, "end_to_end_loopback": loopback_ms,
        },
        "serialized_sizes_bytes": {
            "public_context": len(client.public_context), "ciphertext_vector": ciphertext_bytes,
            "request_payload": request_bytes, "encrypted_response": encrypted_response_bytes,
            "response_payload": response_bytes,
        },
        "plaintext_sequence_sent_to_server": False,
        "plaintext_embedding_sent_to_server": False,
        "secret_key_sent_to_server": False,
        "secret_or_raw_vector_persisted": False,
    }
    return {
        "raw_probability": encrypted_probability,
        "threshold": threshold,
        "head_version": HEAD_VERSION,
        "head_sha256": receipt["head_sha256"],
        "parameter_id": receipt["parameter_id"],
        "prediction_agreement": receipt["prediction_agreement"],
        "receipt": receipt,
    }


def run(*, accession: str | None = None) -> dict[str, Any]:
    """Score one development representation through the genuine CKKS path.

    When ``accession`` is omitted, the historical validation demonstration is
    preserved. A named accession may be selected only from the development
    feature bundle; the sealed test bundle is never opened here.
    """
    training_path = TRAINING_DIR / "training_receipt.json"
    training = read_json(training_path)
    feature_receipt = read_json(FEATURE_DIR / "receipt.json")
    require(training.get("status") == "DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED",
            "training receipt is not development-clean")
    require(feature_receipt.get("scope") == "development" and
            feature_receipt.get("feature_kind") == "dnabert", "unexpected feature bundle")
    weights_path = TRAINING_DIR / "dnabert_s_logistic_weights.npy"
    normalization_path = TRAINING_DIR / "dnabert_s_logistic_normalization.npy"
    artifact = training["dnabert_artifact"]
    require(digest(weights_path) == artifact["weights_sha256"], "head artifact hash mismatch")
    require(digest(normalization_path) == artifact["normalization_sha256"],
            "normalization artifact hash mismatch")
    records_path = FEATURE_DIR / "records.csv"
    features_path = FEATURE_DIR / "features.npy"
    require(digest(records_path) == feature_receipt["records_sha256"], "record hash mismatch")
    require(digest(features_path) == feature_receipt["features_sha256"], "feature hash mismatch")
    with records_path.open("r", encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    if accession is None:
        index = next((i for i, row in enumerate(records) if row["proposed_split"] == "validation"), None)
        require(index is not None, "development bundle has no validation record")
    else:
        matches = [i for i, row in enumerate(records) if row["accession"] == accession]
        require(len(matches) == 1, f"development bundle must contain exactly one {accession} record")
        index = matches[0]
    matrix = np.load(features_path, allow_pickle=False)
    normalization = np.load(normalization_path, allow_pickle=False)
    head = np.load(weights_path, allow_pickle=False)
    require(matrix.shape == (len(records), 768) and normalization.shape == (2, 768)
            and head.shape == (769,), "artifact dimension mismatch")
    standardized = ((matrix[index] - normalization[0]) / normalization[1]).astype(np.float64)
    require(np.isfinite(standardized).all(), "standardized representation contains non-finite values")
    plaintext_logit = float(standardized @ head[:-1].astype(np.float64) + float(head[-1]))

    client = CKKSClient()
    request, encryption_ms, ciphertext_bytes = client.encrypt_request(
        standardized.tolist(), protocol_version=CAPSTONE_PROTOCOL_VERSION,
        head_version=HEAD_VERSION, data_classification=CAPSTONE_DATA_CLASSIFICATION,
    )
    command = [
        sys.executable, "-m", "helixguard.privacy.ckks_server", "--port", "0",
        "--head-artifact", str(weights_path), "--head-version", HEAD_VERSION,
        "--protocol-version", CAPSTONE_PROTOCOL_VERSION,
        "--data-classification", CAPSTONE_DATA_CLASSIFICATION,
    ]
    environment = os.environ.copy()
    source_root = str(ROOT / "src")
    environment["PYTHONPATH"] = source_root + (
        os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else ""
    )
    server = subprocess.Popen(
        command, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        require(server.stdout is not None, "server stdout unavailable")
        startup_line = server.stdout.readline()
        if not startup_line:
            stderr = server.stderr.read() if server.stderr else ""
            raise IntegrationError(f"CKKS server did not start: {stderr[:300]}")
        startup = json.loads(startup_line)
        require(startup.get("status") == "READY" and startup.get("head_version") == HEAD_VERSION
                and startup.get("protocol_version") == CAPSTONE_PROTOCOL_VERSION,
                "CKKS server identity mismatch")
        started = time.perf_counter()
        with socket.create_connection(("127.0.0.1", int(startup["port"])), timeout=30) as connection:
            request_bytes = send_message(connection, request)
            response, response_bytes = receive_message(connection)
        loopback_ms = (time.perf_counter() - started) * 1000
        server.wait(timeout=30)
        if server.returncode != 0:
            stderr = server.stderr.read() if server.stderr else ""
            raise IntegrationError(f"CKKS server failed: {stderr[:300]}")
    finally:
        if server.poll() is None:
            server.kill()
            server.wait(timeout=5)
        if server.stdout is not None:
            server.stdout.close()
        if server.stderr is not None:
            server.stderr.close()
    decrypted_logit, decryption_ms, encrypted_response_bytes = client.decrypt_response(
        response, request=request)
    absolute_error = abs(decrypted_logit - plaintext_logit)
    require(absolute_error < 1e-3, f"CKKS fidelity exceeded tolerance: {absolute_error}")
    record = records[index]
    require(record["proposed_split"] in {"train", "validation"},
            "capstone CKKS integration cannot access a test record")
    receipt = {
        "schema_version": "helixguard-capstone-ckks-integration-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED",
        "data_classification": CAPSTONE_DATA_CLASSIFICATION,
        "protocol_version": CAPSTONE_PROTOCOL_VERSION,
        "head_version": HEAD_VERSION,
        "record": {
            "accession": record["accession"], "split": record["proposed_split"],
            "source_label": record["source_label"], "mapped_label": record.get("mapped_label"),
            "test_record": False,
            "training_member": record["proposed_split"] == "train",
        },
        "artifact_identity": {
            "training_receipt_sha256": digest(training_path),
            "head_sha256": digest(weights_path),
            "normalization_sha256": digest(normalization_path),
            "feature_matrix_sha256": digest(features_path),
            "standardized_vector_sha256": hashlib.sha256(standardized.astype("<f8").tobytes()).hexdigest(),
            "encoder_revision": feature_receipt["settings"]["encoder_revision"],
        },
        "operation": "encrypted_standardized_dnabert_vector_dot_fitted_plaintext_head_plus_bias",
        "dimension": 768,
        "plaintext_logit": plaintext_logit,
        "ckks_decrypted_logit": decrypted_logit,
        "absolute_error": absolute_error,
        "plaintext_probability": _sigmoid(plaintext_logit),
        "ckks_probability": _sigmoid(decrypted_logit),
        "threshold": float(artifact["selected"]["threshold"]),
        "prediction_agreement": (_sigmoid(plaintext_logit) >= artifact["selected"]["threshold"]) ==
                                (_sigmoid(decrypted_logit) >= artifact["selected"]["threshold"]),
        "process_boundary": "SEPARATE_LOCAL_LOOPBACK_PROCESSES",
        "server_process_id": response["server_process_id"],
        "client_process_id": os.getpid(),
        "server_secret_key_present": response["server_context_has_secret_key"],
        "server_decryption_attempt": response["server_decryption_attempt"],
        "timing_ms": {
            "key_generation": client.key_generation_ms, "encryption": encryption_ms,
            "encrypted_evaluation": response["timing_ms"]["encrypted_evaluation"],
            "decryption": decryption_ms, "end_to_end_loopback": loopback_ms,
        },
        "serialized_sizes_bytes": {
            "public_context": len(client.public_context), "ciphertext_vector": ciphertext_bytes,
            "request_payload": request_bytes, "encrypted_response": encrypted_response_bytes,
            "response_payload": response_bytes,
        },
        "secret_or_raw_vector_persisted": False,
        "sealed_test_accessed": False,
        "limitations": [
            "Research integration over one precomputed development representation, not a clinical service",
            "DNABERT feature extraction and train-derived standardization occur on the client before encryption",
            "The fitted linear head is plaintext on the evaluation server; the representation and result remain encrypted in transit/evaluation",
            "Local loopback demonstration without authentication, TLS or production key lifecycle",
            "No raw sequence, representation vector, ciphertext or secret key is persisted in the receipt",
        ],
        "library": {"name": "TenSEAL", "version": ts.__version__},
    }
    if record["proposed_split"] == "train":
        receipt["limitations"].insert(
            1,
            "This accession is a training-set member and is an architecture demonstration only, not performance evidence",
        )
    return receipt


def main() -> int:
    try:
        receipt = run()
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0
    except (IntegrationError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

