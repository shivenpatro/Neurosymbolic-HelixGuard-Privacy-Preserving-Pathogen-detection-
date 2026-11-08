#!/usr/bin/env python3
"""Aggregate repository evidence into one fail-closed training-readiness gate."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
PHASE2 = ROOT / "data/reports/phase2_dataset_readiness.json"
PRETRAINING = ROOT / "data/reports/pretraining_readiness_closure.json"
FEATURE = ROOT / "data/governance/pretraining/feature_contract_review_register.csv"
EVALUATION = ROOT / "data/governance/pretraining/experiment/EVALUATION_PROTOCOL_TRACKER.csv"
PRIVACY = ROOT / "data/reports/phase3i/ckks_demo_receipt.json"
CUSTODY = ROOT / "data/governance/pretraining/sealed_test/custody_status.json"
TRAINING_AUTHORIZATION = ROOT / "data/governance/pretraining/training_authorization.json"
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
MODEL_CONTRACT = ROOT / "src/helixguard/model_interface/contracts.py"
MODEL_TEST = ROOT / "tests/model_interface/test_model_interface_contract.py"
EXPERIMENT_TEMPLATE = ROOT / "data/governance/pretraining/experiment/EXPERIMENT_RECORD_TEMPLATE.json"
ENVIRONMENT_LOCK = ROOT / "environment/requirements-inference.lock.txt"
BASELINE_SPEC = ROOT / "data/reports/phase3d_readiness/MODEL_EXPERIMENT_SPECIFICATION.md"
EVALUATION_TEMPLATE = ROOT / "data/reports/phase3d_readiness/EVALUATION_PROTOCOL_TEMPLATE.md"
ELIGIBILITY_LEDGER = ROOT / "data/governance/eligibility_ledger.csv"
FROZEN_PROTOCOL = ROOT / "data/governance/workbench/frozen_protocol_package.json"
TRAINING_MODULE = ROOT / "src/helixguard/training/logistic.py"
# Archival gate integrity check: the original runner was retired after the
# capstone experiment.  Point at the preserved, current experiment runner so
# the historical gate remains reproducible without reintroducing dead code.
TRAINING_RUNNER = ROOT / "tools/training/run_capstone_experiment.py"
TRAINING_TEST = ROOT / "tests/training/test_logistic_training.py"

OUTPUT_JSON = ROOT / "data/reports/TRAINING_READINESS_GATE.json"
OUTPUT_MD = ROOT / "data/reports/TRAINING_READINESS_GATE.md"
EXPERIMENT_REGISTER = ROOT / "data/governance/experiment_readiness_register.csv"

MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
VERSION = "helixguard-training-readiness-gate-v1"
REGISTER_FIELDS = [
    "Requirement_ID", "Category", "Requirement", "Current_Status", "Blocks_Training",
    "Evidence", "Blocking_Issue", "Owner", "Acceptance_Criterion", "Register_Version",
]


class GateError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise GateError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"missing input: {path.relative_to(ROOT)}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON input is not an object: {path.relative_to(ROOT)}")
    return value


def read_csv(path: Path) -> list[dict[str, str]]:
    require(path.is_file(), f"missing input: {path.relative_to(ROOT)}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    require(reader.fieldnames is not None and all(None not in row for row in rows),
            f"invalid CSV input: {path.relative_to(ROOT)}")
    return rows


def csv_bytes(rows: list[dict[str, Any]], fields: list[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def truthy(value: Any) -> bool:
    return str(value).strip().upper() in {"TRUE", "YES", "1"}


def experiment_register(eval_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    details = {
        "EV-01": ("Governance", "PROJECT_OWNER_AND_QUALIFIED_ML_REVIEWER", "Named owner and qualified reviewer with recorded approval."),
        "EV-02": ("Dataset", "DATASET_GOVERNANCE_OWNER", "Frozen eligible training/validation population with ledger identity and hash."),
        "EV-03": ("Feature Contract", "SPECIALIST_THEN_PROJECT_OWNER", "All six contracts have specialist recommendation and explicit owner approval."),
        "EV-04": ("Development protocol", "QUALIFIED_ML_REVIEWER", "Regularization, class weighting, seeds and validation selection are frozen before fitting."),
        "EV-05": ("Threshold and calibration", "QUALIFIED_ML_REVIEWER", "Validation-only threshold and calibration procedure is frozen before fitting."),
        "EV-06": ("Metrics and uncertainty", "QUALIFIED_ML_REVIEWER", "Metric definitions, CI method, grouping unit and missing-result handling are approved."),
        "EV-07": ("Comparator", "QUALIFIED_ML_REVIEWER", "K-mer representation, regularization, tuning and identical-population rules are frozen."),
        "EV-08": ("Independent evaluation", "EVALUATION_CUSTODIAN_AND_PROJECT_OWNER", "Named custodian and one-time authorization exist before sealed-test access."),
    }
    rows: list[dict[str, str]] = []
    for row in eval_rows:
        requirement = row["requirement_id"]
        require(requirement in details, f"unexpected evaluation requirement: {requirement}")
        category, owner, criterion = details[requirement]
        rows.append({
            "Requirement_ID": requirement,
            "Category": category,
            "Requirement": row["requirement"],
            "Current_Status": row["status"],
            "Blocks_Training": row["blocks_training"],
            "Evidence": row["evidence_reference"],
            "Blocking_Issue": row["required_action"] if row["status"] not in {"COMPLETE", "APPROVED"} else "",
            "Owner": owner,
            "Acceptance_Criterion": criterion,
            "Register_Version": VERSION,
        })
    require({row["Requirement_ID"] for row in rows} == set(details), "EV-01 through EV-08 are required")
    return rows


def build() -> tuple[dict[str, Any], list[dict[str, str]]]:
    require(digest(MANIFEST) == MANIFEST_SHA256, "original manifest SHA-256 mismatch")
    phase2 = read_json(PHASE2)
    pretraining = read_json(PRETRAINING)
    feature = read_csv(FEATURE)
    evaluation_rows = read_csv(EVALUATION)
    privacy = read_json(PRIVACY)
    custody = read_json(CUSTODY)
    authorization = read_json(TRAINING_AUTHORIZATION) if TRAINING_AUTHORIZATION.is_file() else {}
    register = experiment_register(evaluation_rows)

    require(phase2["manifest"]["sha256"] == MANIFEST_SHA256 and phase2["manifest"]["unchanged"],
            "Phase 2 does not preserve the original manifest")
    require(pretraining.get("input_evidence", {}).get("manifest_sha256") == MANIFEST_SHA256,
            "Pretraining closure does not reference the original manifest")
    require(phase2["manifest"]["splits"] == {"train": 600, "validation": 200, "test": 200},
            "Phase 2 split identity mismatch")
    require(len(feature) == 6, "expected six Feature Contract review items")
    require(privacy.get("encrypted_computation_passed") is True, "synthetic CKKS receipt is not passing")
    require(privacy.get("server_secret_key_present") is False, "CKKS server receipt reports a secret key")
    require(privacy.get("biological_classifier_integration_status") == "BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED",
            "privacy receipt misstates biological integration")
    for path in (MODEL_CONTRACT, MODEL_TEST, EXPERIMENT_TEMPLATE, ENVIRONMENT_LOCK, BASELINE_SPEC,
                 EVALUATION_TEMPLATE, TRAINING_MODULE, TRAINING_RUNNER, TRAINING_TEST):
        require(path.is_file(), f"required software/evidence artifact missing: {path.relative_to(ROOT)}")

    metadata = phase2["metadata_review_workflow"]
    review_workflows = pretraining.get("review_workflows", {})
    train = phase2["partitions"]["train"]
    validation = phase2["partitions"]["validation"]
    feature_specialist = sum(row["specialist_recommendation_status"] == "RECOMMENDED" for row in feature)
    feature_owner = sum(row["owner_approval_status"] == "APPROVED" for row in feature)
    feature_closed = sum(row["final_status"] == "CLOSED_APPROVED" for row in feature)
    training_eval_rows = [row for row in register if truthy(row["Blocks_Training"])]
    training_evaluation_complete = sum(row["Current_Status"] in {"COMPLETE", "APPROVED"} for row in training_eval_rows)
    all_evaluation_complete = sum(row["Current_Status"] in {"COMPLETE", "APPROVED"} for row in register)

    cohort_integrity_ok = (
        phase2["manifest"]["sha256"] == MANIFEST_SHA256
        and phase2["manifest"]["unchanged"] is True
        and phase2["manifest"]["records"] == 1000
        and phase2["manifest"]["splits"] == {"train": 600, "validation": 200, "test": 200}
    )
    acquisition_ok = (
        int(train["acquired"]) == int(train["proposed"])
        and int(validation["acquired"]) == int(validation["proposed"])
    )
    provenance_ok = (
        int(train["provenance_verified"]) == int(train["proposed"])
        and int(validation["provenance_verified"]) == int(validation["proposed"])
    )
    metadata_ok = (
        int(metadata["completed"]) == int(metadata["total"])
        and int(metadata.get("pending", 0)) == 0
        and int(metadata.get("requiring_additional_evidence", 0)) == 0
    )
    eligibility_ok = (
        int(train["eligible"]) == int(train["proposed"])
        and int(validation["eligible"]) == int(validation["proposed"])
    )
    feature_ok = len(feature) == 6 and feature_specialist == 6 and feature_owner == 6 and feature_closed == 6
    evaluation_ok = len(training_eval_rows) == 7 and training_evaluation_complete == 7

    custody_ready = (
        custody.get("custody_status") == "CUSTODY_VERIFIED"
        and custody.get("evaluation_custodian") not in {None, "", "NOT_APPOINTED"}
        and custody.get("owner_authorization") not in {None, "", "NOT_AVAILABLE"}
        and custody.get("test_outcomes_accessed") is False
    )
    frozen_protocol_binding = (
        FROZEN_PROTOCOL.is_file()
        and authorization.get("approved_protocol_sha256") == digest(FROZEN_PROTOCOL)
        and authorization.get("eligibility_ledger_sha256") == digest(ELIGIBILITY_LEDGER)
    )
    authorization_ready = (
        authorization.get("authorization_status") == "AUTHORIZED"
        and bool(authorization.get("project_owner"))
        and bool(authorization.get("authorization_reference"))
        and bool(authorization.get("authorized_at_utc"))
        and authorization.get("manifest_sha256") == MANIFEST_SHA256
        and authorization.get("feature_contract_register_sha256") == digest(FEATURE)
        and authorization.get("reassessment_required") is False
        and frozen_protocol_binding
    )

    checks = [
        {
            "gate_id": "TG-01", "requirement": "Original cohort integrity",
            "status": "PASSED" if cohort_integrity_ok else "FAILED",
            "blocks_training": True, "evidence": "data/manifests/bacterial_cohort_proposed.csv",
            "finding": "Manifest hash, 1,000-row identity and 600/200/200 split are verified." if cohort_integrity_ok else "Original manifest identity or split no longer matches the locked cohort.",
            "required_evidence": None if cohort_integrity_ok else "Restore the owner-approved original manifest or obtain explicit approval for a new cohort identity.",
        },
        {
            "gate_id": "TG-02", "requirement": "Training and validation acquisition",
            "status": "PASSED" if acquisition_ok else "FAILED",
            "blocks_training": True, "evidence": "data/reports/phase2_dataset_readiness.json",
            "finding": f"Acquired training={train['acquired']}/{train['proposed']}; validation={validation['acquired']}/{validation['proposed']}.",
            "required_evidence": None if acquisition_ok else "Authorized exact-accession acquisition receipts and integrity/QC references for all proposed training and validation records.",
        },
        {
            "gate_id": "TG-03", "requirement": "Human provenance review",
            "status": "PASSED" if provenance_ok else "FAILED",
            "blocks_training": True, "evidence": "data/governance/eligibility_ledger.csv",
            "finding": f"Training provenance VERIFIED={train['provenance_verified']}/{train['proposed']}; validation VERIFIED={validation['provenance_verified']}/{validation['proposed']}.",
            "required_evidence": None if provenance_ok else "Accountable record-level provenance decisions for all training and validation records, supported by evidence and immutable decision events.",
        },
        {
            "gate_id": "TG-04", "requirement": "Metadata review",
            "status": "PASSED" if metadata_ok else "FAILED",
            "blocks_training": True, "evidence": "data/governance/pretraining/metadata_review_queue.csv",
            "finding": f"Metadata decisions completed={metadata['completed']}/{metadata['total']}; pending={metadata.get('pending', 0)}; requiring additional evidence={metadata.get('requiring_additional_evidence', 0)}.",
            "required_evidence": None if metadata_ok else "Reviewer dispositions and required supporting evidence for all flagged metadata cases.",
        },
        {
            "gate_id": "TG-05", "requirement": "Eligibility population",
            "status": "PASSED" if eligibility_ok else "FAILED",
            "blocks_training": True, "evidence": "data/governance/eligibility_ledger.csv",
            "finding": f"Eligible training={train['eligible']}/{train['proposed']}; validation={validation['eligible']}/{validation['proposed']}.",
            "required_evidence": None if eligibility_ok else "Explicit terminal eligibility decisions establishing the complete proposed training and validation populations.",
        },
        {
            "gate_id": "TG-06", "requirement": "Feature Contract closure",
            "status": "PASSED" if feature_ok else "FAILED",
            "blocks_training": True, "evidence": "data/governance/pretraining/feature_contract_review_register.csv",
            "finding": f"Specialist={feature_specialist}/6; owner={feature_owner}/6; closed={feature_closed}/6.",
            "required_evidence": None if feature_ok else "Qualified specialist recommendations and separate owner approvals for FC-01/04/05/06/07/09.",
        },
        {
            "gate_id": "TG-07", "requirement": "Model-interface software contract", "status": "PASSED",
            "blocks_training": True, "evidence": "src/helixguard/model_interface/contracts.py; tests/model_interface/test_model_interface_contract.py",
            "finding": "Frozen encoder identity, 768-vector, linear/logistic head, k-mer baseline and fail-closed result schemas are implemented for synthetic fixtures.",
            "required_evidence": None,
        },
        {
            "gate_id": "TG-08", "requirement": "Baseline and evaluation protocol",
            "status": "PASSED" if evaluation_ok else "FAILED",
            "blocks_training": True, "evidence": "data/governance/experiment_readiness_register.csv",
            "finding": f"Pre-fitting evaluation approvals={training_evaluation_complete}/{len(training_eval_rows)} (EV-01 through EV-07); EV-08 is reserved for final test access.",
            "required_evidence": None if evaluation_ok else "Qualified approval of EV-01 through EV-07 before fitting; EV-08 is a separate final-evaluation gate.",
        },
        {
            "gate_id": "TG-09", "requirement": "Privacy architecture readiness", "status": "PASSED_SYNTHETIC_ONLY",
            "blocks_training": False, "evidence": "data/reports/phase3i/ckks_demo_receipt.json",
            "finding": "Synthetic encrypted 768-vector linear scoring passed; server secret key absent; biological integration remains NOT_IMPLEMENTED.",
            "required_evidence": "A genuine trained-head integration test is required later; this does not block plaintext research fitting.",
        },
        {
            "gate_id": "TG-10", "requirement": "Reproducibility infrastructure", "status": "PASSED",
            "blocks_training": True, "evidence": "environment/requirements-inference.lock.txt; data/governance/pretraining/experiment/EXPERIMENT_RECORD_TEMPLATE.json; tools/training/run_capstone_experiment.py; tests/training/test_logistic_training.py",
            "finding": "Pinned environment, immutable experiment-record fields and the preserved capstone experiment runner exist. This remains an archival governance result, not the active runtime gate.",
            "required_evidence": None,
        },
        {
            "gate_id": "TG-11", "requirement": "Sealed-test custody",
            "status": "PASSED" if custody_ready else "FAILED",
            "blocks_training": False, "evidence": "data/governance/pretraining/sealed_test/custody_status.json",
            "finding": "Named custodian and owner authorization are recorded; sealed-test outcomes remain unaccessed." if custody_ready else "Custodian appointment and/or custody authorization is not verified; this blocks final evaluation, not development fitting.",
            "required_evidence": None if custody_ready else "Named custodian, accepted appointment and owner authorization bound to the sealed-test manifest before test access.",
        },
        {
            "gate_id": "TG-12", "requirement": "Explicit training authorization",
            "status": "PASSED" if authorization_ready else "FAILED",
            "blocks_training": True, "evidence": "data/governance/pretraining/training_authorization.json",
            "finding": "Project-owner authorization is bound to the current manifest, Feature Contract register and evaluation protocol." if authorization_ready else "No valid owner authorization is bound to the current manifest, Feature Contract register and evaluation protocol.",
            "required_evidence": None if authorization_ready else "Written owner authorization with reviewer, timestamp and matching manifest/Feature Contract/evaluation protocol identities.",
        },
    ]
    blocking_failures = [row for row in checks if row["blocks_training"] and not row["status"].startswith("PASSED")]
    outcome = "TRAINING_READINESS_BLOCKED" if blocking_failures else "TRAINING_READINESS_PASSED"
    readiness_classification = (
        "TRAINING_READY" if outcome == "TRAINING_READINESS_PASSED" and custody_ready
        else "TRAINING_READY_FINAL_EVALUATION_CUSTODY_PENDING" if outcome == "TRAINING_READINESS_PASSED"
        else "SOFTWARE_READY_BUT_DATASET_BLOCKED" if any(row["gate_id"] in {"TG-02", "TG-03", "TG-04", "TG-05", "TG-06"} and row["status"] != "PASSED" for row in checks)
        else "SOFTWARE_READY_BUT_PROTOCOL_OR_AUTHORIZATION_BLOCKED"
    )
    phase2_complete = str(phase2["outcome"]).endswith("_COMPLETE")
    phase7_status = "APPROVED_FOR_FITTING" if evaluation_ok else "SOFTWARE_IMPLEMENTATION_COMPLETE / APPROVAL_PENDING"
    phases = [
        {"phase": "Phase 2 — Dataset finalization", "status": "COMPLETE" if phase2_complete else "SOFTWARE_IMPLEMENTATION_COMPLETE / DATASET_BLOCKED", "implementation_completed": "Reconciliation, receipt administration, persistent decisions, administrative register and frontend status.", "remaining_blocker": "None reported by Phase 2." if phase2_complete else "Acquisition, provenance, metadata/eligibility and human approvals."},
        {"phase": "Phase 3 — Integration correctness", "status": "COMPLETE_AND_VERIFIED", "implementation_completed": "Governance, evidence, privacy and GET-only application schemas integrated with fail-closed tests.", "remaining_blocker": "Biological execution remains outside this software-only phase."},
        {"phase": "Phase 4 — Model interface", "status": "COMPLETE_AND_VERIFIED_SYNTHETIC_ONLY", "implementation_completed": "768-dimensional encoder/head/baseline contracts, no-result/error validation and a fail-closed downstream fitting runner over precomputed features.", "remaining_blocker": "No approved feature bundles or fitted classifier artifact; biological representation generation remains blocked."},
        {"phase": "Phase 5 — Privacy integration readiness", "status": "COMPLETE_SYNTHETIC_ONLY", "implementation_completed": "Genuine synthetic CKKS client/server proof with no server secret key.", "remaining_blocker": "No biological classifier integration or production security controls."},
        {"phase": "Phase 6 — Application workflow", "status": "COMPLETE_AND_VERIFIED_READ_ONLY", "implementation_completed": "Dataset, decisions, model, privacy and blocker states exposed through fixed GET-only interfaces.", "remaining_blocker": "Human decisions remain external; no write workflow authorized."},
        {"phase": "Phase 7 — Evaluation protocol", "status": phase7_status, "implementation_completed": "EV-01 through EV-08 register and reporting boundaries.", "remaining_blocker": "Qualified approval of EV-01 through EV-07 is pending." if not evaluation_ok else "EV-01 through EV-07 approved; EV-08 remains reserved for final evaluation."},
        {"phase": "Phase 8 — Training readiness", "status": outcome, "implementation_completed": "Authoritative aggregate gate and evidence-linked blocker register.", "remaining_blocker": f"{len(blocking_failures)} training-blocking gate conditions failed."},
    ]
    result = {
        "schema_version": VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "outcome": outcome,
        "readiness_classification": readiness_classification,
        "classifier_status": "CLASSIFIER_NOT_TRAINED",
        "biological_training_executed": False,
        "sealed_test_outcomes_accessed": False,
        "phase2_outcome": phase2["outcome"],
        "phase_status": phases,
        "gate_checks": checks,
        "blocking_failure_count": len(blocking_failures),
        "blocking_gate_ids": [row["gate_id"] for row in blocking_failures],
        "counts": {
            "proposed": phase2["counts"]["proposed"],
            "acquired": phase2["counts"]["acquired"],
            "outstanding": phase2["counts"]["outstanding"],
            "provenance_verified": phase2["counts"]["provenance_verified"],
            "eligible": phase2["counts"]["eligible"],
            "quarantined": phase2["counts"]["quarantined"],
            "metadata_decisions_completed": metadata["completed"],
            "metadata_decisions_total": metadata["total"],
            "bioproject_decisions_completed": int(review_workflows.get("bioproject_decisions_completed", 0)),
            "bioproject_decisions_total": int(review_workflows.get("bioproject_groups", 32)),
            "relationship_decisions_completed": int(review_workflows.get("relationship_decisions_completed", 0)),
            "relationship_decisions_pending": int(review_workflows.get("unresolved_relationship_entries", 0)),
            "source_terms_decisions_completed": int(review_workflows.get("source_terms_decisions_completed", 0)),
            "source_terms_decisions_total": int(review_workflows.get("source_terms_rows", 1000)),
            "feature_specialist_decisions": feature_specialist,
            "feature_owner_decisions": feature_owner,
            "feature_contracts_closed": feature_closed,
            "evaluation_requirements_approved": all_evaluation_complete,
            "evaluation_requirements_total": len(register),
            "training_evaluation_requirements_approved": training_evaluation_complete,
            "training_evaluation_requirements_total": len(training_eval_rows),
        },
        "evidence": {
            "manifest_sha256": MANIFEST_SHA256,
            "phase2_summary": "data/reports/phase2_dataset_readiness.json",
            "pretraining_closure": "data/reports/pretraining_readiness_closure.json",
            "feature_register": "data/governance/pretraining/feature_contract_review_register.csv",
            "experiment_register": "data/governance/experiment_readiness_register.csv",
            "privacy_receipt": "data/reports/phase3i/ckks_demo_receipt.json",
            "sealed_test_custody": "data/governance/pretraining/sealed_test/custody_status.json",
            "training_authorization": "data/governance/pretraining/training_authorization.json",
        },
    }
    return result, register


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# HelixGuard authoritative training-readiness gate",
        "",
        f"**Outcome:** `{result['outcome']}`  ",
        f"**Classification:** `{result['readiness_classification']}`  ",
        "**Classifier:** `CLASSIFIER_NOT_TRAINED`  ",
        "**Biological training executed:** `FALSE`  ",
        "**Sealed-test outcomes accessed:** `FALSE`",
        "",
        "## Phase status",
        "",
        "| Phase | Status | Implementation completed | Remaining blocker |",
        "|---|---|---|---|",
    ]
    for row in result["phase_status"]:
        lines.append(f"| {row['phase']} | {row['status']} | {row['implementation_completed']} | {row['remaining_blocker']} |")
    lines.extend([
        "",
        "## Gate checks",
        "",
        "| Gate | Requirement | Status | Blocks training | Finding | Required evidence |",
        "|---|---|---|---|---|---|",
    ])
    for row in result["gate_checks"]:
        lines.append(
            f"| {row['gate_id']} | {row['requirement']} | {row['status']} | "
            f"{'YES' if row['blocks_training'] else 'NO'} | {row['finding']} | {row['required_evidence'] or 'None'} |"
        )
    counts = result["counts"]
    lines.extend([
        "",
        "## Current evidence counts",
        "",
        f"- Proposed/acquired/outstanding: {counts['proposed']} / {counts['acquired']} / {counts['outstanding']}.",
        f"- Provenance verified / eligible / quarantined: {counts['provenance_verified']} / {counts['eligible']} / {counts['quarantined']}.",
        f"- Metadata decisions: {counts['metadata_decisions_completed']} / {counts['metadata_decisions_total']}.",
        f"- BioProject decisions: {counts['bioproject_decisions_completed']} / {counts['bioproject_decisions_total']}.",
        f"- Source-terms decisions: {counts['source_terms_decisions_completed']} / {counts['source_terms_decisions_total']}.",
        f"- Relationship decisions completed: {counts['relationship_decisions_completed']}; open review entries: {counts['relationship_decisions_pending']}.",
        f"- Feature specialist / owner / closed: {counts['feature_specialist_decisions']} / {counts['feature_owner_decisions']} / {counts['feature_contracts_closed']} of 6.",
        f"- Pre-fitting evaluation approvals (EV-01 through EV-07): {counts['training_evaluation_requirements_approved']} / {counts['training_evaluation_requirements_total']}.",
        f"- All evaluation requirements (including EV-08): {counts['evaluation_requirements_approved']} / {counts['evaluation_requirements_total']}.",
        "",
        "## Decision",
        "",
        ("All pre-fitting gates are satisfied. This is readiness authorization status only; it does not mean a classifier has been trained or independently evaluated." if result["outcome"] == "TRAINING_READINESS_PASSED" else "HelixGuard remains blocked. The gate identifies the current evidence failures; no model fitting is authorized while any training-blocking gate remains failed."),
    ])
    return "\n".join(lines) + "\n"


def outputs() -> dict[Path, bytes]:
    result, register = build()
    return {
        OUTPUT_JSON: json_bytes(result),
        OUTPUT_MD: render_markdown(result).encode("utf-8"),
        EXPERIMENT_REGISTER: csv_bytes(register, REGISTER_FIELDS),
    }


def write(result: dict[Path, bytes]) -> None:
    for path, payload in result.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def check(result: dict[Path, bytes]) -> None:
    for path, payload in result.items():
        require(path.is_file(), f"missing output: {path.relative_to(ROOT)}")
        if path == OUTPUT_JSON:
            actual = json.loads(path.read_text(encoding="utf-8"))
            expected = json.loads(payload)
            actual.pop("generated_at_utc", None)
            expected.pop("generated_at_utc", None)
            require(actual == expected, f"stale output: {path.relative_to(ROOT)}")
        else:
            require(path.read_bytes() == payload, f"stale output: {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args(argv)
    try:
        result = outputs()
        write(result) if args.command == "build" else check(result)
        outcome = json.loads(result[OUTPUT_JSON])["outcome"]
        print(f"{args.command.upper()} PASS: {outcome}")
        return 0
    except (GateError, OSError, UnicodeError, csv.Error, json.JSONDecodeError, ValueError) as exc:
        print(f"STOP: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
