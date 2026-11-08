#!/usr/bin/env python3
"""Offline administrative workbench for HelixGuard training readiness.

This module handles metadata and human-issued administrative records only.  It
does not read sequence archives, generate features, load a model, or train a
classifier.  All state transitions are fail-closed and attributable.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pretraining_closure as closure


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
ACQUISITION = ROOT / "data/governance/acquisition_register.csv"
LEDGER = ROOT / "data/governance/eligibility_ledger.csv"
PROVENANCE_RECEIPTS = ROOT / "data/governance/provenance_receipts.csv"
DECISIONS = ROOT / "data/governance/pretraining/review_decisions.csv"
WORKBENCH = ROOT / "data/governance/workbench"
TEMPLATES = WORKBENCH / "templates"
RECEIPTS = WORKBENCH / "development_acquisition_receipts.csv"
RECEIPT_HISTORY = WORKBENCH / "development_acquisition_receipt_history.csv"
IMPORT_HISTORY = WORKBENCH / "import_event_history.jsonl"
PROTOCOL = WORKBENCH / "protocol_approvals.csv"
PROTOCOL_HISTORY = WORKBENCH / "protocol_approval_history.csv"
FROZEN_PROTOCOL = WORKBENCH / "frozen_protocol_package.json"
AUTH_DECISIONS = WORKBENCH / "training_authorization_decisions.csv"
AUTH_HISTORY = WORKBENCH / "training_authorization_history.csv"
CUSTODY_DECISIONS = WORKBENCH / "sealed_test_custody_decisions.csv"
CUSTODY_HISTORY = WORKBENCH / "sealed_test_custody_history.csv"
FEATURE_REGISTER = ROOT / "data/governance/pretraining/feature_contract_review_register.csv"
EVALUATION_TRACKER = ROOT / "data/governance/pretraining/experiment/EVALUATION_PROTOCOL_TRACKER.csv"
TRAINING_AUTHORIZATION = ROOT / "data/governance/pretraining/training_authorization.json"
CUSTODY_STATUS = ROOT / "data/governance/pretraining/sealed_test/custody_status.json"
ACCESS_EVENTS = ROOT / "data/governance/pretraining/sealed_test/access_event_register.csv"
INCIDENTS = ROOT / "data/governance/pretraining/sealed_test/deviation_incident_register.csv"
GATE_JSON = ROOT / "data/reports/TRAINING_READINESS_GATE.json"

MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
VERSION = "helixguard-administrative-workbench-v1"
FEATURE_IDS = ("FC-01", "FC-04", "FC-05", "FC-06", "FC-07", "FC-09")
PROTOCOL_IDS = tuple(f"EV-{number:02d}" for number in range(1, 8))

ACQUISITION_FIELDS = [
    "receipt_event_id", "accession", "original_partition", "original_source_label_reference",
    "acquisition_operator", "acquisition_date", "retrieval_receipt_reference",
    "recorded_checksum_reference", "independent_qc_receipt_reference",
    "operator_attestation_reference",
]
RECEIPT_HISTORY_FIELDS = ACQUISITION_FIELDS + ["row_sha256", "imported_at_utc", "import_batch_id"]
REVIEW_PACKET_FIELDS = [
    "review_type", "subject_id", "observation_fingerprint", "case_summary",
    "affected_records", "original_partitions", "evidence_reference",
    "required_reviewer_role", "decision_id", "previous_decision_id", "decision_status",
    "reviewer", "reviewer_role", "rationale", "reviewer_evidence_reference",
    "decision_reference", "decision_timestamp", "leakage_risk_disposition",
    "required_follow_up", "limitations",
]
FEATURE_PACKET_FIELDS = [
    "requirement_id", "topic", "current_definition", "unresolved_question",
    "observation_fingerprint", "decision_event_id", "previous_decision_id",
    "specialist_recommendation_status", "specialist_name", "specialist_role",
    "specialist_evidence_reference", "specialist_rationale", "specialist_decision_reference",
    "specialist_decision_timestamp", "owner_approval_status", "project_owner",
    "owner_evidence_reference", "owner_rationale", "owner_approval_timestamp",
]
PROTOCOL_FIELDS = [
    "requirement_id", "protocol_version", "proposed_protocol_reference", "responsible_owner",
    "qualified_reviewer", "approval_status", "approval_rationale", "supporting_evidence",
    "approval_timestamp", "decision_event_id", "previous_decision_event_id",
    "training_configuration_sha256", "evidence_fingerprint", "reassessment_required",
]
PROTOCOL_HISTORY_FIELDS = PROTOCOL_FIELDS + ["row_sha256", "captured_at_utc"]
ELIGIBILITY_FIELDS = [
    "decision_event_id", "previous_decision_event_id", "accession", "final_disposition",
    "acquisition_receipt_reference", "provenance_decision_reference",
    "source_terms_decision_reference", "metadata_review_reference", "taxonomy_review_reference",
    "biosample_relationship_review_reference", "bioproject_disposition_reference",
    "homology_review_reference", "feature_contract_version", "reviewer", "reviewer_role",
    "reviewer_rationale", "project_owner", "owner_decision_reference", "decision_timestamp",
]
AUTH_FIELDS = [
    "decision_event_id", "previous_decision_event_id", "project_owner", "authorization_status",
    "authorization_reference", "approval_timestamp", "evidence_document_reference",
    "manifest_sha256", "eligibility_ledger_sha256", "feature_contract_register_sha256",
    "approved_protocol_sha256",
]
AUTH_HISTORY_FIELDS = AUTH_FIELDS + ["row_sha256", "captured_at_utc"]
CUSTODY_FIELDS = [
    "decision_event_id", "previous_decision_event_id", "action", "custodian", "custodian_role",
    "appointment_accepted", "project_owner", "owner_authorization_reference",
    "sealed_test_manifest_sha256", "purpose", "maximum_evaluation_count", "evidence_reference",
    "decision_timestamp", "artifact_identity", "outcomes_accessed", "incident_description",
]
CUSTODY_HISTORY_FIELDS = CUSTODY_FIELDS + ["row_sha256", "captured_at_utc"]


class WorkflowError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise WorkflowError(message)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def row_hash(row: dict[str, Any], fields: Iterable[str] | None = None) -> str:
    selected = {field: row.get(field, "") for field in (fields or sorted(row))}
    payload = json.dumps(selected, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def read_csv(path: Path, fields: list[str] | None = None, optional: bool = False) -> list[dict[str, str]]:
    if optional and not path.is_file():
        return []
    require(path.is_file(), f"missing input: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        actual = reader.fieldnames or []
    require(all(None not in row for row in rows), f"malformed CSV: {path}")
    if fields is not None:
        require(actual == fields, f"CSV schema mismatch: {path}; expected {','.join(fields)}")
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    path.write_bytes(stream.getvalue().encode("utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def unique(rows: Iterable[dict[str, str]], field: str, label: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for row in rows:
        key = row.get(field, "").strip()
        require(key, f"{label} has blank {field}")
        require(key not in result, f"{label} has duplicate {field}: {key}")
        result[key] = row
    return result


def manifest_rows() -> list[dict[str, str]]:
    require(sha256(MANIFEST) == MANIFEST_SHA256, "original cohort manifest SHA-256 mismatch")
    rows = read_csv(MANIFEST)
    require(len(rows) == 1000, "manifest must contain exactly 1,000 records")
    counts = {split: sum(row["proposed_split"] == split for row in rows) for split in ("train", "validation", "test")}
    require(counts == {"train": 600, "validation": 200, "test": 200}, "600/200/200 split changed")
    return rows


def append_import_event(kind: str, source: Path, rows: list[dict[str, str]]) -> None:
    WORKBENCH.mkdir(parents=True, exist_ok=True)
    event = {
        "event_id": f"IMPORT-{kind}-{row_hash({'source': str(source), 'rows': rows})[:20]}",
        "kind": kind,
        "source_path": str(source),
        "source_sha256": sha256(source),
        "row_count": len(rows),
        "captured_at_utc": now(),
        "rows": rows,
    }
    existing = IMPORT_HISTORY.read_text(encoding="utf-8").splitlines() if IMPORT_HISTORY.is_file() else []
    known = {json.loads(line)["event_id"] for line in existing if line.strip()}
    if event["event_id"] not in known:
        with IMPORT_HISTORY.open("a", encoding="utf-8", newline="") as handle:
            handle.write(json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n")


def outstanding_development() -> list[dict[str, str]]:
    manifest = manifest_rows()
    acquisition = unique(read_csv(ACQUISITION), "accession", "acquisition register")
    result = []
    for row in manifest:
        accession = row["refseq_accession_version"]
        if row["proposed_split"] in {"train", "validation"} and acquisition[accession]["acquisition_status"] != "ACQUIRED":
            result.append({
                "receipt_event_id": "",
                "accession": accession,
                "original_partition": row["original_partition"],
                "original_source_label_reference": f"data/source_metadata/METADATA_PF2DB.tsv#line={row['source_row_number']}",
                "acquisition_operator": "",
                "acquisition_date": "",
                "retrieval_receipt_reference": "",
                "recorded_checksum_reference": "",
                "independent_qc_receipt_reference": "",
                "operator_attestation_reference": "",
            })
    return sorted(result, key=lambda row: (row["original_partition"], row["accession"]))


def _review_packets() -> list[dict[str, str]]:
    packet: list[dict[str, str]] = []
    provenance = read_csv(ROOT / "data/governance/pretraining/provenance_review_register.csv")
    for row in provenance:
        packet.append(_review_packet_row(
            "PROVENANCE_ACCESSION", row["accession"], row["observation_fingerprint"],
            f"Provenance review for {row['accession']}", row["accession"], row["proposed_split"],
            row["ncbi_metadata_reference"], row["required_reviewer_role"],
        ))
    metadata = read_csv(ROOT / "data/governance/pretraining/metadata_review_queue.csv")
    for row in metadata:
        packet.append(_review_packet_row(
            "METADATA_ACCESSION", row["requested_accession_version"], row["observation_fingerprint"],
            row["review_flags"], row["requested_accession_version"], row["original_partition"],
            row["metadata_reference"], row["required_reviewer_role"],
        ))
    dossier = read_csv(ROOT / "data/governance/pretraining/bioproject_relationship_dossier.csv")
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in dossier:
        groups[row["bioproject_accession"]].append(row)
    for group, rows in sorted(groups.items()):
        packet.append(_review_packet_row(
            "BIOPROJECT_GROUP", group, rows[0]["observation_fingerprint"],
            rows[0]["review_question"], ";".join(sorted(row["assembly_accession"] for row in rows)),
            rows[0]["group_split_membership"],
            f"data/governance/pretraining/bioproject_relationship_dossier.csv#bioproject={group}",
            rows[0]["required_reviewer_role"],
        ))
    relationships = read_csv(ROOT / "data/governance/pretraining/relationship_review_register.csv")
    for row in relationships:
        if row["review_state"] not in {"EVIDENCE_RECORDED"} and row["relationship_type"] != "BIOPROJECT_GROUPING":
            packet.append(_review_packet_row(
                "RELATIONSHIP", row["relationship_id"], row["observation_fingerprint"],
                f"{row['relationship_type']}: {row['relationship_value']}", row["relationship_value"],
                f"{row['left_split']};{row['right_split']}", row["evidence_reference"],
                row["required_reviewer_role"],
            ))
    terms = read_csv(ROOT / "data/governance/pretraining/source_terms_review_register.csv")
    for row in terms:
        packet.append(_review_packet_row(
            "SOURCE_TERMS_ACCESSION", row["accession"], row["observation_fingerprint"],
            f"Intended-use/source-terms review for {row['accession']}", row["accession"], "",
            row["supporting_reference"], row["required_reviewer_role"],
        ))
    decisions = {(row["review_type"], row["subject_id"]): row for row in read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)}
    for row in packet:
        decision = decisions.get((row["review_type"], row["subject_id"]))
        if decision:
            for target, source in (
                ("decision_id", "decision_id"), ("previous_decision_id", "previous_decision_id"),
                ("decision_status", "decision_status"), ("reviewer", "reviewer"),
                ("reviewer_role", "reviewer_role"), ("rationale", "rationale"),
                ("reviewer_evidence_reference", "evidence_reference"),
                ("decision_reference", "decision_reference"), ("decision_timestamp", "decision_timestamp"),
            ):
                row[target] = decision[source]
    return sorted(packet, key=lambda row: (row["review_type"], row["subject_id"]))


def _review_packet_row(review_type: str, subject: str, fingerprint: str, summary: str,
                       affected: str, partitions: str, evidence: str, role: str) -> dict[str, str]:
    row = {field: "" for field in REVIEW_PACKET_FIELDS}
    row.update({
        "review_type": review_type, "subject_id": subject,
        "observation_fingerprint": fingerprint, "case_summary": summary,
        "affected_records": affected, "original_partitions": partitions,
        "evidence_reference": evidence, "required_reviewer_role": role,
        "decision_status": "PENDING",
    })
    return row


def feature_packet() -> list[dict[str, str]]:
    observations = unique(read_csv(ROOT / "data/governance/pretraining/feature_contract_expert_review_packet.csv"), "requirement_id", "Feature packet")
    decisions = {(row["review_type"], row["subject_id"]): row for row in read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)}
    rows = []
    for requirement in FEATURE_IDS:
        item = observations[requirement]
        decision = decisions.get(("FEATURE_CONTRACT", requirement), closure.empty_decision("FEATURE_CONTRACT", requirement))
        rows.append({
            "requirement_id": requirement, "topic": item["topic"],
            "current_definition": item["owner_approved_principle"],
            "unresolved_question": item["exact_unresolved_question"],
            "observation_fingerprint": item["observation_fingerprint"],
            "decision_event_id": decision["decision_id"], "previous_decision_id": decision["previous_decision_id"],
            "specialist_recommendation_status": decision["specialist_recommendation_status"],
            "specialist_name": decision["specialist_reviewer"], "specialist_role": decision["specialist_role"],
            "specialist_evidence_reference": decision["specialist_evidence_reference"],
            "specialist_rationale": decision["specialist_rationale"],
            "specialist_decision_reference": decision["specialist_decision_reference"],
            "specialist_decision_timestamp": decision["specialist_decision_timestamp"],
            "owner_approval_status": decision["owner_approval_status"], "project_owner": decision["project_owner"],
            "owner_evidence_reference": decision["owner_approval_reference"],
            "owner_rationale": decision["owner_rationale"],
            "owner_approval_timestamp": decision["owner_approval_timestamp"],
        })
    return rows


def protocol_packet() -> list[dict[str, str]]:
    existing = unique(read_csv(PROTOCOL, PROTOCOL_FIELDS, optional=True), "requirement_id", "protocol approvals")
    requirements = unique(read_csv(EVALUATION_TRACKER), "requirement_id", "evaluation tracker")
    rows = []
    for requirement in PROTOCOL_IDS:
        if requirement in existing:
            rows.append(existing[requirement])
        else:
            row = {field: "" for field in PROTOCOL_FIELDS}
            row.update({"requirement_id": requirement, "approval_status": "PENDING", "reassessment_required": "FALSE"})
            rows.append(row)
    return rows


def eligibility_packet() -> list[dict[str, str]]:
    decisions = {(row["review_type"], row["subject_id"]): row for row in read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)}
    ledger = read_csv(LEDGER)
    feature_rows = read_csv(FEATURE_REGISTER)
    features_closed = (
        len(feature_rows) == len(FEATURE_IDS)
        and {row["requirement_id"] for row in feature_rows} == set(FEATURE_IDS)
        and all(row["final_status"] == "CLOSED_APPROVED" for row in feature_rows)
    )
    metadata_cases = {row["requested_accession_version"] for row in read_csv(ROOT / "data/governance/pretraining/metadata_review_queue.csv")}
    projects: dict[str, set[str]] = defaultdict(set)
    for row in read_csv(ROOT / "data/governance/pretraining/bioproject_relationship_dossier.csv"):
        projects[row["assembly_accession"]].add(row["bioproject_accession"])

    def accepted(review_type: str, subject: str) -> bool:
        decision = decisions.get((review_type, subject), {})
        return (decision.get("decision_status") in {"APPROVED", "NO_ACTION_REQUIRED", "VERIFIED"}
                and decision.get("reassessment_required") == "FALSE")
    rows = []
    for item in ledger:
        accession = item["accession"]
        if item["proposed_split"] == "test":
            continue
        provenance = decisions.get(("PROVENANCE_ACCESSION", accession), {})
        terms = decisions.get(("SOURCE_TERMS_ACCESSION", accession), {})
        ready = (
            item["acquisition_status"] == "ACQUIRED"
            and provenance.get("decision_status") == "VERIFIED"
            and provenance.get("reassessment_required") == "FALSE"
            and terms.get("decision_status") == "APPROVED"
            and terms.get("reassessment_required") == "FALSE"
            and features_closed
            and item["eligibility_status"] != "QUARANTINED"
            and all(item[field] == "COMPLETE" for field in (
                "taxonomy_review_status", "biosample_review_status", "homology_review_status"))
            and (accession not in metadata_cases or accepted("METADATA_ACCESSION", accession))
            and all(accepted("BIOPROJECT_GROUP", group) for group in projects.get(accession, set()))
        )
        if ready:
            row = {field: "" for field in ELIGIBILITY_FIELDS}
            row.update({
                "accession": accession, "final_disposition": "PENDING_REVIEW",
                "acquisition_receipt_reference": item["acquisition_receipt_id"],
                "provenance_decision_reference": provenance.get("decision_reference", ""),
                "source_terms_decision_reference": terms.get("decision_reference", ""),
                "feature_contract_version": sha256(FEATURE_REGISTER),
            })
            rows.append(row)
    return rows


def generate() -> dict[str, int]:
    TEMPLATES.mkdir(parents=True, exist_ok=True)
    for path, fields in (
        (RECEIPTS, ACQUISITION_FIELDS), (RECEIPT_HISTORY, RECEIPT_HISTORY_FIELDS),
        (PROTOCOL, PROTOCOL_FIELDS), (PROTOCOL_HISTORY, PROTOCOL_HISTORY_FIELDS),
        (AUTH_DECISIONS, AUTH_FIELDS), (AUTH_HISTORY, AUTH_HISTORY_FIELDS),
        (CUSTODY_DECISIONS, CUSTODY_FIELDS), (CUSTODY_HISTORY, CUSTODY_HISTORY_FIELDS),
    ):
        if not path.is_file():
            write_csv(path, [], fields)
    outstanding = outstanding_development()
    reviews = _review_packets()
    features = feature_packet()
    protocols = protocol_packet()
    eligibility = eligibility_packet()
    write_csv(TEMPLATES / "development_acquisition_intake.csv", outstanding, ACQUISITION_FIELDS)
    write_csv(TEMPLATES / "unified_review_workbench.csv", reviews, REVIEW_PACKET_FIELDS)
    write_csv(TEMPLATES / "feature_contract_review_packet.csv", features, FEATURE_PACKET_FIELDS)
    write_csv(TEMPLATES / "protocol_approval_packet.csv", protocols, PROTOCOL_FIELDS)
    write_csv(TEMPLATES / "terminal_eligibility_packet.csv", eligibility, ELIGIBILITY_FIELDS)
    authorization = {field: "" for field in AUTH_FIELDS}
    authorization.update({
        "authorization_status": "NOT_AUTHORIZED", "manifest_sha256": MANIFEST_SHA256,
        "eligibility_ledger_sha256": sha256(LEDGER),
        "feature_contract_register_sha256": sha256(FEATURE_REGISTER),
        "approved_protocol_sha256": sha256(FROZEN_PROTOCOL) if FROZEN_PROTOCOL.is_file() else "",
    })
    custody = {field: "" for field in CUSTODY_FIELDS}
    custody.update({
        "sealed_test_manifest_sha256": json.loads(CUSTODY_STATUS.read_text(encoding="utf-8"))["sealed_test_manifest_sha256"],
        "appointment_accepted": "FALSE", "outcomes_accessed": "FALSE",
    })
    write_csv(TEMPLATES / "training_authorization_packet.csv", [authorization], AUTH_FIELDS)
    write_csv(TEMPLATES / "sealed_test_custody_packet.csv", [custody], CUSTODY_FIELDS)
    return {
        "outstanding_development_acquisitions": len(outstanding),
        "review_cases": len(reviews), "feature_contracts": len(features),
        "protocol_requirements": len(protocols), "eligibility_ready_cases": len(eligibility),
    }


def validate_acquisition_rows(rows: list[dict[str, str]], require_complete: bool = True) -> None:
    manifest = unique(manifest_rows(), "refseq_accession_version", "manifest")
    current = unique(read_csv(ACQUISITION), "accession", "acquisition register")
    supplied = unique(rows, "accession", "acquisition intake")
    outstanding = {row["accession"] for row in outstanding_development()}
    unexpected = sorted(set(supplied) - outstanding)
    require(not unexpected, f"unexpected or already-acquired accessions: {','.join(unexpected[:10])}")
    if require_complete:
        missing = sorted(outstanding - set(supplied))
        require(not missing, f"missing outstanding development accessions: {','.join(missing[:10])}")
    event_ids = unique(rows, "receipt_event_id", "acquisition intake")
    require(len(event_ids) == len(rows), "duplicate receipt event ID")
    for accession, row in supplied.items():
        source = manifest[accession]
        require(source["proposed_split"] in {"train", "validation"}, f"sealed-test receipt prohibited: {accession}")
        require(row["original_partition"] == source["original_partition"], f"partition mismatch: {accession}")
        expected_label = f"data/source_metadata/METADATA_PF2DB.tsv#line={source['source_row_number']}"
        require(row["original_source_label_reference"] == expected_label, f"source-label reference mismatch: {accession}")
        for field in ACQUISITION_FIELDS:
            require(row[field].strip(), f"missing {field}: {accession}")
        require(current[accession]["acquisition_status"] == "NOT_ACQUIRED", f"acquisition history already exists: {accession}")


def import_acquisition(path: Path, allow_partial: bool = False) -> int:
    rows = read_csv(path, ACQUISITION_FIELDS)
    validate_acquisition_rows(rows, require_complete=not allow_partial)
    existing_receipts = read_csv(RECEIPTS, ACQUISITION_FIELDS, optional=True)
    by_event = unique(existing_receipts, "receipt_event_id", "stored receipts")
    by_accession = {row["accession"]: row for row in existing_receipts}
    for row in rows:
        require(row["receipt_event_id"] not in by_event, f"receipt event already recorded: {row['receipt_event_id']}")
        require(row["accession"] not in by_accession, f"accession receipt already recorded: {row['accession']}")

    acquisition_rows = read_csv(ACQUISITION)
    acquisition = unique(acquisition_rows, "accession", "acquisition register")
    ledger_rows = read_csv(LEDGER)
    ledger = unique(ledger_rows, "accession", "eligibility ledger")
    provenance_rows = read_csv(PROVENANCE_RECEIPTS)
    provenance_by_accession = unique(provenance_rows, "accession", "provenance receipts")
    imported_at = now()
    batch_id = "ACQ-BATCH-" + row_hash({"rows": rows})[:20]
    history = read_csv(RECEIPT_HISTORY, RECEIPT_HISTORY_FIELDS, optional=True)
    for row in rows:
        accession = row["accession"]
        receipt_id = row["receipt_event_id"]
        registered = acquisition[accession]
        registered.update({
            "receipt_id": receipt_id, "acquisition_status": "ACQUIRED",
            "source_provider": "AUTHORIZED_INSTITUTIONAL_OPERATOR",
            "retrieval_timestamp": row["acquisition_date"],
            "evidence_reference": row["retrieval_receipt_reference"],
            "reviewer": row["acquisition_operator"], "verification_status": "EVIDENCE_RECORDED",
            "notes": "Administrative receipt references recorded; archive content not accessed by this workflow.",
        })
        ledger[accession].update({
            "acquisition_status": "ACQUIRED", "acquisition_receipt_id": receipt_id,
            "eligibility_status": "PENDING" if ledger[accession]["eligibility_status"] == "NOT_ASSESSED" else ledger[accession]["eligibility_status"],
        })
        require(accession not in provenance_by_accession, f"provenance receipt already exists without acquisition history: {accession}")
        provenance_row = {field: "" for field in provenance_rows[0]}
        provenance_row.update({
            "receipt_id": "PROV-" + receipt_id, "accession": accession,
            "source_provider": "AUTHORIZED_INSTITUTIONAL_OPERATOR",
            "source_reference": row["retrieval_receipt_reference"],
            "source_release_version": accession, "retrieval_timestamp": row["acquisition_date"],
            "source_terms_review_status": "NOT_REVIEWED",
            "assembly_metadata_reference": row["operator_attestation_reference"],
            "original_artifact_identifier": accession,
            "evidence_reference": "; ".join((row["retrieval_receipt_reference"], row["recorded_checksum_reference"], row["independent_qc_receipt_reference"], row["operator_attestation_reference"])),
            "verification_status": "NOT_VERIFIED",
            "notes": "Administrative evidence references recorded; provenance requires a separate human decision.",
            "unresolved_issues": "HUMAN_PROVENANCE_REVIEW_REQUIRED",
            "receipt_version": "helixguard-governance-register-v1",
        })
        provenance_rows.append(provenance_row)
        history.append({**row, "row_sha256": row_hash(row, ACQUISITION_FIELDS),
                        "imported_at_utc": imported_at, "import_batch_id": batch_id})
    write_csv(RECEIPTS, sorted(existing_receipts + rows, key=lambda item: item["accession"]), ACQUISITION_FIELDS)
    write_csv(RECEIPT_HISTORY, history, RECEIPT_HISTORY_FIELDS)
    write_csv(ACQUISITION, acquisition_rows, list(acquisition_rows[0]))
    write_csv(LEDGER, ledger_rows, list(ledger_rows[0]))
    write_csv(PROVENANCE_RECEIPTS, provenance_rows, list(provenance_rows[0]))
    append_import_event("ACQUISITION", path, rows)
    return len(rows)


def import_reviews(path: Path) -> int:
    rows = read_csv(path, REVIEW_PACKET_FIELDS)
    packet = {(row["review_type"], row["subject_id"]): row for row in _review_packets()}
    require(len(packet) == len(_review_packets()), "duplicate stable review subjects in workbench")
    decisions = read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)
    by_key = {(row["review_type"], row["subject_id"]): row for row in decisions}
    allowed = {
        "PROVENANCE_ACCESSION": {"PENDING", "VERIFIED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE"},
        "METADATA_ACCESSION": {"PENDING", "APPROVED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE", "NO_ACTION_REQUIRED"},
        "BIOPROJECT_GROUP": {"PENDING", "APPROVED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE", "NO_ACTION_REQUIRED"},
        "RELATIONSHIP": {"PENDING", "APPROVED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE", "NO_ACTION_REQUIRED"},
        "SOURCE_TERMS_ACCESSION": {"PENDING", "APPROVED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE"},
    }
    ledger_rows = read_csv(LEDGER)
    ledger = unique(ledger_rows, "accession", "eligibility ledger")
    acquisition_rows = read_csv(ACQUISITION)
    acquisition = unique(acquisition_rows, "accession", "acquisition register")
    provenance_rows = read_csv(PROVENANCE_RECEIPTS)
    provenance_by_accession = unique(provenance_rows, "accession", "provenance receipts")
    imported = 0
    for supplied in rows:
        key = (supplied["review_type"], supplied["subject_id"])
        require(key in packet, f"unknown review subject: {key[0]}:{key[1]}")
        require(supplied["observation_fingerprint"] == packet[key]["observation_fingerprint"], f"stale evidence fingerprint: {key[0]}:{key[1]}")
        require(supplied["decision_status"] in allowed[key[0]], f"invalid decision status: {key[0]}:{key[1]}")
        if supplied["decision_status"] == "PENDING":
            continue
        for field in ("decision_id", "reviewer", "reviewer_role", "rationale", "reviewer_evidence_reference", "decision_reference", "decision_timestamp"):
            require(supplied[field].strip(), f"completed review lacks {field}: {key[0]}:{key[1]}")
        if key[0] == "BIOPROJECT_GROUP":
            require(supplied["leakage_risk_disposition"].strip(), f"BioProject decision lacks leakage disposition: {key[1]}")
            require(supplied["required_follow_up"].strip(), f"BioProject decision lacks follow-up: {key[1]}")
        decision = by_key.get(key, closure.empty_decision(*key))
        previous_id = decision.get("decision_id", "")
        if previous_id and supplied["decision_id"] != previous_id:
            require(supplied["previous_decision_id"] == previous_id, f"supersession does not reference current decision: {key[0]}:{key[1]}")
        decision.update({
            "decision_id": supplied["decision_id"], "previous_decision_id": supplied["previous_decision_id"],
            "decision_status": supplied["decision_status"], "reviewer": supplied["reviewer"],
            "reviewer_role": supplied["reviewer_role"],
            "rationale": supplied["rationale"], "evidence_reference": supplied["reviewer_evidence_reference"],
            "decision_reference": supplied["decision_reference"], "decision_timestamp": supplied["decision_timestamp"],
            "evidence_fingerprint": supplied["observation_fingerprint"], "reassessment_required": "FALSE",
            "record_version": closure.VERSION,
        })
        by_key[key] = decision
        if key[0] == "PROVENANCE_ACCESSION":
            ledger[key[1]]["provenance_status"] = (
                "REVIEW_REQUIRED" if supplied["decision_status"] == "NEEDS_ADDITIONAL_EVIDENCE"
                else supplied["decision_status"]
            )
            ledger[key[1]]["provenance_evidence_reference"] = supplied["reviewer_evidence_reference"]
            if key[1] in provenance_by_accession:
                provenance_by_accession[key[1]]["verification_status"] = ledger[key[1]]["provenance_status"]
                provenance_by_accession[key[1]]["reviewer"] = supplied["reviewer"]
                provenance_by_accession[key[1]]["evidence_reference"] = supplied["reviewer_evidence_reference"]
        elif key[0] == "SOURCE_TERMS_ACCESSION":
            terms_status = (
                "REVIEW_REQUIRED" if supplied["decision_status"] == "NEEDS_ADDITIONAL_EVIDENCE"
                else supplied["decision_status"]
            )
            ledger[key[1]]["source_terms_review_status"] = terms_status
            acquisition[key[1]]["source_terms_review_status"] = terms_status
            if key[1] in provenance_by_accession:
                provenance_by_accession[key[1]]["source_terms_review_status"] = terms_status
        imported += 1
    merged = [by_key[key] for key in sorted(by_key)]
    closure.reconcile_decisions(merged, read_csv(closure.DECISION_HISTORY, closure.HISTORY_FIELDS, optional=True),
                                {(row["review_type"], row["subject_id"]): row["observation_fingerprint"] for row in _review_packets()} |
                                _other_evidence_fingerprints())
    write_csv(DECISIONS, merged, closure.DECISION_FIELDS)
    write_csv(LEDGER, ledger_rows, list(ledger_rows[0]))
    write_csv(ACQUISITION, acquisition_rows, list(acquisition_rows[0]))
    write_csv(PROVENANCE_RECEIPTS, provenance_rows, list(provenance_rows[0]))
    append_import_event("REVIEW", path, rows)
    return imported


def _other_evidence_fingerprints() -> dict[tuple[str, str], str]:
    evidence: dict[tuple[str, str], str] = {}
    for row in read_csv(ROOT / "data/governance/pretraining/feature_contract_expert_review_packet.csv"):
        evidence[("FEATURE_CONTRACT", row["requirement_id"])] = row["observation_fingerprint"]
    for row in read_csv(ROOT / "data/governance/pretraining/relationship_review_register.csv"):
        evidence[("RELATIONSHIP", row["relationship_id"])] = row["observation_fingerprint"]
    for row in read_csv(LEDGER):
        value = closure.fingerprint(row)
        evidence[("ELIGIBILITY_ACCESSION", row["accession"])] = value
        if row["eligibility_status"] == "QUARANTINED":
            evidence[("QUARANTINE_ACCESSION", row["accession"])] = value
    return evidence


def import_features(path: Path) -> int:
    rows = read_csv(path, FEATURE_PACKET_FIELDS)
    require({row["requirement_id"] for row in rows} == set(FEATURE_IDS), "Feature packet must contain exactly the six unresolved items")
    observations = unique(feature_packet(), "requirement_id", "current Feature packet")
    decisions = read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)
    by_key = {(row["review_type"], row["subject_id"]): row for row in decisions}
    for row in rows:
        requirement = row["requirement_id"]
        require(row["observation_fingerprint"] == observations[requirement]["observation_fingerprint"], f"stale Feature evidence: {requirement}")
        require(row["specialist_recommendation_status"] in closure.SPECIALIST_STATUSES, f"invalid specialist status: {requirement}")
        require(row["owner_approval_status"] in closure.OWNER_STATUSES, f"invalid owner status: {requirement}")
        if row["specialist_recommendation_status"] != "NOT_RECORDED":
            for field in ("decision_event_id", "specialist_name", "specialist_role", "specialist_evidence_reference", "specialist_rationale", "specialist_decision_reference", "specialist_decision_timestamp"):
                require(row[field].strip(), f"specialist decision lacks {field}: {requirement}")
        if row["owner_approval_status"] != "NOT_RECORDED":
            require(row["specialist_recommendation_status"] == "RECOMMENDED", f"owner decision requires positive specialist recommendation: {requirement}")
            for field in ("project_owner", "owner_evidence_reference", "owner_rationale", "owner_approval_timestamp"):
                require(row[field].strip(), f"owner decision lacks {field}: {requirement}")
        key = ("FEATURE_CONTRACT", requirement)
        decision = by_key.get(key, closure.empty_decision(*key))
        if decision.get("decision_id") and row["decision_event_id"] != decision["decision_id"]:
            require(row["previous_decision_id"] == decision["decision_id"], f"Feature supersession missing predecessor: {requirement}")
        decision.update({
            "decision_id": row["decision_event_id"], "previous_decision_id": row["previous_decision_id"],
            "specialist_recommendation_status": row["specialist_recommendation_status"],
            "specialist_reviewer": row["specialist_name"], "specialist_role": row["specialist_role"],
            "specialist_rationale": row["specialist_rationale"],
            "specialist_evidence_reference": row["specialist_evidence_reference"],
            "specialist_decision_reference": row["specialist_decision_reference"],
            "specialist_decision_timestamp": row["specialist_decision_timestamp"],
            "owner_approval_status": row["owner_approval_status"], "project_owner": row["project_owner"],
            "owner_rationale": row["owner_rationale"], "owner_approval_reference": row["owner_evidence_reference"],
            "owner_approval_timestamp": row["owner_approval_timestamp"],
            "evidence_fingerprint": row["observation_fingerprint"], "reassessment_required": "FALSE",
            "record_version": closure.VERSION,
        })
        by_key[key] = decision
    write_csv(DECISIONS, [by_key[key] for key in sorted(by_key)], closure.DECISION_FIELDS)
    append_import_event("FEATURE_CONTRACT", path, rows)
    return len(rows)


def validate_protocol_rows(rows: list[dict[str, str]]) -> None:
    unique(rows, "requirement_id", "protocol packet")
    require({row["requirement_id"] for row in rows} == set(PROTOCOL_IDS), "protocol packet must contain EV-01 through EV-07")
    completed_ids = [row["decision_event_id"] for row in rows if row["approval_status"] != "PENDING"]
    require(len(completed_ids) == len(set(completed_ids)), "protocol decisions have duplicate event IDs")
    versions = {row["protocol_version"] for row in rows}
    require(len(versions) == 1 and "" not in versions, "one nonblank protocol version is required")
    configuration_hashes = {
        row["training_configuration_sha256"].strip().lower()
        for row in rows if row["training_configuration_sha256"].strip()
    }
    require(len(configuration_hashes) <= 1, "one training configuration SHA-256 is required")
    if configuration_hashes:
        configuration_hash = next(iter(configuration_hashes))
        require(len(configuration_hash) == 64 and all(character in "0123456789abcdef" for character in configuration_hash),
                "training configuration SHA-256 is invalid")
    for row in rows:
        require(row["approval_status"] in {"PENDING", "APPROVED", "REJECTED", "NEEDS_ADDITIONAL_EVIDENCE"}, f"invalid protocol status: {row['requirement_id']}")
        if row["approval_status"] != "PENDING":
            for field in ("proposed_protocol_reference", "responsible_owner", "qualified_reviewer", "approval_rationale", "supporting_evidence", "approval_timestamp", "decision_event_id"):
                require(row[field].strip(), f"protocol decision lacks {field}: {row['requirement_id']}")
    if all(row["approval_status"] == "APPROVED" for row in rows):
        require(len(configuration_hashes) == 1, "approved protocol requires one training configuration SHA-256")
        require(all(row["training_configuration_sha256"].strip().lower() in configuration_hashes for row in rows),
                "every approved protocol item must bind the same training configuration SHA-256")


def import_protocol(path: Path) -> int:
    rows = read_csv(path, PROTOCOL_FIELDS)
    validate_protocol_rows(rows)
    existing = unique(read_csv(PROTOCOL, PROTOCOL_FIELDS, optional=True), "requirement_id", "existing protocol")
    frozen = json.loads(FROZEN_PROTOCOL.read_text(encoding="utf-8")) if FROZEN_PROTOCOL.is_file() else None
    if frozen and frozen.get("status") == "FROZEN_APPROVED":
        require(rows[0]["protocol_version"] != frozen["protocol_version"], "frozen protocol version is immutable; submit a new version")
    archive_path = WORKBENCH / "protocol_versions" / (row_hash({"version": rows[0]["protocol_version"]}) + ".json")
    if all(row["approval_status"] == "APPROVED" for row in rows):
        require(not archive_path.exists(), "protocol version already frozen; use a new version identity")
    history = read_csv(PROTOCOL_HISTORY, PROTOCOL_HISTORY_FIELDS, optional=True)
    history_hashes = {row["row_sha256"] for row in history}
    for row in rows:
        previous = existing.get(row["requirement_id"])
        if previous and previous["decision_event_id"] and row["decision_event_id"] != previous["decision_event_id"]:
            require(row["previous_decision_event_id"] == previous["decision_event_id"], f"protocol supersession missing predecessor: {row['requirement_id']}")
        row["evidence_fingerprint"] = row_hash({field: row[field] for field in PROTOCOL_FIELDS if field not in {"evidence_fingerprint", "reassessment_required"}})
        row["reassessment_required"] = "FALSE"
        decision_hash = row_hash(row, PROTOCOL_FIELDS)
        if decision_hash not in history_hashes:
            history.append({**row, "row_sha256": decision_hash, "captured_at_utc": now()})
            history_hashes.add(decision_hash)
    write_csv(PROTOCOL, sorted(rows, key=lambda row: row["requirement_id"]), PROTOCOL_FIELDS)
    write_csv(PROTOCOL_HISTORY, history, PROTOCOL_HISTORY_FIELDS)
    if all(row["approval_status"] == "APPROVED" for row in rows):
        package = {
            "schema_version": "helixguard-frozen-protocol-v1", "status": "FROZEN_APPROVED",
            "protocol_version": rows[0]["protocol_version"], "frozen_at_utc": now(),
            "manifest_sha256": MANIFEST_SHA256,
            "training_configuration_sha256": rows[0]["training_configuration_sha256"].strip().lower(),
            "requirements": sorted(rows, key=lambda row: row["requirement_id"]),
        }
        package["package_sha256"] = row_hash(package)
        write_json(archive_path, package)
        write_json(FROZEN_PROTOCOL, package)
    append_import_event("PROTOCOL", path, rows)
    return len(rows)


def import_eligibility(path: Path) -> int:
    rows = read_csv(path, ELIGIBILITY_FIELDS)
    ready = {row["accession"] for row in eligibility_packet()}
    unique(rows, "decision_event_id", "eligibility decisions")
    supplied = unique(rows, "accession", "eligibility decisions")
    ledger_rows = read_csv(LEDGER)
    ledger = unique(ledger_rows, "accession", "eligibility ledger")
    decisions = read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)
    by_key = {(row["review_type"], row["subject_id"]): row for row in decisions}
    allowed = {"ELIGIBLE", "INELIGIBLE", "QUARANTINED", "NEEDS_ADDITIONAL_EVIDENCE", "PENDING_REVIEW"}
    for accession, row in supplied.items():
        require(accession in ready, f"record has not satisfied final-review prerequisites: {accession}")
        require(row["final_disposition"] in allowed, f"invalid final disposition: {accession}")
        for field in ELIGIBILITY_FIELDS:
            if field not in {"previous_decision_event_id"}:
                require(row[field].strip(), f"eligibility decision lacks {field}: {accession}")
        key = ("ELIGIBILITY_ACCESSION", accession)
        decision = by_key.get(key, closure.empty_decision(*key))
        if decision.get("decision_id") and row["decision_event_id"] != decision["decision_id"]:
            require(row["previous_decision_event_id"] == decision["decision_id"], f"eligibility supersession missing predecessor: {accession}")
        generic = {
            "ELIGIBLE": "APPROVED", "INELIGIBLE": "EXCLUDED", "QUARANTINED": "EXCLUDED",
            "NEEDS_ADDITIONAL_EVIDENCE": "NEEDS_ADDITIONAL_EVIDENCE", "PENDING_REVIEW": "PENDING",
        }[row["final_disposition"]]
        decision.update({
            "decision_id": row["decision_event_id"], "previous_decision_id": row["previous_decision_event_id"],
            "decision_status": generic, "reviewer": row["reviewer"], "reviewer_role": row["reviewer_role"],
            "rationale": row["reviewer_rationale"], "evidence_reference": row["owner_decision_reference"],
            "decision_reference": row["owner_decision_reference"], "decision_timestamp": row["decision_timestamp"],
            "record_version": closure.VERSION,
        })
        by_key[key] = decision
        ledger_row = ledger[accession]
        ledger_row.update({
            # Final eligibility disposition must not manufacture completion of
            # separate taxonomy, BioSample or homology review registers.
            "feature_contract_version": row["feature_contract_version"],
            "eligibility_status": "PENDING" if row["final_disposition"] in {"PENDING_REVIEW", "NEEDS_ADDITIONAL_EVIDENCE"} else row["final_disposition"],
            "exclusion_or_quarantine_reason": row["reviewer_rationale"] if row["final_disposition"] != "ELIGIBLE" else "",
            "reviewer": row["reviewer"], "approval_reference": row["owner_decision_reference"],
            "decision_timestamp": row["decision_timestamp"],
        })
    write_csv(LEDGER, ledger_rows, list(ledger_rows[0]))
    write_csv(DECISIONS, [by_key[key] for key in sorted(by_key)], closure.DECISION_FIELDS)
    append_import_event("ELIGIBILITY", path, rows)
    return len(rows)


def materialize_protocol() -> None:
    approvals = unique(read_csv(PROTOCOL, PROTOCOL_FIELDS, optional=True), "requirement_id", "protocol approvals")
    tracker = read_csv(EVALUATION_TRACKER)
    for row in tracker:
        approval = approvals.get(row["requirement_id"])
        if approval and row["requirement_id"] in PROTOCOL_IDS:
            row["status"] = approval["approval_status"] if protocol_package_current() else "REASSESSMENT_REQUIRED"
            row["evidence_reference"] = approval["supporting_evidence"]
            row["required_action"] = "" if approval["approval_status"] == "APPROVED" else "Qualified approval remains incomplete."
    write_csv(EVALUATION_TRACKER, tracker, list(tracker[0]))


def protocol_package_current() -> bool:
    if not FROZEN_PROTOCOL.is_file():
        return False
    package = json.loads(FROZEN_PROTOCOL.read_text(encoding="utf-8"))
    claimed = package.pop("package_sha256", None)
    rows = read_csv(PROTOCOL, PROTOCOL_FIELDS, optional=True)
    return (
        claimed == row_hash(package)
        and package.get("status") == "FROZEN_APPROVED"
        and package.get("manifest_sha256") == MANIFEST_SHA256
        and package.get("requirements") == sorted(rows, key=lambda row: row["requirement_id"])
        and len(rows) == 7
        and {row["requirement_id"] for row in rows} == set(PROTOCOL_IDS)
        and all(row["approval_status"] == "APPROVED" and row["reassessment_required"] == "FALSE" for row in rows)
    )


def _authorization_current(row: dict[str, str]) -> bool:
    return (
        row["manifest_sha256"] == MANIFEST_SHA256
        and row["eligibility_ledger_sha256"] == sha256(LEDGER)
        and row["feature_contract_register_sha256"] == sha256(FEATURE_REGISTER)
        and protocol_package_current() and row["approved_protocol_sha256"] == sha256(FROZEN_PROTOCOL)
    )


def import_authorization(path: Path) -> int:
    rows = read_csv(path, AUTH_FIELDS)
    require(len(rows) == 1, "training authorization import must contain exactly one row")
    row = rows[0]
    require(row["authorization_status"] in {"NOT_AUTHORIZED", "AUTHORIZED", "REVOKED"}, "invalid authorization status")
    if row["authorization_status"] == "AUTHORIZED":
        for field in AUTH_FIELDS:
            if field != "previous_decision_event_id":
                require(row[field].strip(), f"training authorization lacks {field}")
        require(_authorization_current(row), "training authorization artifact hashes do not match current evidence")
        require(GATE_JSON.is_file(), "readiness gate is missing; refresh before importing authorization")
        gate = json.loads(GATE_JSON.read_text(encoding="utf-8"))
        expected = {f"TG-{number:02d}" for number in range(1, 13)}
        require({item.get("gate_id") for item in gate.get("gate_checks", [])} == expected,
                "readiness gate is incomplete; refresh before importing authorization")
        failed_except_authorization = [item for item in gate.get("gate_checks", []) if item.get("blocks_training") and item["gate_id"] != "TG-12" and not item["status"].startswith("PASSED")]
        require(not failed_except_authorization, "training authorization cannot be accepted while prerequisite gates fail")
    history = read_csv(AUTH_HISTORY, AUTH_HISTORY_FIELDS, optional=True)
    previous = read_csv(AUTH_DECISIONS, AUTH_FIELDS, optional=True)
    if previous and previous[-1]["decision_event_id"] != row["decision_event_id"]:
        require(row["previous_decision_event_id"] == previous[-1]["decision_event_id"], "authorization supersession missing predecessor")
    decision_hash = row_hash(row, AUTH_FIELDS)
    if decision_hash not in {item["row_sha256"] for item in history}:
        history.append({**row, "row_sha256": decision_hash, "captured_at_utc": now()})
    write_csv(AUTH_DECISIONS, [row], AUTH_FIELDS)
    write_csv(AUTH_HISTORY, history, AUTH_HISTORY_FIELDS)
    append_import_event("TRAINING_AUTHORIZATION", path, rows)
    return 1


def materialize_authorization() -> None:
    rows = read_csv(AUTH_DECISIONS, AUTH_FIELDS, optional=True)
    if not rows:
        value = {
            "schema_version": "helixguard-training-authorization-v2", "authorization_status": "NOT_AUTHORIZED",
            "project_owner": "", "authorization_reference": "", "authorized_at_utc": "",
            "evidence_document_reference": "", "manifest_sha256": MANIFEST_SHA256,
            "eligibility_ledger_sha256": sha256(LEDGER), "feature_contract_register_sha256": sha256(FEATURE_REGISTER),
            "approved_protocol_sha256": sha256(FROZEN_PROTOCOL) if FROZEN_PROTOCOL.is_file() else "",
            "model_interface_specification": "src/helixguard/model_interface/contracts.py",
            "model_interface_sha256": sha256(ROOT / "src/helixguard/model_interface/contracts.py"),
            "environment_lock": "environment/requirements-inference.lock.txt",
            "environment_lock_sha256": sha256(ROOT / "environment/requirements-inference.lock.txt"),
            "reassessment_required": False, "note": "No owner-issued training authorization has been imported.",
        }
    else:
        row = rows[-1]
        current = _authorization_current(row)
        status = row["authorization_status"] if current else "REASSESSMENT_REQUIRED"
        value = {
            "schema_version": "helixguard-training-authorization-v2", "authorization_status": status,
            "project_owner": row["project_owner"], "authorization_reference": row["authorization_reference"],
            "authorized_at_utc": row["approval_timestamp"], "evidence_document_reference": row["evidence_document_reference"],
            "manifest_sha256": row["manifest_sha256"], "eligibility_ledger_sha256": row["eligibility_ledger_sha256"],
            "feature_contract_register_sha256": row["feature_contract_register_sha256"],
            "approved_protocol_sha256": row["approved_protocol_sha256"],
            "evaluation_protocol_tracker_sha256": sha256(EVALUATION_TRACKER),
            "model_interface_specification": "src/helixguard/model_interface/contracts.py",
            "model_interface_sha256": sha256(ROOT / "src/helixguard/model_interface/contracts.py"),
            "environment_lock": "environment/requirements-inference.lock.txt",
            "environment_lock_sha256": sha256(ROOT / "environment/requirements-inference.lock.txt"),
            "reassessment_required": not current,
        }
    write_json(TRAINING_AUTHORIZATION, value)


def import_custody(path: Path) -> int:
    rows = read_csv(path, CUSTODY_FIELDS)
    allowed = {"APPOINTMENT", "OWNER_CUSTODY_AUTHORIZATION", "FINAL_EVALUATION_AUTHORIZATION", "ACCESS_EVENT", "INCIDENT"}
    unique(rows, "decision_event_id", "custody events")
    current = read_csv(CUSTODY_DECISIONS, CUSTODY_FIELDS, optional=True)
    ids = {row["decision_event_id"] for row in current}
    sealed_hash = json.loads(CUSTODY_STATUS.read_text(encoding="utf-8"))["sealed_test_manifest_sha256"]
    history = read_csv(CUSTODY_HISTORY, CUSTODY_HISTORY_FIELDS, optional=True)
    for row in rows:
        require(row["action"] in allowed, f"invalid custody action: {row['action']}")
        require(row["decision_event_id"] not in ids, f"custody event already recorded: {row['decision_event_id']}")
        require(row["sealed_test_manifest_sha256"] == sealed_hash, "sealed-test manifest identity mismatch")
        for field in ("decision_event_id", "action", "evidence_reference", "decision_timestamp"):
            require(row[field].strip(), f"custody event lacks {field}")
        require(row["outcomes_accessed"] in {"TRUE", "FALSE"}, "outcomes_accessed must be TRUE or FALSE")
        if row["action"] == "APPOINTMENT":
            require(row["custodian"].strip() and row["custodian_role"].strip(), "custodian appointment lacks identity/role")
            require(row["appointment_accepted"] == "TRUE", "unaccepted custodian appointment is not valid")
        if row["action"] in {"OWNER_CUSTODY_AUTHORIZATION", "FINAL_EVALUATION_AUTHORIZATION"}:
            require(row["project_owner"].strip() and row["owner_authorization_reference"].strip(), "owner custody action lacks authorization")
        combined = current + rows
        if row["action"] == "OWNER_CUSTODY_AUTHORIZATION":
            require(any(item["action"] == "APPOINTMENT" and item["appointment_accepted"] == "TRUE" for item in combined),
                    "owner custody authorization requires an accepted custodian appointment")
        if row["action"] == "FINAL_EVALUATION_AUTHORIZATION":
            require(any(item["action"] == "APPOINTMENT" and item["appointment_accepted"] == "TRUE" for item in combined),
                    "final evaluation authorization requires an accepted custodian")
            require(any(item["action"] == "OWNER_CUSTODY_AUTHORIZATION" for item in combined),
                    "final evaluation authorization requires owner custody authorization")
            require(not any(item["action"] == "FINAL_EVALUATION_AUTHORIZATION" for item in current),
                    "one-time final evaluation authorization already exists")
            require(row["maximum_evaluation_count"] == "1", "final evaluation authorization must be one-time")
            require(row["artifact_identity"].strip() and row["purpose"].strip(),
                    "final evaluation authorization lacks frozen artifact identity or purpose")
        if row["action"] == "ACCESS_EVENT":
            require(any(item["action"] == "FINAL_EVALUATION_AUTHORIZATION" for item in combined), "sealed-test access lacks one-time authorization")
            require(sum(item["action"] == "ACCESS_EVENT" for item in combined) <= 1,
                    "one-time final evaluation access count exceeded")
        if row["action"] == "INCIDENT":
            require(row["incident_description"].strip(), "incident lacks description")
        history.append({**row, "row_sha256": row_hash(row, CUSTODY_FIELDS), "captured_at_utc": now()})
    write_csv(CUSTODY_DECISIONS, current + rows, CUSTODY_FIELDS)
    write_csv(CUSTODY_HISTORY, history, CUSTODY_HISTORY_FIELDS)
    append_import_event("SEALED_TEST_CUSTODY", path, rows)
    return len(rows)


def materialize_custody() -> None:
    rows = read_csv(CUSTODY_DECISIONS, CUSTODY_FIELDS, optional=True)
    base = json.loads(CUSTODY_STATUS.read_text(encoding="utf-8"))
    appointment = next((row for row in reversed(rows) if row["action"] == "APPOINTMENT"), None)
    owner = next((row for row in reversed(rows) if row["action"] == "OWNER_CUSTODY_AUTHORIZATION"), None)
    verified = bool(appointment and owner and appointment["appointment_accepted"] == "TRUE")
    base.update({
        "custody_status": "CUSTODY_VERIFIED" if verified else "PROPOSED_NOT_CUSTODY_VERIFIED",
        "evaluation_custodian": appointment["custodian"] if appointment else "NOT_APPOINTED",
        "owner_authorization": owner["owner_authorization_reference"] if owner else "NOT_AVAILABLE",
        "access_events": sum(row["action"] == "ACCESS_EVENT" for row in rows),
        "test_outcomes_accessed": any(row["action"] == "ACCESS_EVENT" and row["outcomes_accessed"] == "TRUE" for row in rows),
        "blocking_reason": "" if verified else (
            base.get("blocking_reason", "Accepted custodian appointment and owner custody authorization are incomplete.")
            if not rows else "Accepted custodian appointment and owner custody authorization are incomplete."
        ),
    })
    write_json(CUSTODY_STATUS, base)
    access_rows = [{
        "event_id": row["decision_event_id"], "timestamp_utc": row["decision_timestamp"],
        "actor": row["custodian"], "role": row["custodian_role"], "purpose": row["purpose"],
        "artifact_identity": row["artifact_identity"], "authorization_reference": row["owner_authorization_reference"],
        "evaluation_count": "1", "outcome_accessed": row["outcomes_accessed"], "deviation_reference": "",
    } for row in rows if row["action"] == "ACCESS_EVENT"]
    write_csv(ACCESS_EVENTS, access_rows, ["event_id", "timestamp_utc", "actor", "role", "purpose", "artifact_identity", "authorization_reference", "evaluation_count", "outcome_accessed", "deviation_reference"])
    incident_rows = [{
        "incident_id": row["decision_event_id"], "timestamp_utc": row["decision_timestamp"],
        "reporter": row["custodian"], "deviation_type": "CUSTODY_INCIDENT", "description": row["incident_description"],
        "affected_artifacts": row["artifact_identity"], "test_outcomes_exposed": row["outcomes_accessed"],
        "corrective_action": "PENDING_OWNER_REVIEW", "owner_disposition": "PENDING", "reference": row["evidence_reference"],
    } for row in rows if row["action"] == "INCIDENT"]
    write_csv(INCIDENTS, incident_rows, ["incident_id", "timestamp_utc", "reporter", "deviation_type", "description", "affected_artifacts", "test_outcomes_exposed", "corrective_action", "owner_disposition", "reference"])


def run_script(name: str) -> None:
    result = subprocess.run([sys.executable, str(ROOT / "tools/governance" / name), "build"], cwd=ROOT, text=True)
    require(result.returncode == 0, f"{name} failed with exit code {result.returncode}")


def run_readiness_report() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools/governance/readiness_report.py"), "--closure"],
        cwd=ROOT, text=True,
    )
    require(result.returncode == 0, f"readiness_report.py failed with exit code {result.returncode}")


def refresh() -> None:
    run_script("pretraining_closure.py")
    materialize_protocol()
    materialize_custody()
    run_readiness_report()
    run_script("dataset_finalization.py")
    materialize_authorization()
    run_script("training_readiness_gate.py")
    generate()


def status() -> dict[str, Any]:
    gate = json.loads(GATE_JSON.read_text(encoding="utf-8")) if GATE_JSON.is_file() else {}
    counts = gate.get("counts", {})
    return {
        "manifest_sha256": sha256(MANIFEST), "outstanding_development_acquisitions": len(outstanding_development()),
        "stored_operator_receipts": len(read_csv(RECEIPTS, ACQUISITION_FIELDS, optional=True)),
        "current_review_decisions": len(read_csv(DECISIONS, closure.DECISION_FIELDS, optional=True)),
        "feature_contracts_closed": counts.get("feature_contracts_closed", 0),
        "protocol_approvals": counts.get("training_evaluation_requirements_approved", 0),
        "eligible_records": counts.get("eligible", 0),
        "training_authorization": json.loads(TRAINING_AUTHORIZATION.read_text(encoding="utf-8")).get("authorization_status"),
        "readiness_outcome": gate.get("outcome", "NOT_GENERATED"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("generate")
    acquisition = sub.add_parser("import-acquisition")
    acquisition.add_argument("--input", type=Path, required=True)
    acquisition.add_argument("--allow-partial", action="store_true")
    for command in ("import-reviews", "import-feature-contracts", "import-protocol", "import-eligibility", "import-training-authorization", "import-custody"):
        item = sub.add_parser(command)
        item.add_argument("--input", type=Path, required=True)
    sub.add_parser("refresh")
    sub.add_parser("status")
    args = parser.parse_args(argv)
    actions = {
        "import-reviews": import_reviews, "import-feature-contracts": import_features,
        "import-protocol": import_protocol, "import-eligibility": import_eligibility,
        "import-training-authorization": import_authorization, "import-custody": import_custody,
    }
    try:
        if args.command == "generate":
            print(json.dumps(generate(), indent=2, sort_keys=True))
        elif args.command == "import-acquisition":
            print(json.dumps({"imported": import_acquisition(args.input, args.allow_partial)}))
        elif args.command in actions:
            print(json.dumps({"imported": actions[args.command](args.input)}))
        elif args.command == "refresh":
            refresh()
            print(json.dumps(status(), indent=2, sort_keys=True))
        elif args.command == "status":
            print(json.dumps(status(), indent=2, sort_keys=True))
        return 0
    except (WorkflowError, closure.ClosureError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
