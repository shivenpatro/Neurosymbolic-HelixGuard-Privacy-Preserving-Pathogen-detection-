#!/usr/bin/env python3
"""Fit v2 linear heads, calibrator, bootstrap heads and selective policy from cached window embeddings.

Data boundaries (enforced by role filtering):
  head weights / standardization  <- train
  L2 and epoch-style selection     <- selection (genus-disjoint)
  calibrator, operating threshold, selective policy, bootstrap disagreement scale <- calibration_* only
No promotion, partition-5 or temporal record is read here.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.calibration import (  # noqa: E402
    Calibrator, calibration_metrics, compare_calibrators_grouped_cv, fit_bootstrap_linear_heads,
    search_selective_policy, sigmoid, summarize_head_disagreement,
)
from helixguard.training.logistic import fit_and_select, metrics as score_metrics  # noqa: E402

V2 = ROOT / "data/manifests/v2"
FEATURES = ROOT / "data/features/v2"
CONFIG = ROOT / "configs/capstone_training_v2.json"
HEAD_CONFIG = {
    "schema_version": "helixguard-linear-training-config-v1", "experiment_id": "helixguard-capstone-v2-heads", "seed": 20261111,
    "optimizer": "ADAM", "learning_rate": 0.03, "max_iterations": 1200, "l2_candidates": [0.0, 0.00001, 0.0001, 0.001, 0.01],
    "threshold_candidates": [0.3, 0.4, 0.5, 0.6, 0.7], "class_weight": "BALANCED", "selection_metric": "macro_f1",
    "standardize": True, "bootstrap_samples": 0, "confidence_level": 0.95, "device": "cuda",
}


def read(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def record_vector(accession: str, tag: str, windows: int, pooling: str) -> np.ndarray:
    if "+" in tag:  # feature concatenation, e.g. base+kmer6
        return np.concatenate([record_vector(accession, part, windows, pooling) for part in tag.split("+")])
    matrix = np.load(FEATURES / tag / f"{accession}.npy")
    if matrix.ndim == 1:  # record-level features (e.g. 6-mer frequencies)
        return matrix.astype(np.float32)
    if windows < matrix.shape[0]:
        matrix = matrix[np.linspace(0, matrix.shape[0] - 1, windows).round().astype(int)]
    if pooling == "length_weighted":
        with np.load(FEATURES / "bank" / f"{accession}.npz") as bank:
            lengths = bank["lengths"].astype(np.float64)
        if windows < len(lengths):
            lengths = lengths[np.linspace(0, len(lengths) - 1, windows).round().astype(int)]
        return (matrix * (lengths / lengths.sum())[:, None]).sum(axis=0).astype(np.float32)
    return matrix.mean(axis=0, dtype=np.float64).astype(np.float32)


def load_set(rows: list[dict], tag: str, windows: int, pooling: str):
    x = np.stack([record_vector(r["accession"], tag, windows, pooling) for r in rows])
    y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows], dtype=np.int64)
    return x, y


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="base")
    parser.add_argument("--windows", type=int, default=64)
    parser.add_argument("--pooling", choices=("mean", "length_weighted"), default="mean")
    parser.add_argument("--roles", type=Path, default=V2 / "bacterial_v2_roles.csv")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--no-calibration", action="store_true", help="ablation runs: train/selection only")
    args = parser.parse_args()

    out = args.out or ROOT / f"outputs/v2_heads/{args.tag}_w{args.windows}_{args.pooling}"
    out.mkdir(parents=True, exist_ok=True)
    roles = read(args.roles)
    by_role = {name: [r for r in roles if r["role"] == name] for name in
               ("train", "selection", "calibration_unseen", "calibration_seen")}
    x_tr, y_tr = load_set(by_role["train"], args.tag, args.windows, args.pooling)
    x_se, y_se = load_set(by_role["selection"], args.tag, args.windows, args.pooling)

    selected = fit_and_select(x_tr, y_tr, x_se, y_se, HEAD_CONFIG, real_run=True)
    mean, scale = selected["mean"], selected["scale"]
    weight, bias = selected["weight"], float(selected["bias"])

    def logits(x: np.ndarray) -> np.ndarray:
        return (((x - mean) / scale).astype(np.float64) @ weight.astype(np.float64)) + bias

    selection_logits = logits(x_se)
    selection_metrics = {
        "at_0_5": score_metrics(y_se, sigmoid(selection_logits), 0.5),
        "at_selected_threshold": selected["metrics"], "l2": selected["l2"],
    }
    result = {"tag": args.tag, "windows": args.windows, "pooling": args.pooling,
              "train": {"records": len(y_tr), "positive": int(y_tr.sum())},
              "selection": {"records": len(y_se), "positive": int(y_se.sum()), **selection_metrics}}
    np.savez(out / "primary_head.npz", weight=weight.astype(np.float32), bias=np.float32(bias),
             mean=mean.astype(np.float32), scale=scale.astype(np.float32))

    if args.no_calibration:
        (out / "metrics.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(result["selection"]["at_0_5"], indent=2))
        return 0

    cal_rows = by_role["calibration_unseen"] + by_role["calibration_seen"]
    x_ca, y_ca = load_set(cal_rows, args.tag, args.windows, args.pooling)
    cal_groups = [r["group_id"] for r in cal_rows]
    cal_logits = logits(x_ca)
    comparison = compare_calibrators_grouped_cv(cal_logits, y_ca, cal_groups, folds=5, seed=20261109)
    chosen = comparison["fitted_calibrator"]
    calibrator = Calibrator(chosen["method"], chosen["slope"], chosen["intercept"], chosen.get("temperature"))
    cal_probs = calibrator.apply_logits(cal_logits)

    thresholds = HEAD_CONFIG and json.loads(CONFIG.read_text(encoding="utf-8"))["calibration"]["operating_threshold_grid"]
    grid = [(t, score_metrics(y_ca, cal_probs, t)["macro_f1"]) for t in thresholds]
    operating_threshold = max(grid, key=lambda item: (item[1], -abs(item[0] - 0.5)))[0]

    # bootstrap heads (class-stratified, group-level) on standardized TRAIN features
    train_groups = [r["group_id"] for r in by_role["train"]]
    x_std = ((x_tr - mean) / scale).astype(np.float64)
    boot_w, boot_b, boot_receipts = fit_bootstrap_linear_heads(x_std, y_tr, train_groups, count=20, seed=20261109)
    x_ca_std = ((x_ca - mean) / scale).astype(np.float64)
    boot_logits = x_ca_std @ boot_w.astype(np.float64).T + boot_b.astype(np.float64)
    boot_probs = calibrator.apply_logits(boot_logits.reshape(-1)).reshape(boot_logits.shape)
    disagreement = boot_probs.std(axis=1, ddof=1)
    policy = search_selective_policy(cal_probs, y_ca, disagreement)

    def subset_metrics(mask_rows: list[dict]) -> dict:
        idx = [i for i, r in enumerate(cal_rows) if r in mask_rows]
        return {"records": len(idx), "raw": calibration_metrics(y_ca[idx], sigmoid(cal_logits[idx])),
                "calibrated": calibration_metrics(y_ca[idx], cal_probs[idx]),
                "classification_at_operating_threshold": score_metrics(y_ca[idx], cal_probs[idx], operating_threshold)}

    result["calibration"] = {
        "comparison": {k: comparison[k] for k in ("selected_method", "selection_rationale", "candidate_metrics_out_of_fold",
                                                  "fitted_calibrator", "fold_count")},
        "operating_threshold": operating_threshold, "threshold_grid_macro_f1": grid,
        "unseen_genus": subset_metrics(by_role["calibration_unseen"]),
        "seen_genus": subset_metrics(by_role["calibration_seen"]),
        "pooled": {"raw": calibration_metrics(y_ca, sigmoid(cal_logits)), "calibrated": calibration_metrics(y_ca, cal_probs)},
    }
    result["selective_policy"] = policy
    result["bootstrap_heads"] = {"count": 20, "uncertainty_status": "HEAD_BOOTSTRAP_DISAGREEMENT",
                                 "calibration_disagreement_mean": float(disagreement.mean()),
                                 "calibration_disagreement_p95": float(np.quantile(disagreement, 0.95)),
                                 "example_summary": summarize_head_disagreement(float(cal_probs[0]), boot_probs[0])}
    np.savez(out / "bootstrap_heads.npz", weights=boot_w.astype(np.float32), biases=boot_b.astype(np.float32))
    (out / "calibrator.json").write_text(json.dumps({**calibrator.to_dict(), "operating_threshold": operating_threshold}, indent=2) + "\n", encoding="utf-8")
    (out / "selective_policy.json").write_text(json.dumps(policy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "bootstrap_receipts.json").write_text(json.dumps(boot_receipts, indent=2) + "\n", encoding="utf-8")
    result["artifact_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*") if p.is_file()}
    result["config_sha256"] = hashlib.sha256(CONFIG.read_bytes()).hexdigest()
    result["roles_sha256"] = hashlib.sha256(args.roles.read_bytes()).hexdigest()
    (out / "metrics.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"selection_at_0_5": result["selection"]["at_0_5"],
                      "calibration_method": comparison["selected_method"], "operating_threshold": operating_threshold,
                      "policy": policy.get("status")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
