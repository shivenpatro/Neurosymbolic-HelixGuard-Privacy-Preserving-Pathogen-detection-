#!/usr/bin/env python3
"""Perform the one-time frozen HelixGuard partition-5 evaluation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.logistic import _bootstrap_intervals, metrics  # noqa: E402


TRAINING_CONFIG = ROOT / "configs/capstone_training_v1.json"
CONFIG_SHA256 = "119a66915a0f38579dbe06c5a56bd6728562a6cc13433ce164af7f6e60ff21ea"
RECORD_FIELDS = [
    "accession", "proposed_split", "source_label", "mapped_label",
    "archive_sha256", "sequence_sha256", "local_path",
]


class EvaluationError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise EvaluationError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"missing JSON artifact: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON artifact is not an object: {path}")
    return value


def load_bundle(path: Path, kind: str) -> tuple[np.ndarray, list[dict[str, str]], dict[str, Any]]:
    receipt = read_json(path / "receipt.json")
    records_path = path / "records.csv"
    matrix_path = path / "features.npy"
    require(receipt.get("schema_version") == "helixguard-capstone-feature-bundle-v1"
            and receipt.get("scope") == "test" and receipt.get("feature_kind") == kind,
            f"invalid {kind} test bundle")
    require(receipt.get("records_sha256") == digest(records_path)
            and receipt.get("features_sha256") == digest(matrix_path),
            f"{kind} test bundle hash mismatch")
    with records_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    require(reader.fieldnames == RECORD_FIELDS and rows and all(row["proposed_split"] == "test" for row in rows),
            f"{kind} test record schema or split mismatch")
    matrix = np.load(matrix_path, allow_pickle=False)
    require(matrix.dtype == np.float32 and matrix.ndim == 2 and len(matrix) == len(rows)
            and np.isfinite(matrix).all(), f"invalid {kind} test matrix")
    return matrix, rows, receipt


def evaluate_model(matrix: np.ndarray, labels: np.ndarray, training_dir: Path,
                   prefix: str, threshold: float, config: dict[str, Any]) -> tuple[dict[str, Any], np.ndarray]:
    weights = np.load(training_dir / f"{prefix}_weights.npy", allow_pickle=False)
    normalization = np.load(training_dir / f"{prefix}_normalization.npy", allow_pickle=False)
    require(weights.ndim == 1 and len(weights) == matrix.shape[1] + 1, f"{prefix} weight dimension mismatch")
    require(normalization.shape == (2, matrix.shape[1]), f"{prefix} normalization dimension mismatch")
    standardized = ((matrix - normalization[0]) / normalization[1]).astype(np.float32)
    logits = standardized @ weights[:-1] + weights[-1]
    scores = 1.0 / (1.0 + np.exp(-np.clip(logits.astype(np.float64), -40, 40)))
    result = metrics(labels, scores, threshold)
    result["confidence_intervals"] = _bootstrap_intervals(labels, scores, threshold, config)
    return result, scores


def run(training_dir: Path, dnabert_bundle: Path, kmer_bundle: Path, output: Path) -> dict[str, Any]:
    require(not output.exists(), "final evaluation output already exists; one-time evaluation will not overwrite")
    require(digest(TRAINING_CONFIG) == CONFIG_SHA256, "frozen training configuration identity mismatch")
    config = read_json(TRAINING_CONFIG)
    training = read_json(training_dir / "training_receipt.json")
    require(training.get("status") == "DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED"
            and training.get("sealed_test_accessed") is False, "development training receipt is not test-clean")
    dnabert_x, records, dnabert_receipt = load_bundle(dnabert_bundle, "dnabert")
    kmer_x, kmer_records, kmer_receipt = load_bundle(kmer_bundle, "kmer")
    identity = [(row["accession"], row["source_label"], row["sequence_sha256"]) for row in records]
    kmer_identity = [(row["accession"], row["source_label"], row["sequence_sha256"]) for row in kmer_records]
    require(identity == kmer_identity, "test feature populations differ")
    require(dnabert_receipt["acquisition_receipt_sha256"] == kmer_receipt["acquisition_receipt_sha256"]
            == training["acquisition_receipt_sha256"], "training/test acquisition snapshot mismatch")
    labels = np.array([1 if row["source_label"] == "Pathogenic" else 0 for row in records], dtype=np.int64)
    require(len(np.unique(labels)) == 2, "test cohort must contain both classes")
    dnabert_threshold = float(training["dnabert_artifact"]["selected"]["threshold"])
    kmer_threshold = float(training["kmer_artifact"]["selected"]["threshold"])
    dnabert_metrics, dnabert_scores = evaluate_model(
        dnabert_x, labels, training_dir, "dnabert_s_logistic", dnabert_threshold, config)
    kmer_metrics, kmer_scores = evaluate_model(
        kmer_x, labels, training_dir, "kmer_logistic", kmer_threshold, config)
    output.mkdir(parents=True)
    predictions = [
        {
            "accession": row["accession"], "source_label": row["source_label"],
            "label": int(label), "dnabert_score": float(dnabert_score),
            "dnabert_prediction": int(dnabert_score >= dnabert_threshold),
            "kmer_score": float(kmer_score), "kmer_prediction": int(kmer_score >= kmer_threshold),
        }
        for row, label, dnabert_score, kmer_score in zip(
            records, labels, dnabert_scores, kmer_scores, strict=True)
    ]
    predictions_path = output / "test_predictions.json"
    predictions_path.write_text(json.dumps(predictions, indent=2) + "\n", encoding="utf-8")
    result = {
        "schema_version": "helixguard-capstone-final-evaluation-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FINAL_TEST_EVALUATION_COMPLETE",
        "experiment_id": training["experiment_id"],
        "training_receipt_sha256": digest(training_dir / "training_receipt.json"),
        "configuration_sha256": CONFIG_SHA256,
        "test_population": len(records),
        "test_positive": int(np.sum(labels == 1)), "test_negative": int(np.sum(labels == 0)),
        "dnabert_threshold_frozen_from_validation": dnabert_threshold,
        "kmer_threshold_frozen_from_validation": kmer_threshold,
        "dnabert_test_metrics": dnabert_metrics,
        "kmer_test_metrics": kmer_metrics,
        "predictions_sha256": digest(predictions_path),
        "one_time_evaluation": True,
        "post_test_tuning_permitted": False,
        "limitations": training["limitations"],
    }
    receipt = output / "final_evaluation_receipt.json"
    receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-dir", type=Path, default=ROOT / "outputs/capstone_experiment_v1")
    parser.add_argument("--dnabert-bundle", type=Path, default=ROOT / "data/features/capstone_v1/test_dnabert_s_w16")
    parser.add_argument("--kmer-bundle", type=Path, default=ROOT / "data/features/capstone_v1/test_kmer_k6")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/capstone_final_evaluation_v1")
    args = parser.parse_args(argv)
    try:
        result = run(args.training_dir, args.dnabert_bundle, args.kmer_bundle, args.output)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (EvaluationError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
