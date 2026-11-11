#!/usr/bin/env python3
"""Package the deployed v2 head bundle (development data only; no holdout, no promotion cohort).

Primary head   : the linear head trained jointly with the chosen LoRA adapter (variant A, epoch 2), standardization included.
Bootstrap heads: 20 class-stratified biological-group-bootstrap logistic heads refit on TRAIN embeddings of the same tuned
                 encoder, standardized with the SAME mean/scale as the primary head (one client-side standardization).
Calibrator     : temperature vs Platt by 5-fold biological-group CV on the pooled calibration sets; operating threshold by
                 macro-F1 on the same sets.
Selective policy: searched on the calibration sets only.
Output         : outputs/v2_release/ (adapter.pt copy, primary_head.npz, bootstrap_heads.npz, calibrator.json,
                 selective_policy.json, release_manifest.json).
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.calibration import (  # noqa: E402
    Calibrator, compare_calibrators_grouped_cv, fit_bootstrap_linear_heads, search_selective_policy, sigmoid,
)
from helixguard.training.logistic import metrics as score_metrics  # noqa: E402

V2 = ROOT / "data/manifests/v2"
F = ROOT / "data/features/v2/merged_A"
OUT = ROOT / "outputs/v2_release"
ADAPTER = ROOT / "outputs/v2_lora_A/best_adapter.pt"
HEAD_CKPT = ROOT / "outputs/v2_lora_A/epoch_2.pt"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if OUT.exists() and any(OUT.iterdir()):
        print("STOP: outputs/v2_release already exists", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    roles = list(csv.DictReader(open(V2 / "bacterial_v2_roles.csv", encoding="utf-8")))
    by = {n: [r for r in roles if r["role"] == n] for n in ("train", "calibration_unseen", "calibration_seen")}
    cal_rows = by["calibration_unseen"] + by["calibration_seen"]

    def mean_vec(rows):
        return np.stack([np.load(F / f"{r['accession']}.npy").mean(axis=0) for r in rows]).astype(np.float64)

    def lab(rows):
        return np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])

    state = torch.load(HEAD_CKPT, map_location="cpu")["head"]
    mean, scale = state["mean"].numpy().astype(np.float64), state["scale"].numpy().astype(np.float64)
    w = state["linear.weight"].numpy().astype(np.float64).reshape(-1)
    b = float(state["linear.bias"])
    x_cal, y_cal = mean_vec(cal_rows), lab(cal_rows)
    cal_logits = ((x_cal - mean) / scale) @ w + b

    comp = compare_calibrators_grouped_cv(cal_logits, y_cal, [r["group_id"] for r in cal_rows], folds=5, seed=20261109)
    c = comp["fitted_calibrator"]
    calibrator = Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature"))
    cal_probs = calibrator.apply_logits(cal_logits)
    grid = [(t, score_metrics(y_cal, cal_probs, t)["macro_f1"]) for t in (0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70)]
    threshold = max(grid, key=lambda g: (g[1], -abs(g[0] - 0.5)))[0]

    x_tr, y_tr = mean_vec(by["train"]), lab(by["train"])
    x_tr_std = (x_tr - mean) / scale
    bw, bb, receipts = fit_bootstrap_linear_heads(x_tr_std, y_tr, [r["group_id"] for r in by["train"]], count=20, seed=20261109)
    boot_logits = ((x_cal - mean) / scale) @ bw.astype(np.float64).T + bb.astype(np.float64)
    boot_probs = calibrator.apply_logits(boot_logits.reshape(-1)).reshape(boot_logits.shape)
    disagreement = boot_probs.std(axis=1, ddof=1)
    policy = search_selective_policy(cal_probs, y_cal, disagreement)

    np.savez(OUT / "primary_head.npz", weight=w.astype(np.float32), bias=np.float32(b), mean=mean.astype(np.float32), scale=scale.astype(np.float32))
    np.savez(OUT / "bootstrap_heads.npz", weights=bw.astype(np.float32), biases=bb.astype(np.float32))
    (OUT / "calibrator.json").write_text(json.dumps({**calibrator.to_dict(), "operating_threshold": threshold,
                                                      "selection": comp["selection_rationale"]}, indent=2) + "\n", encoding="utf-8")
    (OUT / "selective_policy.json").write_text(json.dumps(policy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    shutil.copy2(ADAPTER, OUT / "adapter.pt")
    manifest = {
        "schema_version": "helixguard-v2-release-v1", "bundle_version": "helixguard-v2-head-bundle-1",
        "encoder_revision": "00e47f96cdea35e4b6f5df89e5419cbe47d490c6", "adapter_variant": "A", "adapter_epoch": 2,
        "adapter_parameters": 1327104, "windows": 64, "pooling": "mean", "embedding_dimension": 768, "head_count": 21,
        "uncertainty_semantics": "HEAD_BOOTSTRAP_DISAGREEMENT", "calibrator": calibrator.method,
        "operating_threshold": threshold, "selective_policy_status": policy.get("status"),
        "deviation": "primary head is the jointly trained LoRA head (protocol said refit); chosen on selection and unseen-genus calibration data only",
        "artifact_sha256": {p.name: sha(p) for p in sorted(OUT.glob("*")) if p.is_file()},
        "bootstrap_receipts": receipts[:3], "holdout_used": False,
    }
    (OUT / "release_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("calibrator", "operating_threshold", "selective_policy_status")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
