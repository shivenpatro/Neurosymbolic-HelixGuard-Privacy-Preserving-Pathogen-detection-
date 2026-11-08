#!/usr/bin/env python3
"""Filter the temporal candidate pool by exact and near-identity overlap."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import sourmash


ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "data/manifests/bacterial_temporal_candidate_v1.csv"
ACQUISITION = ROOT / "data/manifests/bacterial_temporal_acquisition_receipt_v1.csv"
CURRENT_RECORDS = [ROOT / "data/features/capstone_v1/development_dnabert_s_w16/records.csv",
                   ROOT / "data/features/capstone_v1/test_dnabert_s_w16/records.csv"]
CURRENT_CACHE = ROOT / ".cache/homology_sourmash_4_9_4_k31_scaled1000"
TEMPORAL_CACHE = ROOT / ".cache/temporal_homology_sourmash_4_9_4_k31_scaled1000"
OUTPUT = ROOT / "data/manifests/bacterial_temporal_evaluation_v1.csv"
REPORT = ROOT / "data/reports/temporal_cohort_freeze_v1.json"
OVERLAPS = ROOT / "data/reports/temporal_candidate_overlap_audit_v1.csv"
QUOTAS = {"Pathogenic": 154, "No Pathogenic": 46}


def read(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def iter_sequences(path: Path):
    with gzip.open(path, "rt", encoding="ascii") as handle:
        parts = []
        for raw in handle:
            line = raw.strip()
            if not line: continue
            if line.startswith(">"):
                if parts: yield "".join(parts)
                parts = []
            else: parts.append(line.upper())
        if parts: yield "".join(parts)


def temporal_sketch(accession: str, path: Path) -> sourmash.MinHash:
    TEMPORAL_CACHE.mkdir(parents=True, exist_ok=True)
    cache = TEMPORAL_CACHE / f"{accession}.json"
    if cache.is_file(): return sourmash.load_one_signature(str(cache), ksize=31).minhash
    mh = sourmash.MinHash(n=0, ksize=31, scaled=1000)
    for sequence in iter_sequences(path): mh.add_sequence(sequence, force=True)
    with cache.open("wt", encoding="utf-8") as handle:
        sourmash.save_signatures([sourmash.SourmashSignature(mh, name=accession)], handle)
    return mh


def main() -> int:
    candidates = read(CANDIDATE)
    receipts = {row["accession"]: row for row in read(ACQUISITION)}
    current = [row for path in CURRENT_RECORDS for row in read(path)]
    current_sketches = {row["accession"]: sourmash.load_one_signature(
        str(CURRENT_CACHE / f"{row['accession']}.json"), ksize=31).minhash for row in current}
    current_hashes = {row["sequence_sha256"] for row in current}
    sketches = {}; audit = []
    for index, row in enumerate(candidates, start=1):
        receipt = receipts.get(row["accession"])
        if not receipt or receipt["status"] != "ACQUIRED_VALIDATED":
            audit.append({"accession": row["accession"], "status": "EXCLUDED_UNAVAILABLE",
                          "closest_current_accession": "", "estimated_ani": "", "max_containment": ""})
            continue
        if receipt["sequence_sha256"] in current_hashes:
            audit.append({"accession": row["accession"], "status": "EXCLUDED_EXACT_SEQUENCE_OVERLAP",
                          "closest_current_accession": "", "estimated_ani": "1", "max_containment": "1"})
            continue
        mh = temporal_sketch(row["accession"], ROOT / receipt["local_path"]); sketches[row["accession"]] = mh
        best = (0.0, 0.0, "")
        for current_accession, current_mh in current_sketches.items():
            containment = float(mh.max_containment(current_mh))
            if containment <= 0: continue
            ani = float(mh.max_containment_ani(current_mh).ani)
            if (ani, containment) > best[:2]: best = (ani, containment, current_accession)
        status = "EXCLUDED_HIGH_RISK_CURRENT_OVERLAP" if best[0] >= 0.99 and best[1] >= 0.90 else "ELIGIBLE"
        audit.append({"accession": row["accession"], "status": status,
                      "closest_current_accession": best[2], "estimated_ani": f"{best[0]:.8f}",
                      "max_containment": f"{best[1]:.8f}"})
        if index % 20 == 0: print(f"audited {index}/{len(candidates)}", flush=True)
    audit_by_id = {row["accession"]: row for row in audit}
    eligible = [row for row in candidates if audit_by_id[row["accession"]]["status"] == "ELIGIBLE"]
    # Remove near-identical duplicates inside the temporal pool deterministically.
    kept = []
    for row in sorted(eligible, key=lambda value: (value["selection_rank"], value["accession"])):
        mh = sketches[row["accession"]]
        duplicate = False
        for previous in kept:
            other = sketches[previous["accession"]]
            containment = float(mh.max_containment(other))
            if containment >= 0.90 and float(mh.max_containment_ani(other).ani) >= 0.99:
                audit_by_id[row["accession"]]["status"] = "EXCLUDED_TEMPORAL_NEAR_DUPLICATE"
                duplicate = True; break
        if not duplicate: kept.append(row)
    selected = []
    for label, quota in QUOTAS.items():
        members = [row for row in kept if row["source_label"] == label]
        members.sort(key=lambda value: (value["selection_rank"], value["accession"]))
        selected.extend(members[:quota])
    if Counter(row["source_label"] for row in selected) != Counter(QUOTAS):
        raise RuntimeError("overlap-filtered temporal pool cannot satisfy the frozen 154/46 target")
    fields = ["accession", "genbank_accession", "source_label", "mapped_label", "organism", "species", "strain",
              "taxonomy_id", "assembly_level", "release_date", "selection_rank", "local_path", "archive_sha256",
              "sequence_sha256", "closest_current_accession", "estimated_ani", "max_containment"]
    output_rows = []
    for row in selected:
        receipt, similarity = receipts[row["accession"]], audit_by_id[row["accession"]]
        output_rows.append({**row, "local_path": receipt["local_path"], "archive_sha256": receipt["archive_sha256"],
                            "sequence_sha256": receipt["sequence_sha256"],
                            "closest_current_accession": similarity["closest_current_accession"],
                            "estimated_ani": similarity["estimated_ani"], "max_containment": similarity["max_containment"]})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(output_rows)
    with OVERLAPS.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["accession", "status", "closest_current_accession", "estimated_ani", "max_containment"])
        writer.writeheader(); writer.writerows(audit)
    report = {"schema_version": "helixguard-temporal-cohort-freeze-v1",
              "created_at_utc": datetime.now(timezone.utc).isoformat(),
              "status": "OVERLAP_REDUCED_TEMPORAL_COHORT_FROZEN_BEFORE_INFERENCE",
              "candidate_records": len(candidates), "final_records": len(output_rows),
              "class_counts": dict(Counter(row["source_label"] for row in output_rows)),
              "exclusion_counts": dict(Counter(row["status"] for row in audit)),
              "manifest_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
              "overlap_audit_sha256": hashlib.sha256(OVERLAPS.read_bytes()).hexdigest(),
              "tool": {"name": "sourmash", "version": "4.9.4", "ksize": 31, "scaled": 1000},
              "high_risk_thresholds": {"estimated_ani": 0.99, "max_containment": 0.90},
              "model_scores_consulted": False, "inference_started": False,
              "claim_boundary": "Overlap-reduced temporal evaluation; not an independent clinical benchmark."}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True)); return 0


if __name__ == "__main__": raise SystemExit(main())
