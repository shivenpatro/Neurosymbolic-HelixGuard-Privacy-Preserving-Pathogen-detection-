"""Run an integrated, synthetic-only HelixGuard architecture demonstration."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from helixguard.evidence.pushdown import PushdownVerifier  # noqa: E402
from helixguard.evidence.reconcile import reconcile  # noqa: E402
from helixguard.privacy.ckks_server import SyntheticLinearHead  # noqa: E402
from helixguard.privacy.synthetic_demo import execute_local_roundtrip  # noqa: E402


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _valid_provenance_events() -> list[dict[str, Any]]:
    return [
        {"event_type": "OPEN_SCOPE", "scope_type": "package", "scope_id": "DEMO-PKG-001", "parent_scope_id": None},
        {"event_type": "OPEN_SCOPE", "scope_type": "source", "scope_id": "DEMO-SRC-001", "parent_scope_id": "DEMO-PKG-001"},
        {"event_type": "OPEN_SCOPE", "scope_type": "claim", "scope_id": "DEMO-CLAIM-001", "parent_scope_id": "DEMO-SRC-001"},
        {
            "event_type": "ATTACH_EVIDENCE",
            "evidence_id": "DEMO-EVIDENCE-001",
            "claim_scope_id": "DEMO-CLAIM-001",
            "source_scope_id": "DEMO-SRC-001",
            "source_reference": "synthetic://fictional-source/document-001",
            "content_sha256": _sha256("fictional non-biological source text"),
        },
        {"event_type": "CLOSE_SCOPE", "scope_id": "DEMO-CLAIM-001"},
        {"event_type": "CLOSE_SCOPE", "scope_id": "DEMO-SRC-001"},
        {"event_type": "CLOSE_SCOPE", "scope_id": "DEMO-PKG-001"},
    ]


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def build_demo() -> dict[str, Any]:
    head = SyntheticLinearHead.create()
    vector = [0.20 if weight >= 0 else -0.20 for weight in head.weights]
    ckks = execute_local_roundtrip(vector)
    score = _sigmoid(float(ckks["decrypted_score"]))

    pda = PushdownVerifier().verify(_valid_provenance_events())
    invalid_pda = PushdownVerifier().verify([
        {"event_type": "OPEN_SCOPE", "scope_type": "package", "scope_id": "BAD-PKG", "parent_scope_id": None},
        {"event_type": "CLOSE_SCOPE", "scope_id": "MISMATCHED-PKG"},
    ])

    privacy = "CKKS_ENCRYPTED_SCORE_DECRYPTED_BY_CLIENT"
    cases = [
        {
            "case_id": "DEMO-AGREEMENT",
            **reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=score, uncertainty="LOW",
                        evidence_status="CONSISTENT", pda_status=pda.status, privacy_status=privacy),
        },
        {
            "case_id": "DEMO-EVIDENCE-CONFLICT",
            **reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=score, uncertainty="LOW",
                        evidence_status="CONFLICT", pda_status=pda.status, privacy_status=privacy),
        },
        {
            "case_id": "DEMO-PDA-VIOLATION",
            **reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=score, uncertainty="LOW",
                        evidence_status="CONSISTENT", pda_status=invalid_pda.status, privacy_status=privacy),
        },
        {
            "case_id": "DEMO-UNCERTAINTY",
            **reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.50, uncertainty="HIGH",
                        evidence_status="CONSISTENT", pda_status=pda.status, privacy_status=privacy),
        },
        {
            "case_id": "DEMO-MODEL-UNAVAILABLE",
            **reconcile(model_status="MODEL_UNAVAILABLE", score=None, uncertainty="UNAVAILABLE",
                        evidence_status="CONSISTENT", pda_status=pda.status, privacy_status="NOT_RUN"),
        },
    ]

    return {
        "schema_version": "helixguard-integrated-synthetic-demo-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "title": "HelixGuard integrated synthetic vertical slice",
        "data_classification": "SYNTHETIC_TEST_DATA",
        "notice": (
            "Synthetic architecture demonstration only. No DNA/FASTA, biological embedding, "
            "biological label, trained biological model, pathogenicity rule or prediction is used."
        ),
        "pipeline": [
            {"stage": 1, "component": "Local representation", "status": "SYNTHETIC_768D_VECTOR", "detail": "Deterministic fictional numeric vector; not DNABERT-S output."},
            {"stage": 2, "component": "CKKS client", "status": "ENCRYPTED", "detail": "Client-generated secret key remains client-side."},
            {"stage": 3, "component": "Remote linear scoring", "status": "ENCRYPTED_EVALUATION_PASSED", "detail": "Separate local server process evaluates encrypted vector against a fictional plaintext linear head."},
            {"stage": 4, "component": "Client decryption", "status": "DECRYPTED_SYNTHETIC_SCORE", "detail": "Client validates response identity and decrypts one scalar."},
            {"stage": 5, "component": "Typed evidence", "status": "GENERIC_PROVENANCE_EVENTS", "detail": "Fictional package/source/claim/evidence relationship."},
            {"stage": 6, "component": "Pushdown verifier", "status": pda.status, "detail": "Generic nested-scope and source-binding grammar; not a biological PDA rule pack."},
            {"stage": 7, "component": "Neuro-symbolic reconciliation", "status": "FIVE_POLICY_CASES", "detail": "Agreement, evidence conflict, invalid stack, uncertainty and missing-model paths."},
        ],
        "synthetic_representation": {
            "dimension": 768,
            "origin": "DETERMINISTIC_SYNTHETIC_NUMBERS",
            "encoder": "NOT_USED",
            "head_version": head.version,
            "head_status": "FICTIONAL_FIXED_WEIGHTS_NOT_TRAINED",
        },
        "ckks": {
            "status": "PASSED_SYNTHETIC_ONLY",
            "library": "TenSEAL 0.3.18",
            "scheme": "CKKS",
            "operation": "ENCRYPTED_768_VECTOR_DOT_FICTIONAL_PLAINTEXT_WEIGHTS_PLUS_BIAS",
            "decrypted_score": ckks["decrypted_score"],
            "plaintext_reference": ckks["plaintext_reference"],
            "absolute_error": ckks["absolute_error"],
            "encryption_ms": ckks["encryption_ms"],
            "encrypted_evaluation_ms": ckks["encrypted_evaluation_ms"],
            "decryption_ms": ckks["decryption_ms"],
            "end_to_end_loopback_ms": ckks["end_to_end_loopback_ms"],
            "public_context_bytes": ckks["public_context_bytes"],
            "ciphertext_vector_bytes": ckks["ciphertext_vector_bytes"],
            "encrypted_response_bytes": ckks["encrypted_response_bytes"],
            "server_context_has_secret_key": ckks["server_context_has_secret_key"],
            "server_decryption_attempt": ckks["server_decryption_attempt"],
        },
        "generic_provenance_pda": pda.to_dict(),
        "invalid_pda_negative_control": invalid_pda.to_dict(),
        "reconciliation_cases": cases,
        "actual_biological_project_state": {
            "classifier_status": "CLASSIFIER_NOT_TRAINED",
            "biological_model_integration": "NOT_IMPLEMENTED",
            "biological_evaluation": "NOT_AVAILABLE",
            "biological_result": "BIOLOGICAL_RESULT_NO_RESULT",
            "reason": "No biological sequence or embedding is processed by this synthetic-only demonstration.",
        },
        "limitations": [
            "The synthetic vector is not a biological representation or trained encoder output.",
            "The fictional linear head is fixed synthetic arithmetic, not a fitted classifier.",
            "The provenance PDA is generic and does not implement mechanism-specific biological constraints.",
            "CKKS is demonstrated on a local loopback process boundary without TLS or authentication.",
            "The synthetic score transform and thresholds are illustrative and are not calibrated probabilities.",
            "No biological accuracy, generalization, pathogenicity or clinical utility claim is supported.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--receipt",
        type=Path,
        default=ROOT / "data" / "demo" / "integrated" / "synthetic_vertical_slice_receipt.json",
    )
    args = parser.parse_args()
    result = build_demo()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    args.receipt.write_text(rendered, encoding="utf-8")
    print(json.dumps({
        "status": "SYNTHETIC_VERTICAL_SLICE_PASSED",
        "receipt": str(args.receipt),
        "ckks_absolute_error": result["ckks"]["absolute_error"],
        "server_secret_key_present": result["ckks"]["server_context_has_secret_key"],
        "pda_status": result["generic_provenance_pda"]["status"],
        "reconciliation_dispositions": [
            {"case_id": row["case_id"], "disposition": row["disposition"]}
            for row in result["reconciliation_cases"]
        ],
        "biological_result": result["actual_biological_project_state"]["biological_result"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
