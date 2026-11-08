#!/usr/bin/env python3
"""Audit exact and FracMinHash cross-split similarity without changing splits."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import sourmash


ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "data/features/capstone_v1/development_dnabert_s_w16/records.csv"
TEST_RECORDS = ROOT / "data/features/capstone_v1/test_dnabert_s_w16/records.csv"
METADATA = ROOT / "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_by_accession.csv"
OUTPUT = ROOT / "data/reports/homology_audit_v1"
CACHE = ROOT / ".cache/homology_sourmash_4_9_4_k31_scaled1000"
KSIZE = 31
SCALED = 1000


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def save_csv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def sequences(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="ascii") as handle:
        parts: list[str] = []
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if parts:
                    yield "".join(parts)
                parts = []
            else:
                parts.append(line.upper())
        if parts:
            yield "".join(parts)


def sketch(row: dict[str, str]) -> sourmash.MinHash:
    CACHE.mkdir(parents=True, exist_ok=True)
    cache = CACHE / f"{row['accession']}.json"
    if cache.is_file():
        sig = sourmash.load_one_signature(str(cache), ksize=KSIZE)
        return sig.minhash
    mh = sourmash.MinHash(n=0, ksize=KSIZE, scaled=SCALED)
    for sequence in sequences(ROOT / row["local_path"]):
        mh.add_sequence(sequence, force=True)
    if len(mh) == 0:
        raise ValueError(f"empty sourmash sketch: {row['accession']}")
    signature = sourmash.SourmashSignature(mh, name=row["accession"])
    with cache.open("wt", encoding="utf-8") as handle:
        sourmash.save_signatures([signature], handle)
    return mh


def main() -> int:
    records = read_csv(RECORDS) + read_csv(TEST_RECORDS)
    if len(records) != 933 or len({row["accession"] for row in records}) != 933:
        raise RuntimeError("homology audit requires the exact 933-record frozen cohort")
    split_order = {"train": 0, "validation": 1, "test": 2}
    records.sort(key=lambda row: (split_order[row["proposed_split"]], row["accession"]))
    metadata = {row["accession"]: row for row in read_csv(METADATA)} if METADATA.is_file() else {}
    sketches = {}
    for index, row in enumerate(records, start=1):
        sketches[row["accession"]] = sketch(row)
        if index % 25 == 0 or index == len(records):
            print(f"sketched {index}/{len(records)}", flush=True)
    exact_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in records:
        exact_groups[row["sequence_sha256"]].append(row)
    exact_rows = []
    for digest, group in exact_groups.items():
        if len(group) > 1:
            exact_rows.append({"sequence_sha256": digest, "accessions": ";".join(item["accession"] for item in group),
                               "splits": ";".join(item["proposed_split"] for item in group),
                               "cross_split": len({item["proposed_split"] for item in group}) > 1})
    pairs = []
    checked = 0
    for left_index, left in enumerate(records):
        for right in records[left_index + 1:]:
            if left["proposed_split"] == right["proposed_split"]:
                continue
            checked += 1
            left_sketch, right_sketch = sketches[left["accession"]], sketches[right["accession"]]
            containment = float(left_sketch.max_containment(right_sketch))
            if containment <= 0:
                continue
            ani = float(left_sketch.max_containment_ani(right_sketch).ani)
            if ani < 0.95:
                continue
            left_meta, right_meta = metadata.get(left["accession"], {}), metadata.get(right["accession"], {})
            pairs.append({
                "left_accession": left["accession"], "left_split": left["proposed_split"],
                "right_accession": right["accession"], "right_split": right["proposed_split"],
                "estimated_ani": f"{ani:.8f}", "max_containment": f"{containment:.8f}",
                "related_ge_0_95": True,
                "high_risk_near_identity": ani >= 0.99 and containment >= 0.90,
                "same_biosample": bool(left_meta.get("biosample_accession") and
                                        left_meta.get("biosample_accession") != "NOT_REPORTED" and
                                        left_meta.get("biosample_accession") == right_meta.get("biosample_accession")),
                "same_strain_text": bool(left.get("strain") and left.get("strain") == right.get("strain")),
            })
    pair_fields = ["left_accession", "left_split", "right_accession", "right_split", "estimated_ani",
                   "max_containment", "related_ge_0_95", "high_risk_near_identity", "same_biosample",
                   "same_strain_text"]
    save_csv(OUTPUT / "cross_split_related_pairs.csv", pairs, pair_fields)
    save_csv(OUTPUT / "exact_sequence_groups.csv", exact_rows,
             ["sequence_sha256", "accessions", "splits", "cross_split"])
    summary = {
        "schema_version": "helixguard-homology-audit-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "COMPLETE_REPORT_ONLY_NO_SPLIT_CHANGES",
        "cohort_records": len(records), "cross_split_pairs_checked": checked,
        "tool": {"name": "sourmash", "version": "4.9.4", "ksize": KSIZE, "scaled": SCALED,
                 "molecule": "DNA", "canonical_kmers": True},
        "thresholds": {"reported_estimated_ani": 0.95, "high_risk_estimated_ani": 0.99,
                       "high_risk_max_containment": 0.90},
        "exact_duplicate_groups": len(exact_rows),
        "cross_split_related_pairs_ge_0_95": len(pairs),
        "cross_split_high_risk_pairs": sum(row["high_risk_near_identity"] for row in pairs),
        "split_or_model_changed": False,
        "claim_boundary": (
            "FracMinHash ANI is an estimated k-mer similarity audit. The existing split and fitted model were not changed; "
            "results qualify, rather than erase, the original performance claims."
        ),
        "artifact_sha256": {
            "cross_split_related_pairs.csv": hashlib.sha256((OUTPUT / "cross_split_related_pairs.csv").read_bytes()).hexdigest(),
            "exact_sequence_groups.csv": hashlib.sha256((OUTPUT / "exact_sequence_groups.csv").read_bytes()).hexdigest(),
        },
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
