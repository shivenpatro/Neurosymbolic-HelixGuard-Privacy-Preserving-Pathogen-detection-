#!/usr/bin/env python3
"""Metadata-only NCBI assembly review. Never reads sequence/archive files."""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "manifests" / "bacterial_cohort_proposed.csv"
INPUT = ROOT / "data" / "reports" / "phase3e" / "metadata_lookup_2026-11-07" / "ncbi_assembly_metadata.jsonl"
OUT_DIR = INPUT.parent
RECORD_CSV = OUT_DIR / "ncbi_metadata_by_accession.csv"
GROUP_CSV = OUT_DIR / "ncbi_metadata_relationships.csv"
REPORT = ROOT / "data" / "reports" / "phase3e" / "NCBI_METADATA_LOOKUP_REPORT_2026-11-07.md"


def load_manifest():
    with MANIFEST.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_accession = {row["refseq_accession_version"]: row for row in rows}
    if len(rows) != 1000 or len(by_accession) != len(rows):
        raise SystemExit("Manifest row count or accession uniqueness check failed.")
    return rows, by_accession


def load_reports():
    rows = []
    with INPUT.open(encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise SystemExit(f"Invalid JSONL at line {line_number}: {exc}") from exc
    return rows


def main():
    manifest_rows, manifest = load_manifest()
    reports = load_reports()
    if len(reports) != 1000:
        raise SystemExit(f"Expected 1000 metadata reports; received {len(reports)}.")

    output = []
    unmatched = []
    seen = collections.Counter()
    for item in reports:
        accession = item.get("accession") or item.get("current_accession")
        if accession not in manifest:
            unmatched.append(accession or "<missing accession>")
            continue
        seen[accession] += 1
        proposed = manifest[accession]
        assembly = item.get("assembly_info") or {}
        biosample = assembly.get("biosample") or {}
        ani = item.get("average_nucleotide_identity") or {}
        organism = item.get("organism") or {}
        row = {
            "accession": accession,
            "proposed_split": proposed["proposed_split"],
            "source_taxonomy_id": proposed.get("taxonomy_id", ""),
            "ncbi_taxonomy_id": organism.get("tax_id", ""),
            "ncbi_organism_name": organism.get("organism_name", ""),
            "assembly_status": assembly.get("assembly_status", "NOT_REPORTED"),
            "assembly_level": assembly.get("assembly_level", ""),
            "biosample_accession": biosample.get("accession", ""),
            "bioproject_accession": assembly.get("bioproject_accession", ""),
            "submitter": assembly.get("submitter", ""),
            "current_accession": item.get("current_accession", ""),
            "paired_accession": item.get("paired_accession", ""),
            "taxonomy_check_status": ani.get("taxonomy_check_status", "NOT_REPORTED"),
            "ani_match_status": ani.get("match_status", "NOT_REPORTED"),
        }
        output.append(row)

    if unmatched:
        raise SystemExit(f"Returned metadata included {len(unmatched)} unmatched records: {unmatched[:10]}")
    duplicates = [accession for accession, count in seen.items() if count != 1]
    if duplicates or len(output) != len(manifest_rows) or set(seen) != set(manifest):
        raise SystemExit(
            f"Accession reconciliation failed: output={len(output)}, "
            f"unique={len(seen)}, duplicate_or_nonunit={len(duplicates)}."
        )
    output.sort(key=lambda row: row["accession"])

    record_fields = list(output[0].keys())
    with RECORD_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=record_fields)
        writer.writeheader()
        writer.writerows(output)

    groups = []
    for key in ("biosample_accession", "bioproject_accession", "ncbi_taxonomy_id"):
        buckets = collections.defaultdict(list)
        for row in output:
            value = str(row[key]).strip()
            if value:
                buckets[value].append(row)
        for value, members in buckets.items():
            splits = sorted({member["proposed_split"] for member in members})
            groups.append({
                "relationship_type": key,
                "relationship_id": value,
                "record_count": len(members),
                "split_membership": ";".join(splits),
                "cross_split": str(len(splits) > 1).upper(),
                "accessions": ";".join(member["accession"] for member in members),
            })

    with GROUP_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["relationship_type", "relationship_id", "record_count",
                        "split_membership", "cross_split", "accessions"],
        )
        writer.writeheader()
        writer.writerows(sorted(groups, key=lambda row: (row["relationship_type"], row["relationship_id"])))

    def counts(field):
        return collections.Counter(row[field] or "MISSING" for row in output)

    def cross_split(field):
        return [
            row for row in groups
            if row["relationship_type"] == field and row["cross_split"] == "TRUE"
        ]

    biosample_missing = sum(not row["biosample_accession"] for row in output)
    summary = {
        "assembly_status": counts("assembly_status"),
        "taxonomy_check_status": counts("taxonomy_check_status"),
        "ani_match_status": counts("ani_match_status"),
    }
    bs_cross = cross_split("biosample_accession")
    bp_cross = cross_split("bioproject_accession")
    tax_cross = cross_split("ncbi_taxonomy_id")
    current_diff = sum(
        bool(row["current_accession"]) and row["current_accession"] != row["accession"]
        for row in output
    )
    missing_fields = {
        "biosample": biosample_missing,
        "bioproject": sum(not row["bioproject_accession"] for row in output),
        "submitter": sum(not row["submitter"] for row in output),
        "ncbi_taxonomy_id": sum(not row["ncbi_taxonomy_id"] for row in output),
    }

    def md_table(counter):
        return "\n".join(f"| {name} | {count} |" for name, count in sorted(counter.items()))

    report = f"""# NCBI assembly metadata lookup — 7 November 2026

**Scope:** NCBI Datasets assembly metadata only. No genome packages, FASTA, sequence reports or new sequence comparisons were requested.
**Tool:** NCBI Datasets CLI 18.41.0.
**Retrieval:** one metadata-summary command using the 1,000 accession list derived from the unchanged proposed manifest.
**Exit status:** 0.
**Classifier status:** NOT TRAINED.
**Eligibility promotion:** NONE.

## 1. Accession reconciliation

- Proposed manifest rows: {len(manifest_rows)}
- NCBI metadata JSONL records: {len(reports)}
- Matched unique accession records: {len(output)}
- Unmatched records: {len(unmatched)}
- Duplicate/non-unit accession matches: {len(duplicates)}
- Records whose current accession differs from the requested accession: {current_diff}

All 1,000 requested accessions reconciled one-to-one with the returned metadata records.

## 2. Current assembly status

| NCBI assembly status | Records |
|---|---:|
{md_table(summary["assembly_status"])}

## 3. BioSample, BioProject and taxonomy metadata

| Metadata field | Missing records |
|---|---:|
| BioSample accession | {missing_fields["biosample"]} |
| BioProject accession | {missing_fields["bioproject"]} |
| Submitter | {missing_fields["submitter"]} |
| NCBI organism taxonomy ID | {missing_fields["ncbi_taxonomy_id"]} |

### BioSample IDs shared across proposed splits

- Cross-split BioSample groups: {len(bs_cross)}
- Distinct BioSample IDs with cross-split membership are listed in `ncbi_metadata_relationships.csv`.
- Same-BioSample records across splits are metadata relationship flags requiring review; they are not automatically re-labelled or reassigned.

### BioProject IDs shared across proposed splits

- Cross-split BioProject groups: {len(bp_cross)}
- BioProject membership is a project-level relationship and is not, on its own, proof that two records are the same biological sample.

### NCBI taxonomy IDs shared across proposed splits

- Cross-split NCBI taxonomy-ID groups: {len(tax_cross)}
- These NCBI assembly taxonomy IDs are reported separately from the PathogenFinder2 source phenotype taxonomy IDs in the proposed manifest.

## 4. NCBI taxonomy-check metadata

| NCBI taxonomy check status | Records |
|---|---:|
{md_table(summary["taxonomy_check_status"])}

| NCBI ANI match status (reported categorical field) | Records |
|---|---:|
{md_table(summary["ani_match_status"])}

These are categorical status fields reported by NCBI. This report did not calculate ANI, compare sequences or independently validate the NCBI result. Any non-OK, missing or unexpected state must be manually reviewed; it is not an automatic label change or eligibility decision.

## 5. Generated metadata-only artifacts

- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_assembly_metadata.jsonl` — raw NCBI assembly metadata summary.
- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_by_accession.csv` — one reconciled row per proposed accession.
- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_relationships.csv` — BioSample, BioProject and NCBI taxonomy-ID group membership.
- `data/reports/phase3e/NCBI_METADATA_LOOKUP_REPORT_2026-11-07.md` — this report.

## 6. Governance interpretation

This lookup improves metadata availability for all 1,000 proposed records. It does not itself complete provenance review. In particular:
- metadata presence does not prove the original phenotype assertion;
- assembly status does not establish suitability for the proposed study;
- BioProject sharing is not equivalent to shared BioSample;
- an NCBI taxonomy check is not an independent project-side biological review;
- an NCBI-provided ANI category is not a new HelixGuard sequence-homology assessment;
- public availability does not resolve every submitter-specific right or redistribution term.

No field in the existing acquisition, provenance or eligibility ledgers was promoted by this script. The 20-acquired / 980-outstanding counts remain unchanged; no sequence archive was acquired.

## 7. Explicit non-execution statement

This script reads only the proposed metadata manifest and the NCBI JSONL assembly metadata response. It does not read or process FASTA, genome archives, sequence reports or model representations; it does not calculate sequence similarity, train/evaluate a classifier, access sealed-test performance outcomes or alter Git state.
"""
    REPORT.write_text(report, encoding="utf-8")

    print(f"manifest_rows={len(manifest_rows)}")
    print(f"metadata_rows={len(output)}")
    print(f"exact_accession_reconciliation=PASS")
    print(f"biosample_missing={missing_fields['biosample']}")
    print(f"biosample_cross_split_groups={len(bs_cross)}")
    print(f"bioproject_cross_split_groups={len(bp_cross)}")
    print(f"ncbi_taxonomy_cross_split_groups={len(tax_cross)}")
    print(f"current_accession_differs={current_diff}")
    print("assembly_status=" + json.dumps(dict(summary["assembly_status"]), sort_keys=True))
    print("taxonomy_check_status=" + json.dumps(dict(summary["taxonomy_check_status"]), sort_keys=True))
    print("ani_match_status=" + json.dumps(dict(summary["ani_match_status"]), sort_keys=True))
    print(f"record_csv={RECORD_CSV}")
    print(f"group_csv={GROUP_CSV}")
    print(f"report={REPORT}")


if __name__ == "__main__":
    main()
