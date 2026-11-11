#!/usr/bin/env python3
"""Run the validation-only v1 calibration infrastructure exercise.

This command intentionally accepts no test or temporal prediction path.  It
uses the immutable 191-record v1 validation predictions and cohort metadata,
then labels the result as a non-promoted baseline experiment.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.calibration import (  # noqa: E402
    CalibrationError,
    compare_calibrators_grouped_cv,
    probabilities_to_logits,
)


PREDICTIONS = ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_validation_predictions.json"
TRAINING_RECEIPT = ROOT / "outputs/capstone_experiment_v1/training_receipt.json"
MANIFEST = ROOT / "data/manifests/bacterial_capstone_experiment_manifest.csv"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _genus(scientific_name: str) -> str:
    pieces = scientific_name.strip().split()
    if not pieces:
        raise CalibrationError("scientific name is empty")
    return pieces[0]


def run(output: Path) -> dict[str, Any]:
    if output.exists():
        raise CalibrationError(f"refusing to overwrite calibration output: {output}")
    receipt = json.loads(TRAINING_RECEIPT.read_text(encoding="utf-8"))
    expected_hash = receipt["dnabert_artifact"]["validation_predictions_sha256"]
    if digest(PREDICTIONS) != expected_hash:
        raise CalibrationError("immutable v1 validation predictions failed hash verification")
    predictions = json.loads(PREDICTIONS.read_text(encoding="utf-8"))
    if not isinstance(predictions, list) or len(predictions) != 191:
        raise CalibrationError("expected exactly 191 v1 validation predictions")
    metadata: dict[str, dict[str, str]] = {}
    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["proposed_split"] == "validation":
                metadata[row["accession"]] = row
    accessions = [str(row["accession"]) for row in predictions]
    if len(set(accessions)) != len(accessions) or any(accession not in metadata for accession in accessions):
        raise CalibrationError("validation prediction identities do not match the frozen manifest")
    if any(metadata[accession]["proposed_split"] != "validation" for accession in accessions):
        raise CalibrationError("non-validation record entered calibration")
    labels = np.asarray([int(row["label"]) for row in predictions], dtype=np.int64)
    probabilities = np.asarray([float(row["score"]) for row in predictions], dtype=np.float64)
    genera = np.asarray([_genus(metadata[accession]["organism"]) for accession in accessions])
    result = compare_calibrators_grouped_cv(
        probabilities_to_logits(probabilities), labels, genera, folds=5, seed=20261109,
    )
    artifact = {
        "schema_version": "helixguard-baseline-calibration-experiment-v1",
        "experiment_status": "BASELINE_CALIBRATION_EXPERIMENT",
        "promotion_status": "NOT_PROMOTED_SMALL_SHIFTED_VALIDATION_COHORT",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "inputs": {
            "predictions": str(PREDICTIONS.relative_to(ROOT)).replace("\\", "/"),
            "predictions_sha256": digest(PREDICTIONS),
            "training_receipt_sha256": digest(TRAINING_RECEIPT),
            "manifest_sha256": digest(MANIFEST),
            "record_count": len(predictions),
            "positive_count": int(np.sum(labels == 1)),
            "negative_count": int(np.sum(labels == 0)),
            "unique_genus_count": int(np.unique(genera).size),
            "allowed_role": "validation",
            "test_accessed": False,
            "temporal_accessed": False,
        },
        "comparison": result,
        "limitations": [
            "The 191-record validation cohort is small and composition-shifted relative to held-out evaluation.",
            "This result exercises calibration infrastructure and does not promote a v1 calibrator.",
            "No test or temporal outcomes were used for fitting or selection.",
            "Calibration does not establish clinical validity.",
        ],
    }
    output.mkdir(parents=True)
    report = output / "calibration_report.json"
    report.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": "helixguard-artifact-hash-manifest-v1",
        "artifacts": [{"path": report.name, "sha256": digest(report)}],
    }
    (output / "artifact_hashes.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/calibration_baseline_v1")
    args = parser.parse_args(argv)
    try:
        result = run(args.output)
        print(json.dumps({
            "status": result["experiment_status"],
            "promotion_status": result["promotion_status"],
            "selected_method": result["comparison"]["selected_method"],
            "test_accessed": result["inputs"]["test_accessed"],
        }, indent=2, sort_keys=True))
        return 0
    except (CalibrationError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
