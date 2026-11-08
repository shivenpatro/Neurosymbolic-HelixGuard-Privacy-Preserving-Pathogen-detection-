#!/usr/bin/env python3
"""Run the frozen HelixGuard academic capstone experiment.

This is the active capstone runner. It consumes only reproducible feature bundles derived from available
exact assemblies, preserves original train/validation roles, and rejects every
test record.  The final test cohort is evaluated by a separate one-time tool.
"""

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
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

from helixguard.training.logistic import TrainingError, fit_and_select, validate_config  # noqa: E402


CONFIG_SHA256 = "119a66915a0f38579dbe06c5a56bd6728562a6cc13433ce164af7f6e60ff21ea"
PROTOCOL = ROOT / "configs/CAPSTONE_EXPERIMENT_PROTOCOL_V1.md"
MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
RECORD_FIELDS = [
    "accession", "proposed_split", "source_label", "mapped_label",
    "archive_sha256", "sequence_sha256", "local_path",
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise TrainingError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"missing JSON artifact: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON artifact must be an object: {path}")
    return value


def read_records(path: Path) -> list[dict[str, str]]:
    require(path.is_file(), f"missing record artifact: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    require(reader.fieldnames == RECORD_FIELDS and all(None not in row for row in rows),
            "feature record schema mismatch")
    require(len({row["accession"] for row in rows}) == len(rows), "duplicate feature accession")
    require(all(row["proposed_split"] in {"train", "validation"} for row in rows),
            "test or unknown rows are prohibited during development fitting")
    return rows


def load_bundle(path: Path, *, expected_kind: str) -> tuple[np.ndarray, list[dict[str, str]], dict[str, Any]]:
    receipt = read_json(path / "receipt.json")
    records_path = path / "records.csv"
    features_path = path / "features.npy"
    require(receipt.get("schema_version") == "helixguard-capstone-feature-bundle-v1", "unsupported feature bundle")
    require(receipt.get("feature_kind") == expected_kind and receipt.get("scope") == "development",
            f"unexpected {expected_kind} bundle identity")
    require(receipt.get("manifest_sha256") == MANIFEST_SHA256, "feature bundle manifest mismatch")
    require(receipt.get("records_sha256") == digest(records_path), "feature record hash mismatch")
    require(receipt.get("features_sha256") == digest(features_path), "feature matrix hash mismatch")
    records = read_records(records_path)
    matrix = np.load(features_path, allow_pickle=False)
    require(matrix.dtype == np.float32 and matrix.ndim == 2 and matrix.shape[0] == len(records),
            "feature matrix shape or dtype mismatch")
    require(matrix.shape[1] == receipt.get("dimension") and np.isfinite(matrix).all(),
            "feature matrix content mismatch")
    require(receipt.get("record_count") == len(records), "feature receipt count mismatch")
    require(sum(row["proposed_split"] == "train" for row in records) >= 400,
            "fewer than 400 available training records")
    require(sum(row["proposed_split"] == "validation" for row in records) >= 100,
            "fewer than 100 available validation records")
    return matrix, records, receipt


def _sigmoid(value: np.ndarray) -> np.ndarray:
    clipped = np.clip(value.astype(np.float64), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def _jsonable(result: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in result.items() if key not in {"weight", "mean", "scale", "loss_history"}}


def save_model(output: Path, name: str, result: dict[str, Any], x_validation: np.ndarray,
               y_validation: np.ndarray, accessions: list[str]) -> dict[str, Any]:
    weights = output / f"{name}_weights.npy"
    normalization = output / f"{name}_normalization.npy"
    scores_path = output / f"{name}_validation_scores.npy"
    np.save(weights, np.concatenate((result["weight"].astype(np.float32),
                                     np.array([result["bias"]], dtype=np.float32))), allow_pickle=False)
    np.save(normalization, np.stack((result["mean"], result["scale"])).astype(np.float32), allow_pickle=False)
    standardized = ((x_validation - result["mean"]) / result["scale"]).astype(np.float32)
    scores = _sigmoid(standardized @ result["weight"] + result["bias"])
    np.save(scores_path, scores.astype(np.float64), allow_pickle=False)
    score_rows = [
        {"accession": accession, "label": int(label), "score": float(score)}
        for accession, label, score in zip(accessions, y_validation, scores, strict=True)
    ]
    score_json = output / f"{name}_validation_predictions.json"
    score_json.write_text(json.dumps(score_rows, indent=2) + "\n", encoding="utf-8")
    return {
        "weights": weights.name, "weights_sha256": digest(weights),
        "normalization": normalization.name, "normalization_sha256": digest(normalization),
        "validation_scores": scores_path.name, "validation_scores_sha256": digest(scores_path),
        "validation_predictions": score_json.name, "validation_predictions_sha256": digest(score_json),
        "selected": _jsonable(result),
    }


def run(config_path: Path, dnabert_path: Path, kmer_path: Path, output: Path) -> dict[str, Any]:
    require(PROTOCOL.is_file(), "frozen capstone protocol is missing")
    require(config_path.is_file() and digest(config_path) == CONFIG_SHA256,
            "training configuration differs from the predeclared protocol")
    require(not output.exists(), "output directory already exists")
    config = read_json(config_path)
    validate_config(config, real_run=True)
    dnabert_x, records, dnabert_receipt = load_bundle(dnabert_path, expected_kind="dnabert")
    kmer_x, kmer_records, kmer_receipt = load_bundle(kmer_path, expected_kind="kmer")
    identity = [(row["accession"], row["proposed_split"], row["source_label"], row["sequence_sha256"]) for row in records]
    kmer_identity = [(row["accession"], row["proposed_split"], row["source_label"], row["sequence_sha256"]) for row in kmer_records]
    require(identity == kmer_identity, "DNABERT-S and k-mer bundle populations differ")
    require(dnabert_receipt.get("acquisition_receipt_sha256") == kmer_receipt.get("acquisition_receipt_sha256"),
            "feature bundles were not derived from the same acquisition snapshot")
    labels = np.array([1 if row["source_label"] == "Pathogenic" else 0 for row in records], dtype=np.int64)
    train = np.array([row["proposed_split"] == "train" for row in records])
    require(len(np.unique(labels[train])) == len(np.unique(labels[~train])) == 2, "both splits must contain both classes")
    dnabert = fit_and_select(dnabert_x[train], labels[train], dnabert_x[~train], labels[~train], config, real_run=True)
    kmer = fit_and_select(kmer_x[train], labels[train], kmer_x[~train], labels[~train], config, real_run=True)

    output.mkdir(parents=True)
    validation_accessions = [row["accession"] for row in records if row["proposed_split"] == "validation"]
    dnabert_artifact = save_model(output, "dnabert_s_logistic", dnabert,
                                   dnabert_x[~train], labels[~train], validation_accessions)
    kmer_artifact = save_model(output, "kmer_logistic", kmer,
                               kmer_x[~train], labels[~train], validation_accessions)
    receipt = {
        "schema_version": "helixguard-capstone-training-receipt-v1",
        "experiment_id": config["experiment_id"],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED",
        "authorization_basis": "PROJECT_OWNER_EXPLICIT_CURRENT_CHAT_REQUEST_2026-11-08",
        "protocol_reference": str(PROTOCOL.relative_to(ROOT)).replace("\\", "/"),
        "protocol_sha256": digest(PROTOCOL),
        "configuration_sha256": CONFIG_SHA256,
        "manifest_sha256": MANIFEST_SHA256,
        "acquisition_receipt_sha256": dnabert_receipt["acquisition_receipt_sha256"],
        "population": {
            "train": int(np.sum(train)), "validation": int(np.sum(~train)), "test": 0,
            "train_positive": int(np.sum(labels[train] == 1)),
            "train_negative": int(np.sum(labels[train] == 0)),
            "validation_positive": int(np.sum(labels[~train] == 1)),
            "validation_negative": int(np.sum(labels[~train] == 0)),
        },
        "sealed_test_accessed": False,
        "dnabert_bundle": dnabert_receipt,
        "kmer_bundle": kmer_receipt,
        "dnabert_artifact": dnabert_artifact,
        "kmer_artifact": kmer_artifact,
        "limitations": [
            "Validation metrics are development evidence and are not final held-out performance.",
            "Unavailable or suppressed exact assemblies are excluded without accession substitution.",
            "The source labels are context-dependent PathogenFinder2 research labels.",
            "Independent sequence-homology separation has not yet been established.",
        ],
    }
    receipt_path = output / "training_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/capstone_training_v1.json")
    parser.add_argument("--dnabert-bundle", type=Path, default=ROOT / "data/features/capstone_v1/development_dnabert_s_w16")
    parser.add_argument("--kmer-bundle", type=Path, default=ROOT / "data/features/capstone_v1/development_kmer_k6")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/capstone_experiment_v1")
    args = parser.parse_args(argv)
    try:
        receipt = run(args.config, args.dnabert_bundle, args.kmer_bundle, args.output)
        print(json.dumps({
            "status": receipt["status"], "population": receipt["population"],
            "dnabert_validation": receipt["dnabert_artifact"]["selected"]["metrics"],
            "kmer_validation": receipt["kmer_artifact"]["selected"]["metrics"],
        }, indent=2, sort_keys=True))
        return 0
    except (TrainingError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
