"""Fail-closed neuro-symbolic reconciliation policy for synthetic demonstrations.

Thresholds in this module are illustrative software fixtures, not calibrated
biological decision thresholds and not a pathogenicity decision system.
"""
from __future__ import annotations

import math
from typing import Any


DEMO_HIGH_THRESHOLD = 0.65
DEMO_LOW_THRESHOLD = 0.35


def reconcile(
    *,
    model_status: str,
    score: float | None,
    uncertainty: str,
    evidence_status: str,
    pda_status: str,
    privacy_status: str,
) -> dict[str, Any]:
    """Preserve each channel and return an explicit demo disposition."""
    if score is not None and (not isinstance(score, (int, float)) or not math.isfinite(float(score)) or not 0 <= float(score) <= 1):
        raise ValueError("synthetic score must be a finite number between 0 and 1")
    if uncertainty not in {"LOW", "HIGH", "UNAVAILABLE"}:
        raise ValueError("unsupported uncertainty state")
    if evidence_status not in {"CONSISTENT", "MISSING", "CONFLICT", "UNSUPPORTED"}:
        raise ValueError("unsupported evidence state")
    if pda_status not in {"FORMALLY_COMPLETE", "INCOMPLETE", "VIOLATION", "CONFLICT", "UNSUPPORTED"}:
        raise ValueError("unsupported PDA state")

    disposition = "NO_RESULT"
    reason = "No synthetic score is available; missing output is never converted into a negative result."

    privacy_valid = privacy_status in {
        "PASSED",
        "CKKS_ENCRYPTED_SCORE_DECRYPTED_BY_CLIENT",
        "SYNTHETIC_CKKS_DECRYPTION_PASSED",
    }
    if model_status == "SYNTHETIC_SCORE_AVAILABLE" and score is not None:
        if not privacy_valid:
            disposition = "NO_RESULT"
            reason = "The privacy/scoring stage is not confirmed; a score cannot be used without a valid encrypted-scoring receipt."
        elif pda_status in {"VIOLATION", "CONFLICT", "UNSUPPORTED"}:
            disposition = "REVIEW_REQUIRED"
            reason = "The typed evidence-scope verifier reports a violation, conflict or unsupported event."
        elif uncertainty in {"HIGH", "UNAVAILABLE"} or DEMO_LOW_THRESHOLD < float(score) < DEMO_HIGH_THRESHOLD:
            disposition = "ABSTAIN_REVIEW"
            reason = "The synthetic score is uncertain or near the illustrative decision boundary."
        elif pda_status != "FORMALLY_COMPLETE":
            disposition = "REVIEW_REQUIRED"
            reason = "The typed evidence-scope verifier is incomplete."
        elif evidence_status in {"CONFLICT", "MISSING", "UNSUPPORTED"}:
            disposition = "CONFLICT_REVIEW" if evidence_status == "CONFLICT" else "INSUFFICIENT_EVIDENCE_REVIEW"
            reason = "The synthetic model channel cannot override missing, conflicting or unsupported evidence."
        elif float(score) >= DEMO_HIGH_THRESHOLD:
            disposition = "DEMO_SUPPORTED_SIGNAL"
            reason = "Illustrative synthetic score and generic provenance evidence agree under the demo policy."
        elif float(score) <= DEMO_LOW_THRESHOLD:
            disposition = "DEMO_LOW_SIGNAL"
            reason = "Illustrative synthetic score is low and the generic provenance evidence is consistent; this is not a biological negative."
        else:
            disposition = "ABSTAIN_REVIEW"
            reason = "No rule supports an automatic disposition for this synthetic score."

    return {
        "schema_version": "helixguard-neuro-symbolic-reconciliation-demo-v1",
        "data_classification": "SYNTHETIC_TEST_DATA",
        "model": {
            "status": model_status,
            "score": None if score is None else float(score),
            "score_semantics": "ILLUSTRATIVE_SYNTHETIC_SCORE_NOT_A_BIOLOGICAL_PROBABILITY",
            "uncertainty": uncertainty,
        },
        "evidence": {"status": evidence_status, "domain": "GENERIC_FICTIONAL_PROVENANCE"},
        "pda": {"status": pda_status, "grammar_domain": "GENERIC_FICTIONAL_PROVENANCE"},
        "privacy": {"status": privacy_status},
        "disposition": disposition,
        "reason": reason,
        "thresholds": {
            "high": DEMO_HIGH_THRESHOLD,
            "low": DEMO_LOW_THRESHOLD,
            "status": "ILLUSTRATIVE_SYNTHETIC_ONLY_NOT_CALIBRATED",
        },
        "limitations": [
            "No biological sequence, embedding or biological label is used.",
            "The vector and linear-head weights are deterministic synthetic numbers, not a trained model.",
            "The generic PDA is not a mechanism-specific biological verifier.",
            "This demonstration is not a pathogen prediction, clinical result or evidence of biological performance.",
        ],
    }
