#!/usr/bin/env python3
"""One-time evaluation of immutable v1 on the frozen temporal cohort."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis.pipeline import FrozenDNABERTEncoder, frozen_windows  # noqa: E402
from helixguard.biological.fasta import parse_fasta  # noqa: E402
from helixguard.privacy.capstone_integration import fitted_artifacts  # noqa: E402
from helixguard.training.logistic import metrics  # noqa: E402


MANIFEST = ROOT / "data/manifests/bacterial_temporal_evaluation_v1.csv"
FREEZE = ROOT / "data/reports/temporal_cohort_freeze_v1.json"
OUTPUT = ROOT / "outputs/temporal_evaluation_v1"
CACHE = ROOT / "data/features/temporal_evaluation_v1"
SEED = 20261108


def bootstrap_groups(rows: list[dict[str, str]], y: np.ndarray, scores: np.ndarray,
                     threshold: float, samples: int = 2000) -> dict[str, list[float]]:
    """Class-stratified group bootstrap using strain when available."""
    rng = np.random.default_rng(SEED)
    names = ("accuracy", "precision", "recall", "specificity", "macro_f1", "mcc", "auroc", "auprc")
    values = {name: [] for name in names}
    grouped: dict[tuple[int, str], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        strain = row.get("strain", "").strip().casefold()
        group_id = strain if strain and strain not in {"na", "n/a", "none", "unknown"} else row["accession"]
        grouped[(int(y[index]), group_id)].append(index)
    by_class = {
        label: [indices for (group_label, _), indices in grouped.items() if group_label == label]
        for label in (0, 1)
    }
    if not all(by_class.values()):
        raise RuntimeError("group bootstrap requires both classes")
    for _ in range(samples):
        selected_groups = []
        for label in (0, 1):
            choices = rng.integers(0, len(by_class[label]), size=len(by_class[label]))
            selected_groups.extend(by_class[label][int(choice)] for choice in choices)
        selected = np.array([index for group in selected_groups for index in group], dtype=np.int64)
        result = metrics(y[selected], scores[selected], threshold)
        for name in names: values[name].append(result[name])
    return {name: [float(np.quantile(items, .025)), float(np.quantile(items, .975))] for name, items in values.items()}


def main() -> int:
    freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
    manifest_hash = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    if freeze["status"] != "OVERLAP_REDUCED_TEMPORAL_COHORT_FROZEN_BEFORE_INFERENCE" or freeze["manifest_sha256"] != manifest_hash or freeze["inference_started"] is not False:
        raise RuntimeError("temporal manifest is not frozen cleanly before inference")
    with MANIFEST.open("r", encoding="utf-8", newline="") as handle: rows = list(csv.DictReader(handle))
    if len(rows) != 200: raise RuntimeError("temporal evaluation manifest must contain 200 records")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    start_receipt = OUTPUT / "inference_start_receipt.json"
    if (OUTPUT / "evaluation_receipt.json").exists() or start_receipt.exists():
        raise RuntimeError("temporal inference has already started; refusing a second evaluation")
    start_receipt.write_text(json.dumps({
        "schema_version": "helixguard-temporal-inference-start-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": manifest_hash,
        "model_changed": False,
        "threshold_changed": False,
        "status": "FROZEN_MANIFEST_VERIFIED_INFERENCE_STARTED",
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    encoder = FrozenDNABERTEncoder(); CACHE.mkdir(parents=True, exist_ok=True); vectors = []
    for index, row in enumerate(rows, start=1):
        cache = CACHE / f"{row['accession']}.npy"
        if cache.is_file(): vector = np.load(cache, allow_pickle=False)
        else:
            with gzip.open(ROOT / row["local_path"], "rt", encoding="ascii") as handle: fasta = handle.read()
            vector, _ = encoder.encode(frozen_windows(parse_fasta(fasta)))
            with cache.open("wb") as handle: np.save(handle, vector, allow_pickle=False)
        if vector.shape != (768,) or vector.dtype != np.float32 or not np.isfinite(vector).all(): raise RuntimeError(f"invalid vector: {row['accession']}")
        vectors.append(vector)
        if index % 10 == 0: print(f"encoded {index}/{len(rows)}", flush=True)
    matrix = np.stack(vectors); fitted = fitted_artifacts(); norm = fitted["normalization"].astype(np.float64); head = fitted["head"].astype(np.float64)
    logits = ((matrix.astype(np.float64) - norm[0]) / norm[1]) @ head[:-1] + head[-1]
    scores = 1 / (1 + np.exp(-np.clip(logits, -40, 40))); y = np.array([1 if row["source_label"] == "Pathogenic" else 0 for row in rows], dtype=np.int64)
    threshold = float(fitted["artifact"]["selected"]["threshold"]); result = metrics(y, scores, threshold)
    genus_groups = defaultdict(list)
    for index, row in enumerate(rows): genus_groups[row["species"].split()[0]].append(index)
    per_genus = {}
    for genus, indices in genus_groups.items():
        labels = y[indices]
        if len(indices) >= 10 and len(np.unique(labels)) == 2: per_genus[genus] = {"n": len(indices), **metrics(labels, scores[indices], threshold)}
    np.save(OUTPUT / "scores.npy", scores, allow_pickle=False)
    score_rows = [{"accession": row["accession"], "source_label": row["source_label"], "raw_probability": f"{scores[i]:.12f}",
                   "threshold_decision": "PATHOGEN_CAPACITY_HUMAN_CONTEXT" if scores[i] >= threshold else "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"}
                  for i, row in enumerate(rows)]
    with (OUTPUT / "predictions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(score_rows[0])); writer.writeheader(); writer.writerows(score_rows)
    receipt = {"schema_version": "helixguard-frozen-temporal-evaluation-v1", "created_at_utc": datetime.now(timezone.utc).isoformat(),
               "status": "ONE_TIME_FROZEN_TEMPORAL_EVALUATION_COMPLETE", "cohort": "OVERLAP_REDUCED_PATHOGENFINDER2_2024",
               "record_count": len(rows), "class_counts": dict(Counter(row["source_label"] for row in rows)),
               "manifest_sha256": manifest_hash, "model_changed": False, "threshold_changed": False,
               "calibration_status": "NOT_CALIBRATED", "uncertainty_status": "NOT_AVAILABLE",
               "requires_review": True, "metrics": result,
               "confidence_intervals_95_group_bootstrap": bootstrap_groups(rows, y, scores, threshold),
               "bootstrap_group_unit": "normalized strain when available, otherwise accession",
               "per_genus_minimum_n_10": per_genus,
               "head_sha256": hashlib.sha256(fitted["weights_path"].read_bytes()).hexdigest(),
               "normalization_sha256": hashlib.sha256(fitted["normalization_path"].read_bytes()).hexdigest(),
               "predictions_sha256": hashlib.sha256((OUTPUT / "predictions.csv").read_bytes()).hexdigest(),
               "plaintext_scoring_scope": "evaluation benchmark only; production analysis uses CKKS",
               "claim_boundary": "Overlap-reduced temporal research evaluation, not independent clinical validation."}
    (OUTPUT / "evaluation_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "record_count": len(rows), "metrics": result}, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
