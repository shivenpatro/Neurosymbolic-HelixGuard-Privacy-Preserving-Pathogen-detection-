"""Reconcile fitted-model, CKKS and biological-PDA channels without conflation."""

from __future__ import annotations

import math
from typing import Any

from .pda import VerificationResult


def reconcile_biological_channels(
    *,
    model_response: dict[str, Any],
    ckks_receipt: dict[str, Any],
    pda_result: VerificationResult,
    evidence_receipt: dict[str, Any],
) -> dict[str, Any]:
    """Return a research disposition while preserving every source channel."""
    accession = model_response.get("record_reference", {}).get("accession")
    if not accession or ckks_receipt.get("record", {}).get("accession") != accession:
        raise ValueError("model and CKKS record accessions do not match")
    if evidence_receipt.get("assembly_accession") != accession:
        raise ValueError("model and evidence record accessions do not match")
    output = model_response.get("output")
    if not isinstance(output, dict):
        raise ValueError("model response has no available output")
    score = output.get("score")
    if not isinstance(score, (int, float)) or not math.isfinite(float(score)) or not 0 <= score <= 1:
        raise ValueError("model response score is invalid")

    privacy_passed = (
        ckks_receipt.get("status") == "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED"
        and ckks_receipt.get("prediction_agreement") is True
        and ckks_receipt.get("server_secret_key_present") is False
        and ckks_receipt.get("absolute_error", 1.0) < 1e-3
    )
    neural_decision = output.get("decision")
    evidence_supported = pda_result.status == "FORMALLY_COMPLETE"

    if not privacy_passed:
        disposition = "NO_RESULT"
        reason = "The encrypted scoring receipt did not pass all fidelity and key-separation checks."
    elif pda_result.status in {"VIOLATION", "CONFLICT"}:
        disposition = "BIOLOGICAL_EVIDENCE_REVIEW_REQUIRED"
        reason = "The mechanism verifier found an invalid or conflicting evidence hierarchy."
    elif pda_result.status != "FORMALLY_COMPLETE":
        disposition = "INCOMPLETE_EVIDENCE_REVIEW_REQUIRED"
        reason = "The biological bundle does not contain a formally complete mechanism hierarchy."
    elif neural_decision == "PATHOGEN_CAPACITY_HUMAN_CONTEXT":
        disposition = "SUPPORTED_RESEARCH_SIGNAL_REVIEW_REQUIRED"
        reason = (
            "The fitted neural head and independently sourced T3SS hierarchy provide concordant "
            "research signals; calibration and human review remain required."
        )
    else:
        disposition = "NEURAL_EVIDENCE_CONFLICT_REVIEW_REQUIRED"
        reason = (
            "The neural channel is below its selected threshold while the independent mechanism "
            "bundle is complete; neither channel is allowed to override the other."
        )

    return {
        "schema_version": "helixguard-biological-reconciliation-v1",
        "record": {
            "accession": accession,
            "split": model_response["record_reference"].get("split"),
            "training_member": model_response["record_reference"].get("training_member"),
        },
        "neural_channel": {
            "status": model_response.get("result_status"),
            "score": float(score),
            "score_semantics": output.get("score_semantics"),
            "decision": neural_decision,
            "threshold_reference": output.get("threshold_reference"),
            "calibration_status": "NOT_YET_CALIBRATED",
        },
        "biological_evidence_channel": {
            "status": "SOURCE_BOUND_COMPLETE" if evidence_supported else "NOT_COMPLETE",
            "assembly_accession": evidence_receipt.get("assembly_accession"),
            "annotation_release": evidence_receipt.get("annotation_release"),
            "source_package_sha256": evidence_receipt.get("source_package_sha256"),
            "selected_feature_count": len(evidence_receipt.get("selected_features", [])),
            "claim": "source-supported T3SS annotation hierarchy",
            "not_a_label": True,
        },
        "formal_verifier_channel": {
            "variant": pda_result.variant,
            "status": pda_result.status,
            "rule_id": pda_result.rule_id,
            "rule_version": pda_result.rule_version,
            "events_processed": pda_result.events_processed,
            "maximum_stack_depth": pda_result.maximum_stack_depth,
            "required_roles_found": list(pda_result.required_roles_found),
            "findings": list(pda_result.findings),
        },
        "privacy_channel": {
            "status": "PASSED" if privacy_passed else "FAILED",
            "scheme": "CKKS",
            "plaintext_probability": ckks_receipt.get("plaintext_probability"),
            "decrypted_probability": ckks_receipt.get("ckks_probability"),
            "absolute_logit_error": ckks_receipt.get("absolute_error"),
            "prediction_agreement": ckks_receipt.get("prediction_agreement"),
            "server_secret_key_present": ckks_receipt.get("server_secret_key_present"),
        },
        "disposition": disposition,
        "reason": reason,
        "automatic_clinical_decision": False,
        "claim_boundary": (
            "Capstone research demonstration only. A complete T3SS hierarchy is supporting "
            "mechanistic evidence, not a pathogen label or clinical diagnosis."
        ),
    }
