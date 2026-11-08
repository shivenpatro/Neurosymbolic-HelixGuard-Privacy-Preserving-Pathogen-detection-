#!/usr/bin/env python3
"""Freeze a deterministic 300-record PathogenFinder2 temporal candidate pool."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT / "data/source_metadata/METADATA_PF2DB.tsv"
LATER = ROOT / "data/source_metadata/METADATA_2024strain.tsv"
CURRENT_RECORDS = [
    ROOT / "data/features/capstone_v1/development_dnabert_s_w16/records.csv",
    ROOT / "data/features/capstone_v1/test_dnabert_s_w16/records.csv",
]
OUTPUT = ROOT / "data/manifests/bacterial_temporal_candidate_v1.csv"
RECEIPT = ROOT / "data/reports/temporal_candidate_freeze_v1.json"
SEED = "20261108"
QUOTAS = {"Pathogenic": 231, "No Pathogenic": 69}


def rows(path: Path, delimiter: str = ",") -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def normalized(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def accession_values(row: dict[str, str]) -> set[str]:
    return {value for key, value in row.items() if "accession" in key.lower() and value}


def rank(accession: str) -> str:
    return hashlib.sha256(f"{SEED}\0{accession}".encode()).hexdigest()


def main() -> int:
    main = rows(MAIN, "\t")
    later = rows(LATER, "\t")
    main_accessions = set().union(*(accession_values(row) for row in main))
    current_accessions = {row["accession"] for path in CURRENT_RECORDS for row in rows(path)}
    main_by_refseq = {row.get("Assembly Accession RefSeq", ""): row for row in main}
    current_groups = set()
    for accession in current_accessions:
        row = main_by_refseq.get(accession, {})
        current_groups.add((normalized(row.get("Species_DBs", "")), normalized(row.get("Strain_DBs", ""))))
    current_groups.discard(("", ""))
    audit = []
    eligible = []
    for row in later:
        accession = row.get("assembly_accession_refseq", "").strip()
        label = row.get("PathoPhenotype", "").strip()
        group = (normalized(row.get("Species_DBs", "")), normalized(row.get("Strain_DBs", "")))
        reasons = []
        if not accession or not row.get("FTP path refseq", "").strip():
            reasons.append("missing_refseq_or_ftp")
        if accession in main_accessions or row.get("assembly_accession_genbank", "") in main_accessions:
            reasons.append("exact_main_accession_overlap")
        if group in current_groups and group != ("", ""):
            reasons.append("species_strain_metadata_overlap_current_cohort")
        if label not in QUOTAS:
            reasons.append("unsupported_label")
        item = {
            "accession": accession, "genbank_accession": row.get("assembly_accession_genbank", ""),
            "source_label": label, "mapped_label": (
                "PATHOGEN_CAPACITY_HUMAN_CONTEXT" if label == "Pathogenic"
                else "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"
            ),
            "organism": row.get("Organism Name Refseq", ""), "species": row.get("Species_DBs", ""),
            "strain": row.get("Strain_DBs", ""), "taxonomy_id": row.get("TaxID refseq", ""),
            "assembly_level": row.get("assembly_level_refseq", ""),
            "release_date": row.get("seq_rel_date_refseq", ""),
            "ftp_path": row.get("FTP path refseq", ""), "selection_rank": rank(accession),
            "exclusion_reasons": ";".join(reasons),
        }
        audit.append(item)
        if not reasons:
            eligible.append(item)
    selected = []
    for label, quota in QUOTAS.items():
        members = sorted((item for item in eligible if item["source_label"] == label),
                         key=lambda item: (item["selection_rank"], item["accession"]))
        if len(members) < quota:
            raise RuntimeError(f"temporal source lacks {quota} eligible {label} records")
        selected.extend(members[:quota])
    selected.sort(key=lambda item: (item["source_label"], item["selection_rank"]))
    fields = ["accession", "genbank_accession", "source_label", "mapped_label", "organism", "species",
              "strain", "taxonomy_id", "assembly_level", "release_date", "ftp_path", "selection_rank"]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(selected)
    receipt = {
        "schema_version": "helixguard-temporal-candidate-freeze-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "CANDIDATE_POOL_FROZEN_BEFORE_INFERENCE",
        "seed": SEED, "source_rows": len(later), "candidate_records": len(selected),
        "class_counts": dict(Counter(item["source_label"] for item in selected)),
        "exact_main_accession_overlaps_excluded": sum("exact_main_accession_overlap" in item["exclusion_reasons"] for item in audit),
        "metadata_group_overlaps_excluded": sum("species_strain_metadata_overlap_current_cohort" in item["exclusion_reasons"] for item in audit),
        "manifest_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "selection_consulted_model_scores": False, "inference_started": False,
        "source_sha256": {MAIN.name: hashlib.sha256(MAIN.read_bytes()).hexdigest(),
                          LATER.name: hashlib.sha256(LATER.read_bytes()).hexdigest()},
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
