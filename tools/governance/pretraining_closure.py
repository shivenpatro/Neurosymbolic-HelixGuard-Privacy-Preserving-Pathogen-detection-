#!/usr/bin/env python3
"""Build deterministic metadata-only pre-training governance artifacts.

This command reads only explicit metadata/documentation inputs. It never reads
sequence/archive content and never promotes biological eligibility.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
METADATA_JSONL = ROOT / "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_assembly_metadata.jsonl"
HISTORICAL_QUEUE = ROOT / "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_review_queue.csv"
LEDGER = ROOT / "data/governance/eligibility_ledger.csv"
ACQUISITION = ROOT / "data/governance/acquisition_register.csv"
PROVENANCE = ROOT / "data/governance/provenance_receipts.csv"
FEATURE = ROOT / "data/governance/feature_contract_closure_register.csv"
INFERENCE_LOCK = ROOT / "environment/requirements-inference.lock.txt"
OUT = ROOT / "data/governance/pretraining"
REPORT_OUT = ROOT / "data/reports/pretraining"
DECISIONS = OUT / "review_decisions.csv"
DECISION_HISTORY = OUT / "review_decision_history.csv"
DECISION_TEMPLATE = OUT / "review_decision_template.csv"
FEATURE_REVIEW_REGISTER = OUT / "feature_contract_review_register.csv"

MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
VERSION = "helixguard-pretraining-governance-v1-2026-11-07"
METADATA_REFERENCE = "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_assembly_metadata.jsonl"
KNOWN_TAXONOMY = {"195", "33038", "40324", "550", "61645"}
REVIEW_ANI = {"below_threshold_mismatch", "mismatch", "low_coverage", "NOT_REPORTED"}

DECISION_FIELDS = [
    "review_type", "subject_id", "decision_id", "previous_decision_id",
    "decision_status", "reviewer", "reviewer_role",
    "rationale", "evidence_reference", "decision_reference", "decision_timestamp",
    "specialist_recommendation_status", "specialist_reviewer", "specialist_role",
    "specialist_rationale", "specialist_evidence_reference",
    "specialist_decision_reference", "specialist_decision_timestamp",
    "owner_approval_status", "project_owner", "owner_rationale",
    "owner_approval_reference", "owner_approval_timestamp", "evidence_fingerprint",
    "reassessment_required", "record_version",
]
HISTORY_FIELDS = [
    "history_id", "review_type", "subject_id", "decision_hash", "history_status",
    "captured_record_json", "evidence_fingerprint", "record_version",
]
FEATURE_REVIEW_FIELDS = [
    "requirement_id", "topic", "current_definition", "known_ambiguity",
    "existing_implementation_reference", "specialist_recommendation_status",
    "specialist_reviewer", "specialist_evidence_reference", "owner_approval_status",
    "project_owner", "owner_evidence_reference", "decision_event_id", "final_status",
    "observation_fingerprint", "register_version",
]
GENERIC_DECISIONS = {
    "PENDING", "APPROVED", "REJECTED", "EXCLUDED", "NO_ACTION_REQUIRED", "VERIFIED",
    "NEEDS_ADDITIONAL_EVIDENCE",
}
SPECIALIST_STATUSES = {"NOT_RECORDED", "RECOMMENDED", "REJECTED"}
OWNER_STATUSES = {"NOT_RECORDED", "APPROVED", "REJECTED"}


class ClosureError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ClosureError(message)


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
    require(reader.fieldnames is not None and all(None not in row for row in rows), f"malformed CSV: {path}")
    return rows


def csv_bytes(rows: list[dict[str, Any]], fields: list[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def fingerprint(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def empty_decision(review_type: str, subject_id: str) -> dict[str, str]:
    row = {field: "" for field in DECISION_FIELDS}
    row.update({
        "review_type": review_type,
        "subject_id": subject_id,
        "decision_status": "PENDING",
        "specialist_recommendation_status": "NOT_RECORDED",
        "owner_approval_status": "NOT_RECORDED",
        "reassessment_required": "FALSE",
        "record_version": VERSION,
    })
    return row


def _complete_generic(row: dict[str, str]) -> bool:
    return row["decision_status"] != "PENDING"


def _complete_specialist(row: dict[str, str]) -> bool:
    return row["specialist_recommendation_status"] != "NOT_RECORDED"


def _complete_owner(row: dict[str, str]) -> bool:
    return row["owner_approval_status"] != "NOT_RECORDED"


def feature_final_status(decision: dict[str, str] | None) -> str:
    if not decision:
        return "AWAITING_SPECIALIST_RECOMMENDATION"
    if decision["reassessment_required"] == "TRUE":
        return "REASSESSMENT_REQUIRED"
    if decision["specialist_recommendation_status"] == "REJECTED":
        return "SPECIALIST_REJECTED"
    if decision["specialist_recommendation_status"] != "RECOMMENDED":
        return "AWAITING_SPECIALIST_RECOMMENDATION"
    if decision["owner_approval_status"] == "APPROVED":
        return "CLOSED_APPROVED"
    if decision["owner_approval_status"] == "REJECTED":
        return "CLOSED_REJECTED"
    return "AWAITING_OWNER_APPROVAL"


def validate_decision(row: dict[str, str], evidence: dict[tuple[str, str], str]) -> None:
    key = (row["review_type"], row["subject_id"])
    require(key in evidence, f"decision references unknown stable subject: {key[0]}:{key[1]}")
    require(row["decision_status"] in GENERIC_DECISIONS,
            f"invalid decision_status for {key[0]}:{key[1]}")
    require(row["specialist_recommendation_status"] in SPECIALIST_STATUSES,
            f"invalid specialist recommendation for {key[0]}:{key[1]}")
    require(row["owner_approval_status"] in OWNER_STATUSES,
            f"invalid owner approval for {key[0]}:{key[1]}")
    require(row["reassessment_required"] in {"TRUE", "FALSE"},
            f"invalid reassessment flag for {key[0]}:{key[1]}")
    any_complete = _complete_generic(row) or _complete_specialist(row) or _complete_owner(row)
    require(not any_complete or bool(row["decision_id"]),
            f"completed decision lacks decision_id: {key[0]}:{key[1]}")
    require(row["decision_id"] != row["previous_decision_id"] or not row["decision_id"],
            f"decision cannot supersede itself: {key[0]}:{key[1]}")
    if row["review_type"] == "FEATURE_CONTRACT":
        require(row["decision_status"] == "PENDING",
                f"Feature Contract generic decision must remain PENDING: {key[1]}")
        if _complete_specialist(row):
            require(all(row[field] for field in (
                "specialist_reviewer", "specialist_role", "specialist_rationale",
                "specialist_evidence_reference", "specialist_decision_reference",
                "specialist_decision_timestamp",
            )), f"incomplete specialist recommendation: {key[1]}")
        if _complete_owner(row):
            require(_complete_specialist(row), f"owner approval lacks specialist recommendation: {key[1]}")
            require(all(row[field] for field in (
                "project_owner", "owner_rationale", "owner_approval_reference",
                "owner_approval_timestamp",
            )), f"incomplete owner approval: {key[1]}")
    else:
        require(not _complete_specialist(row) and not _complete_owner(row),
                f"non-Feature decision contains specialist/owner Feature fields: {key[0]}:{key[1]}")
        if _complete_generic(row):
            require(all(row[field] for field in (
                "reviewer", "reviewer_role", "rationale", "evidence_reference",
                "decision_reference", "decision_timestamp",
            )), f"incomplete completed decision: {key[0]}:{key[1]}")


def reconcile_decisions(
    existing: list[dict[str, str]],
    history: list[dict[str, str]],
    evidence: dict[tuple[str, str], str],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    decisions_by_key: dict[tuple[str, str], dict[str, str]] = {}
    decision_ids: set[str] = set()
    for source in existing:
        require(set(source) == set(DECISION_FIELDS), "review decision register schema mismatch")
        row = {field: source.get(field, "") for field in DECISION_FIELDS}
        key = (row["review_type"], row["subject_id"])
        require(key not in decisions_by_key, f"duplicate review decision stable identifier: {key[0]}:{key[1]}")
        validate_decision(row, evidence)
        if row["decision_id"]:
            require(row["decision_id"] not in decision_ids,
                    f"duplicate decision_id: {row['decision_id']}")
            decision_ids.add(row["decision_id"])
        current_fingerprint = evidence[key]
        if not row["evidence_fingerprint"]:
            row["evidence_fingerprint"] = current_fingerprint
        elif row["evidence_fingerprint"] != current_fingerprint:
            row["reassessment_required"] = "TRUE"
        row["record_version"] = VERSION
        decisions_by_key[key] = row

    history_by_hash: dict[str, dict[str, str]] = {}
    prior_ids_by_key: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for row in history:
        require(set(row) == set(HISTORY_FIELDS), "review decision history schema mismatch")
        require(row["decision_hash"] not in history_by_hash,
                f"duplicate decision history hash: {row['decision_hash']}")
        try:
            captured = json.loads(row["captured_record_json"])
        except json.JSONDecodeError as exc:
            raise ClosureError(f"invalid decision history JSON: {row['history_id']}") from exc
        require(isinstance(captured, dict), f"invalid decision history record: {row['history_id']}")
        captured_id = str(captured.get("decision_id") or "")
        if captured_id:
            prior_ids_by_key[(row["review_type"], row["subject_id"])].add(captured_id)
        history_by_hash[row["decision_hash"]] = row

    for row in decisions_by_key.values():
        if not (_complete_generic(row) or _complete_specialist(row) or _complete_owner(row)):
            continue
        key = (row["review_type"], row["subject_id"])
        prior_ids = prior_ids_by_key.get(key, set())
        if prior_ids and row["decision_id"] not in prior_ids:
            require(row["previous_decision_id"] in prior_ids,
                    f"superseding decision lacks valid previous_decision_id: {key[0]}:{key[1]}")
        human_record = {field: row[field] for field in DECISION_FIELDS if field not in {"record_version"}}
        decision_hash = fingerprint(human_record)
        if decision_hash in history_by_hash:
            continue
        history_row = {
            "history_id": "DH-" + decision_hash[:20],
            "review_type": row["review_type"],
            "subject_id": row["subject_id"],
            "decision_hash": decision_hash,
            "history_status": "REASSESSMENT_REQUIRED" if row["reassessment_required"] == "TRUE" else "DECISION_SNAPSHOT",
            "captured_record_json": json.dumps(human_record, sort_keys=True, separators=(",", ":")),
            "evidence_fingerprint": row["evidence_fingerprint"],
            "record_version": VERSION,
        }
        history_by_hash[decision_hash] = history_row

    return (
        [decisions_by_key[key] for key in sorted(decisions_by_key)],
        [history_by_hash[key] for key in sorted(history_by_hash)],
    )


def read_optional_csv(path: Path, fields: list[str]) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    rows = read_csv(path)
    require(not rows or set(rows[0]) == set(fields), f"schema mismatch: {path.relative_to(ROOT)}")
    if not rows:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            actual_fields = set(reader.fieldnames or [])
            expected_fields = set(fields)
            legacy_empty_decisions = (
                path == DECISIONS
                and actual_fields == expected_fields - {"decision_id", "previous_decision_id"}
            )
            require(actual_fields == expected_fields or legacy_empty_decisions,
                    f"schema mismatch: {path.relative_to(ROOT)}")
    return rows


def index(rows: Iterable[dict[str, str]], field: str, label: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for row in rows:
        key = row.get(field, "")
        require(key != "", f"{label} has blank {field}")
        require(key not in result, f"{label} has duplicate {field}: {key}")
        result[key] = row
    return result


def load_metadata() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with METADATA_JSONL.open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ClosureError(f"invalid metadata JSONL line {line_number}: {exc}") from exc
            require(isinstance(value, dict), f"metadata JSONL line {line_number} is not an object")
            rows.append(value)
    return rows


def metadata_row(item: dict[str, Any], source: dict[str, str]) -> dict[str, str]:
    assembly = item.get("assembly_info") or {}
    biosample = assembly.get("biosample") or {}
    organism = item.get("organism") or {}
    ani = item.get("average_nucleotide_identity") or {}
    requested = source["refseq_accession_version"]
    returned = str(item.get("accession") or "")
    require(returned == requested, f"returned accession/version does not exactly match request: {requested} -> {returned}")
    return {
        "requested_accession_version": requested,
        "returned_accession_version": returned,
        "current_accession_version": str(item.get("current_accession") or "NOT_REPORTED"),
        "paired_accession_version": str(item.get("paired_accession") or "NOT_REPORTED"),
        "record_id": source["record_id"],
        "proposed_split": source["proposed_split"],
        "original_partition": source["original_partition"],
        "source_label": source["source_phenotype"],
        "mapped_project_label": source["mapped_project_label"],
        "source_taxonomy_id": source.get("taxonomy_id", ""),
        "ncbi_taxonomy_id": str(organism.get("tax_id") or "NOT_REPORTED"),
        "ncbi_organism_name": str(organism.get("organism_name") or "NOT_REPORTED"),
        "assembly_status": str(assembly.get("assembly_status") or "NOT_REPORTED"),
        "assembly_level": str(assembly.get("assembly_level") or "NOT_REPORTED"),
        "assembly_name": str(assembly.get("assembly_name") or "NOT_REPORTED"),
        "biosample_accession": str(biosample.get("accession") or "NOT_REPORTED"),
        "bioproject_accession": str(assembly.get("bioproject_accession") or "NOT_REPORTED"),
        "submitter": str(assembly.get("submitter") or "NOT_REPORTED"),
        "source_database": str(item.get("source_database") or "NOT_REPORTED"),
        "taxonomy_check_status": str(ani.get("taxonomy_check_status") or "NOT_REPORTED"),
        "ani_categorical_status": str(ani.get("match_status") or "NOT_REPORTED"),
        "metadata_lookup_status": "LOCATED_EXACT_REQUEST_MATCH",
        "metadata_reference": f"{METADATA_REFERENCE}#accession={requested}",
        "reconciliation_version": VERSION,
    }


def review_flags(row: dict[str, str]) -> list[str]:
    flags: list[str] = []
    if row["assembly_status"] != "current":
        flags.append(f"ASSEMBLY_STATUS:{row['assembly_status']}")
    if row["taxonomy_check_status"] != "OK":
        flags.append(f"TAXONOMY_CHECK:{row['taxonomy_check_status']}")
    if row["current_accession_version"] != row["requested_accession_version"]:
        flags.append(f"CURRENT_ACCESSION_DIFFERS:{row['current_accession_version']}")
    if row["ani_categorical_status"] in REVIEW_ANI:
        flags.append(f"ANI_STATUS:{row['ani_categorical_status']}")
    return flags


def reviewer_role(flags: list[str]) -> str:
    roles: list[str] = []
    if any(flag.startswith(("TAXONOMY_CHECK:", "ANI_STATUS:")) for flag in flags):
        roles.append("QUALIFIED_BIOINFORMATICS_REVIEWER")
    if any(flag.startswith(("ASSEMBLY_STATUS:", "CURRENT_ACCESSION_DIFFERS:")) for flag in flags):
        roles.append("DATA_PROVENANCE_REVIEWER")
    return ";".join(roles) or "NOT_APPLICABLE"


def required_evidence(flags: list[str]) -> str:
    evidence: list[str] = []
    if any(flag.startswith("ASSEMBLY_STATUS:") for flag in flags):
        evidence.append("authoritative assembly-status/version disposition")
    if any(flag.startswith("CURRENT_ACCESSION_DIFFERS:") for flag in flags):
        evidence.append("reviewed original-versus-current accession decision")
    if any(flag.startswith(("TAXONOMY_CHECK:", "ANI_STATUS:")) for flag in flags):
        evidence.append("qualified interpretation of NCBI-reported taxonomy/ANI metadata")
    return "; ".join(evidence)


def build() -> dict[Path, bytes]:
    require(digest(MANIFEST) == MANIFEST_SHA256, "original manifest SHA-256 mismatch")
    manifest = read_csv(MANIFEST)
    require(len(manifest) == 1000, "manifest must contain exactly 1,000 records")
    manifest_by_accession = index(manifest, "refseq_accession_version", "manifest")
    metadata = load_metadata()
    require(len(metadata) == 1000, "metadata JSONL must contain exactly 1,000 records")
    metadata_by_accession = index(
        [{"accession": str(item.get("accession") or ""), "item": item} for item in metadata],
        "accession",
        "metadata JSONL",
    )
    require(set(metadata_by_accession) == set(manifest_by_accession), "metadata accession set differs from manifest")
    reconciled = [
        metadata_row(metadata_by_accession[accession]["item"], manifest_by_accession[accession])
        for accession in sorted(manifest_by_accession)
    ]
    acquisition = index(read_csv(ACQUISITION), "accession", "acquisition register")
    ledger = index(read_csv(LEDGER), "accession", "eligibility ledger")
    provenance = index(read_csv(PROVENANCE), "accession", "provenance receipts")
    require(set(acquisition) == set(manifest_by_accession), "acquisition register accession set mismatch")
    require(set(ledger) == set(manifest_by_accession), "eligibility ledger accession set mismatch")

    review_rows: list[dict[str, str]] = []
    for row in reconciled:
        flags = review_flags(row)
        if not flags:
            continue
        accession = row["requested_accession_version"]
        review_rows.append({
            **row,
            "review_flags": ";".join(flags),
            "existing_acquisition_status": acquisition[accession]["acquisition_status"],
            "existing_provenance_status": ledger[accession]["provenance_status"],
            "existing_eligibility_status": ledger[accession]["eligibility_status"],
            "required_reviewer_role": reviewer_role(flags),
            "required_evidence": required_evidence(flags),
            "review_state": "REVIEW_REQUIRED",
        })
    require(len(review_rows) == 148, f"computed review queue has {len(review_rows)} records; expected 148")
    historical = index(read_csv(HISTORICAL_QUEUE), "accession", "historical review queue")
    computed = {row["requested_accession_version"]: row["review_flags"] for row in review_rows}
    require(set(computed) == set(historical), "computed review queue accession set differs from historical queue")
    require(all(computed[key] == historical[key]["review_flags"] for key in computed), "computed review flags differ from historical queue")

    by_bioproject: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    by_biosample: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    by_taxonomy: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    for row in reconciled:
        if row["bioproject_accession"] != "NOT_REPORTED":
            by_bioproject[row["bioproject_accession"]].append(row)
        if row["biosample_accession"] != "NOT_REPORTED":
            by_biosample[row["biosample_accession"]].append(row)
        if row["ncbi_taxonomy_id"] != "NOT_REPORTED":
            by_taxonomy[row["ncbi_taxonomy_id"]].append(row)
    cross_bioproject = {key: rows for key, rows in by_bioproject.items() if len({row["proposed_split"] for row in rows}) > 1}
    cross_biosample = {key: rows for key, rows in by_biosample.items() if len({row["proposed_split"] for row in rows}) > 1}
    cross_taxonomy = {key: rows for key, rows in by_taxonomy.items() if len({row["proposed_split"] for row in rows}) > 1}
    require(len(cross_bioproject) == 32, "cross-split BioProject group count differs from 32")
    require(len(cross_biosample) == 0, "cross-split BioSample evidence no longer equals zero")
    require(set(cross_taxonomy) == KNOWN_TAXONOMY, "cross-split NCBI taxonomy IDs differ from known intersections")

    dossier: list[dict[str, str]] = []
    for group, members in sorted(cross_bioproject.items()):
        biosamples = [row["biosample_accession"] for row in members]
        same_biosample = "TRUE" if len(set(biosamples)) < len(biosamples) else "FALSE"
        group_splits = ";".join(sorted({row["proposed_split"] for row in members}))
        for row in sorted(members, key=lambda item: item["requested_accession_version"]):
            dossier.append({
                "bioproject_accession": group,
                "group_record_count": str(len(members)),
                "group_split_membership": group_splits,
                "assembly_accession": row["requested_accession_version"],
                "current_accession_version": row["current_accession_version"],
                "proposed_split": row["proposed_split"],
                "biosample_accession": row["biosample_accession"],
                "submitter": row["submitter"],
                "organism": row["ncbi_organism_name"],
                "ncbi_taxonomy_id": row["ncbi_taxonomy_id"],
                "assembly_status": row["assembly_status"],
                "group_contains_repeated_biosample": same_biosample,
                "known_cross_split_taxonomy_overlap": "TRUE" if row["ncbi_taxonomy_id"] in KNOWN_TAXONOMY else "FALSE",
                "review_question": "Does shared BioProject membership create a grouping/leakage risk beyond identical BioSample reuse?",
                "review_state": "REVIEW_REQUIRED",
                "required_reviewer_role": "QUALIFIED_BIOINFORMATICS_OR_DATA_GOVERNANCE_REVIEWER",
                "dossier_version": VERSION,
            })

    version_review = []
    for row in reconciled:
        if row["current_accession_version"] != row["requested_accession_version"]:
            version_review.append({
                "requested_accession_version": row["requested_accession_version"],
                "returned_current_accession_version": row["current_accession_version"],
                "proposed_split": row["proposed_split"],
                "assembly_status": row["assembly_status"],
                "taxonomy_check_status": row["taxonomy_check_status"],
                "ani_categorical_status": row["ani_categorical_status"],
                "metadata_reference": row["metadata_reference"],
                "review_state": "REVIEW_REQUIRED",
                "required_reviewer_role": "DATA_PROVENANCE_REVIEWER",
            })
    require(len(version_review) == 12, "current accession difference count differs from 12")

    provenance_workflow: list[dict[str, str]] = []
    source_terms: list[dict[str, str]] = []
    for row in reconciled:
        accession = row["requested_accession_version"]
        acq = acquisition[accession]
        led = ledger[accession]
        prov = provenance.get(accession)
        acquired = acq["acquisition_status"] == "ACQUIRED"
        review_state = "REVIEW_REQUIRED" if led["provenance_status"] == "REVIEW_REQUIRED" else "NOT_REVIEWED"
        provenance_workflow.append({
            "accession": accession,
            "requested_accession_version": accession,
            "current_accession_version": row["current_accession_version"],
            "proposed_split": row["proposed_split"],
            "acquisition_status": acq["acquisition_status"],
            "source_provider": acq.get("source_provider") or "NCBI_REFSEQ_METADATA_ONLY",
            "submitter": row["submitter"],
            "assembly_status": row["assembly_status"],
            "bioproject_accession": row["bioproject_accession"],
            "biosample_accession": row["biosample_accession"],
            "source_release_version": acq.get("source_release_version") or row["current_accession_version"],
            "ncbi_metadata_reference": row["metadata_reference"],
            "retrieval_receipt_reference": acq.get("evidence_reference", "") if acquired else "",
            "archive_checksum_reference": "data/manifests/bacterial_pilot20_retrieval_receipt.csv#accession=" + accession if acquired else "",
            "independent_qc_reference": "data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md#accession=" + accession if acquired else "",
            "existing_provenance_status": led["provenance_status"],
            "review_state": review_state,
            "required_reviewer_role": "DATA_PROVENANCE_REVIEWER",
            "required_evidence": "Independent review of source identity, metadata consistency and source-label provenance",
            "evidence_reference": prov.get("evidence_reference", "") if prov else "",
            "workflow_version": VERSION,
        })
        source_terms.append({
            "accession": accession,
            "source_provider": "NCBI_REFSEQ",
            "submitter": row["submitter"],
            "source_assembly_reference": row["current_accession_version"],
            "software_license_reference": "data/source_metadata/LICENSE.PathogenFinder2.txt (Apache-2.0; repository/software scope)",
            "metadata_documentation_license_reference": "docs/data/DATA_SOURCE_PROVENANCE.md; data/source_metadata/DataPF2.md",
            "underlying_sequence_terms_reference": "NCBI Website and Data Usage Policies and Disclaimers: https://www.ncbi.nlm.nih.gov/home/about/policies/",
            "phenotype_annotation_provenance": f"PathogenFinder2 pinned revision 3837caf6710da5da3038f5d1246dd82ab26e003a; {row['source_label']}",
            "known_submitter_or_third_party_rights_evidence": "NOT_AVAILABLE",
            "intended_project_use": "University capstone computational research; no clinical use",
            "intended_redistribution_publication_use": "Metadata/result citation planned; redistribution scope requires review",
            "review_status": "NOT_REVIEWED",
            "required_reviewer_role": "INSTITUTIONAL_OR_OWNER_SOURCE_TERMS_REVIEWER",
            "supporting_reference": "data/reports/phase3e/PHASE3E_METADATA_ONLY_REVIEW_2026-11-07.md#source-terms-and-rights",
            "register_version": VERSION,
        })

    relationship_rows: list[dict[str, str]] = [
        {
            "relationship_id": "REL-METADATA-COMPONENTS",
            "relationship_type": "METADATA_COMPONENT_GROUPING",
            "left_split": "all",
            "right_split": "all",
            "relationship_value": "1000_DISTINCT_COMPONENT_IDS",
            "record_count": "1000",
            "observation_status": "RESOLVED_WITH_EVIDENCE",
            "review_state": "EVIDENCE_RECORDED",
            "evidence_reference": "data/manifests/bacterial_cohort_proposed.csv#metadata_component_id",
            "limitation": "Metadata component grouping is not sequence-level independence.",
            "required_reviewer_role": "NOT_APPLICABLE",
        },
        {
            "relationship_id": "REL-BIOSAMPLE-CROSS-SPLIT",
            "relationship_type": "BIOSAMPLE_GROUPING",
            "left_split": "all",
            "right_split": "all",
            "relationship_value": "ZERO_IDENTICAL_BIOSAMPLE_IDS_SHARED_ACROSS_SPLITS",
            "record_count": "0",
            "observation_status": "RESOLVED_WITH_EVIDENCE",
            "review_state": "EVIDENCE_RECORDED",
            "evidence_reference": "data/governance/pretraining/biosample_cross_split_evidence.json",
            "limitation": "Does not establish strain-level, species-level or sequence-homology independence.",
            "required_reviewer_role": "NOT_APPLICABLE",
        },
    ]
    for group, members in sorted(cross_bioproject.items()):
        relationship_rows.append({
            "relationship_id": f"REL-BIOPROJECT-{group}",
            "relationship_type": "BIOPROJECT_GROUPING",
            "left_split": ";".join(sorted({row["proposed_split"] for row in members})),
            "right_split": "NOT_APPLICABLE",
            "relationship_value": group,
            "record_count": str(len(members)),
            "observation_status": "IMPLEMENTED_REVIEW_REQUIRED",
            "review_state": "REVIEW_REQUIRED",
            "evidence_reference": f"data/governance/pretraining/bioproject_relationship_dossier.csv#bioproject={group}",
            "limitation": "Shared BioProject is not automatically the same isolate or BioSample.",
            "required_reviewer_role": "QUALIFIED_BIOINFORMATICS_OR_DATA_GOVERNANCE_REVIEWER",
        })
    for taxid in sorted(KNOWN_TAXONOMY, key=int):
        members = cross_taxonomy[taxid]
        relationship_rows.append({
            "relationship_id": f"REL-TAXONOMY-{taxid}",
            "relationship_type": "NCBI_TAXONOMY_INTERSECTION",
            "left_split": ";".join(sorted({row["proposed_split"] for row in members})),
            "right_split": "NOT_APPLICABLE",
            "relationship_value": taxid,
            "record_count": str(len(members)),
            "observation_status": "IMPLEMENTED_REVIEW_REQUIRED",
            "review_state": "REVIEW_REQUIRED",
            "evidence_reference": "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_relationships.csv",
            "limitation": "Taxonomy intersection is not sequence-homology evidence.",
            "required_reviewer_role": "QUALIFIED_BIOINFORMATICS_REVIEWER",
        })
    relationship_rows.append({
        "relationship_id": "REL-SEQUENCE-HOMOLOGY",
        "relationship_type": "SEQUENCE_HOMOLOGY",
        "left_split": "all",
        "right_split": "all",
        "relationship_value": "NOT_ASSESSED",
        "record_count": "1000",
        "observation_status": "BLOCKED_BY_MISSING_DATA",
        "review_state": "NOT_ASSESSED",
        "evidence_reference": "NOT_AVAILABLE",
        "limitation": "No sequence-content comparison is authorized or available in this work package.",
        "required_reviewer_role": "QUALIFIED_BIOINFORMATICS_REVIEWER_AFTER_AUTHORIZED_SEQUENCE_EVIDENCE",
    })

    feature_rows = read_csv(FEATURE)
    feature_details = {
        "FC-01": ("Which ambiguity-containing windows/records are eligible under the tested tokenizer contract?", "Changes inclusion, class composition and reproducibility.", "Phase 2B synthetic tokenizer/model compatibility; N-containing receipt evidence.", "Exclude affected windows; reviewed record-level exclusion; explicitly supported future representation.", "Qualified bioinformatics and ML reviewer", "None; predecessor for FC-07"),
        "FC-04": ("How are up to 64 windows allocated, ordered and tie-broken across contigs?", "Defines which sequence regions reach the encoder.", "Owner-approved deterministic label-independent principle; synthetic multi-contig requirements.", "Length-proportional; deterministic round-robin; another capacity-aware label-independent policy.", "Qualified bioinformatics/ML reviewer", "Precedes FC-07"),
        "FC-05": ("What numerator/denominator and overlap rule define sampled coverage?", "Avoids incomparable or misleading coverage claims.", "Owner-approved separate sampled/whole-record reporting principle.", "Unique-span coverage; raw and unique span pair; another predeclared formula.", "Qualified bioinformatics/ML reviewer", "Must share accepted-window and coordinate definitions with FC-01/04/06"),
        "FC-06": ("How are short terminal segments handled without invented biological content?", "Changes observation counts and aggregation inputs.", "Synthetic token boundary evidence; non-fabrication principle.", "Retain shorter valid inputs; exclude below reviewed minimum; no tail observation.", "Qualified bioinformatics and ML reviewer", "Precedes FC-07"),
        "FC-07": ("What eligibility rule applies when fewer than 64 valid windows exist?", "Controls record inclusion and variable-count handling.", "64 is an owner-approved cap; missing observations cannot be fabricated.", "Accept any positive count; reviewed minimum; predeclared ineligibility criterion.", "Qualified bioinformatics/ML reviewer", "Depends on FC-01, FC-04 and FC-06"),
        "FC-09": ("How are variable accepted window vectors aggregated to one 768-dimensional record vector?", "Directly defines classifier input and decision boundary.", "Masked-mean synthetic evidence; deterministic aggregation principle.", "Unweighted mean; reviewed coverage/length weighting; another simple predeclared formula.", "Qualified ML reviewer with bioinformatics input", "Consumes FC-01/04/05/06/07 outputs"),
    }
    expert_packet = []
    tracker_items = []
    for row in sorted(feature_rows, key=lambda item: item["requirement_id"]):
        requirement = row["requirement_id"]
        require(requirement in feature_details, f"unexpected Feature Contract row: {requirement}")
        question, matters, compatibility, alternatives, role, dependency = feature_details[requirement]
        expert_packet.append({
            "requirement_id": requirement,
            "topic": row["topic"],
            "owner_approved_principle": row["owner_approved_principle"],
            "exact_unresolved_question": question,
            "why_decision_matters": matters,
            "existing_model_compatibility_evidence": compatibility,
            "alternatives_requiring_review": alternatives,
            "required_evidence": row["required_next_evidence"],
            "required_specialist_role": role,
            "cross_item_dependency": dependency,
            "reference_orientation_scope": "OWNER_APPROVED_INITIAL_SCOPE",
            "window_cap_interpretation": "64_IS_A_CAP_NOT_COMPLETE_COVERAGE",
            "closure_status": row["closure_status"],
            "packet_version": VERSION,
        })
        tracker_items.append({
            "requirement_id": requirement,
            "closure_status": row["closure_status"],
            "specialist_review_status": row["specialist_review_status"],
            "owner_approval_status": row["owner_approval_status"],
            "blocks_biological_execution": row["blocks_biological_execution"] == "TRUE",
            "required_specialist_role": role,
            "required_next_evidence": row["required_next_evidence"],
            "dependencies": dependency,
        })

    evidence_fingerprints: dict[tuple[str, str], str] = {}
    for row in review_rows:
        value = fingerprint(row)
        row["observation_fingerprint"] = value
        evidence_fingerprints[("METADATA_ACCESSION", row["requested_accession_version"])] = value
    for group, members in sorted(cross_bioproject.items()):
        group_rows = [row for row in dossier if row["bioproject_accession"] == group]
        value = fingerprint(group_rows)
        for row in group_rows:
            row["observation_fingerprint"] = value
        evidence_fingerprints[("BIOPROJECT_GROUP", group)] = value
    for row in version_review:
        row["observation_fingerprint"] = fingerprint(row)
    for row in provenance_workflow:
        value = fingerprint(row)
        row["observation_fingerprint"] = value
        evidence_fingerprints[("PROVENANCE_ACCESSION", row["accession"])] = value
    for row in source_terms:
        value = fingerprint(row)
        row["observation_fingerprint"] = value
        evidence_fingerprints[("SOURCE_TERMS_ACCESSION", row["accession"])] = value
    for row in relationship_rows:
        value = fingerprint(row)
        row["observation_fingerprint"] = value
        evidence_fingerprints[("RELATIONSHIP", row["relationship_id"])] = value
    for row in expert_packet:
        value = fingerprint(row)
        row["observation_fingerprint"] = value
        evidence_fingerprints[("FEATURE_CONTRACT", row["requirement_id"])] = value
    for accession, row in sorted(ledger.items()):
        value = fingerprint(row)
        evidence_fingerprints[("ELIGIBILITY_ACCESSION", accession)] = value
        if row["eligibility_status"] == "QUARANTINED":
            evidence_fingerprints[("QUARANTINE_ACCESSION", accession)] = value

    existing_decisions = read_optional_csv(DECISIONS, DECISION_FIELDS)
    existing_history = read_optional_csv(DECISION_HISTORY, HISTORY_FIELDS)
    decisions, decision_history = reconcile_decisions(
        existing_decisions,
        existing_history,
        evidence_fingerprints,
    )
    decisions_by_key = {(row["review_type"], row["subject_id"]): row for row in decisions}
    feature_review_rows: list[dict[str, str]] = []
    for observation in expert_packet:
        requirement = observation["requirement_id"]
        decision = decisions_by_key.get(("FEATURE_CONTRACT", requirement))
        specialist_status = decision["specialist_recommendation_status"] if decision else "NOT_RECORDED"
        owner_status = decision["owner_approval_status"] if decision else "NOT_RECORDED"
        final_status = feature_final_status(decision)
        feature_review_rows.append({
            "requirement_id": requirement,
            "topic": observation["topic"],
            "current_definition": observation["owner_approved_principle"],
            "known_ambiguity": observation["exact_unresolved_question"],
            "existing_implementation_reference": observation["existing_model_compatibility_evidence"],
            "specialist_recommendation_status": specialist_status,
            "specialist_reviewer": decision["specialist_reviewer"] if decision else "",
            "specialist_evidence_reference": decision["specialist_evidence_reference"] if decision else "",
            "owner_approval_status": owner_status,
            "project_owner": decision["project_owner"] if decision else "",
            "owner_evidence_reference": decision["owner_approval_reference"] if decision else "",
            "decision_event_id": decision["decision_id"] if decision else "",
            "final_status": final_status,
            "observation_fingerprint": observation["observation_fingerprint"],
            "register_version": VERSION,
        })
    active_completed = sum(
        (_complete_generic(row) or _complete_specialist(row) or _complete_owner(row))
        and row["reassessment_required"] == "FALSE"
        for row in decisions
    )

    sealed_rows = [row for row in manifest if row["proposed_split"] == "test"]
    require(len(sealed_rows) == 200, "sealed-test split no longer contains 200 records")
    sealed_identity = [
        {"accession": row["refseq_accession_version"], "original_partition": row["original_partition"], "proposed_split": "test"}
        for row in sorted(sealed_rows, key=lambda item: item["refseq_accession_version"])
    ]
    sealed_identity_bytes = csv_bytes(sealed_identity, ["accession", "original_partition", "proposed_split"])
    sealed_hash = hashlib.sha256(sealed_identity_bytes).hexdigest()

    custody_status = {
        "schema_version": "helixguard-sealed-test-custody-status-v1",
        "custody_status": "PROPOSED_NOT_CUSTODY_VERIFIED",
        "evaluation_custodian": "NOT_APPOINTED",
        "owner_authorization": "NOT_AVAILABLE",
        "sealed_test_record_count": 200,
        "sealed_test_manifest_sha256": sealed_hash,
        "eligibility_ledger_version": next(iter({row["ledger_version"] for row in ledger.values()})),
        "eligibility_ledger_sha256": digest(LEDGER),
        "access_events": 0,
        "test_outcomes_accessed": False,
        "blocking_reason": "No actual custodian appointment or owner custody authorization exists.",
    }

    experiment_template = {
        "schema_version": "helixguard-experiment-record-v1",
        "experiment_identifier": "NOT_AVAILABLE",
        "owner": "NOT_AVAILABLE",
        "qualified_reviewer": "NOT_AVAILABLE",
        "dataset": {
            "manifest_path": "data/manifests/bacterial_cohort_proposed.csv",
            "manifest_sha256": MANIFEST_SHA256,
            "eligibility_ledger_version": custody_status["eligibility_ledger_version"],
            "eligibility_ledger_sha256": custody_status["eligibility_ledger_sha256"],
            "acquisition_register_version": next(iter({row["register_version"] for row in acquisition.values()})),
            "provenance_workflow_version": VERSION,
            "feature_contract_version": "NOT_AVAILABLE",
            "admitted_counts": {"train": "NOT_AVAILABLE", "validation": "NOT_AVAILABLE", "test": "NOT_AVAILABLE"},
            "class_counts": "NOT_AVAILABLE",
        },
        "model": {
            "encoder": "DNABERT-S",
            "revision": "00e47f96cdea35e4b6f5df89e5419cbe47d490c6",
            "checkpoint_hash": "NOT_AVAILABLE",
            "downstream_classifier": "REGULARIZED_LINEAR_OR_LOGISTIC_HEAD_NOT_TRAINED",
            "artifact_hash": "NOT_AVAILABLE",
        },
        "environment": {
            "dependency_lock": "environment/requirements-inference.lock.txt",
            "dependency_lock_sha256": digest(INFERENCE_LOCK),
            "hardware_runtime_identity": "NOT_AVAILABLE",
        },
        "configuration": {
            "training_seed": "NOT_AVAILABLE",
            "configuration_identity": "NOT_AVAILABLE",
            "baseline": "K_MER_COMPARATOR_RETAINED_CONFIGURATION_NOT_AVAILABLE",
            "threshold_calibration_protocol": "NOT_AVAILABLE",
            "metric_definitions": "NOT_AVAILABLE",
            "confidence_interval_method": "NOT_AVAILABLE",
            "grouping_resampling_unit": "NOT_AVAILABLE",
        },
        "partition_roles": {"train": "MODEL_FITTING", "validation": "PREDECLARED_SELECTION_ONLY", "test": "SEALED_ONE_TIME_EVALUATION_ONLY"},
        "artifacts": {"prediction_hash": "NOT_AVAILABLE", "model_hash": "NOT_AVAILABLE", "result_report": "NOT_AVAILABLE"},
        "deviations": [],
        "approvals": [],
        "status": "UNPOPULATED_BLOCKED",
    }

    eval_tracker_rows = [
        {"requirement_id": "EV-01", "requirement": "Qualified protocol owner/reviewer assigned", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/reports/phase3d_readiness/EVALUATION_PROTOCOL_TEMPLATE.md", "required_action": "Assign accountable owner and qualified reviewer."},
        {"requirement_id": "EV-02", "requirement": "Eligibility population frozen", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/governance/eligibility_ledger.csv", "required_action": "Complete provenance, terms, taxonomy, relationship, homology and eligibility decisions."},
        {"requirement_id": "EV-03", "requirement": "Feature Contract closed", "status": "OPEN_6_ITEMS", "blocks_training": "TRUE", "evidence_reference": "data/governance/pretraining/feature_contract_closure_tracker.json", "required_action": "Obtain specialist decisions and owner approval."},
        {"requirement_id": "EV-04", "requirement": "Training/validation selection rules frozen", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/reports/phase3d_readiness/EVALUATION_PROTOCOL_TEMPLATE.md", "required_action": "Predeclare regularization, class weighting, seed and validation selection."},
        {"requirement_id": "EV-05", "requirement": "Threshold and calibration protocol frozen", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/reports/phase3d_readiness/EVALUATION_PROTOCOL_TEMPLATE.md", "required_action": "Predeclare threshold/calibration using validation only."},
        {"requirement_id": "EV-06", "requirement": "Metric and confidence-interval definitions frozen", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/reports/phase3d_readiness/EVALUATION_PROTOCOL_TEMPLATE.md", "required_action": "Qualified reviewer approves metric, CI and grouping unit."},
        {"requirement_id": "EV-07", "requirement": "K-mer baseline configuration frozen", "status": "NOT_AVAILABLE", "blocks_training": "TRUE", "evidence_reference": "data/reports/phase3d_readiness/MODEL_EXPERIMENT_SPECIFICATION.md", "required_action": "Specify comparator on the same eligible population."},
        {"requirement_id": "EV-08", "requirement": "Sealed-test custodian and one-time authorization", "status": "NOT_APPOINTED", "blocks_training": "FALSE", "evidence_reference": "data/governance/pretraining/sealed_test/custody_status.json", "required_action": "Appoint custodian and authorize access before final evaluation; no test outcomes for development."},
    ]

    summary = {
        "schema_version": "helixguard-metadata-reconciliation-summary-v1",
        "version": VERSION,
        "manifest_sha256": MANIFEST_SHA256,
        "counts": {
            "requested": 1000,
            "returned": len(metadata),
            "matched_exact_accession_version": len(reconciled),
            "unmatched": 0,
            "duplicate_or_nonunit": 0,
            "review_queue": len(review_rows),
            "current_accession_version_differences": len(version_review),
            "cross_split_biosample_groups": len(cross_biosample),
            "cross_split_bioproject_groups": len(cross_bioproject),
            "cross_split_ncbi_taxonomy_groups": len(cross_taxonomy),
            "metadata_component_cross_split_groups": 0,
        },
        "assembly_status": dict(sorted(collections.Counter(row["assembly_status"] for row in reconciled).items())),
        "taxonomy_check_status": dict(sorted(collections.Counter(row["taxonomy_check_status"] for row in reconciled).items())),
        "ani_categorical_status": dict(sorted(collections.Counter(row["ani_categorical_status"] for row in reconciled).items())),
        "known_taxonomy_intersections": sorted(KNOWN_TAXONOMY, key=int),
        "review_queue_status": "IMPLEMENTED_REVIEW_REQUIRED",
        "provenance_verified": 0,
        "eligible": 0,
        "homology_status": "NOT_ASSESSED",
        "source_terms_status": "NOT_REVIEWED",
        "decision_persistence": {
            "current_decision_rows": len(decisions),
            "active_completed_decisions": active_completed,
            "reassessment_required": sum(row["reassessment_required"] == "TRUE" for row in decisions),
            "history_rows": len(decision_history),
            "stable_identifier": "review_type+subject_id",
        },
    }

    aggregate_report = f"""# Metadata reconciliation and relationship review

**Version:** {VERSION}  
**Scope:** metadata only; no sequence/archive access  
**Outcome:** exact one-to-one reconciliation; human and specialist decisions remain open

## Reconciliation

- Original manifest: 1,000 records; SHA-256 `{MANIFEST_SHA256}`.
- Exact requested accession/version matches: 1,000.
- Unmatched or duplicate/non-unit matches: 0.
- Current accession/version differences: 12; originals preserved in `accession_version_review.csv`.
- Assembly status: current 928, suppressed 67, previous 5.
- Taxonomy check: OK 902, Failed 29, Inconclusive 46, NOT_REPORTED 23.
- Actionable review queue: 148 records; no automatic label, accession, split or eligibility change.

## Relationships

- Original metadata component IDs: 1,000 distinct; zero cross-split components and zero recorded component-label conflicts.
- Identical BioSample IDs across splits: 0.
- Cross-split BioProject groups: 32, covering {len(dossier)} assembly memberships. Every group is reviewable; none is automatically treated as the same isolate.
- Cross-split NCBI taxonomy IDs: {', '.join(sorted(KNOWN_TAXONOMY, key=int))}.
- Sequence-homology independence: NOT ASSESSED.

## Governance interpretation

Metadata location is not acquisition, provenance verification, source-terms clearance, phenotype validation, homology assessment or eligibility. The 20 acquired records retain their existing provenance states, including the quarantine of `GCF_000176475.1`; 980 records remain `NOT_ACQUIRED`. No eligibility promotion occurred.
"""

    appointment = f"""# Evaluation Custodian appointment record

**Record version:** {VERSION}  
**Current status:** NOT APPOINTED / NOT CUSTODY-VERIFIED  
**Sealed-test manifest SHA-256:** `{sealed_hash}`

| Field | Value |
|---|---|
| Actual custodian identity | NOT AVAILABLE |
| Custodian role | NOT AVAILABLE |
| Project-owner authorization | NOT AVAILABLE |
| Appointment date | NOT AVAILABLE |
| Eligibility-ledger version/hash | {custody_status['eligibility_ledger_version']} / `{custody_status['eligibility_ledger_sha256']}` |
| Evaluation protocol version | NOT AVAILABLE |
| Permitted purpose/evaluation count | NOT AVAILABLE |

This template does not appoint a person. Custody remains unverified until an actual named custodian accepts the role and owner authorization is recorded.
"""
    authorization = f"""# Sealed-test custody authorization template

**Status:** UNPOPULATED / NOT AUTHORIZED  
**Sealed-test manifest SHA-256:** `{sealed_hash}`

| Authorization field | Value |
|---|---|
| Project owner | NOT AVAILABLE |
| Evaluation Custodian | NOT AVAILABLE |
| Authorized purpose | NOT AVAILABLE |
| Maximum evaluation count | NOT AVAILABLE |
| Model artifact identity/hash | NOT AVAILABLE |
| Feature Contract version | NOT AVAILABLE |
| Eligibility-ledger version/hash | {custody_status['eligibility_ledger_version']} / `{custody_status['eligibility_ledger_sha256']}` |
| Evaluation protocol version | NOT AVAILABLE |
| Threshold/calibration identity | NOT AVAILABLE |
| Authorization timestamp | NOT AVAILABLE |
| Owner signature/reference | NOT AVAILABLE |

No access is authorized by this unpopulated template.
"""

    outputs: dict[Path, bytes] = {
        OUT / "metadata_reconciliation.csv": csv_bytes(reconciled, list(reconciled[0])),
        OUT / "metadata_review_queue.csv": csv_bytes(review_rows, list(review_rows[0])),
        OUT / "bioproject_relationship_dossier.csv": csv_bytes(dossier, list(dossier[0])),
        OUT / "accession_version_review.csv": csv_bytes(version_review, list(version_review[0])),
        OUT / "biosample_cross_split_evidence.json": json_bytes({
            "schema_version": "helixguard-biosample-cross-split-evidence-v1",
            "manifest_sha256": MANIFEST_SHA256,
            "records_with_biosample_id": sum(row["biosample_accession"] != "NOT_REPORTED" for row in reconciled),
            "cross_split_identical_biosample_groups": 0,
            "status": "RESOLVED_WITH_EVIDENCE",
            "limitation": "This does not establish species, strain, isolate or sequence-homology independence.",
            "evidence_source": METADATA_REFERENCE,
        }),
        OUT / "provenance_review_register.csv": csv_bytes(provenance_workflow, list(provenance_workflow[0])),
        OUT / "source_terms_review_register.csv": csv_bytes(source_terms, list(source_terms[0])),
        OUT / "relationship_review_register.csv": csv_bytes(relationship_rows, list(relationship_rows[0])),
        OUT / "feature_contract_expert_review_packet.csv": csv_bytes(expert_packet, list(expert_packet[0])),
        OUT / "feature_contract_closure_tracker.json": json_bytes({
            "schema_version": "helixguard-feature-contract-closure-tracker-v1",
            "version": VERSION,
            "reference_orientation": "OWNER_APPROVED_INITIAL_SCOPE",
            "windows_per_record": "64_CAP_NOT_COMPLETE_COVERAGE",
            "closure_sequence": ["FC-01", "FC-04", "FC-06", "FC-07", "FC-05", "FC-09"],
            "items": tracker_items,
            "closed_count": 0,
            "open_count": 6,
        }),
        DECISIONS: csv_bytes(decisions, DECISION_FIELDS),
        DECISION_HISTORY: csv_bytes(decision_history, HISTORY_FIELDS),
        DECISION_TEMPLATE: csv_bytes([], DECISION_FIELDS),
        FEATURE_REVIEW_REGISTER: csv_bytes(feature_review_rows, FEATURE_REVIEW_FIELDS),
        OUT / "sealed_test/sealed_test_manifest_identity.csv": sealed_identity_bytes,
        OUT / "sealed_test/custody_status.json": json_bytes(custody_status),
        OUT / "sealed_test/EVALUATION_CUSTODIAN_APPOINTMENT.md": appointment.encode("utf-8"),
        OUT / "sealed_test/CUSTODY_AUTHORIZATION_TEMPLATE.md": authorization.encode("utf-8"),
        OUT / "sealed_test/access_event_register.csv": csv_bytes([], ["event_id", "timestamp_utc", "actor", "role", "purpose", "artifact_identity", "authorization_reference", "evaluation_count", "outcome_accessed", "deviation_reference"]),
        OUT / "sealed_test/model_feature_threshold_freeze_checklist.csv": csv_bytes([
            {"item": item, "status": "NOT_AVAILABLE", "artifact_identity_or_hash": "", "reviewer": "", "approval_reference": "", "timestamp_utc": ""}
            for item in ("ELIGIBILITY_LEDGER", "FEATURE_CONTRACT", "MODEL_ARTIFACT", "BASELINE_CONFIGURATION", "EVALUATION_CODE", "THRESHOLD_CALIBRATION", "EVALUATION_PROTOCOL", "REPORTING_PLAN")
        ], ["item", "status", "artifact_identity_or_hash", "reviewer", "approval_reference", "timestamp_utc"]),
        OUT / "sealed_test/one_time_evaluation_authorization_checklist.csv": csv_bytes([
            {"item": item, "status": "NOT_AVAILABLE", "evidence_reference": "", "responsible_actor": "", "timestamp_utc": ""}
            for item in ("CUSTODIAN_APPOINTED", "OWNER_AUTHORIZED", "TEST_MANIFEST_HASH_VERIFIED", "FREEZE_CHECKLIST_COMPLETE", "PERMITTED_EVALUATION_COUNT_DECLARED", "ACCESS_LOG_READY", "DEVIATION_PROCESS_READY")
        ], ["item", "status", "evidence_reference", "responsible_actor", "timestamp_utc"]),
        OUT / "sealed_test/deviation_incident_register.csv": csv_bytes([], ["incident_id", "timestamp_utc", "reporter", "deviation_type", "description", "affected_artifacts", "test_outcomes_exposed", "corrective_action", "owner_disposition", "reference"]),
        OUT / "sealed_test/final_evaluation_release_checklist.csv": csv_bytes([
            {"item": item, "status": "NOT_AVAILABLE", "evidence_reference": "", "reviewer": "", "approval_reference": ""}
            for item in ("IMMUTABLE_EVALUATION_RECORD", "ACCESS_LOG_VERIFIED", "FROZEN_IDENTITIES_VERIFIED", "DEVIATIONS_DISPOSED", "LIMITATIONS_REPORTED", "OWNER_RELEASE_APPROVAL")
        ], ["item", "status", "evidence_reference", "reviewer", "approval_reference"]),
        OUT / "experiment/EXPERIMENT_RECORD_TEMPLATE.json": json_bytes(experiment_template),
        OUT / "experiment/EVALUATION_PROTOCOL_TRACKER.csv": csv_bytes(eval_tracker_rows, list(eval_tracker_rows[0])),
        REPORT_OUT / "metadata_reconciliation_summary.json": json_bytes(summary),
        REPORT_OUT / "METADATA_RECONCILIATION_AND_RELATIONSHIP_REPORT.md": aggregate_report.encode("utf-8"),
    }
    return outputs


def write_outputs(outputs: dict[Path, bytes]) -> None:
    for path, payload in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def check_outputs(outputs: dict[Path, bytes]) -> None:
    for path, expected in outputs.items():
        require(path.is_file(), f"missing derived artifact: {path.relative_to(ROOT)}")
        require(path.read_bytes() == expected, f"derived artifact is not deterministic/current: {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args(argv)
    try:
        outputs = build()
        if args.command == "build":
            write_outputs(outputs)
        else:
            check_outputs(outputs)
        summary = json.loads(outputs[REPORT_OUT / "metadata_reconciliation_summary.json"])
        print(
            f"{args.command.upper()} PASS: matched={summary['counts']['matched_exact_accession_version']} "
            f"review_queue={summary['counts']['review_queue']} "
            f"bioproject_groups={summary['counts']['cross_split_bioproject_groups']} "
            f"biosample_cross_split={summary['counts']['cross_split_biosample_groups']}"
        )
        return 0
    except (ClosureError, OSError, csv.Error, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
