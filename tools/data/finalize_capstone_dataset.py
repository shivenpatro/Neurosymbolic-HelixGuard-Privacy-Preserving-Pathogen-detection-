#!/usr/bin/env python3
"""Freeze the available, exact-sequence-deduplicated capstone cohort snapshot."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
ACQUISITION = ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv"
OUTPUT = ROOT / "data/manifests/bacterial_capstone_experiment_manifest.csv"
SUMMARY = ROOT / "data/reports/capstone_dataset_snapshot.json"
REPORT = ROOT / "data/reports/CAPSTONE_DATASET_SNAPSHOT.md"
MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
SUCCESS = {"ACQUIRED", "REUSED_VERIFIED_DOWNLOAD", "REUSED_VERIFIED_PILOT"}

FIELDS = [
    "record_id", "accession", "genbank_accession", "organism", "strain",
    "taxonomy_id", "source_label", "mapped_label", "original_partition",
    "proposed_split", "ncbi_assembly_status", "acquisition_status",
    "archive_sha256", "sequence_sha256", "local_path", "contig_count",
    "total_bases", "ambiguity_bases", "experiment_status", "exclusion_reason",
    "duplicate_representative", "original_manifest_sha256", "snapshot_version",
]


class FinalizationError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise FinalizationError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    require(path.is_file(), f"missing input: {path.relative_to(ROOT)}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    require(reader.fieldnames is not None and all(None not in row for row in rows),
            f"malformed CSV: {path.relative_to(ROOT)}")
    return rows


def atomic_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, path)


def build() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    require(digest(MANIFEST) == MANIFEST_SHA256, "original manifest identity mismatch")
    manifest = read_csv(MANIFEST)
    acquisition_rows = read_csv(ACQUISITION)
    require(len(manifest) == 1000, "original manifest must contain 1,000 rows")
    require(len(acquisition_rows) == 1000, "acquisition must finish all 1,000 records before snapshot")
    acquisition = {row["accession"]: row for row in acquisition_rows}
    require(len(acquisition) == 1000, "acquisition accessions are not unique")

    representatives: dict[str, str] = {}
    rows: list[dict[str, Any]] = []
    duplicate_groups: dict[str, list[str]] = defaultdict(list)
    for source in manifest:
        accession = source["refseq_accession_version"]
        require(accession in acquisition, f"missing acquisition disposition: {accession}")
        acquired = acquisition[accession]
        status = "EXCLUDED_UNAVAILABLE"
        reason = acquired["acquisition_status"]
        representative = ""
        sequence_hash = acquired["sequence_sha256"]
        if acquired["acquisition_status"] in SUCCESS and acquired["gzip_fasta_status"] == "PASS":
            require(len(sequence_hash) == 64, f"verified record lacks sequence hash: {accession}")
            if sequence_hash in representatives:
                status = "EXCLUDED_EXACT_SEQUENCE_DUPLICATE"
                representative = representatives[sequence_hash]
                reason = f"normalized sequence content duplicates {representative}"
                duplicate_groups[sequence_hash].extend([representative, accession])
            else:
                status = "INCLUDED"
                reason = ""
                representatives[sequence_hash] = accession
        rows.append({
            "record_id": source["record_id"], "accession": accession,
            "genbank_accession": source["genbank_accession_version"],
            "organism": source["organism"], "strain": source["strain"],
            "taxonomy_id": source["taxonomy_id"], "source_label": source["source_phenotype"],
            "mapped_label": source["mapped_project_label"],
            "original_partition": source["original_partition"], "proposed_split": source["proposed_split"],
            "ncbi_assembly_status": acquired["ncbi_assembly_status"],
            "acquisition_status": acquired["acquisition_status"],
            "archive_sha256": acquired["archive_sha256"], "sequence_sha256": sequence_hash,
            "local_path": acquired["local_path"], "contig_count": acquired["contig_count"],
            "total_bases": acquired["total_bases"], "ambiguity_bases": acquired["ambiguity_bases"],
            "experiment_status": status, "exclusion_reason": reason,
            "duplicate_representative": representative,
            "original_manifest_sha256": MANIFEST_SHA256,
            "snapshot_version": "helixguard-capstone-dataset-snapshot-v1",
        })

    included = [row for row in rows if row["experiment_status"] == "INCLUDED"]
    require(len({row["sequence_sha256"] for row in included}) == len(included),
            "included cohort contains exact sequence duplicates")
    split_counts = Counter(row["proposed_split"] for row in included)
    class_by_split = Counter((row["proposed_split"], row["source_label"]) for row in included)
    for split in ("train", "validation", "test"):
        require(class_by_split[(split, "Pathogenic")] > 0 and class_by_split[(split, "No Pathogenic")] > 0,
                f"{split} lacks both classes after finalization")
    cross_split_duplicates = 0
    for sequence_hash in duplicate_groups:
        members = [row for row in rows if row["sequence_sha256"] == sequence_hash]
        cross_split_duplicates += len({row["proposed_split"] for row in members}) > 1
    summary = {
        "schema_version": "helixguard-capstone-dataset-snapshot-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "original_manifest_sha256": MANIFEST_SHA256,
        "acquisition_receipt_sha256": digest(ACQUISITION),
        "original_records": 1000,
        "included_records": len(included),
        "status_counts": dict(Counter(row["experiment_status"] for row in rows)),
        "included_split_counts": dict(split_counts),
        "included_class_by_split": {
            f"{split}:{label}": count for (split, label), count in sorted(class_by_split.items())
        },
        "exact_duplicate_group_count": len(duplicate_groups),
        "cross_split_exact_duplicate_group_count": cross_split_duplicates,
        "sequence_homology_independence_established": False,
        "source_label_semantics": "PathogenFinder2 bacterial pathogenic capacity in the human context",
        "test_access_for_model_selection": False,
    }
    return rows, summary


def render(summary: dict[str, Any]) -> str:
    classes = summary["included_class_by_split"]
    return f"""# HelixGuard capstone dataset snapshot

**Status:** `FROZEN_AVAILABLE_COHORT`  
**Original manifest:** `{summary['original_manifest_sha256']}`  
**Acquisition receipt:** `{summary['acquisition_receipt_sha256']}`

## Population

| Split | Included | Pathogenic | No Pathogenic |
|---|---:|---:|---:|
| Train | {summary['included_split_counts'].get('train', 0)} | {classes.get('train:Pathogenic', 0)} | {classes.get('train:No Pathogenic', 0)} |
| Validation | {summary['included_split_counts'].get('validation', 0)} | {classes.get('validation:Pathogenic', 0)} | {classes.get('validation:No Pathogenic', 0)} |
| Test | {summary['included_split_counts'].get('test', 0)} | {classes.get('test:Pathogenic', 0)} | {classes.get('test:No Pathogenic', 0)} |

Original records: {summary['original_records']}. Included exact assemblies after availability and exact-sequence deduplication: {summary['included_records']}.

## Exclusions and leakage boundary

Status counts: `{json.dumps(summary['status_counts'], sort_keys=True)}`.

Exact duplicate groups: {summary['exact_duplicate_group_count']}; cross-split exact duplicate groups: {summary['cross_split_exact_duplicate_group_count']}. Only the first original-manifest occurrence of identical normalized sequence content is retained. No accession version is substituted.

The official split is preserved for every included record. Exact duplication is addressed, but sequence-homology independence is **not established**; that limitation must remain in model and report claims.

## Label and test boundary

Labels remain the PathogenFinder2 operational labels for bacterial pathogenic capacity in the human context. No taxonomy, annotation hit or model output changes them. The test split is acquired and frozen but is not used for development selection.
"""


def main() -> int:
    try:
        rows, summary = build()
        atomic_csv(OUTPUT, rows)
        summary["snapshot_manifest_sha256"] = digest(OUTPUT)
        SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        REPORT.write_text(render(summary), encoding="utf-8")
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    except (FinalizationError, OSError, ValueError) as exc:
        print(f"STOP: {exc}", file=os.sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
