#!/usr/bin/env python3
"""Convert raw NCBI Datasets JSON-lines output (UTF-16 from PowerShell redirection)
to UTF-8 and flatten the fields HelixGuard v2 needs into one CSV per input."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/v2"

FIELDS = [
    "accession", "current_accession", "paired_accession", "assembly_status", "assembly_level",
    "organism_name", "tax_id", "infraspecific_strain", "biosample", "bioproject",
    "release_date", "taxonomy_check_status", "submitted_species", "best_ani_match_species",
    "best_ani", "contig_n50", "contig_count", "total_sequence_length", "gc_percent",
    "checkm_completeness", "checkm_contamination", "refseq_category", "annotation_name",
]


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def get(d, *keys, default=""):
    for key in keys:
        if not isinstance(d, dict) or key not in d:
            return default
        d = d[key]
    return d


def flatten(record: dict) -> dict:
    info = record.get("assembly_info", {})
    stats = record.get("assembly_stats", {})
    ani = record.get("average_nucleotide_identity", {})
    bio = info.get("biosample", {})
    org = record.get("organism", {})
    return {
        "accession": record.get("accession", ""),
        "current_accession": record.get("current_accession", ""),
        "paired_accession": record.get("paired_accession", ""),
        "assembly_status": info.get("assembly_status", ""),
        "assembly_level": info.get("assembly_level", ""),
        "organism_name": org.get("organism_name", ""),
        "tax_id": org.get("tax_id", ""),
        "infraspecific_strain": get(org, "infraspecific_names", "strain"),
        "biosample": bio.get("accession", ""),
        "bioproject": info.get("bioproject_accession", ""),
        "release_date": info.get("release_date", ""),
        "taxonomy_check_status": ani.get("taxonomy_check_status", ""),
        "submitted_species": ani.get("submitted_species", ""),
        "best_ani_match_species": get(ani, "best_ani_match", "organism_name"),
        "best_ani": get(ani, "best_ani_match", "ani"),
        "contig_n50": stats.get("contig_n50", ""),
        "contig_count": stats.get("number_of_contigs", ""),
        "total_sequence_length": stats.get("total_sequence_length", ""),
        "gc_percent": stats.get("gc_percent", ""),
        "checkm_completeness": get(record, "checkm_info", "completeness"),
        "checkm_contamination": get(record, "checkm_info", "contamination"),
        "refseq_category": info.get("refseq_category", ""),
        "annotation_name": get(record, "annotation_info", "name"),
    }


def convert(name: str) -> int:
    source = CACHE / f"ncbi_{name}.jsonl"
    text = read_text(source)
    utf8 = CACHE / f"ncbi_{name}.utf8.jsonl"
    rows, bad = [], 0
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(flatten(json.loads(line)))
            lines.append(line)
        except json.JSONDecodeError:
            bad += 1
    utf8.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (CACHE / f"ncbi_{name}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: records={len(rows)} unparseable_lines={bad}")
    return len(rows)


if __name__ == "__main__":
    for item in ("later", "dev"):
        convert(item)
    sys.exit(0)
