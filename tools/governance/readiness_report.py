"""Validate metadata-only governance registers and report dataset readiness.

The utility deliberately rejects biological sequence/archive input paths. It
does not calculate a score and never emits READY_FOR_TRAINING.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = {
    "manifest": ROOT / "data/manifests/bacterial_cohort_proposed.csv",
    "ledger": ROOT / "data/governance/eligibility_ledger.csv",
    "acquisition": ROOT / "data/governance/acquisition_register.csv",
    "provenance": ROOT / "data/governance/provenance_receipts.csv",
    "leakage": ROOT / "data/governance/partition_leakage_register.csv",
    "feature": ROOT / "data/governance/feature_contract_closure_register.csv",
    "custody": ROOT / "data/governance/SEALED_TEST_CUSTODY.md",
    "json": ROOT / "data/reports/phase3e/DATASET_READINESS_SUMMARY.json",
    "markdown": ROOT / "data/reports/phase3e/DATASET_READINESS_SUMMARY.md",
    "pretraining_summary": ROOT / "data/reports/pretraining/metadata_reconciliation_summary.json",
    "pretraining_queue": ROOT / "data/governance/pretraining/metadata_review_queue.csv",
    "pretraining_bioproject": ROOT / "data/governance/pretraining/bioproject_relationship_dossier.csv",
    "pretraining_provenance": ROOT / "data/governance/pretraining/provenance_review_register.csv",
    "pretraining_terms": ROOT / "data/governance/pretraining/source_terms_review_register.csv",
    "pretraining_relationships": ROOT / "data/governance/pretraining/relationship_review_register.csv",
    "pretraining_feature": ROOT / "data/governance/pretraining/feature_contract_closure_tracker.json",
    "pretraining_custody": ROOT / "data/governance/pretraining/sealed_test/custody_status.json",
    "pretraining_evaluation": ROOT / "data/governance/pretraining/experiment/EVALUATION_PROTOCOL_TRACKER.csv",
    "pretraining_decisions": ROOT / "data/governance/pretraining/review_decisions.csv",
    "closure_json": ROOT / "data/reports/pretraining_readiness_closure.json",
    "closure_markdown": ROOT / "data/reports/PRETRAINING_READINESS_CLOSURE_REPORT.md",
}

EXPECTED_MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
EXPECTED_SPLITS = {"train": 600, "validation": 200, "test": 200}
SPLIT_PARTITIONS = {"train": {"1", "2", "4"}, "validation": {"3"}, "test": {"5"}}
REQUIRED_FC = {"FC-01", "FC-04", "FC-05", "FC-06", "FC-07", "FC-09"}
KNOWN_TAXONOMY_RISKS = {"33038", "40324", "61645", "195", "550"}

MANIFEST_COLUMNS = {
    "refseq_accession_version", "source_phenotype", "mapped_project_label",
    "original_partition", "proposed_split",
}
LEDGER_COLUMNS = {
    "accession", "source_label", "mapped_project_label", "original_partition",
    "proposed_split", "acquisition_status", "acquisition_receipt_id",
    "provenance_status", "provenance_evidence_reference",
    "source_terms_review_status", "taxonomy_review_status",
    "biosample_review_status", "homology_review_status",
    "feature_contract_version", "eligibility_status",
    "exclusion_or_quarantine_reason", "reviewer", "approval_reference",
    "decision_timestamp", "required_approval", "manifest_sha256", "ledger_version",
}
ACQUISITION_COLUMNS = {
    "receipt_id", "accession", "proposed_split", "original_partition",
    "acquisition_status", "evidence_reference", "source_terms_review_status",
    "verification_status", "register_version",
}
PROVENANCE_COLUMNS = {
    "receipt_id", "accession", "source_provider", "source_reference",
    "source_release_version", "retrieval_timestamp", "source_terms_review_status",
    "assembly_metadata_reference", "original_artifact_identifier",
    "evidence_reference", "reviewer", "verification_status", "notes",
    "unresolved_issues", "receipt_version",
}
LEAKAGE_COLUMNS = {
    "risk_id", "left_split", "right_split", "left_source_partitions",
    "right_source_partitions", "taxonomy_id", "taxonomy_overlap_status",
    "biosample_relationship_status", "assembly_group_relationship_status",
    "homology_assessment_status", "evidence_reference",
    "independence_claim_permitted", "reviewer_decision", "reviewer",
    "decision_reference", "register_version",
}
FEATURE_COLUMNS = {
    "requirement_id", "topic", "closure_status", "owner_approved_principle",
    "specialist_review_status", "owner_approval_status",
    "blocks_biological_execution", "evidence_reference",
    "required_next_evidence", "register_version",
}

ALLOWED = {
    "acquisition_status": {"NOT_ACQUIRED", "ACQUIRED", "ACQUISITION_EVIDENCE_INCOMPLETE"},
    "provenance_status": {"NOT_VERIFIED", "REVIEW_REQUIRED", "VERIFIED", "REJECTED"},
    "eligibility_status": {"NOT_ASSESSED", "PENDING", "ELIGIBLE", "INELIGIBLE", "QUARANTINED"},
    "terms_status": {"NOT_REVIEWED", "REVIEW_REQUIRED", "APPROVED", "REJECTED"},
    "review_status": {"NOT_ASSESSED", "REVIEW_REQUIRED", "COMPLETE", "REJECTED"},
    "closure_status": {"OPEN", "READY_FOR_SPECIALIST_REVIEW", "READY_FOR_OWNER_APPROVAL", "CLOSED"},
    "specialist_status": {"NOT_RECORDED", "REVIEW_REQUIRED", "REVIEWED"},
    "fc_owner_status": {"DETAIL_OPEN", "PRINCIPLE_APPROVED_DETAIL_OPEN", "READY_FOR_APPROVAL", "APPROVED"},
    "acquisition_verification": {"NOT_APPLICABLE", "EVIDENCE_RECORDED", "REVIEW_REQUIRED"},
    "boolean": {"TRUE", "FALSE"},
    "taxonomy_overlap": {"KNOWN_INTERSECTION", "NO_TAXONOMY_ID_INTERSECTION_FOUND"},
    "relationship": {"NOT_ASSESSED", "NO_RELATIONSHIP_FOUND", "RELATIONSHIP_FOUND", "REVIEW_REQUIRED"},
    "reviewer_decision": {"PENDING", "RISK_ACCEPTED", "EXCLUSION_REQUIRED", "NO_ACTION_REQUIRED"},
}

READINESS_STATES = {
    "BLOCKED", "GOVERNANCE_INCOMPLETE", "READY_FOR_REVIEW", "READY_FOR_SEPARATE_AUTHORIZATION"
}


class GovernanceError(RuntimeError):
    """Raised when a governance artifact fails a hard validation gate."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise GovernanceError(message)


def metadata_path(path: Path) -> Path:
    path = path.resolve()
    lower_parts = {part.casefold() for part in path.parts}
    forbidden_parts = {"genomes", "sequences", "fasta", ".model_cache"}
    forbidden_suffixes = {".fa", ".fasta", ".fna", ".ffn", ".faa", ".gz", ".zip"}
    require(not (lower_parts & forbidden_parts), f"biological/model path is forbidden: {path}")
    require(path.suffix.casefold() not in forbidden_suffixes, f"biological/archive input is forbidden: {path}")
    return path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path, required: set[str], label: str) -> list[dict[str, str]]:
    path = metadata_path(path)
    require(path.is_file(), f"missing {label}: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = set(reader.fieldnames or [])
        missing = sorted(required - fields)
        require(not missing, f"{label} missing columns: {', '.join(missing)}")
        rows = list(reader)
    require(all(None not in row for row in rows), f"{label} has malformed rows")
    return rows


def unique_index(rows: Iterable[dict[str, str]], key: str, label: str) -> dict[str, dict[str, str]]:
    index: dict[str, dict[str, str]] = {}
    for row in rows:
        value = row[key]
        require(value != "", f"{label} has blank {key}")
        require(value not in index, f"{label} has duplicate {key}: {value}")
        index[value] = row
    return index


def validate_status(rows: Iterable[dict[str, str]], field: str, allowed: set[str], label: str) -> None:
    invalid = sorted({row[field] for row in rows if row[field] not in allowed})
    require(not invalid, f"{label} has invalid {field}: {', '.join(invalid)}")


def parse_custody_status(path: Path) -> str:
    path = metadata_path(path)
    require(path.is_file(), f"missing sealed-test custody document: {path}")
    text = path.read_text(encoding="utf-8")
    match = re.search(r"Current custody status:\*\*\s*([^\r\n]+)", text)
    require(match is not None, "sealed-test custody document lacks the required status line")
    return match.group(1).strip()


def validate_manifest(
    manifest: list[dict[str, str]],
    expected_total: int,
    expected_splits: dict[str, int],
) -> dict[str, dict[str, str]]:
    index = unique_index(manifest, "refseq_accession_version", "manifest")
    require(len(index) == expected_total, f"manifest has {len(index)} rows; expected {expected_total}")
    split_counts = Counter(row["proposed_split"] for row in manifest)
    require(dict(split_counts) == expected_splits, f"manifest split counts differ: {dict(split_counts)}")
    for row in manifest:
        split = row["proposed_split"]
        require(split in SPLIT_PARTITIONS, f"manifest has invalid split: {split}")
        require(row["original_partition"] in SPLIT_PARTITIONS[split],
                f"manifest partition/split mismatch for {row['refseq_accession_version']}")
    return index


def validate_governance(
    manifest_path: Path,
    ledger_path: Path,
    acquisition_path: Path,
    provenance_path: Path,
    leakage_path: Path,
    feature_path: Path,
    custody_path: Path,
    expected_total: int = 1000,
    expected_splits: dict[str, int] | None = None,
    expected_manifest_sha256: str | None = EXPECTED_MANIFEST_SHA256,
) -> dict:
    expected_splits = expected_splits or EXPECTED_SPLITS
    manifest_path = metadata_path(manifest_path)
    manifest = read_csv(manifest_path, MANIFEST_COLUMNS, "manifest")
    manifest_by_accession = validate_manifest(manifest, expected_total, expected_splits)
    manifest_hash = sha256(manifest_path)
    if expected_manifest_sha256 is not None:
        require(manifest_hash == expected_manifest_sha256, "manifest SHA-256 mismatch")

    ledger = read_csv(ledger_path, LEDGER_COLUMNS, "eligibility ledger")
    acquisition = read_csv(acquisition_path, ACQUISITION_COLUMNS, "acquisition register")
    provenance = read_csv(provenance_path, PROVENANCE_COLUMNS, "provenance receipts")
    leakage = read_csv(leakage_path, LEAKAGE_COLUMNS, "partition leakage register")
    feature = read_csv(feature_path, FEATURE_COLUMNS, "feature closure register")

    ledger_by_accession = unique_index(ledger, "accession", "eligibility ledger")
    acquisition_by_accession = unique_index(acquisition, "accession", "acquisition register")
    provenance_by_accession = unique_index(provenance, "accession", "provenance receipts")
    unique_index(acquisition, "receipt_id", "acquisition register")
    unique_index(provenance, "receipt_id", "provenance receipts")
    unique_index(leakage, "risk_id", "partition leakage register")
    feature_by_id = unique_index(feature, "requirement_id", "feature closure register")

    manifest_accessions = set(manifest_by_accession)
    require(set(ledger_by_accession) == manifest_accessions, "ledger accession set does not match manifest")
    require(set(acquisition_by_accession) == manifest_accessions,
            "acquisition register accession set does not match manifest")
    require(set(provenance_by_accession) <= manifest_accessions,
            "provenance receipt accession absent from manifest")
    require(REQUIRED_FC <= set(feature_by_id), "feature closure register is missing required FC rows")

    validate_status(ledger, "acquisition_status", ALLOWED["acquisition_status"], "eligibility ledger")
    validate_status(ledger, "provenance_status", ALLOWED["provenance_status"], "eligibility ledger")
    validate_status(ledger, "eligibility_status", ALLOWED["eligibility_status"], "eligibility ledger")
    validate_status(ledger, "source_terms_review_status", ALLOWED["terms_status"], "eligibility ledger")
    for field in ("taxonomy_review_status", "biosample_review_status", "homology_review_status"):
        validate_status(ledger, field, ALLOWED["review_status"], "eligibility ledger")
    validate_status(acquisition, "acquisition_status", ALLOWED["acquisition_status"], "acquisition register")
    validate_status(acquisition, "source_terms_review_status", ALLOWED["terms_status"], "acquisition register")
    validate_status(acquisition, "verification_status", ALLOWED["acquisition_verification"], "acquisition register")
    validate_status(provenance, "verification_status", ALLOWED["provenance_status"], "provenance receipts")
    validate_status(provenance, "source_terms_review_status", ALLOWED["terms_status"], "provenance receipts")
    validate_status(feature, "closure_status", ALLOWED["closure_status"], "feature closure register")
    validate_status(feature, "specialist_review_status", ALLOWED["specialist_status"], "feature closure register")
    validate_status(feature, "owner_approval_status", ALLOWED["fc_owner_status"], "feature closure register")
    validate_status(feature, "blocks_biological_execution", ALLOWED["boolean"], "feature closure register")
    validate_status(leakage, "taxonomy_overlap_status", ALLOWED["taxonomy_overlap"], "partition leakage register")
    for field in ("biosample_relationship_status", "assembly_group_relationship_status", "homology_assessment_status"):
        validate_status(leakage, field, ALLOWED["relationship"], "partition leakage register")
    validate_status(leakage, "independence_claim_permitted", ALLOWED["boolean"], "partition leakage register")
    validate_status(leakage, "reviewer_decision", ALLOWED["reviewer_decision"], "partition leakage register")

    ledger_versions = {row["ledger_version"] for row in ledger}
    feature_versions = {row["register_version"] for row in feature}
    require(len(ledger_versions) == 1 and "" not in ledger_versions, "ledger must use one nonblank version")
    require(len(feature_versions) == 1 and "" not in feature_versions,
            "feature closure register must use one nonblank version")

    for accession, manifest_row in manifest_by_accession.items():
        ledger_row = ledger_by_accession[accession]
        acquisition_row = acquisition_by_accession[accession]
        require(ledger_row["source_label"] == manifest_row["source_phenotype"],
                f"ledger source label mismatch: {accession}")
        require(ledger_row["mapped_project_label"] == manifest_row["mapped_project_label"],
                f"ledger mapped label mismatch: {accession}")
        require(ledger_row["original_partition"] == manifest_row["original_partition"],
                f"ledger partition mismatch: {accession}")
        require(ledger_row["proposed_split"] == manifest_row["proposed_split"],
                f"ledger split mismatch: {accession}")
        require(acquisition_row["original_partition"] == manifest_row["original_partition"],
                f"acquisition partition mismatch: {accession}")
        require(acquisition_row["proposed_split"] == manifest_row["proposed_split"],
                f"acquisition split mismatch: {accession}")
        require(ledger_row["acquisition_status"] == acquisition_row["acquisition_status"],
                f"ledger/acquisition status mismatch: {accession}")
        require(ledger_row["acquisition_receipt_id"] == acquisition_row["receipt_id"],
                f"ledger/acquisition receipt mismatch: {accession}")
        require(ledger_row["manifest_sha256"] == manifest_hash,
                f"ledger manifest hash mismatch: {accession}")

        eligibility = ledger_row["eligibility_status"]
        if eligibility == "ELIGIBLE":
            require(ledger_row["acquisition_status"] == "ACQUIRED", f"eligible record not acquired: {accession}")
            require(ledger_row["provenance_status"] == "VERIFIED", f"eligible record provenance not verified: {accession}")
            require(ledger_row["source_terms_review_status"] == "APPROVED",
                    f"eligible record source terms not approved: {accession}")
            for field in ("taxonomy_review_status", "biosample_review_status", "homology_review_status"):
                require(ledger_row[field] == "COMPLETE", f"eligible record has incomplete {field}: {accession}")
            require(all(ledger_row[field] for field in (
                "feature_contract_version", "reviewer", "approval_reference", "decision_timestamp"
            )), f"eligible record lacks explicit decision evidence: {accession}")
        if eligibility in {"INELIGIBLE", "QUARANTINED"}:
            require(ledger_row["exclusion_or_quarantine_reason"] != "",
                    f"terminal exclusion lacks reason: {accession}")
            require(ledger_row["approval_reference"] != "",
                    f"terminal exclusion lacks approval reference: {accession}")

    for accession, receipt in provenance_by_accession.items():
        require(acquisition_by_accession[accession]["acquisition_status"] == "ACQUIRED",
                f"provenance receipt exists for non-acquired record: {accession}")
        require(ledger_by_accession[accession]["provenance_status"] == receipt["verification_status"],
                f"ledger/provenance receipt mismatch: {accession}")

    recorded_taxonomy_risks = {
        row["taxonomy_id"] for row in leakage
        if row["taxonomy_overlap_status"] == "KNOWN_INTERSECTION"
    }
    require(recorded_taxonomy_risks == KNOWN_TAXONOMY_RISKS,
            "known taxonomy-intersection register differs from approved evidence")
    require(all(row["independence_claim_permitted"] == "FALSE" for row in leakage),
            "independence claim cannot be permitted with current evidence")

    custody_status = parse_custody_status(custody_path)

    acquisition_counts = Counter(row["acquisition_status"] for row in ledger)
    provenance_counts = Counter(row["provenance_status"] for row in ledger)
    eligibility_counts = Counter(row["eligibility_status"] for row in ledger)
    acquired = acquisition_counts["ACQUIRED"]
    eligible = eligibility_counts["ELIGIBLE"]
    outstanding = len(ledger) - acquired
    unresolved_fc = sorted(
        row["requirement_id"] for row in feature
        if row["requirement_id"] in REQUIRED_FC and row["closure_status"] != "CLOSED"
    )
    relationship_open = sum(
        row[field] in {"NOT_ASSESSED", "REVIEW_REQUIRED"}
        for row in leakage
        for field in ("biosample_relationship_status", "assembly_group_relationship_status", "homology_assessment_status")
    )

    by_partition = {}
    for split in ("train", "validation", "test"):
        rows = [row for row in ledger if row["proposed_split"] == split]
        by_partition[split] = {
            "proposed": len(rows),
            "acquired": sum(row["acquisition_status"] == "ACQUIRED" for row in rows),
            "provenance_verified": sum(row["provenance_status"] == "VERIFIED" for row in rows),
            "eligible": sum(row["eligibility_status"] == "ELIGIBLE" for row in rows),
            "pending": sum(row["eligibility_status"] == "PENDING" for row in rows),
            "not_assessed": sum(row["eligibility_status"] == "NOT_ASSESSED" for row in rows),
            "quarantined": sum(row["eligibility_status"] == "QUARANTINED" for row in rows),
        }

    blockers = []
    if outstanding:
        blockers.append(f"{outstanding} proposed records are not acquired")
    if provenance_counts["VERIFIED"] < acquired:
        blockers.append(f"{acquired - provenance_counts['VERIFIED']} acquired records lack VERIFIED provenance")
    if not eligible:
        blockers.append("no proposed record is established as ELIGIBLE")
    if unresolved_fc:
        blockers.append("Feature Contract closure remains open: " + ", ".join(unresolved_fc))
    if relationship_open:
        blockers.append("BioSample, assembly-group or homology evidence remains incomplete")
    if "NOT YET CUSTODY-VERIFIED" in custody_status:
        blockers.append("sealed-test custody is not verified")

    terminal_eligibility = eligibility_counts["ELIGIBLE"] + eligibility_counts["INELIGIBLE"] + eligibility_counts["QUARANTINED"]
    all_provenance_terminal = provenance_counts["VERIFIED"] + provenance_counts["REJECTED"] == len(ledger)
    all_governance_reviewed = all(
        row["source_terms_review_status"] in {"APPROVED", "REJECTED"}
        and row["taxonomy_review_status"] in {"COMPLETE", "REJECTED"}
        and row["biosample_review_status"] in {"COMPLETE", "REJECTED"}
        and row["homology_review_status"] in {"COMPLETE", "REJECTED"}
        for row in ledger
    )
    fc_ready_for_review = all(
        feature_by_id[fc]["closure_status"] in {"READY_FOR_SPECIALIST_REVIEW", "READY_FOR_OWNER_APPROVAL", "CLOSED"}
        for fc in REQUIRED_FC
    )
    fc_closed = not unresolved_fc
    leakage_decided = all(row["reviewer_decision"] != "PENDING" for row in leakage)
    custody_verified = custody_status == "CUSTODY_VERIFIED"

    if outstanding or eligible == 0 or not fc_ready_for_review:
        readiness = "BLOCKED"
    elif not all_provenance_terminal or not all_governance_reviewed or terminal_eligibility != len(ledger):
        readiness = "GOVERNANCE_INCOMPLETE"
    elif not fc_closed or not leakage_decided or not custody_verified:
        readiness = "READY_FOR_REVIEW"
    else:
        readiness = "READY_FOR_SEPARATE_AUTHORIZATION"
    require(readiness in READINESS_STATES, "internal readiness-state error")

    return {
        "schema_version": "helixguard-dataset-readiness-summary-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "overall_readiness": readiness,
        "outcome_class": "A_GOVERNANCE_INFRASTRUCTURE_IMPLEMENTED_GATES_OUTSTANDING",
        "counts": {
            "proposed": len(ledger),
            "acquired": acquired,
            "outstanding": outstanding,
            "provenance_verified": provenance_counts["VERIFIED"],
            "provenance_not_verified": provenance_counts["NOT_VERIFIED"],
            "provenance_review_required": provenance_counts["REVIEW_REQUIRED"],
            "provenance_rejected": provenance_counts["REJECTED"],
            "eligible": eligible,
            "pending": eligibility_counts["PENDING"],
            "not_assessed": eligibility_counts["NOT_ASSESSED"],
            "ineligible": eligibility_counts["INELIGIBLE"],
            "quarantined": eligibility_counts["QUARANTINED"],
        },
        "counts_by_partition": by_partition,
        "feature_contract": {
            "required_closure_items": sorted(REQUIRED_FC),
            "unresolved_items": unresolved_fc,
            "unresolved_count": len(unresolved_fc),
            "specialist_review_recorded": any(
                feature_by_id[fc]["specialist_review_status"] == "REVIEWED" for fc in REQUIRED_FC
            ),
        },
        "leakage": {
            "known_taxonomy_intersections": sorted(KNOWN_TAXONOMY_RISKS, key=int),
            "known_taxonomy_risk_count": len(KNOWN_TAXONOMY_RISKS),
            "relationship_checks_open": relationship_open,
            "homology_independence_established": False,
            "independence_claim_permitted": False,
        },
        "sealed_test": {
            "proposed_records": by_partition["test"]["proposed"],
            "acquired_records": by_partition["test"]["acquired"],
            "custody_status": custody_status,
            "outcomes_accessed": False,
        },
        "blockers": blockers,
        "input_evidence": {
            "manifest_path": str(manifest_path.relative_to(ROOT)).replace("\\", "/") if ROOT in manifest_path.parents else str(manifest_path),
            "manifest_sha256": manifest_hash,
            "ledger_version": next(iter(ledger_versions)),
            "feature_register_version": next(iter(feature_versions)),
        },
        "classifier_status": "NOT_TRAINED",
        "biological_performance_metrics": None,
    }


def render_markdown(summary: dict) -> str:
    counts = summary["counts"]
    lines = [
        "# Dataset readiness summary",
        "",
        f"**Generated (UTC):** {summary['generated_at_utc']}",
        f"**Overall readiness:** {summary['overall_readiness']}",
        "**Classifier status:** NOT TRAINED",
        "**Biological performance metrics:** NOT AVAILABLE",
        "",
        "## Cohort status",
        "",
        "| Measure | Count |",
        "|---|---:|",
        f"| Proposed | {counts['proposed']} |",
        f"| Acquired | {counts['acquired']} |",
        f"| Outstanding | {counts['outstanding']} |",
        f"| Provenance verified | {counts['provenance_verified']} |",
        f"| Provenance not verified | {counts['provenance_not_verified']} |",
        f"| Provenance review required | {counts['provenance_review_required']} |",
        f"| Provenance rejected | {counts['provenance_rejected']} |",
        f"| Eligible | {counts['eligible']} |",
        f"| Pending | {counts['pending']} |",
        f"| Not assessed | {counts['not_assessed']} |",
        f"| Ineligible | {counts['ineligible']} |",
        f"| Quarantined | {counts['quarantined']} |",
        "",
        "## Partition status",
        "",
        "| Split | Proposed | Acquired | Provenance verified | Eligible | Pending | Not assessed | Quarantined |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("train", "validation", "test"):
        row = summary["counts_by_partition"][split]
        lines.append(
            f"| {split} | {row['proposed']} | {row['acquired']} | {row['provenance_verified']} | "
            f"{row['eligible']} | {row['pending']} | {row['not_assessed']} | {row['quarantined']} |"
        )
    lines.extend([
        "",
        "## Feature Contract closure",
        "",
        f"Unresolved count: **{summary['feature_contract']['unresolved_count']}**",
        "",
        "Unresolved items: " + ", ".join(summary["feature_contract"]["unresolved_items"]),
        "",
        "No qualified specialist review is recorded." if not summary["feature_contract"]["specialist_review_recorded"]
        else "A specialist review is recorded; consult the closure register for scope.",
        "",
        "## Leakage and independence",
        "",
        "Known taxonomy intersections: " + ", ".join(summary["leakage"]["known_taxonomy_intersections"]),
        "",
        f"Open relationship checks: {summary['leakage']['relationship_checks_open']}",
        "",
        "Sequence-homology independence is **NOT ESTABLISHED**. An independence claim is not permitted.",
        "",
        "## Sealed test",
        "",
        f"Custody status: **{summary['sealed_test']['custody_status']}**",
        f"Proposed records: {summary['sealed_test']['proposed_records']}",
        f"Acquired records: {summary['sealed_test']['acquired_records']}",
        "Outcomes accessed in Phase 3E: **NO**",
        "",
        "## Blocking conditions",
        "",
    ])
    lines.extend(f"- {blocker}" for blocker in summary["blockers"])
    lines.extend([
        "",
        "## Interpretation",
        "",
        "This is outcome A: governance infrastructure is implemented, but dataset and Feature Contract approvals remain outstanding. It is not a training authorization.",
        "",
        "The 1,000-record roles remain 600 training, 200 validation and 200 sealed test. The sealed test is not training data.",
        "",
    ])
    return "\n".join(lines)


def json_text(summary: dict) -> str:
    return json.dumps(summary, indent=2, sort_keys=True) + "\n"


def read_json_object(path: Path, label: str) -> dict:
    path = metadata_path(path)
    require(path.is_file(), f"missing {label}: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GovernanceError(f"invalid {label}: {path}") from exc
    require(isinstance(value, dict), f"{label} must contain a JSON object")
    return value


def integrate_pretraining_evidence(
    summary: dict,
    metadata_summary_path: Path,
    review_queue_path: Path,
    bioproject_path: Path,
    provenance_path: Path,
    source_terms_path: Path,
    relationships_path: Path,
    feature_tracker_path: Path,
    custody_status_path: Path,
    evaluation_tracker_path: Path,
    review_decisions_path: Path,
) -> dict:
    metadata = read_json_object(metadata_summary_path, "metadata reconciliation summary")
    queue = read_csv(review_queue_path, {
        "requested_accession_version", "current_accession_version", "proposed_split",
        "assembly_status", "taxonomy_check_status", "ani_categorical_status",
        "biosample_accession", "bioproject_accession", "submitter", "review_flags",
        "existing_acquisition_status", "existing_provenance_status",
        "existing_eligibility_status", "required_reviewer_role", "required_evidence",
        "review_state", "observation_fingerprint",
    }, "metadata review queue")
    bioproject = read_csv(bioproject_path, {
        "bioproject_accession", "assembly_accession", "proposed_split", "biosample_accession",
        "review_state", "required_reviewer_role", "observation_fingerprint",
    }, "BioProject relationship dossier")
    provenance = read_csv(provenance_path, {
        "accession", "acquisition_status", "existing_provenance_status", "review_state",
        "required_reviewer_role", "observation_fingerprint",
    }, "provenance review register")
    source_terms = read_csv(source_terms_path, {
        "accession", "review_status", "required_reviewer_role", "observation_fingerprint",
        "underlying_sequence_terms_reference", "phenotype_annotation_provenance",
    }, "source terms review register")
    relationships = read_csv(relationships_path, {
        "relationship_id", "relationship_type", "observation_status", "review_state",
        "required_reviewer_role", "observation_fingerprint",
    }, "relationship review register")
    feature = read_json_object(feature_tracker_path, "Feature Contract closure tracker")
    custody = read_json_object(custody_status_path, "sealed-test custody status")
    evaluation = read_csv(evaluation_tracker_path, {
        "requirement_id", "requirement", "status", "blocks_training", "required_action",
    }, "evaluation protocol tracker")
    decisions = read_csv(review_decisions_path, {
        "review_type", "subject_id", "decision_id", "previous_decision_id",
        "decision_status", "reviewer", "reviewer_role",
        "rationale", "evidence_reference", "decision_reference", "decision_timestamp",
        "specialist_recommendation_status", "specialist_reviewer", "specialist_role",
        "specialist_rationale", "specialist_evidence_reference",
        "specialist_decision_reference", "specialist_decision_timestamp",
        "owner_approval_status", "project_owner", "owner_rationale",
        "owner_approval_reference", "owner_approval_timestamp", "evidence_fingerprint",
        "reassessment_required", "record_version",
    }, "review decision register")

    counts = metadata.get("counts") or {}
    require(counts.get("requested") == 1000, "metadata reconciliation does not cover 1,000 requests")
    require(counts.get("returned") == 1000, "metadata reconciliation does not contain 1,000 returned records")
    require(counts.get("matched_exact_accession_version") == 1000, "metadata reconciliation is not one-to-one exact")
    require(counts.get("unmatched") == 0 and counts.get("duplicate_or_nonunit") == 0,
            "metadata reconciliation has unmatched or duplicate records")
    require(len(queue) == 148 and all(row["review_state"] == "REVIEW_REQUIRED" for row in queue),
            "metadata review queue must contain 148 unresolved cases")
    bioproject_groups = {row["bioproject_accession"] for row in bioproject}
    require(len(bioproject_groups) == 32, "BioProject dossier must contain 32 cross-split groups")
    require(all(row["review_state"] == "REVIEW_REQUIRED" for row in bioproject),
            "BioProject dossier has an invalid generated review state")
    require(len(provenance) == 1000, "provenance workflow must cover all 1,000 accessions")
    require(len(source_terms) == 1000, "source-terms register must cover all 1,000 accessions")
    require(all(row["review_status"] == "NOT_REVIEWED" for row in source_terms),
            "source-terms observation register contains an invalid generated state")
    require(feature.get("open_count") == 6 and feature.get("closed_count") == 0,
            "Feature Contract tracker must retain six open items")
    custody_state = custody.get("custody_status")
    require(custody_state in {"PROPOSED_NOT_CUSTODY_VERIFIED", "CUSTODY_VERIFIED"},
            "custody status is invalid")
    if custody_state == "CUSTODY_VERIFIED":
        require(custody.get("evaluation_custodian") not in {None, "", "NOT_APPOINTED"},
                "verified custody lacks an accepted custodian")
        require(custody.get("owner_authorization") not in {None, "", "NOT_AVAILABLE"},
                "verified custody lacks owner authorization")
    require(custody.get("test_outcomes_accessed") is False, "sealed-test outcome access was recorded")
    require(all(row["status"] not in {"COMPLETE", "APPROVED"} for row in evaluation),
            "evaluation tracker contains unsupported completion")

    review_flag_counts = Counter()
    for row in queue:
        review_flag_counts.update(row["review_flags"].split(";"))
    review_flag_categories = Counter(flag.split(":", 1)[0] for flag in review_flag_counts)
    assembly_status = metadata.get("assembly_status") or {}
    taxonomy_status = metadata.get("taxonomy_check_status") or {}
    provenance_review_states = Counter(row["review_state"] for row in provenance)
    unresolved_relationships = sum(row["review_state"] in {"REVIEW_REQUIRED", "NOT_ASSESSED"} for row in relationships)
    incomplete_evaluation = [row for row in evaluation if row["status"] not in {"COMPLETE", "APPROVED"}]

    decision_keys: set[tuple[str, str]] = set()
    generic_completed: dict[str, set[str]] = defaultdict(set)
    feature_specialist_completed: set[str] = set()
    feature_owner_completed: set[str] = set()
    reassessment_count = 0
    expected_subjects = {
        "METADATA_ACCESSION": {
            row["requested_accession_version"]: row["observation_fingerprint"] for row in queue
        },
        "BIOPROJECT_GROUP": {},
        "PROVENANCE_ACCESSION": {
            row["accession"]: row["observation_fingerprint"] for row in provenance
        },
        "SOURCE_TERMS_ACCESSION": {
            row["accession"]: row["observation_fingerprint"] for row in source_terms
        },
        "RELATIONSHIP": {
            row["relationship_id"]: row["observation_fingerprint"] for row in relationships
        },
        "FEATURE_CONTRACT": {requirement: "" for requirement in REQUIRED_FC},
        "ELIGIBILITY_ACCESSION": {row["accession"]: "" for row in provenance},
        "QUARANTINE_ACCESSION": {"GCF_000176475.1": ""},
    }
    for row in bioproject:
        subject = row["bioproject_accession"]
        observed = row["observation_fingerprint"]
        previous = expected_subjects["BIOPROJECT_GROUP"].setdefault(subject, observed)
        require(previous == observed, f"BioProject group has inconsistent observation fingerprints: {subject}")

    generic_statuses = {"PENDING", "APPROVED", "REJECTED", "EXCLUDED", "NO_ACTION_REQUIRED", "VERIFIED"}
    specialist_statuses = {"NOT_RECORDED", "RECOMMENDED", "REJECTED"}
    owner_statuses = {"NOT_RECORDED", "APPROVED", "REJECTED"}
    decision_ids: set[str] = set()
    for row in decisions:
        key = (row["review_type"], row["subject_id"])
        require(key not in decision_keys, f"duplicate review decision stable identifier: {key[0]}:{key[1]}")
        decision_keys.add(key)
        require(key[0] in expected_subjects and key[1] in expected_subjects[key[0]],
                f"review decision references unknown stable subject: {key[0]}:{key[1]}")
        require(row["decision_status"] in generic_statuses,
                f"invalid decision status: {key[0]}:{key[1]}")
        require(row["specialist_recommendation_status"] in specialist_statuses,
                f"invalid specialist recommendation: {key[0]}:{key[1]}")
        require(row["owner_approval_status"] in owner_statuses,
                f"invalid owner approval: {key[0]}:{key[1]}")
        require(row["reassessment_required"] in {"TRUE", "FALSE"},
                f"invalid reassessment flag: {key[0]}:{key[1]}")
        any_complete = (
            row["decision_status"] != "PENDING"
            or row["specialist_recommendation_status"] != "NOT_RECORDED"
            or row["owner_approval_status"] != "NOT_RECORDED"
        )
        require(not any_complete or bool(row["decision_id"]),
                f"completed decision lacks decision_id: {key[0]}:{key[1]}")
        if row["decision_id"]:
            require(row["decision_id"] not in decision_ids,
                    f"duplicate decision_id: {row['decision_id']}")
            decision_ids.add(row["decision_id"])
        expected_fingerprint = expected_subjects[key[0]][key[1]]
        if expected_fingerprint and row["reassessment_required"] == "FALSE":
            require(row["evidence_fingerprint"] == expected_fingerprint,
                    f"decision evidence changed without reassessment: {key[0]}:{key[1]}")
        if row["reassessment_required"] == "TRUE":
            reassessment_count += 1
            continue
        if row["review_type"] == "FEATURE_CONTRACT":
            require(row["decision_status"] == "PENDING",
                    f"Feature Contract generic decision must remain PENDING: {row['subject_id']}")
            specialist_done = row["specialist_recommendation_status"] in {"RECOMMENDED", "REJECTED"}
            owner_done = row["owner_approval_status"] in {"APPROVED", "REJECTED"}
            if specialist_done:
                require(all(row[field] for field in (
                    "specialist_reviewer", "specialist_role", "specialist_rationale",
                    "specialist_evidence_reference", "specialist_decision_reference",
                    "specialist_decision_timestamp",
                )), f"incomplete specialist recommendation: {row['subject_id']}")
            require(not owner_done or specialist_done,
                    f"Feature Contract owner approval lacks specialist recommendation: {row['subject_id']}")
            if owner_done:
                require(all(row[field] for field in (
                    "project_owner", "owner_rationale", "owner_approval_reference",
                    "owner_approval_timestamp",
                )), f"incomplete Feature Contract owner decision: {row['subject_id']}")
            if specialist_done:
                feature_specialist_completed.add(row["subject_id"])
            if owner_done:
                feature_owner_completed.add(row["subject_id"])
        else:
            require(row["specialist_recommendation_status"] == "NOT_RECORDED"
                    and row["owner_approval_status"] == "NOT_RECORDED",
                    f"non-Feature decision contains Feature fields: {key[0]}:{key[1]}")
            if row["decision_status"] != "PENDING":
                require(all(row[field] for field in (
                    "reviewer", "reviewer_role", "rationale", "evidence_reference",
                    "decision_reference", "decision_timestamp",
                )), f"incomplete completed decision: {key[0]}:{key[1]}")
                if row["decision_status"] != "NEEDS_ADDITIONAL_EVIDENCE":
                    generic_completed[row["review_type"]].add(row["subject_id"])

    metadata_completed = len(generic_completed["METADATA_ACCESSION"])
    bioproject_completed = len(generic_completed["BIOPROJECT_GROUP"])
    provenance_completed = len(generic_completed["PROVENANCE_ACCESSION"])
    source_terms_completed = len(generic_completed["SOURCE_TERMS_ACCESSION"])
    relationship_completed = len(generic_completed["RELATIONSHIP"])
    metadata_pending = len(queue) - metadata_completed
    bioproject_pending = len(bioproject_groups) - bioproject_completed
    provenance_pending = len(provenance) - provenance_completed
    source_terms_pending = len(source_terms) - source_terms_completed
    feature_specialist_pending = 6 - len(feature_specialist_completed)
    feature_owner_pending = 6 - len(feature_owner_completed)
    require(min(metadata_pending, bioproject_pending, provenance_pending, source_terms_pending,
                feature_specialist_pending, feature_owner_pending) >= 0,
            "review decision count exceeds its observation population")

    blockers = [
        {
            "blocker_id": "PT-ACQUISITION-001", "category": "BLOCKED_BY_MISSING_DATA",
            "issue": "980 proposed assemblies are NOT_ACQUIRED",
            "responsible_role": "PROJECT_OWNER_AND_AUTHORIZED_DATA_ACQUISITION_OPERATOR",
            "required_evidence": "Versioned acquisition receipts and integrity evidence for the authorized cohort",
            "next_action": "Acquire only under separate authorization; preserve exact accessions and splits.",
        },
        {
            "blocker_id": "PT-PROVENANCE-001", "category": "IMPLEMENTED_REVIEW_REQUIRED",
            "issue": f"{provenance_pending} provenance decisions remain pending; the eligibility ledger has no VERIFIED provenance",
            "responsible_role": "DATA_PROVENANCE_REVIEWER",
            "required_evidence": "Independent source identity and source-label provenance review with accountable decisions",
            "next_action": "Complete the 1,000-row provenance workflow without treating checksum/QC as phenotype proof.",
        },
        {
            "blocker_id": "PT-TERMS-001", "category": "AWAITING_OWNER",
            "issue": f"{source_terms_pending} source-terms decisions remain pending",
            "responsible_role": "INSTITUTIONAL_OR_OWNER_SOURCE_TERMS_REVIEWER",
            "required_evidence": "Documented intended-use and redistribution decision; submitter/third-party considerations",
            "next_action": "Review the implemented source-terms register; do not infer blanket clearance.",
        },
        {
            "blocker_id": "PT-METADATA-001", "category": "AWAITING_SPECIALIST",
            "issue": f"{metadata_pending} of 148 metadata cases remain pending or require reassessment",
            "responsible_role": "QUALIFIED_BIOINFORMATICS_AND_DATA_PROVENANCE_REVIEWERS",
            "required_evidence": "Recorded dispositions for non-current, taxonomy/ANI and version-difference flags",
            "next_action": "Review the actionable queue; do not change source labels automatically.",
        },
        {
            "blocker_id": "PT-BIOPROJECT-001", "category": "AWAITING_SPECIALIST",
            "issue": f"{bioproject_pending} of 32 cross-split BioProject groups remain pending or require reassessment",
            "responsible_role": "QUALIFIED_BIOINFORMATICS_OR_DATA_GOVERNANCE_REVIEWER",
            "required_evidence": "Group-by-group decision using the BioProject dossier",
            "next_action": "Determine whether each grouping creates a leakage risk beyond identical BioSample reuse.",
        },
        {
            "blocker_id": "PT-HOMOLOGY-001", "category": "BLOCKED_BY_MISSING_DATA",
            "issue": "Sequence-homology independence is NOT_ASSESSED",
            "responsible_role": "QUALIFIED_BIOINFORMATICS_REVIEWER",
            "required_evidence": "Separately authorized sequence-homology evidence and reviewed decision",
            "next_action": "Do not claim sequence/species/strain independence from metadata alone.",
        },
        {
            "blocker_id": "PT-FEATURE-001", "category": "AWAITING_SPECIALIST",
            "issue": f"Feature Contract decisions remain open: {feature_specialist_pending} specialist and {feature_owner_pending} owner decisions pending",
            "responsible_role": "QUALIFIED_BIOINFORMATICS_AND_ML_REVIEWERS_THEN_PROJECT_OWNER",
            "required_evidence": "Specialist decisions, exact specifications, synthetic checks and owner approvals",
            "next_action": "Use the six-item expert packet in its recorded dependency order.",
        },
        {
            "blocker_id": "PT-CUSTODY-001", "category": "AWAITING_OWNER",
            "issue": "No Evaluation Custodian or custody authorization exists",
            "responsible_role": "PROJECT_OWNER_AND_NAMED_EVALUATION_CUSTODIAN",
            "required_evidence": "Named appointment, accepted role and owner authorization bound to frozen identities",
            "next_action": "Complete the appointment and authorization records before sealed-test access.",
        },
        {
            "blocker_id": "PT-EVALUATION-001", "category": "AWAITING_OWNER",
            "issue": f"{len(incomplete_evaluation)} evaluation/protocol requirements remain incomplete",
            "responsible_role": "PROJECT_OWNER_AND_QUALIFIED_ML_REVIEWER",
            "required_evidence": "Approved predeclared training/validation, metric, CI, baseline and threshold protocol",
            "next_action": "Populate and approve the experiment/protocol records before fitting.",
        },
        {
            "blocker_id": "PT-ELIGIBILITY-001", "category": "BLOCKED_BY_MISSING_DATA",
            "issue": "Zero records are established as ELIGIBLE",
            "responsible_role": "ACCOUNTABLE_DATASET_REVIEWERS_AND_PROJECT_OWNER",
            "required_evidence": "Terminal governance decisions recorded in the versioned eligibility ledger",
            "next_action": "Do not fit a classifier until an adequate train/validation population is admitted.",
        },
    ]

    summary.update({
        "schema_version": "helixguard-pretraining-readiness-closure-v1",
        "overall_readiness": "PRETRAINING_READINESS_BLOCKED",
        "pretraining_outcome": "PRETRAINING_READINESS_BLOCKED",
        "metadata_reconciliation": {
            **counts,
            "assembly_status": assembly_status,
            "taxonomy_check_status": taxonomy_status,
            "ani_categorical_status": metadata.get("ani_categorical_status"),
            "known_taxonomy_intersections": metadata.get("known_taxonomy_intersections"),
            "review_flag_category_counts": dict(sorted(review_flag_categories.items())),
        },
        "review_workflows": {
            "metadata_cases": len(queue),
            "metadata_decisions_completed": metadata_completed,
            "metadata_decisions_pending": metadata_pending,
            "bioproject_groups": len(bioproject_groups),
            "bioproject_decisions_completed": bioproject_completed,
            "bioproject_decisions_pending": bioproject_pending,
            "provenance_rows": len(provenance),
            "provenance_review_states": dict(provenance_review_states),
            "provenance_decisions_completed": provenance_completed,
            "provenance_decisions_pending": provenance_pending,
            "source_terms_rows": len(source_terms),
            "source_terms_decisions_completed": source_terms_completed,
            "source_terms_decisions_pending": source_terms_pending,
            "unresolved_relationship_entries": unresolved_relationships,
            "relationship_decisions_completed": relationship_completed,
            "feature_specialist_decisions_completed": len(feature_specialist_completed),
            "feature_specialist_decisions_pending": feature_specialist_pending,
            "feature_owner_decisions_completed": len(feature_owner_completed),
            "feature_owner_decisions_pending": feature_owner_pending,
            "decisions_requiring_reassessment": reassessment_count,
        },
        "sealed_test_custody": custody,
        "evaluation_protocol": {
            "requirements": len(evaluation),
            "incomplete": len(incomplete_evaluation),
            "sealed_test_outcomes_accessed": False,
            "kmer_baseline_retained": True,
        },
        "privacy": {
            "synthetic_ckks_status": "SYNTHETIC_CKKS_DEMONSTRATION_PASSED",
            "biological_classifier_integration": "BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED",
        },
        "classifier_status": "CLASSIFIER_NOT_TRAINED",
        "biological_result_status": "BIOLOGICAL_RESULT_NO_RESULT",
        "blocker_register": blockers,
    })
    return summary


def render_closure_markdown(summary: dict, queue: list[dict[str, str]] | None = None) -> str:
    metadata = summary["metadata_reconciliation"]
    counts = summary["counts"]
    blockers = summary["blocker_register"]
    lines = [
        "# HelixGuard pre-training readiness closure report",
        "",
        f"**Generated (UTC):** {summary['generated_at_utc']}",
        f"**Final outcome:** `{summary['pretraining_outcome']}`",
        "**Classifier:** `CLASSIFIER_NOT_TRAINED`",
        "**Biological result:** `BIOLOGICAL_RESULT_NO_RESULT`",
        "",
        "## 1. Executive status",
        "",
        "All independently actionable metadata reconciliation, review-workflow, custody-template, experiment-record and read-only application infrastructure is implemented. Phase 4 is not authorized or ready because acquisition, provenance, source-terms, specialist, Feature Contract, eligibility and protocol evidence remains incomplete.",
        "",
        "## 2. Original cohort identity and split preservation",
        "",
        f"- Original manifest SHA-256: `{summary['input_evidence']['manifest_sha256']}`.",
        "- Splits remain 600 training / 200 validation / 200 sealed test.",
        "- Original accessions, versions, labels, partitions and split assignments were not changed.",
        "",
        "## 3. Acquisition and eligibility",
        "",
        f"- Proposed: {counts['proposed']}; acquired: {counts['acquired']}; outstanding: {counts['outstanding']}.",
        f"- Provenance VERIFIED: {counts['provenance_verified']}; eligible: {counts['eligible']}; quarantined: {counts['quarantined']}.",
        "- The 19 acquired NOT_VERIFIED records remain unpromoted. `GCF_000176475.1` remains REVIEW_REQUIRED and quarantined.",
        "",
        "## 4. NCBI metadata reconciliation",
        "",
        f"- Requested/returned/exact matches: {metadata['requested']} / {metadata['returned']} / {metadata['matched_exact_accession_version']}.",
        f"- Unmatched/duplicate: {metadata['unmatched']} / {metadata['duplicate_or_nonunit']}.",
        f"- Assembly status: {json.dumps(metadata['assembly_status'], sort_keys=True)}.",
        f"- Taxonomy check: {json.dumps(metadata['taxonomy_check_status'], sort_keys=True)}.",
        f"- Review queue: {metadata['review_queue']}; current-version differences: {metadata['current_accession_version_differences']}.",
        "",
        "## 5. Provenance and source-terms review",
        "",
        "The 1,000-row provenance workflow links metadata for all records and retrieval/checksum/QC references only for the 20 acquired records. Checksums and QC are not treated as source phenotype proof. The separate 1,000-row source-terms register distinguishes software, documentation, underlying sequence, phenotype provenance and publication/redistribution considerations. No legal or institutional clearance is claimed.",
        "",
        "## 6. Relationship and leakage findings",
        "",
        "- 1,000 distinct metadata component IDs; zero cross-split metadata components.",
        f"- Cross-split identical BioSample IDs: {metadata['cross_split_biosample_groups']} (evidence recorded).",
        f"- Cross-split BioProject groups: {metadata['cross_split_bioproject_groups']} (all REVIEW_REQUIRED).",
        "- Known NCBI/source taxonomy intersections: " + ", ".join(str(v) for v in metadata["known_taxonomy_intersections"]) + ".",
        "- Sequence-homology independence: NOT ASSESSED. Metadata does not establish species-, strain- or sequence-level independence.",
        "",
        "## 7. Metadata review cases",
        "",
        f"Generated observations and human decisions are separate. Completed decisions: {summary['review_workflows']['metadata_decisions_completed']}; pending/reassessment: {summary['review_workflows']['metadata_decisions_pending']}. The authoritative observation queue is `data/governance/pretraining/metadata_review_queue.csv`; decisions are keyed by stable identifiers in `review_decisions.csv`.",
        "",
        "| Accession | Split | Flags | Required reviewer | Disposition |",
        "|---|---|---|---|---|",
    ]
    for row in queue or []:
        flags = row["review_flags"].replace("|", "\\|")
        lines.append(f"| {row['requested_accession_version']} | {row['proposed_split']} | {flags} | {row['required_reviewer_role']} | {row['review_state']} |")
    lines.extend([
        "",
        "## 8. Feature Contract",
        "",
        f"FC-01, FC-04, FC-05, FC-06, FC-07 and FC-09 remain OPEN in the closure tracker. Specialist decisions completed/pending: {summary['review_workflows']['feature_specialist_decisions_completed']} / {summary['review_workflows']['feature_specialist_decisions_pending']}. Owner decisions completed/pending: {summary['review_workflows']['feature_owner_decisions_completed']} / {summary['review_workflows']['feature_owner_decisions_pending']}. A specialist recommendation never implies owner approval.",
        "",
        "| ID | Topic | Closure | Specialist review | Owner detail approval |",
        "|---|---|---|---|---|",
        "| FC-01 | Ambiguous bases | OPEN | NOT_RECORDED | PRINCIPLE_APPROVED_DETAIL_OPEN |",
        "| FC-04 | Contig distribution | OPEN | NOT_RECORDED | PRINCIPLE_APPROVED_DETAIL_OPEN |",
        "| FC-05 | Sampled coverage formula | OPEN | NOT_RECORDED | PRINCIPLE_APPROVED_DETAIL_OPEN |",
        "| FC-06 | Short tails | OPEN | NOT_RECORDED | PRINCIPLE_APPROVED_DETAIL_OPEN |",
        "| FC-07 | Fewer than 64 windows | OPEN | NOT_RECORDED | PRINCIPLE_APPROVED_DETAIL_OPEN |",
        "| FC-09 | Record-level aggregation | OPEN | NOT_RECORDED | DETAIL_OPEN |",
        "",
        "## 9. Sealed-test custody",
        "",
        f"- Status: {summary['sealed_test_custody']['custody_status']}.",
        f"- Custodian: {summary['sealed_test_custody']['evaluation_custodian']}; owner authorization: {summary['sealed_test_custody']['owner_authorization']}.",
        f"- Sealed-test identity hash: `{summary['sealed_test_custody']['sealed_test_manifest_sha256']}`.",
        "- Appointment, authorization, access, freeze, one-time evaluation, incident and release artifacts exist but are unpopulated.",
        "",
        "## 10. Evaluation and reproducibility",
        "",
        f"The experiment record captures required identities with unknown fields as `NOT_AVAILABLE`. {summary['evaluation_protocol']['incomplete']} protocol requirements remain incomplete. Training/validation roles and the sealed-test boundary are preserved; the original k-mer comparator remains in scope.",
        "",
        "## 11. CKKS boundary",
        "",
        "`SYNTHETIC_CKKS_DEMONSTRATION_PASSED` is engineering evidence only. `BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED` remains the biological-system status.",
        "",
        "## 12. Implementation status table",
        "",
        "| Classification | Items |",
        "|---|---|",
        "| RESOLVED_WITH_EVIDENCE | 1,000 exact metadata matches; zero shared cross-split BioSample IDs; zero cross-split metadata components; five taxonomy intersections preserved; CKKS synthetic demo passed |",
        "| IMPLEMENTED_REVIEW_REQUIRED | 148-case queue; 32-group BioProject dossier; provenance/source-terms/relationship workflows; custody and experiment templates |",
        "| AWAITING_SPECIALIST | Metadata dispositions; BioProject decisions; six Feature Contract decisions; future homology interpretation |",
        "| AWAITING_OWNER | Feature Contract approval; source-terms/use decision; custodian appointment; protocol approval |",
        "| BLOCKED_BY_MISSING_DATA | 980 assemblies; independent provenance evidence; homology evidence; eligible training/validation population |",
        "| NOT_IMPLEMENTED | Biological features/embeddings; classifier fitting; k-mer result; biological CKKS integration; sealed-test evaluation |",
        "",
        "Implemented evidence is stored under `data/governance/pretraining/`; deterministic metadata reports are under `data/reports/pretraining/`; the authoritative closure artifacts are `data/reports/PRETRAINING_READINESS_CLOSURE_REPORT.md` and `data/reports/pretraining_readiness_closure.json`.",
        "",
        "## 13. Exact blockers before Phase 4",
        "",
        "| ID | Category | Issue | Responsible role | Required evidence / next action |",
        "|---|---|---|---|---|",
    ])
    for item in blockers:
        lines.append(
            f"| {item['blocker_id']} | {item['category']} | {item['issue']} | {item['responsible_role']} | "
            f"{item['required_evidence']} — {item['next_action']} |"
        )
    lines.extend([
        "",
        "## 14. Reproducibility",
        "",
        "```powershell",
        ".\\.venv\\Scripts\\python.exe -B tools\\governance\\pretraining_closure.py check",
        ".\\.venv\\Scripts\\python.exe -B tools\\governance\\readiness_report.py --closure --check --output-json data\\reports\\pretraining_readiness_closure.json --output-markdown data\\reports\\PRETRAINING_READINESS_CLOSURE_REPORT.md",
        "```",
        "",
        "## 15. Final decision",
        "",
        "`PRETRAINING_READINESS_BLOCKED`",
        "",
        "No Phase 4 training authorization is implied. The 600/200/200 roles and sealed-test protections remain unchanged.",
        "",
    ])
    return "\n".join(lines)


def write_outputs(summary: dict, json_path: Path, markdown_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json_text(summary), encoding="utf-8", newline="\n")
    markdown_path.write_text(render_markdown(summary), encoding="utf-8", newline="\n")


def check_outputs(summary: dict, json_path: Path, markdown_path: Path) -> None:
    require(json_path.is_file(), f"missing readiness JSON: {json_path}")
    require(markdown_path.is_file(), f"missing readiness Markdown: {markdown_path}")
    existing = json.loads(json_path.read_text(encoding="utf-8"))
    summary["generated_at_utc"] = existing.get("generated_at_utc")
    require(json_path.read_text(encoding="utf-8") == json_text(summary), "readiness JSON differs from current registers")
    require(markdown_path.read_text(encoding="utf-8") == render_markdown(summary),
            "readiness Markdown differs from current registers")


def write_closure_outputs(
    summary: dict,
    queue: list[dict[str, str]],
    json_path: Path,
    markdown_path: Path,
) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json_text(summary), encoding="utf-8", newline="\n")
    markdown_path.write_text(render_closure_markdown(summary, queue), encoding="utf-8", newline="\n")


def check_closure_outputs(
    summary: dict,
    queue: list[dict[str, str]],
    json_path: Path,
    markdown_path: Path,
) -> None:
    require(json_path.is_file(), f"missing closure JSON: {json_path}")
    require(markdown_path.is_file(), f"missing closure Markdown: {markdown_path}")
    existing = json.loads(json_path.read_text(encoding="utf-8"))
    summary["generated_at_utc"] = existing.get("generated_at_utc")
    require(json_path.read_text(encoding="utf-8") == json_text(summary),
            "closure JSON differs from current evidence")
    require(markdown_path.read_text(encoding="utf-8") == render_closure_markdown(summary, queue),
            "closure Markdown differs from current evidence")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULTS["manifest"])
    parser.add_argument("--ledger", type=Path, default=DEFAULTS["ledger"])
    parser.add_argument("--acquisition-register", type=Path, default=DEFAULTS["acquisition"])
    parser.add_argument("--provenance-receipts", type=Path, default=DEFAULTS["provenance"])
    parser.add_argument("--leakage-register", type=Path, default=DEFAULTS["leakage"])
    parser.add_argument("--feature-register", type=Path, default=DEFAULTS["feature"])
    parser.add_argument("--custody-document", type=Path, default=DEFAULTS["custody"])
    parser.add_argument("--output-json", type=Path, default=DEFAULTS["json"])
    parser.add_argument("--output-markdown", type=Path, default=DEFAULTS["markdown"])
    parser.add_argument("--metadata-summary", type=Path, default=DEFAULTS["pretraining_summary"])
    parser.add_argument("--metadata-review-queue", type=Path, default=DEFAULTS["pretraining_queue"])
    parser.add_argument("--bioproject-dossier", type=Path, default=DEFAULTS["pretraining_bioproject"])
    parser.add_argument("--provenance-workflow", type=Path, default=DEFAULTS["pretraining_provenance"])
    parser.add_argument("--source-terms-register", type=Path, default=DEFAULTS["pretraining_terms"])
    parser.add_argument("--relationship-register", type=Path, default=DEFAULTS["pretraining_relationships"])
    parser.add_argument("--feature-tracker", type=Path, default=DEFAULTS["pretraining_feature"])
    parser.add_argument("--custody-status", type=Path, default=DEFAULTS["pretraining_custody"])
    parser.add_argument("--evaluation-tracker", type=Path, default=DEFAULTS["pretraining_evaluation"])
    parser.add_argument("--review-decisions", type=Path, default=DEFAULTS["pretraining_decisions"])
    parser.add_argument("--closure", action="store_true", help="integrate pre-training closure evidence")
    parser.add_argument("--check", action="store_true", help="validate outputs against current registers")
    args = parser.parse_args(argv)
    try:
        summary = validate_governance(
            args.manifest, args.ledger, args.acquisition_register,
            args.provenance_receipts, args.leakage_register,
            args.feature_register, args.custody_document,
        )
        if args.closure:
            summary = integrate_pretraining_evidence(
                summary,
                args.metadata_summary,
                args.metadata_review_queue,
                args.bioproject_dossier,
                args.provenance_workflow,
                args.source_terms_register,
                args.relationship_register,
                args.feature_tracker,
                args.custody_status,
                args.evaluation_tracker,
                args.review_decisions,
            )
            queue = read_csv(args.metadata_review_queue, {
                "requested_accession_version", "proposed_split", "review_flags",
                "required_reviewer_role", "review_state", "observation_fingerprint",
            }, "metadata review queue")
            if args.check:
                check_closure_outputs(summary, queue, args.output_json, args.output_markdown)
                action = "CHECK"
            else:
                write_closure_outputs(summary, queue, args.output_json, args.output_markdown)
                action = "WRITE"
        elif args.check:
            check_outputs(summary, args.output_json, args.output_markdown)
            action = "CHECK"
        else:
            write_outputs(summary, args.output_json, args.output_markdown)
            action = "WRITE"
        print(
            f"{action} PASS: readiness={summary['overall_readiness']} "
            f"proposed={summary['counts']['proposed']} acquired={summary['counts']['acquired']} "
            f"eligible={summary['counts']['eligible']}"
        )
        return 0
    except (GovernanceError, OSError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
