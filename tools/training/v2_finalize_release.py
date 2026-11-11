#!/usr/bin/env python3
"""Add the exploratory 15% selective policy and the familiarity index to the release manifest (development data only)."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from helixguard.training.calibration import Calibrator, search_selective_policy  # noqa: E402

R = ROOT / "outputs/v2_release"
h, b = np.load(R / "primary_head.npz"), np.load(R / "bootstrap_heads.npz")
c = json.loads((R / "calibrator.json").read_text())
cal = Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature"))
roles = [r for r in csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8"))
         if r["role"] in ("calibration_unseen", "calibration_seen")]
x = np.stack([np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(axis=0) for r in roles]).astype(np.float64)
y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in roles])
xs = (x - h["mean"].astype(np.float64)) / h["scale"].astype(np.float64)
p = cal.apply_logits(xs @ h["weight"].astype(np.float64) + float(h["bias"]))
bl = xs @ b["weights"].astype(np.float64).T + b["biases"].astype(np.float64)
d = cal.apply_logits(bl.reshape(-1)).reshape(bl.shape).std(axis=1, ddof=1)
policy = search_selective_policy(p, y, d, minimum_per_class=50, maximum_error=0.15)
policy["exploratory"] = True
policy["note"] = "error cap 0.15 chosen after the pre-declared 0.10 cap found no valid policy; development calibration data only"
(R / "selective_policy_exploratory15.json").write_text(json.dumps(policy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
manifest = json.loads((R / "release_manifest.json").read_text())
manifest["artifact_sha256"] = {q.name: hashlib.sha256(q.read_bytes()).hexdigest() for q in sorted(R.glob("*")) if q.is_file() and q.name != "release_manifest.json"}
manifest["exploratory_policy_15"] = policy["status"]
manifest["familiarity"] = {"index": "familiarity_index.npz", "method": "FracMinHash k=31 scaled=1000 max-containment to 5,600 training genomes",
                           "bands": {"VERY_FAMILIAR": ">=0.30", "FAMILIAR": "0.05-0.30", "DISTANT": "0.005-0.05", "UNFAMILIAR": "<0.005"},
                           "development_auroc_by_band": {"VERY_FAMILIAR": 0.964, "FAMILIAR": 0.907, "DISTANT": 0.758, "UNFAMILIAR": 0.691}}
(R / "release_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(policy, indent=2))
