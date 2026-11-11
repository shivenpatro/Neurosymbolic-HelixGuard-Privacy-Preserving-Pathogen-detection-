#!/usr/bin/env python3
"""Freeze and hash the one-time v1-vs-v2 promotion cohort BEFORE any v2 inference on it.

All retained non-pathogenic records (at most 60) plus pathogenic records in the pre-declared rank order
fill 200 records.  No model score is read.  Overwrite-protected.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
CONFIG = ROOT / "configs/capstone_training_v2.json"


def main() -> int:
    out = V2 / "bacterial_v2_promotion_cohort_SEALED.csv"
    receipt_path = V2 / "bacterial_v2_promotion_cohort_SEALED_receipt.json"
    if out.exists() or receipt_path.exists():
        print("STOP: promotion cohort is already sealed", file=sys.stderr)
        return 2
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))["promotion_cohort"]
    rows = [r for r in csv.DictReader((V2 / "bacterial_v2_groups.csv").open(encoding="utf-8"))
            if r["set"] == "promo" and not r["exclusion"]]
    neg = sorted((r for r in rows if r["label"] == "No Pathogenic"), key=lambda r: (int(r["rank_in_label"]), r["accession"]))
    pos = sorted((r for r in rows if r["label"] == "Pathogenic"), key=lambda r: (int(r["rank_in_label"]), r["accession"]))
    neg = neg[: cfg["maximum_negatives"]]
    pos = pos[: cfg["final_records"] - len(neg)]
    chosen = neg + pos
    fields = ["accession", "label", "genus", "taxon_cluster", "group_id", "nearest_dev_ani", "biosample",
              "sequence_sha256", "local_path", "rank_in_label"]
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(chosen)
    anis = [float(r["nearest_dev_ani"]) for r in chosen if r["nearest_dev_ani"]]
    receipt = {
        "schema_version": "helixguard-v2-promotion-seal-v1", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "SEALED_BEFORE_ANY_V2_INFERENCE_ON_THESE_RECORDS",
        "records": len(chosen), "labels": dict(Counter(r["label"] for r in chosen)),
        "genera": len({r["genus"] for r in chosen}),
        "gated_decision_allowed": len(neg) >= cfg["minimum_negatives_for_gated_decision"],
        "minimum_negatives_for_gated_decision": cfg["minimum_negatives_for_gated_decision"],
        "nearest_dev_ani_bins": {"<0.95": sum(a < 0.95 for a in anis), "0.95-0.98": sum(0.95 <= a < 0.98 for a in anis),
                                 ">=0.98": sum(a >= 0.98 for a in anis)},
        "manifest_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        "config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        "groups_sha256": hashlib.sha256((V2 / "bacterial_v2_groups.csv").read_bytes()).hexdigest(),
        "model_scores_consulted": False, "v2_inference_on_these_records_started": False,
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
