#!/usr/bin/env python3
"""Reconcile HelixGuard dataset evidence without reading biological content.

The command imports existing administrative receipts, validates exact identities,
and writes a concise readiness summary. It never opens genome archives, changes
review decisions, promotes eligibility, or accesses sealed-test outcomes.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
SOURCE_METADATA = ROOT / "data/source_metadata/METADATA_PF2DB.tsv"
PILOT_RECEIPT = ROOT / "data/manifests/bacterial_pilot20_retrieval_receipt.csv"
PILOT_HASHES = ROOT / "data/manifests/bacterial_pilot20_archive_hashes_v2.csv"
PILOT_QC = ROOT / "data/manifests/bacterial_pilot20_independent_qc_v2.csv"
LEDGER = ROOT / "data/governance/eligibility_ledger.csv"
ACQUISITION = ROOT / "data/governance/acquisition_register.csv"
PROVENANCE = ROOT / "data/governance/provenance_receipts.csv"
METADATA_QUEUE = ROOT / "data/governance/pretraining/metadata_review_queue.csv"
BIOPROJECT_DOSSIER = ROOT / "data/governance/pretraining/bioproject_relationship_dossier.csv"
DECISIONS = ROOT / "data/governance/pretraining/review_decisions.csv"
OPERATOR_RECEIPTS = ROOT / "data/governance/workbench/development_acquisition_receipts.csv"

SUMMARY = ROOT / "data/reports/phase2_dataset_readiness.json"
REPORT = ROOT / "data/reports/PHASE2_DATASET_FINALIZATION_REPORT.md"
PILOT_STATUS = ROOT / "data/governance/pilot20_evidence_status.csv"
ADMIN_REGISTER = ROOT / "data/governance/dataset_administrative_register.csv"

MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
SOURCE_SHA256 = "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
SOURCE_REVISION = "3837caf6710da5da3038f5d1246dd82ab26e003a"
LABEL_MAP = {
    "Pathogenic": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
    "No Pathogenic": "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT",
}
EXPECTED_SPLITS = {"train": 600, "validation": 200, "test": 200}
EXPECTED_PARTITIONS = {"train": {"1", "2", "4"}, "validation": {"3"}, "test": {"5"}}
VERSION = "helixguard-phase2-dataset-finalization-v1"
OPERATOR_RECEIPT_FIELDS = [
    "receipt_event_id", "accession", "original_partition", "original_source_label_reference",
    "acquisition_operator", "acquisition_date", "retrieval_receipt_reference",
    "recorded_checksum_reference", "independent_qc_receipt_reference",
    "operator_attestation_reference",
]

PILOT_FIELDS = [
    "accession", "proposed_split", "original_partition", "source_label",
    "mapped_project_label", "acquisition_status", "acquisition_receipt_id",
    "retrieval_receipt_reference", "checksum_reference", "qc_reference",
    "source_label_reference", "source_label_trace_status", "provenance_status",
    "eligibility_status", "metadata_review_status", "bioproject_review_status",
    "evidence_outcome", "next_required_action", "register_version",
]
ADMIN_FIELDS = [
    "accession", "original_partition", "proposed_split", "source_label",
    "mapped_project_label", "acquisition_status", "retrieval_receipt_reference",
    "checksum_reference", "independent_qc_reference", "source_label_reference",
    "provenance_reviewer_status", "metadata_review_status", "decision_event_ids",
    "current_administrative_disposition", "outstanding_issues", "register_version",
]


class DatasetFinalizationError(RuntimeError):
    """Raised when administrative dataset evidence fails closed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise DatasetFinalizationError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path, delimiter: str = ",") -> list[dict[str, str]]:
    try:
        display_path: Path | str = path.relative_to(ROOT)
    except ValueError:
        display_path = path
    require(path.is_file(), f"missing administrative input: {display_path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        require(reader.fieldnames is not None, f"missing CSV header: {display_path}")
        rows = list(reader)
    require(all(None not in row for row in rows), f"malformed CSV: {display_path}")
    return rows


def unique_index(rows: list[dict[str, str]], field: str, label: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for row in rows:
        key = row.get(field, "")
        require(key != "", f"{label} has blank {field}")
        require(key not in result, f"{label} has duplicate {field}: {key}")
        result[key] = row
    return result


def csv_bytes(rows: list[dict[str, Any]], fields: list[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def count_matrix(rows: list[dict[str, str]], predicate=lambda _row: True) -> dict[str, dict[str, Any]]:
    matrix: dict[str, dict[str, Any]] = {}
    for split in ("train", "validation", "test"):
        selected = [row for row in rows if row["proposed_split"] == split and predicate(row)]
        labels = Counter(row["source_label"] for row in selected)
        matrix[split] = {
            "total": len(selected),
            "source_labels": {
                "Pathogenic": labels["Pathogenic"],
                "No Pathogenic": labels["No Pathogenic"],
            },
        }
    return matrix


def reconcile_accession_sets(
    reference_rows: list[dict[str, str]],
    observed_rows: list[dict[str, str]],
    reference_field: str,
    observed_field: str,
    label: str,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    reference = unique_index(reference_rows, reference_field, f"{label} reference")
    observed = unique_index(observed_rows, observed_field, f"{label} observed")
    missing = sorted(set(reference) - set(observed))
    unexpected = sorted(set(observed) - set(reference))
    require(not missing, f"{label} missing accessions: {', '.join(missing)}")
    require(not unexpected, f"{label} unexpected accessions: {', '.join(unexpected)}")
    return reference, observed


def validate_source_mapping(
    manifest_row: dict[str, str],
    source_row: dict[str, str],
    referenced_line_accession: str,
) -> None:
    accession = manifest_row["refseq_accession_version"]
    require(source_row["Assembly Accession RefSeq"] == accession,
            f"source accession mismatch for {accession}")
    require(source_row["PathoPhenotype"] == manifest_row["source_phenotype"],
            f"source-label mismatch for {accession}")
    require(LABEL_MAP.get(source_row["PathoPhenotype"]) == manifest_row["mapped_project_label"],
            f"project-label mapping mismatch for {accession}")
    require(source_row["Partition"] == manifest_row["original_partition"],
            f"source-partition mismatch for {accession}")
    require(source_row["Assembly Accession Genbank"] == manifest_row["genbank_accession_version"],
            f"source GenBank accession mismatch for {accession}")
    require(referenced_line_accession == accession, f"source row reference mismatch for {accession}")


def validate_pilot_evidence(
    accession: str,
    manifest_row: dict[str, str],
    receipt: dict[str, str],
    archive: dict[str, str],
    quality: dict[str, str],
    registered: dict[str, str],
) -> None:
    require(receipt["accession"] == accession, f"retrieval accession mismatch: {accession}")
    require(receipt["retrieval_status"] == "SUCCESS", f"retrieval receipt is not successful: {accession}")
    require(receipt["original_partition"] == manifest_row["original_partition"],
            f"retrieval partition mismatch: {accession}")
    require(receipt["source_phenotype"] == manifest_row["source_phenotype"],
            f"retrieval source-label mismatch: {accession}")
    require(receipt["mapped_label"] == manifest_row["mapped_project_label"],
            f"retrieval mapped-label mismatch: {accession}")
    require(receipt["fna_gz_sha256"] == archive["compressed_gz_sha256"] == quality["compressed_gz_sha256"],
            f"receipt/hash/QC checksum mismatch: {accession}")
    require(archive["file_found"] == "True" and archive["gzip_ok"] == "True",
            f"archive receipt is incomplete: {accession}")
    require(quality["file_found"] == "True" and quality["gzip_ok"] == "True",
            f"QC receipt is incomplete: {accession}")
    require(quality["qc_status"].startswith("PASS_") and quality["hash_match_historical"] == "MATCH",
            f"QC receipt does not pass administrative validation: {accession}")
    require(registered["accession"] == accession and registered["acquisition_status"] == "ACQUIRED",
            f"acquisition register mismatch: {accession}")
    require(registered["verification_status"] == "EVIDENCE_RECORDED",
            f"acquisition register lacks recorded evidence: {accession}")


def validate_source_trace(manifest: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    require(sha256(SOURCE_METADATA) == SOURCE_SHA256, "PathogenFinder2 source metadata SHA-256 mismatch")
    source_rows = read_csv(SOURCE_METADATA, delimiter="\t")
    source = unique_index(source_rows, "Assembly Accession RefSeq", "PathogenFinder2 source metadata")
    trace: dict[str, dict[str, str]] = {}
    for row in manifest:
        accession = row["refseq_accession_version"]
        require(row["source_repository_revision"] == SOURCE_REVISION,
                f"unexpected source revision for {accession}")
        require(row["source_metadata_sha256"] == SOURCE_SHA256,
                f"unexpected source hash for {accession}")
        require(row["source_metadata_file"] == "METADATA_PF2DB.tsv",
                f"unexpected source metadata file for {accession}")
        require(accession in source, f"manifest accession absent from PathogenFinder2 source: {accession}")
        original = source[accession]
        line_number = int(row["source_row_number"])
        require(line_number >= 2, f"invalid source row reference for {accession}")
        validate_source_mapping(row, original, source_rows[line_number - 2]["Assembly Accession RefSeq"])
        trace[accession] = {
            "status": "SOURCE_LABEL_TRACE_AVAILABLE",
            "reference": f"data/source_metadata/METADATA_PF2DB.tsv#line={line_number}",
        }
    return trace


def build_summary() -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, str]]]:
    require(sha256(MANIFEST) == MANIFEST_SHA256, "original manifest SHA-256 mismatch")
    manifest = read_csv(MANIFEST)
    require(len(manifest) == 1000, "original manifest must contain 1,000 records")
    manifest_by_accession = unique_index(manifest, "refseq_accession_version", "original manifest")
    require(Counter(row["proposed_split"] for row in manifest) == Counter(EXPECTED_SPLITS),
            "original 600/200/200 split changed")
    for split, partitions in EXPECTED_PARTITIONS.items():
        observed = {row["original_partition"] for row in manifest if row["proposed_split"] == split}
        require(observed == partitions, f"original partition mapping changed for {split}")
    require(all(row["mapped_project_label"] == LABEL_MAP.get(row["source_phenotype"]) for row in manifest),
            "manifest contains unsupported source-label mapping")
    normalized_manifest = [
        {**row, "accession": row["refseq_accession_version"], "source_label": row["source_phenotype"]}
        for row in manifest
    ]
    source_trace = validate_source_trace(manifest)

    ledger = read_csv(LEDGER)
    ledger_by_accession = unique_index(ledger, "accession", "eligibility ledger")
    acquisition = read_csv(ACQUISITION)
    acquisition_by_accession = unique_index(acquisition, "accession", "acquisition register")
    provenance = read_csv(PROVENANCE)
    provenance_by_accession = unique_index(provenance, "accession", "provenance receipts")
    require(set(ledger_by_accession) == set(manifest_by_accession), "eligibility ledger accession set mismatch")
    require(set(acquisition_by_accession) == set(manifest_by_accession), "acquisition register accession set mismatch")

    for accession, source in manifest_by_accession.items():
        ledger_row = ledger_by_accession[accession]
        acquisition_row = acquisition_by_accession[accession]
        for field in ("proposed_split", "original_partition"):
            require(ledger_row[field] == source[field], f"ledger {field} mismatch for {accession}")
            require(acquisition_row[field] == source[field], f"acquisition {field} mismatch for {accession}")
        require(ledger_row["source_label"] == source["source_phenotype"],
                f"ledger source-label mismatch for {accession}")
        require(ledger_row["mapped_project_label"] == source["mapped_project_label"],
                f"ledger mapped-label mismatch for {accession}")
        require(ledger_row["manifest_sha256"] == MANIFEST_SHA256,
                f"ledger manifest identity mismatch for {accession}")
        require(ledger_row["acquisition_status"] == acquisition_row["acquisition_status"],
                f"acquisition status is not synchronized for {accession}")

    acquired = {accession for accession, row in acquisition_by_accession.items()
                if row["acquisition_status"] == "ACQUIRED"}
    receipts = read_csv(PILOT_RECEIPT)
    receipt_by_accession = unique_index(receipts, "accession", "pilot retrieval receipt")
    pilot_acquired = set(receipt_by_accession)
    require(len(pilot_acquired) == 20, "pilot retrieval receipt must retain exactly 20 records")
    require(pilot_acquired <= acquired, "pilot receipt contains an accession not recorded as acquired")
    hashes = unique_index(read_csv(PILOT_HASHES), "accession", "pilot archive hash receipt")
    qc = unique_index(read_csv(PILOT_QC), "accession", "pilot independent QC receipt")
    require(set(hashes) == pilot_acquired, "pilot archive hash/receipt mismatch")
    require(set(qc) == pilot_acquired, "pilot QC/receipt mismatch")

    operator_rows = read_csv(OPERATOR_RECEIPTS) if OPERATOR_RECEIPTS.is_file() else []
    if operator_rows:
        require(list(operator_rows[0]) == OPERATOR_RECEIPT_FIELDS,
                "authorized-operator receipt schema mismatch")
    operator_by_accession = unique_index(operator_rows, "accession", "authorized-operator receipts") if operator_rows else {}
    operator_acquired = set(operator_by_accession)
    require(not (operator_acquired & pilot_acquired), "operator receipts duplicate pilot acquisition history")
    require(acquired == pilot_acquired | operator_acquired,
            "acquisition register contains records without a supported receipt history")
    for accession, row in operator_by_accession.items():
        source = manifest_by_accession.get(accession)
        require(source is not None, f"operator receipt accession absent from manifest: {accession}")
        require(source["proposed_split"] in {"train", "validation"},
                f"sealed-test receipt entered through development workflow: {accession}")
        require(row["original_partition"] == source["original_partition"],
                f"operator receipt partition mismatch: {accession}")
        expected_reference = f"data/source_metadata/METADATA_PF2DB.tsv#line={source['source_row_number']}"
        require(row["original_source_label_reference"] == expected_reference,
                f"operator receipt source-label reference mismatch: {accession}")
        require(all(row[field].strip() for field in OPERATOR_RECEIPT_FIELDS),
                f"operator receipt is incomplete: {accession}")
        registered = acquisition_by_accession[accession]
        require(registered["receipt_id"] == row["receipt_event_id"],
                f"operator receipt event mismatch: {accession}")
        require(registered["evidence_reference"] == row["retrieval_receipt_reference"],
                f"operator retrieval reference mismatch: {accession}")

    for accession in sorted(pilot_acquired):
        receipt = receipt_by_accession[accession]
        archive = hashes[accession]
        quality = qc[accession]
        registered = acquisition_by_accession[accession]
        require(accession in manifest_by_accession, f"acquired accession absent from manifest: {accession}")
        validate_pilot_evidence(
            accession,
            manifest_by_accession[accession],
            receipt,
            archive,
            quality,
            registered,
        )
        require(accession in provenance_by_accession,
                f"acquired record lacks provenance receipt: {accession}")

    require(all(row["acquisition_status"] == "NOT_ACQUIRED"
                for accession, row in acquisition_by_accession.items() if accession not in acquired),
            "non-receipted records must remain NOT_ACQUIRED")

    metadata_queue = read_csv(METADATA_QUEUE)
    metadata_by_accession = unique_index(metadata_queue, "requested_accession_version", "metadata review queue")
    dossier = read_csv(BIOPROJECT_DOSSIER)
    bioproject_by_accession: dict[str, set[str]] = defaultdict(set)
    for row in dossier:
        require(row["assembly_accession"] in manifest_by_accession,
                f"BioProject dossier accession absent from manifest: {row['assembly_accession']}")
        bioproject_by_accession[row["assembly_accession"]].add(row["bioproject_accession"])

    decisions = read_csv(DECISIONS)
    decision_keys: set[tuple[str, str]] = set()
    active_provenance_decisions: dict[str, str] = {}
    active_decision_counts: Counter[str] = Counter()
    reassessment_decisions = 0
    decisions_by_subject: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in decisions:
        key = (row["review_type"], row["subject_id"])
        require(key not in decision_keys, f"duplicate persistent decision: {key[0]}:{key[1]}")
        decision_keys.add(key)
        decisions_by_subject[row["subject_id"]].append(row)
        if row["reassessment_required"] == "TRUE":
            reassessment_decisions += 1
            continue
        if row["review_type"] == "FEATURE_CONTRACT":
            if row["specialist_recommendation_status"] != "NOT_RECORDED":
                active_decision_counts["FEATURE_SPECIALIST"] += 1
            if row["owner_approval_status"] != "NOT_RECORDED":
                active_decision_counts["FEATURE_OWNER"] += 1
        elif row["decision_status"] != "PENDING":
            active_decision_counts[row["review_type"]] += 1
            if row["review_type"] == "PROVENANCE_ACCESSION":
                require(row["subject_id"] in ledger_by_accession,
                        f"persistent provenance decision references unknown accession: {row['subject_id']}")
                active_provenance_decisions[row["subject_id"]] = row["decision_status"]

    pilot_rows: list[dict[str, str]] = []
    for accession in sorted(pilot_acquired):
        source = manifest_by_accession[accession]
        ledger_row = ledger_by_accession[accession]
        registered = acquisition_by_accession[accession]
        provenance_row = provenance_by_accession[accession]
        metadata_status = "REVIEW_REQUIRED" if accession in metadata_by_accession else "NO_QUEUE_FLAG"
        project_groups = sorted(bioproject_by_accession.get(accession, set()))
        bioproject_status = "REVIEW_REQUIRED:" + ";".join(project_groups) if project_groups else "NO_CROSS_SPLIT_GROUP"
        if ledger_row["eligibility_status"] == "QUARANTINED":
            outcome = "QUARANTINED"
            next_action = "Retain quarantine unless a new accountable decision with stronger evidence is recorded."
        elif registered["acquisition_status"] != "ACQUIRED":
            outcome = "ACQUISITION_EVIDENCE_MISSING"
            next_action = "Record an authorized acquisition receipt and integrity references."
        elif provenance_row["verification_status"] == "REVIEW_REQUIRED":
            outcome = "REVIEW_REQUIRED"
            next_action = "Qualified provenance/taxonomy review and persistent disposition required."
        elif provenance_row["verification_status"] != "VERIFIED":
            outcome = "PROVENANCE_INCOMPLETE"
            next_action = "Complete accountable source-label and assembly provenance review."
        else:
            outcome = "EVIDENCE_COMPLETE_FOR_REVIEW"
            next_action = "Proceed to explicit human eligibility review; do not auto-promote."
        pilot_rows.append({
            "accession": accession,
            "proposed_split": source["proposed_split"],
            "original_partition": source["original_partition"],
            "source_label": source["source_phenotype"],
            "mapped_project_label": source["mapped_project_label"],
            "acquisition_status": registered["acquisition_status"],
            "acquisition_receipt_id": registered["receipt_id"],
            "retrieval_receipt_reference": f"data/manifests/bacterial_pilot20_retrieval_receipt.csv#accession={accession}",
            "checksum_reference": f"data/manifests/bacterial_pilot20_archive_hashes_v2.csv#accession={accession}",
            "qc_reference": f"data/manifests/bacterial_pilot20_independent_qc_v2.csv#accession={accession}",
            "source_label_reference": source_trace[accession]["reference"],
            "source_label_trace_status": source_trace[accession]["status"],
            "provenance_status": ledger_row["provenance_status"],
            "eligibility_status": ledger_row["eligibility_status"],
            "metadata_review_status": metadata_status,
            "bioproject_review_status": bioproject_status,
            "evidence_outcome": outcome,
            "next_required_action": next_action,
            "register_version": VERSION,
        })

    administrative_rows: list[dict[str, str]] = []
    for accession in sorted(manifest_by_accession):
        source = manifest_by_accession[accession]
        ledger_row = ledger_by_accession[accession]
        registered = acquisition_by_accession[accession]
        acquired_record = registered["acquisition_status"] == "ACQUIRED"
        subject_decisions = decisions_by_subject.get(accession, [])
        metadata_decisions = [
            row for row in subject_decisions
            if row["review_type"] == "METADATA_ACCESSION" and row["reassessment_required"] == "FALSE"
            and row["decision_status"] != "PENDING"
        ]
        provenance_decisions = [
            row for row in subject_decisions
            if row["review_type"] == "PROVENANCE_ACCESSION" and row["reassessment_required"] == "FALSE"
            and row["decision_status"] != "PENDING"
        ]
        if metadata_decisions:
            metadata_status = "COMPLETED:" + metadata_decisions[-1]["decision_status"]
        elif accession in metadata_by_accession:
            metadata_status = "REVIEW_REQUIRED"
        else:
            metadata_status = "NO_QUEUE_FLAG"
        provenance_status = (
            "DECIDED:" + provenance_decisions[-1]["decision_status"]
            if provenance_decisions else ledger_row["provenance_status"]
        )
        issues: list[str] = []
        if not acquired_record:
            issues.append("AUTHORIZED_ACQUISITION_RECEIPT_REQUIRED")
        if ledger_row["provenance_status"] != "VERIFIED":
            issues.append("HUMAN_PROVENANCE_VERIFICATION_REQUIRED")
        if accession in metadata_by_accession and not metadata_decisions:
            issues.append("METADATA_REVIEW_DECISION_REQUIRED")
        if accession in bioproject_by_accession:
            issues.append("BIOPROJECT_RELATIONSHIP_REVIEW_REQUIRED")
        if ledger_row["source_terms_review_status"] != "APPROVED":
            issues.append("SOURCE_TERMS_REVIEW_REQUIRED")
        if ledger_row["eligibility_status"] == "QUARANTINED":
            disposition = "QUARANTINED"
        elif ledger_row["eligibility_status"] == "ELIGIBLE":
            disposition = "ELIGIBLE"
        elif not acquired_record:
            disposition = "ACQUISITION_REQUIRED"
        elif ledger_row["provenance_status"] != "VERIFIED":
            disposition = "PROVENANCE_REVIEW_PENDING"
        elif accession in metadata_by_accession and not metadata_decisions:
            disposition = "METADATA_REVIEW_PENDING"
        else:
            disposition = "ELIGIBILITY_REVIEW_PENDING"
        operator_receipt = operator_by_accession.get(accession)
        administrative_rows.append({
            "accession": accession,
            "original_partition": source["original_partition"],
            "proposed_split": source["proposed_split"],
            "source_label": source["source_phenotype"],
            "mapped_project_label": source["mapped_project_label"],
            "acquisition_status": registered["acquisition_status"],
            "retrieval_receipt_reference": (
                operator_receipt["retrieval_receipt_reference"] if operator_receipt else
                f"data/manifests/bacterial_pilot20_retrieval_receipt.csv#accession={accession}"
                if acquired_record else ""
            ),
            "checksum_reference": (
                operator_receipt["recorded_checksum_reference"] if operator_receipt else
                f"data/manifests/bacterial_pilot20_archive_hashes_v2.csv#accession={accession}"
                if acquired_record else ""
            ),
            "independent_qc_reference": (
                operator_receipt["independent_qc_receipt_reference"] if operator_receipt else
                f"data/manifests/bacterial_pilot20_independent_qc_v2.csv#accession={accession}"
                if acquired_record else ""
            ),
            "source_label_reference": source_trace[accession]["reference"],
            "provenance_reviewer_status": provenance_status,
            "metadata_review_status": metadata_status,
            "decision_event_ids": ";".join(sorted(
                row["decision_id"] for row in subject_decisions if row["decision_id"]
            )),
            "current_administrative_disposition": disposition,
            "outstanding_issues": ";".join(issues) if issues else "NONE_RECORDED",
            "register_version": VERSION,
        })

    split_counts: dict[str, dict[str, Any]] = {}
    for split in ("train", "validation", "test"):
        split_ledger = [row for row in ledger if row["proposed_split"] == split]
        split_counts[split] = {
            "proposed": len(split_ledger),
            "acquired": sum(row["acquisition_status"] == "ACQUIRED" for row in split_ledger),
            "outstanding": sum(row["acquisition_status"] == "NOT_ACQUIRED" for row in split_ledger),
            "source_label_traceable": sum(row["accession"] in source_trace for row in split_ledger),
            "provenance_verified": sum(row["provenance_status"] == "VERIFIED" for row in split_ledger),
            "eligible": sum(row["eligibility_status"] == "ELIGIBLE" for row in split_ledger),
            "quarantined": sum(row["eligibility_status"] == "QUARANTINED" for row in split_ledger),
            "awaiting_review": sum(row["eligibility_status"] in {"PENDING", "NOT_ASSESSED"} for row in split_ledger),
            "class_counts": {
                label: {
                    "proposed": sum(row["source_label"] == label for row in split_ledger),
                    "acquired": sum(row["source_label"] == label and row["acquisition_status"] == "ACQUIRED" for row in split_ledger),
                    "provenance_verified": sum(row["source_label"] == label and row["provenance_status"] == "VERIFIED" for row in split_ledger),
                    "eligible": sum(row["source_label"] == label and row["eligibility_status"] == "ELIGIBLE" for row in split_ledger),
                }
                for label in ("Pathogenic", "No Pathogenic")
            },
        }

    acquired_manifest = [row for row in normalized_manifest if row["accession"] in acquired]
    eligible_accessions = {row["accession"] for row in ledger if row["eligibility_status"] == "ELIGIBLE"}
    eligible_manifest = [row for row in normalized_manifest if row["accession"] in eligible_accessions]
    outcome_counts = Counter(row["evidence_outcome"] for row in pilot_rows)
    metadata_acquired = sorted(acquired & set(metadata_by_accession))
    bioproject_acquired = sorted(acquired & set(bioproject_by_accession))
    pilot_metadata = sorted(pilot_acquired & set(metadata_by_accession))
    pilot_bioproject = sorted(pilot_acquired & set(bioproject_by_accession))
    current_decision_verified = sum(status == "VERIFIED" for status in active_provenance_decisions.values())
    completed_metadata_subjects = {
        row["subject_id"] for row in decisions
        if row["review_type"] == "METADATA_ACCESSION"
        and row["decision_status"] not in {"PENDING", "NEEDS_ADDITIONAL_EVIDENCE"}
        and row["reassessment_required"] == "FALSE"
    }
    metadata_partition_counts = Counter(row["proposed_split"] for row in metadata_queue)

    development_acquired = split_counts["train"]["acquired"] + split_counts["validation"]["acquired"]
    development_provenance = split_counts["train"]["provenance_verified"] + split_counts["validation"]["provenance_verified"]
    development_eligible = split_counts["train"]["eligible"] + split_counts["validation"]["eligible"]
    phase2_complete = development_acquired == 800 and development_provenance == 800 and development_eligible == 800
    summary = {
        "schema_version": VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "outcome": "PHASE2_DATASET_FINALIZATION_COMPLETE" if phase2_complete else "PHASE2_DATASET_FINALIZATION_BLOCKED",
        "software_implementation": "COMPLETE",
        "data_acquisition": "DEVELOPMENT_COMPLETE" if development_acquired == 800 else "INCOMPLETE",
        "provenance_verification": "DEVELOPMENT_COMPLETE" if development_provenance == 800 else "INCOMPLETE",
        "dataset_eligibility": "DEVELOPMENT_ESTABLISHED" if development_eligible == 800 else "NOT_ESTABLISHED",
        "training_validation_population": "ESTABLISHED" if development_eligible == 800 else "NOT_ESTABLISHED",
        "classifier_status": "CLASSIFIER_NOT_TRAINED",
        "manifest": {
            "path": "data/manifests/bacterial_cohort_proposed.csv",
            "sha256": MANIFEST_SHA256,
            "records": 1000,
            "splits": EXPECTED_SPLITS,
            "unchanged": True,
        },
        "source_label_traceability": {
            "source": "PathogenFinder2 METADATA_PF2DB.tsv",
            "source_revision": SOURCE_REVISION,
            "source_sha256": SOURCE_SHA256,
            "traceable_records": len(source_trace),
            "missing_or_inconsistent_records": 0,
            "human_provenance_verified_records": sum(row["provenance_status"] == "VERIFIED" for row in ledger),
            "active_persistent_provenance_decisions": len(active_provenance_decisions),
            "active_persistent_verified_decisions": current_decision_verified,
            "limitation": "Source-row traceability is not human provenance verification or modelling eligibility.",
        },
        "persistent_review_decisions": {
            "register_rows": len(decisions),
            "active_completed_by_type": dict(sorted(active_decision_counts.items())),
            "requiring_reassessment": reassessment_decisions,
            "provenance_verified_decisions_not_reflected_in_ledger": sorted(
                accession for accession, status in active_provenance_decisions.items()
                if status == "VERIFIED" and ledger_by_accession[accession]["provenance_status"] != "VERIFIED"
            ),
            "automatic_eligibility_promotion": False,
        },
        "counts": {
            "proposed": 1000,
            "acquired": len(acquired),
            "outstanding": 1000 - len(acquired),
            "provenance_verified": sum(row["provenance_status"] == "VERIFIED" for row in ledger),
            "eligible": len(eligible_accessions),
            "quarantined": sum(row["eligibility_status"] == "QUARANTINED" for row in ledger),
            "metadata_review_cases": len(metadata_by_accession),
            "acquired_metadata_review_cases": len(metadata_acquired),
            "cross_split_bioproject_groups": len({row["bioproject_accession"] for row in dossier}),
            "acquired_records_in_cross_split_bioproject_groups": len(bioproject_acquired),
            "cross_split_identical_biosample_groups": 0,
            "administrative_register_rows": len(administrative_rows),
        },
        "partitions": split_counts,
        "class_counts": {
            "proposed": count_matrix(normalized_manifest),
            "acquired": count_matrix(acquired_manifest),
            "eligible": count_matrix(eligible_manifest),
        },
        "pilot20": {
            "records": 20,
            "outcomes": dict(sorted(outcome_counts.items())),
            "metadata_review_accessions": pilot_metadata,
            "cross_split_bioproject_accessions": pilot_bioproject,
            "human_provenance_review_candidates": sum(
                row["evidence_outcome"] == "PROVENANCE_INCOMPLETE" for row in pilot_rows
            ),
            "human_eligibility_review_ready": sum(
                row["evidence_outcome"] == "EVIDENCE_COMPLETE_FOR_REVIEW" for row in pilot_rows
            ),
        },
        "metadata_review_workflow": {
            "total": len(metadata_by_accession),
            "completed": len(completed_metadata_subjects),
            "pending": len(metadata_by_accession) - len(completed_metadata_subjects),
            "requiring_additional_evidence": sum(
                accession not in completed_metadata_subjects for accession in metadata_by_accession
            ),
            "affecting_acquired_records": len(metadata_acquired),
            "by_partition": {
                "train": metadata_partition_counts["train"],
                "validation": metadata_partition_counts["validation"],
                "test": metadata_partition_counts["test"],
            },
            "decision_template": "data/governance/pretraining/review_decision_template.csv",
            "decision_register": "data/governance/pretraining/review_decisions.csv",
        },
        "feature_contract_decisions": {
            "specialist_recommendations_completed": active_decision_counts["FEATURE_SPECIALIST"],
            "owner_approvals_completed": active_decision_counts["FEATURE_OWNER"],
            "total_contracts": 6,
            "review_register": "data/governance/pretraining/feature_contract_review_register.csv",
        },
        "cohort_options": {
            "option_a_original_1000": {
                "status": "PRESERVED_NOT_READY",
                "proposed": 1000,
                "acquired": len(acquired),
                "eligible": len(eligible_accessions),
                "remaining_acquisition": 1000 - len(acquired),
            },
            "option_b_smaller_cohort": {
                "status": "NOT_PROPOSED_NOT_APPROVED",
                "currently_acquired_candidate_records": len(acquired),
                "candidate_partition_counts": {split: split_counts[split]["acquired"] for split in split_counts},
                "candidate_class_counts": count_matrix(acquired_manifest),
                "currently_eligible_records": len(eligible_accessions),
                "limitation": "The acquired pilot has training records only and cannot establish a training/validation experiment.",
                "required_approval": "Project owner and qualified reviewer approval before any cohort or partition revision.",
            },
        },
        "known_risks": {
            "metadata_review_cases": 148,
            "cross_split_bioproject_groups": 32,
            "cross_split_identical_biosample_groups": 0,
            "taxonomy_intersections": ["195", "550", "33038", "40324", "61645"],
            "sequence_homology_independence": "NOT_ASSESSED",
            "sealed_test_outcomes_accessed": False,
        },
        "blockers": [
            f"{800 - development_acquired} development records remain NOT_ACQUIRED; sealed-test acquisition is separately controlled.",
            f"{800 - development_provenance} development records lack human-verified provenance in the eligibility ledger.",
            f"{800 - development_eligible} development records are not established as ELIGIBLE.",
            f"Validation acquired records: {split_counts['validation']['acquired']} of 200.",
            "Persistent metadata, BioProject, source-terms, Feature Contract and eligibility decisions remain incomplete.",
            "Sequence-homology independence has not been assessed; sealed-test custody remains protected and incomplete.",
        ],
    }
    return summary, pilot_rows, administrative_rows


def render_report(summary: dict[str, Any], pilot_rows: list[dict[str, str]]) -> str:
    lines = [
        "# HelixGuard Phase 2 dataset finalization report",
        "",
        f"**Outcome:** `{summary['outcome']}`  ",
        "**Classifier:** `CLASSIFIER_NOT_TRAINED`  ",
        "**Boundary:** Administrative metadata and recorded receipts only; no biological archive content was opened or processed.",
        "",
        "## Actual dataset status",
        "",
        "| Split | Proposed | Acquired | Outstanding | Provenance verified | Eligible | Quarantined | Pathogenic acquired | No Pathogenic acquired |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("train", "validation", "test"):
        item = summary["partitions"][split]
        lines.append(
            f"| {split} | {item['proposed']} | {item['acquired']} | {item['outstanding']} | "
            f"{item['provenance_verified']} | {item['eligible']} | {item['quarantined']} | "
            f"{item['class_counts']['Pathogenic']['acquired']} | "
            f"{item['class_counts']['No Pathogenic']['acquired']} |"
        )
    lines.extend([
        "",
        f"The immutable manifest remains 1,000 records with SHA-256 `{MANIFEST_SHA256}` and the original 600/200/200 allocation. Exact PathogenFinder2 source-row, accession, source-label, partition and project-label mapping traceability is available for all 1,000 records. This is source metadata traceability, not completed human provenance verification: verified provenance remains {summary['counts']['provenance_verified']} and eligible remains {summary['counts']['eligible']}.",
        "",
        "## Existing 20-record pilot",
        "",
        "All 20 recorded acquisitions match exact manifest accessions and versions, original training partitions, retrieval receipts, compressed-archive checksum receipts and independent QC receipts. These checks validate recorded administrative evidence; they do not independently prove phenotype labels or modelling eligibility.",
        "",
        f"The 1,000-row administrative register is `data/governance/dataset_administrative_register.csv`. Metadata decisions remain {summary['metadata_review_workflow']['completed']} / {summary['metadata_review_workflow']['total']}; Feature Contract specialist and owner decisions remain {summary['feature_contract_decisions']['specialist_recommendations_completed']} / 6 and {summary['feature_contract_decisions']['owner_approvals_completed']} / 6. The exportable decision template is header-only and contains no invented reviewer action.",
        "",
        "| Accession | Source label | Metadata review | BioProject review | Provenance | Eligibility | Outcome |",
        "|---|---|---|---|---|---|---|",
    ])
    for row in pilot_rows:
        lines.append(
            f"| {row['accession']} | {row['source_label']} | {row['metadata_review_status']} | "
            f"{row['bioproject_review_status']} | {row['provenance_status']} | "
            f"{row['eligibility_status']} | {row['evidence_outcome']} |"
        )
    lines.extend([
        "",
        "## Cohort decision",
        "",
        "- **Option A — original 1,000:** preserved and unchanged, but only 20 training records are acquired and none are eligible.",
        "- **Option B — smaller cohort:** not proposed or approved. The only currently acquired candidate pool is 20 training records (15 Pathogenic, 5 No Pathogenic), with zero validation records and zero eligible records. It therefore cannot presently support the intended train/validation workflow.",
        "- No accession, label, source partition or proposed split was changed. No sample-size threshold was invented.",
        "",
        "## Remaining requirements",
        "",
    ])
    lines.extend(f"- {item}" for item in summary["blockers"])
    lines.extend([
        "",
        "## Status separation",
        "",
        "- Software implementation: **COMPLETE**.",
        f"- Data acquisition: **{summary['data_acquisition']}**.",
        f"- Human provenance verification: **{summary['provenance_verification']}**.",
        f"- Dataset eligibility: **{summary['dataset_eligibility']}**.",
        f"- Training/validation population: **{summary['training_validation_population']}**.",
        f"- Phase 2: **{summary['outcome']}**.",
        "",
        "Phase 3 must not begin until an authorized acquisition path supplies an adequate training and validation population, accountable provenance and eligibility decisions are recorded, the Feature Contract and evaluation prerequisites are closed, and the owner separately authorizes the next phase. The sealed test remains protected from development use.",
    ])
    return "\n".join(lines) + "\n"


def outputs() -> dict[Path, bytes]:
    summary, pilot_rows, administrative_rows = build_summary()
    return {
        SUMMARY: json_bytes(summary),
        REPORT: render_report(summary, pilot_rows).encode("utf-8"),
        PILOT_STATUS: csv_bytes(pilot_rows, PILOT_FIELDS),
        ADMIN_REGISTER: csv_bytes(administrative_rows, ADMIN_FIELDS),
    }


def write(result: dict[Path, bytes]) -> None:
    for path, payload in result.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def check(result: dict[Path, bytes]) -> None:
    for path, payload in result.items():
        require(path.is_file(), f"missing generated output: {path.relative_to(ROOT)}")
        if path == SUMMARY:
            actual = json.loads(path.read_text(encoding="utf-8"))
            expected = json.loads(payload)
            actual.pop("generated_at_utc", None)
            expected.pop("generated_at_utc", None)
            require(actual == expected, f"generated output is stale: {path.relative_to(ROOT)}")
        else:
            require(path.read_bytes() == payload, f"generated output is stale: {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args(argv)
    try:
        result = outputs()
        if args.command == "build":
            write(result)
        else:
            check(result)
        summary = json.loads(result[SUMMARY])
        print(
            f"{args.command.upper()} PASS: outcome={summary['outcome']} "
            f"acquired={summary['counts']['acquired']} "
            f"provenance_verified={summary['counts']['provenance_verified']} "
            f"eligible={summary['counts']['eligible']}"
        )
        return 0
    except (DatasetFinalizationError, OSError, UnicodeError, csv.Error, json.JSONDecodeError, ValueError) as exc:
        print(f"STOP: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
