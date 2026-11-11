#!/usr/bin/env python3
"""Learning curve (development data only): frozen-DNABERT-S head fitted on 12.5/25/50/100% of the training genomes.
Does more training data help on known-genus and on never-seen-genus genomes?  3 random subsets per size."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from helixguard.training.logistic import fit_and_select  # noqa: E402

CFG = {"schema_version": "helixguard-linear-training-config-v1", "experiment_id": "learning-curve", "seed": 20261111, "optimizer": "ADAM",
       "learning_rate": 0.03, "max_iterations": 600, "l2_candidates": [0.001, 0.01], "threshold_candidates": [0.5],
       "class_weight": "BALANCED", "selection_metric": "macro_f1", "standardize": True, "bootstrap_samples": 0,
       "confidence_level": 0.95, "device": "cuda"}
roles = list(csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8")))
by = {n: [r for r in roles if r["role"] == n] for n in ("train", "selection", "calibration_unseen", "calibration_seen")}


def load(rows):
    return (np.stack([np.load(ROOT / f"data/features/v2/base/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float32),
            np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows]))


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main() -> int:
    xt, yt = load(by["train"])
    xs, ys = load(by["selection"])
    xu, yu = load(by["calibration_unseen"])
    xk, yk = load(by["calibration_seen"])
    rng = np.random.default_rng(20261111)
    out = {}
    for frac in (0.125, 0.25, 0.5, 1.0):
        vals = {"selection": [], "unseen": [], "known": []}
        for rep in range(3 if frac < 1 else 1):
            idx = np.sort(rng.choice(len(yt), int(len(yt) * frac), replace=False)) if frac < 1 else np.arange(len(yt))
            if yt[idx].min() == yt[idx].max():
                continue
            sel = fit_and_select(xt[idx], yt[idx], xs, ys, CFG, real_run=True)
            mean, scale, w, b = sel["mean"], sel["scale"], sel["weight"].astype(np.float64), float(sel["bias"])
            f = lambda x: ((x - mean) / scale).astype(np.float64) @ w + b
            vals["selection"].append(auroc(ys, f(xs)))
            vals["unseen"].append(auroc(yu, f(xu)))
            vals["known"].append(auroc(yk, f(xk)))
        out[str(int(len(yt) * frac))] = {k: [round(float(np.mean(v)), 3), round(float(np.std(v)), 3)] for k, v in vals.items()}
    json.dump(out, open(ROOT / "outputs/v2_learning_curve.json", "w"), indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
