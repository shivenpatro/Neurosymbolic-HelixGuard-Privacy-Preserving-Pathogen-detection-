from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import VerificationResult, reconcile_biological_channels  # noqa: E402


def pda(status: str = "FORMALLY_COMPLETE") -> VerificationResult:
    return VerificationResult(
        variant="FULL_PDA", status=status, rule_id="rule", rule_version="1",
        events_processed=12, required_roles_found=("a",), required_roles_missing=(),
        maximum_stack_depth=4, trace=(), findings=(),
    )


def model(decision: str = "PATHOGEN_CAPACITY_HUMAN_CONTEXT") -> dict:
    return {
        "result_status": "AVAILABLE",
        "record_reference": {"accession": "GCF_1.1", "split": "train", "training_member": True},
        "output": {
            "score": 0.9,
            "score_semantics": "RAW_FITTED_LOGISTIC_PROBABILITY_NOT_CALIBRATED_FOR_CLINICAL_USE",
            "decision": decision,
            "threshold_reference": "validation threshold",
        },
    }


def ckks() -> dict:
    return {
        "status": "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED",
        "record": {"accession": "GCF_1.1"},
        "prediction_agreement": True,
        "server_secret_key_present": False,
        "absolute_error": 1e-6,
        "plaintext_probability": 0.9,
        "ckks_probability": 0.900001,
    }


def evidence() -> dict:
    return {
        "assembly_accession": "GCF_1.1", "annotation_release": "release",
        "source_package_sha256": "a" * 64, "selected_features": [{"gene": "x"}],
    }


class BiologicalReconciliationTests(unittest.TestCase):
    def test_concordant_channels_preserve_review_requirement(self) -> None:
        result = reconcile_biological_channels(
            model_response=model(), ckks_receipt=ckks(), pda_result=pda(),
            evidence_receipt=evidence(),
        )
        self.assertEqual(result["disposition"], "SUPPORTED_RESEARCH_SIGNAL_REVIEW_REQUIRED")
        self.assertEqual(result["neural_channel"]["calibration_status"], "NOT_YET_CALIBRATED")
        self.assertTrue(result["biological_evidence_channel"]["not_a_label"])
        self.assertFalse(result["automatic_clinical_decision"])

    def test_channel_conflict_is_not_erased(self) -> None:
        result = reconcile_biological_channels(
            model_response=model("NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"),
            ckks_receipt=ckks(), pda_result=pda(), evidence_receipt=evidence(),
        )
        self.assertEqual(result["disposition"], "NEURAL_EVIDENCE_CONFLICT_REVIEW_REQUIRED")

    def test_invalid_pda_and_failed_privacy_fail_closed(self) -> None:
        invalid = reconcile_biological_channels(
            model_response=model(), ckks_receipt=ckks(), pda_result=pda("VIOLATION"),
            evidence_receipt=evidence(),
        )
        self.assertEqual(invalid["disposition"], "BIOLOGICAL_EVIDENCE_REVIEW_REQUIRED")
        broken_ckks = ckks()
        broken_ckks["server_secret_key_present"] = True
        failed = reconcile_biological_channels(
            model_response=model(), ckks_receipt=broken_ckks, pda_result=pda(),
            evidence_receipt=evidence(),
        )
        self.assertEqual(failed["disposition"], "NO_RESULT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
