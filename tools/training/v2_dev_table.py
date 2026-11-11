#!/usr/bin/env python3
"""Development-data comparison table for v2 models (no holdout, no promotion cohort).

Models: frozen DNABERT-S head (v2a), tuned DNABERT-S (LoRA variant A with its jointly trained head), v2 6-mer head.
Calibrator + operating threshold are fitted on the pooled calibration sets only (protocol section 7); the
selection set is therefore out-of-sample for them (but was used to choose the LoRA epoch/variant).
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.calibration import Calibrator, compare_calibrators_grouped_cv, sigmoid  # noqa: E402
from helixguard.training.logistic import metrics as score_metrics  # noqa: E402

V2 = ROOT / "data/manifests/v2"
F = ROOT / "data/features/v2"
roles = list(csv.DictReader(open(V2 / "bacterial_v2_roles.csv", encoding="utf-8")))
SETS = {"selection": [r for r in roles if r["role"] == "selection"],
        "calibration_unseen": [r for r in roles if r["role"] == "calibration_unseen"],
        "calibration_seen": [r for r in roles if r["role"] == "calibration_seen"]}
CAL = SETS["calibration_unseen"] + SETS["calibration_seen"]


def labels(rows):
    return np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])


def vec_mean(tag, rows):
    return np.stack([np.load(F / tag / f"{r['accession']}.npy").mean(axis=0) for r in rows]).astype(np.float64)


def vec_flat(tag, rows):
    return np.stack([np.load(F / tag / f"{r['accession']}.npy") for r in rows]).astype(np.float64)


def head_npz(path):
    h = np.load(path)
    return h["weight"].astype(np.float64), float(h["bias"]), h["mean"].astype(np.float64), h["scale"].astype(np.float64)


def make_models():
    models = {}
    w, b, m, s = head_npz(ROOT / "outputs/v2_heads/base_w64_mean/primary_head.npz")
    models["v2a: frozen DNABERT-S + linear head"] = lambda rows: ((vec_mean("base", rows) - m) / s) @ w + b
    st = torch.load(ROOT / "outputs/v2_lora_A/epoch_2.pt", map_location="cpu")["head"]
    wj, bj = st["linear.weight"].numpy().astype(np.float64).reshape(-1), float(st["linear.bias"])
    mj, sj = st["mean"].numpy().astype(np.float64), st["scale"].numpy().astype(np.float64)
    models["v2: tuned DNABERT-S (LoRA A) + joint head"] = lambda rows: ((vec_mean("merged_A", rows) - mj) / sj) @ wj + bj
    wk, bk, mk, sk = head_npz(ROOT / "outputs/v2_heads/kmer6_full/primary_head.npz")
    models["v2: canonical 6-mer + linear head"] = lambda rows: ((vec_flat("kmer6", rows) - mk) / sk) @ wk + bk
    return models


def group_bootstrap_auroc(y, score, groups, reps=400, seed=20261110):
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    idx = {g: np.flatnonzero(groups == g) for g in ug}
    vals = []
    for _ in range(reps):
        pick = np.concatenate([idx[g] for g in rng.choice(ug, ug.size, replace=True)])
        ys, ss = y[pick], score[pick]
        if ys.min() == ys.max():
            continue
        r = rankdata(ss)
        n1, n0 = ys.sum(), (1 - ys).sum()
        vals.append((r[ys == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
    return float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def main() -> int:
    out = {}
    y_cal = labels(CAL)
    groups_cal = [r["group_id"] for r in CAL]
    for name, fn in make_models().items():
        cal_logits = fn(CAL)
        comp = compare_calibrators_grouped_cv(cal_logits, y_cal, groups_cal, folds=5, seed=20261109)
        c = comp["fitted_calibrator"]
        cal = Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature"))
        grid = [(t, score_metrics(y_cal, cal.apply_logits(cal_logits), t)["macro_f1"]) for t in (0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7)]
        thr = max(grid, key=lambda g: (g[1], -abs(g[0] - 0.5)))[0]
        res = {"calibrator": c["method"], "operating_threshold": thr, "sets": {}}
        for set_name, rows in SETS.items():
            y = labels(rows)
            logits = fn(rows)
            prob = cal.apply_logits(logits)
            m = score_metrics(y, prob, thr)
            lo, hi = group_bootstrap_auroc(y, logits, np.array([r["group_id"] for r in rows]))
            res["sets"][set_name] = {
                "n": len(rows), "positives": int(y.sum()), "negatives": int((1 - y).sum()),
                "auroc": m["auroc"], "auroc_ci95": [lo, hi], "auprc": m["auprc"], "accuracy": m["accuracy"],
                "sensitivity": m["recall"], "specificity": m["specificity"], "precision": m["precision"],
                "macro_f1": m["macro_f1"], "mcc": m["mcc"], "brier_calibrated": m["brier_score"],
                "ece10_calibrated": m["ece_10_bin"],
                "brier_raw": score_metrics(y, sigmoid(logits), 0.5)["brier_score"],
                "ece10_raw": score_metrics(y, sigmoid(logits), 0.5)["ece_10_bin"],
            }
        out[name] = res
    (ROOT / "outputs/v2_dev_comparison.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    labels_map = {"selection": "Selection set (1,200 genomes, never-seen genera; used to pick the LoRA epoch)",
                  "calibration_unseen": "Calibration, never-seen genera (552; independent of every model choice)",
                  "calibration_seen": "Calibration, known genera (600; different groups from training)"}
    md = ["# HelixGuard model comparison", "",
          "Generated by `tools/training/v2_dev_table.py`. Calibrator and operating threshold are fitted on the pooled calibration sets only; "
          "on those two sets the thresholded numbers are therefore in-sample for the calibrator. The sealed holdout has NOT been used.", ""]
    for set_name in SETS:
        md += [f"## {labels_map[set_name]}", "",
               "| Model | n (pos/neg) | AUROC [95% CI] | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier (cal.) | ECE (cal.) |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
        for name, res in out.items():
            s = res["sets"][set_name]
            md.append(f"| {name} | {s['n']} ({s['positives']}/{s['negatives']}) | {s['auroc']:.3f} [{s['auroc_ci95'][0]:.3f}, {s['auroc_ci95'][1]:.3f}] | "
                      f"{s['auprc']:.3f} | {s['accuracy']:.3f} | {s['sensitivity']:.3f} | {s['specificity']:.3f} | {s['macro_f1']:.3f} | "
                      f"{s['mcc']:.3f} | {s['brier_calibrated']:.3f} | {s['ece10_calibrated']:.3f} |")
        md.append("")
    md += ["Operating thresholds (calibrated probability): " + ", ".join(f"{n}: {r['operating_threshold']} ({r['calibrator']})" for n, r in out.items()), ""]
    (ROOT / "MODEL_COMPARISON_V2_DEV.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
