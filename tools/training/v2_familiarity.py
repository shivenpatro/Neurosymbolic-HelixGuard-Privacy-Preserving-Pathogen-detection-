#!/usr/bin/env python3
"""Familiarity index for the v2 release and its evidence (development data only; holdout untouched).

Index: FracMinHash sketches (sourmash k=31, scaled=1000) of the 5,600 TRAINING genomes, stored as one sorted hash table.
Query: a genome's sketch -> containment against every training genome -> nearest training genome (max containment).
Evidence: performance of the tuned model on selection + calibration genomes, stratified by that nearest-containment.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
SK = ROOT / ".cache/v2/sketches"
OUT = ROOT / "outputs/v2_release"
roles = list(csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8")))


def build_index() -> dict:
    train = [r for r in roles if r["role"] == "train"]
    sketches = [np.load(SK / f"{r['accession']}.npy") for r in train]
    sizes = np.array([s.size for s in sketches], dtype=np.int64)
    hashes = np.concatenate(sketches)
    owner = np.repeat(np.arange(len(train), dtype=np.int32), sizes)
    order = np.argsort(hashes, kind="stable")
    np.savez(OUT / "familiarity_index.npz", hashes=hashes[order], owner=owner[order], sizes=sizes,
             accessions=np.array([r["accession"] for r in train]), genera=np.array([r["genus"] for r in train]))
    return {"hashes": hashes[order], "owner": owner[order], "sizes": sizes,
            "accessions": [r["accession"] for r in train], "genera": [r["genus"] for r in train]}


def nearest(index: dict, query: np.ndarray, exclude_owner: int | None = None) -> tuple[float, int]:
    # Post-hoc correction (2026-11-12): exact multi-owner counting (see pipeline_v2.nearest).
    hashes = index["hashes"]
    left = np.searchsorted(hashes, query, side="left")
    right = np.searchsorted(hashes, query, side="right")
    counts = right - left
    if int(counts.sum()) == 0:
        return 0.0, -1
    positions = np.concatenate([np.arange(a, b) for a, b in zip(left[counts > 0], right[counts > 0])])
    shared = np.bincount(index["owner"][positions], minlength=index["sizes"].size)
    containment = shared / np.minimum(index["sizes"], query.size)
    best = int(containment.argmax())
    return float(containment[best]), best


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main() -> int:
    index = build_index()
    import torch
    st = torch.load(ROOT / "outputs/v2_lora_A/epoch_2.pt", map_location="cpu")["head"]
    wj, bj = st["linear.weight"].numpy().astype(np.float64).reshape(-1), float(st["linear.bias"])
    mj, sj = st["mean"].numpy().astype(np.float64), st["scale"].numpy().astype(np.float64)
    rows = [r for r in roles if r["role"] in ("selection", "calibration_unseen", "calibration_seen")]
    sim = np.array([nearest(index, np.load(SK / f"{r['accession']}.npy"))[0] for r in rows])
    y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
    x = np.stack([np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float64)
    logit = ((x - mj) / sj) @ wj + bj
    bands = [("very familiar (containment >= 0.30)", 0.30, 2), ("familiar (0.05 - 0.30)", 0.05, 0.30),
             ("distant (0.005 - 0.05)", 0.005, 0.05), ("unfamiliar (< 0.005)", 0.0, 0.005)]
    report = {"records": len(rows), "quantiles_of_nearest_containment": {str(q): float(np.quantile(sim, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
              "bands": []}
    for name, lo, hi in bands:
        m = (sim >= lo) & (sim < hi)
        if m.sum() < 30 or y[m].min() == y[m].max():
            report["bands"].append({"band": name, "n": int(m.sum())})
            continue
        pred = (logit[m] >= 0.0).astype(int)   # raw-logit sign; the calibrated threshold is applied by the app
        report["bands"].append({"band": name, "n": int(m.sum()), "pos": int(y[m].sum()), "neg": int((1 - y[m]).sum()),
                                "auroc": round(auroc(y[m], logit[m]), 3),
                                "share_of_known_genus_set": round(float(np.mean([r["role"] == "calibration_seen" for r, k in zip(rows, m) if k])), 3)})
    json.dump(report, open(ROOT / "outputs/v2_familiarity_evidence.json", "w"), indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
