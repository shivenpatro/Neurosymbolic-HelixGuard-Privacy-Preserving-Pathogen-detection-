#!/usr/bin/env python3
"""Diagnostic (development data only): is the model mostly a taxonomy lookup?

1. Genus-prior score: for each evaluation genome, the smoothed pathogenic rate of its taxon cluster in the TRAINING set
   (global rate if the cluster is unseen).  Its AUROC vs the tuned model's AUROC.
2. Within-cluster discrimination: for clusters that contain BOTH labels in the evaluation set, subtract each cluster's mean
   logit and measure AUROC on the pooled remainder.  A genus-prior (constant inside a cluster) scores 0.5 by construction.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
roles = list(csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8")))
train = [r for r in roles if r["role"] == "train"]
pos, tot = Counter(), Counter()
for r in train:
    tot[r["taxon_cluster"]] += 1
    pos[r["taxon_cluster"]] += r["label"] == "Pathogenic"
global_rate = sum(pos.values()) / sum(tot.values())
st = torch.load(ROOT / "outputs/v2_lora_A/epoch_2.pt", map_location="cpu")["head"]
wj, bj = st["linear.weight"].numpy().astype(np.float64).reshape(-1), float(st["linear.bias"])
mj, sj = st["mean"].numpy().astype(np.float64), st["scale"].numpy().astype(np.float64)


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


out = {"training_clusters": len(tot), "global_pathogenic_rate": round(global_rate, 3),
       "training_clusters_pure_pathogenic": sum(1 for c in tot if pos[c] == tot[c]),
       "training_clusters_pure_nonpathogenic": sum(1 for c in tot if pos[c] == 0),
       "training_clusters_mixed": sum(1 for c in tot if 0 < pos[c] < tot[c])}
for name in ("calibration_seen", "calibration_unseen", "selection"):
    rows = [r for r in roles if r["role"] == name]
    y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
    x = np.stack([np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float64)
    logit = ((x - mj) / sj) @ wj + bj
    prior = np.array([(pos[r["taxon_cluster"]] + 2 * global_rate) / (tot[r["taxon_cluster"]] + 2) if tot[r["taxon_cluster"]] else global_rate for r in rows])
    seen_cluster = np.array([tot[r["taxon_cluster"]] > 0 for r in rows])
    entry = {"n": len(rows), "share_with_training_cluster": round(float(seen_cluster.mean()), 3),
             "auroc_model": round(auroc(y, logit), 3), "auroc_genus_prior_only": round(auroc(y, prior), 3)}
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["taxon_cluster"]].append(i)
    kept, resid = [], []
    for c, idx in groups.items():
        if len(idx) >= 8 and 0 < y[idx].sum() < len(idx):
            kept.extend(idx)
            resid.extend(logit[idx] - logit[idx].mean())
    if kept and y[kept].min() != y[kept].max():
        entry["within_cluster"] = {"clusters": sum(1 for c, idx in groups.items() if len(idx) >= 8 and 0 < y[idx].sum() < len(idx)),
                                   "genomes": len(kept), "auroc_model_after_removing_cluster_mean": round(auroc(y[kept], np.array(resid)), 3),
                                   "auroc_genus_prior": 0.5}
    out[name] = entry
json.dump(out, open(ROOT / "outputs/v2_taxonomy_diagnostic.json", "w"), indent=2)
