"""Fail-closed contracts around the fitted classifier scoring boundary.

Raw DNA remains client-side. The interface accepts either explicit synthetic
test vectors or pinned biological DNABERT-S representations with an auditable
record reference.
"""

from __future__ import annotations

import math
import re
from typing import Any


SCHEMA_VERSION = "helixguard-model-interface-v1"
ENCODER_NAME = "DNABERT-S"
ENCODER_REVISION = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
REPRESENTATION_DIMENSION = 768
CLASSIFIER_FAMILIES = {"REGULARIZED_LINEAR", "LOGISTIC_REGRESSION"}
BASELINE_FAMILIES = {"KMER_LINEAR_BASELINE"}
MODEL_STATUSES = {
    "UNTRAINED", "UNAVAILABLE", "BLOCKED", "LOADING",
    "READY_FOR_VALIDATION", "VALIDATED", "ERROR",
}
RESULT_STATUSES = {
    "NOT_REQUESTED", "UNAVAILABLE", "INELIGIBLE_INPUT",
    "PENDING_REVIEW", "AVAILABLE", "ERROR",
}
REVIEW_STATUSES = {
    "NOT_REVIEWED", "REVIEW_REQUIRED", "UNDER_REVIEW",
    "ACCEPTED_FOR_STATED_SCOPE", "REJECTED_FOR_STATED_SCOPE",
}
EVIDENCE_STATUSES = {
    "NOT_AVAILABLE", "INCOMPLETE", "COMPLETE_FOR_ENGINEERING",
    "COMPLETE_FOR_VALIDATION", "COMPLETE_FOR_FINAL_EVALUATION",
}
DECISIONS = {
    "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
    "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT",
}
NO_OUTPUT_MODEL_STATUSES = {"UNTRAINED", "UNAVAILABLE", "BLOCKED", "LOADING", "ERROR"}
FORBIDDEN_PAYLOAD_FIELDS = {
    "sequence", "fasta", "bases", "nucleotide_sequence", "genome_archive",
}
DATA_CLASSIFICATIONS = {
    "SYNTHETIC_NON_BIOLOGICAL_TEST_DATA",
    "BIOLOGICAL_DNABERT_S_REPRESENTATION",
}
ACCESSION_PATTERN = re.compile(r"^(?:GCF|GCA)_\d+\.\d+$")


class ContractError(ValueError):
    """Raised when a model-interface payload violates the frozen contract."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def _require_fields(value: dict[str, Any], fields: set[str], label: str) -> None:
    missing = sorted(fields - set(value))
    require(not missing, f"{label} missing fields: {', '.join(missing)}")


def _forbid_biological_payload(value: Any, path: str = "payload") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            require(key.lower() not in FORBIDDEN_PAYLOAD_FIELDS,
                    f"{path} contains forbidden biological field: {key}")
            _forbid_biological_payload(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _forbid_biological_payload(child, f"{path}[{index}]")


def validate_component_identity(identity: dict[str, Any]) -> None:
    _require_fields(identity, {
        "component_name", "component_version", "encoder_name", "encoder_revision",
        "representation_dimension", "classifier_family", "classifier_status",
        "classifier_artifact_id", "classifier_artifact_sha256", "environment_reference",
        "feature_contract_reference", "dataset_manifest_sha256",
        "eligibility_ledger_reference", "experiment_reference", "protocol_reference",
    }, "component identity")
    require(identity["encoder_name"] == ENCODER_NAME, "unexpected encoder identity")
    require(identity["encoder_revision"] == ENCODER_REVISION, "unexpected encoder revision")
    require(identity["representation_dimension"] == REPRESENTATION_DIMENSION,
            "representation dimension must be 768")
    require(identity["classifier_family"] in CLASSIFIER_FAMILIES,
            "unsupported classifier family")
    require(identity["classifier_status"] in MODEL_STATUSES, "invalid classifier status")
    if identity["classifier_status"] in {"UNTRAINED", "UNAVAILABLE", "BLOCKED", "ERROR"}:
        require(identity["classifier_artifact_id"] is None, "unavailable classifier cannot name an artifact")
        require(identity["classifier_artifact_sha256"] is None,
                "unavailable classifier cannot claim an artifact hash")
    else:
        require(bool(identity["classifier_artifact_id"]), "ready classifier lacks artifact identity")
        artifact_hash = identity["classifier_artifact_sha256"]
        require(isinstance(artifact_hash, str) and len(artifact_hash) == 64,
                "ready classifier lacks a SHA-256 artifact identity")
        require(all(identity[field] for field in (
            "environment_reference", "feature_contract_reference",
            "eligibility_ledger_reference", "experiment_reference", "protocol_reference",
        )), "ready classifier identity has incomplete reproducibility references")


def validate_baseline_identity(identity: dict[str, Any]) -> None:
    _require_fields(identity, {
        "baseline_family", "status", "configuration_reference", "artifact_id",
        "artifact_sha256", "dataset_reference", "eligibility_ledger_reference",
        "protocol_reference",
    }, "baseline identity")
    require(identity["baseline_family"] in BASELINE_FAMILIES, "unsupported baseline family")
    require(identity["status"] in MODEL_STATUSES, "invalid baseline status")
    if identity["status"] in {"UNTRAINED", "UNAVAILABLE", "BLOCKED", "ERROR"}:
        require(identity["artifact_id"] is None and identity["artifact_sha256"] is None,
                "unavailable baseline cannot claim a fitted artifact")
    else:
        require(bool(identity["artifact_id"]), "ready baseline lacks artifact identity")
        require(isinstance(identity["artifact_sha256"], str) and len(identity["artifact_sha256"]) == 64,
                "ready baseline lacks artifact SHA-256")
        require(all(identity[field] for field in (
            "configuration_reference", "dataset_reference", "eligibility_ledger_reference",
            "protocol_reference",
        )), "ready baseline has incomplete reproducibility references")


def validate_request(request: dict[str, Any]) -> None:
    _forbid_biological_payload(request)
    _require_fields(request, {
        "schema_version", "request_id", "data_classification", "representation",
        "record_reference", "component_reference",
    }, "request")
    require(request["schema_version"] == SCHEMA_VERSION, "unsupported request schema")
    classification = request["data_classification"]
    require(classification in DATA_CLASSIFICATIONS, "unsupported request data classification")
    vector = request["representation"]
    require(isinstance(vector, list) and len(vector) == REPRESENTATION_DIMENSION,
            "representation must contain exactly 768 values")
    require(all(isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(float(value)) for value in vector),
            "representation contains a non-finite or non-numeric value")
    require(isinstance(request["component_reference"], str) and request["component_reference"].strip(),
            "request lacks a component reference")
    record = request["record_reference"]
    if classification == "SYNTHETIC_NON_BIOLOGICAL_TEST_DATA":
        require(record is None, "synthetic contract validation cannot carry a biological record reference")
    else:
        require(isinstance(record, dict), "biological representation requires a record reference")
        _require_fields(record, {
            "accession", "split", "sequence_sha256", "feature_bundle_sha256",
        }, "biological record reference")
        require(bool(ACCESSION_PATTERN.fullmatch(str(record["accession"]))),
                "biological record reference has an invalid accession.version")
        require(record["split"] in {"train", "validation"},
                "biological scoring interface accepts development records only")
        for field in ("sequence_sha256", "feature_bundle_sha256"):
            value = record[field]
            require(isinstance(value, str) and len(value) == 64
                    and all(character in "0123456789abcdefABCDEF" for character in value),
                    f"biological record reference has an invalid {field}")


def biological_result_envelope(
    *,
    request_id: str,
    accession: str,
    split: str,
    score: float,
    threshold: float,
    head_sha256: str,
    sequence_sha256: str,
    evidence_references: list[str],
    run_reference: str,
) -> dict[str, Any]:
    """Create a validated research response for the fitted biological head."""
    require(bool(ACCESSION_PATTERN.fullmatch(accession)), "invalid accession.version")
    require(split in {"train", "validation"}, "biological response must use a development record")
    require(isinstance(score, (int, float)) and math.isfinite(float(score)) and 0 <= score <= 1,
            "biological score must be finite and between zero and one")
    require(isinstance(threshold, (int, float)) and math.isfinite(float(threshold))
            and 0 < threshold < 1, "biological threshold must be between zero and one")
    require(isinstance(head_sha256, str) and len(head_sha256) == 64,
            "fitted head requires a SHA-256 identity")
    require(isinstance(sequence_sha256, str) and len(sequence_sha256) == 64,
            "sequence requires a SHA-256 identity")
    decision = (
        "PATHOGEN_CAPACITY_HUMAN_CONTEXT"
        if float(score) >= float(threshold)
        else "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"
    )
    response = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "data_classification": "BIOLOGICAL_DNABERT_S_REPRESENTATION",
        "component_identity": {
            "component_name": "helixguard-dnabert-s-linear-head",
            "component_version": "capstone-dnabert-s-logistic-v1",
            "encoder_name": ENCODER_NAME,
            "encoder_revision": ENCODER_REVISION,
            "representation_dimension": REPRESENTATION_DIMENSION,
            "classifier_family": "LOGISTIC_REGRESSION",
            "classifier_status": "VALIDATED",
            "classifier_artifact_id": "dnabert_s_logistic_weights.npy",
            "classifier_artifact_sha256": head_sha256,
            "environment_reference": "environment/requirements-inference.lock.txt",
            "feature_contract_reference": "data/features/capstone_v1/development_dnabert_s_w16/receipt.json",
            "dataset_manifest_sha256": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
            "eligibility_ledger_reference": "data/manifests/bacterial_capstone_experiment_manifest.csv",
            "experiment_reference": "outputs/capstone_experiment_v1/training_receipt.json",
            "protocol_reference": "configs/CAPSTONE_EXPERIMENT_PROTOCOL_V1.md",
        },
        "model_status": "VALIDATED",
        "result_status": "AVAILABLE",
        "record_reference": {
            "accession": accession,
            "split": split,
            "sequence_sha256": sequence_sha256,
            "training_member": split == "train",
        },
        "output": {
            "score": float(score),
            "score_semantics": "RAW_FITTED_LOGISTIC_PROBABILITY_NOT_CALIBRATED_FOR_CLINICAL_USE",
            "decision": decision,
            "threshold_reference": "validation-selected threshold in training_receipt.json",
        },
        "evidence_references": list(evidence_references),
        "evidence_completeness": "COMPLETE_FOR_VALIDATION",
        "review_status": "REVIEW_REQUIRED",
        "limitations": [
            "Research classifier output, not a clinical diagnosis",
            "The raw logistic score has not yet passed the planned calibration gate",
            "A training-member result is architecture evidence only and cannot establish performance"
            if split == "train" else
            "A single development result cannot establish generalization",
        ],
        "errors": [],
        "audit": {"run_reference": run_reference, "created_at": None},
    }
    validate_response(response)
    return response


def validate_response(response: dict[str, Any]) -> None:
    _forbid_biological_payload(response)
    _require_fields(response, {
        "schema_version", "request_id", "component_identity", "model_status",
        "result_status", "record_reference", "output", "evidence_references",
        "evidence_completeness", "review_status", "limitations", "errors", "audit",
    }, "response")
    require(response["schema_version"] == SCHEMA_VERSION, "unsupported response schema")
    validate_component_identity(response["component_identity"])
    require(response["model_status"] in MODEL_STATUSES, "invalid model status")
    require(response["result_status"] in RESULT_STATUSES, "invalid result status")
    require(response["review_status"] in REVIEW_STATUSES, "invalid review status")
    require(response["evidence_completeness"] in EVIDENCE_STATUSES,
            "invalid evidence completeness")
    require(isinstance(response["limitations"], list), "limitations must be an array")
    require(isinstance(response["errors"], list), "errors must be an array")
    if response["model_status"] in NO_OUTPUT_MODEL_STATUSES:
        require(response["output"] is None, "unavailable model status cannot carry output")
        require(response["result_status"] != "AVAILABLE",
                "unavailable model status cannot claim an available result")
    if response["result_status"] != "AVAILABLE":
        require(response["output"] is None, "non-available result cannot carry output")
    else:
        require(response["model_status"] == "VALIDATED", "available result requires VALIDATED model")
        output = response["output"]
        require(isinstance(output, dict), "available result lacks output object")
        _require_fields(output, {"score", "score_semantics", "decision", "threshold_reference"}, "output")
        require(isinstance(output["score"], (int, float)) and math.isfinite(float(output["score"])),
                "available result has invalid score")
        require(output["decision"] in DECISIONS, "available result has invalid decision")
        require(bool(output["score_semantics"]), "available score lacks semantics")
        require(bool(output["threshold_reference"]), "available decision lacks threshold reference")
        require(response["evidence_completeness"] in {
            "COMPLETE_FOR_VALIDATION", "COMPLETE_FOR_FINAL_EVALUATION",
        }, "available result lacks validation-complete evidence")


def no_result_envelope(request_id: str, error_code: str = "MODEL_UNTRAINED") -> dict[str, Any]:
    identity = {
        "component_name": "helixguard-linear-head",
        "component_version": "NOT_AVAILABLE",
        "encoder_name": ENCODER_NAME,
        "encoder_revision": ENCODER_REVISION,
        "representation_dimension": REPRESENTATION_DIMENSION,
        "classifier_family": "LOGISTIC_REGRESSION",
        "classifier_status": "UNTRAINED",
        "classifier_artifact_id": None,
        "classifier_artifact_sha256": None,
        "environment_reference": "environment/requirements-inference.lock.txt",
        "feature_contract_reference": None,
        "dataset_manifest_sha256": "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
        "eligibility_ledger_reference": None,
        "experiment_reference": None,
        "protocol_reference": None,
    }
    envelope = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "component_identity": identity,
        "model_status": "UNTRAINED",
        "result_status": "UNAVAILABLE",
        "record_reference": None,
        "output": None,
        "evidence_references": [],
        "evidence_completeness": "NOT_AVAILABLE",
        "review_status": "NOT_REVIEWED",
        "limitations": ["No fitted biological classifier artifact exists."],
        "errors": [{"code": error_code, "message": "No result available."}],
        "audit": {"run_reference": None, "created_at": None},
    }
    validate_response(envelope)
    return envelope
