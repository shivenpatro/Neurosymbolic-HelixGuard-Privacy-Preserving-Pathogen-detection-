"""Synthetic non-biological tests for the future model-service boundary."""

from __future__ import annotations

import math
import sys
import unittest
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.model_interface.contracts import (  # noqa: E402
    ContractError,
    SCHEMA_VERSION,
    biological_result_envelope,
    no_result_envelope,
    validate_baseline_identity,
    validate_request,
    validate_response,
)


class ModelInterfaceContractTests(unittest.TestCase):
    def request(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "request_id": "SYNTHETIC-REQUEST-001",
            "data_classification": "SYNTHETIC_NON_BIOLOGICAL_TEST_DATA",
            "representation": [0.0] * 768,
            "record_reference": None,
            "component_reference": "SYNTHETIC-CONTRACT-CHECK",
        }

    def test_exact_768_dimension_is_accepted(self) -> None:
        validate_request(self.request())

    def test_wrong_dimension_and_nonfinite_values_are_rejected(self) -> None:
        short = self.request()
        short["representation"] = [0.0] * 767
        with self.assertRaisesRegex(ContractError, "exactly 768"):
            validate_request(short)
        invalid = self.request()
        invalid["representation"][4] = math.nan
        with self.assertRaisesRegex(ContractError, "non-finite"):
            validate_request(invalid)

    def test_biological_payload_fields_are_rejected(self) -> None:
        request = self.request()
        request["sequence"] = "ACGT"
        with self.assertRaisesRegex(ContractError, "forbidden biological field"):
            validate_request(request)

    def test_pinned_biological_representation_is_accepted_without_raw_dna(self) -> None:
        request = self.request()
        request.update({
            "request_id": "BIOLOGICAL-REQUEST-001",
            "data_classification": "BIOLOGICAL_DNABERT_S_REPRESENTATION",
            "record_reference": {
                "accession": "GCF_002242285.1",
                "split": "train",
                "sequence_sha256": "a" * 64,
                "feature_bundle_sha256": "b" * 64,
            },
            "component_reference": "capstone-dnabert-s-logistic-v1",
        })
        validate_request(request)
        request["record_reference"]["split"] = "test"
        with self.assertRaisesRegex(ContractError, "development records only"):
            validate_request(request)

    def test_biological_result_preserves_review_and_training_member_limit(self) -> None:
        response = biological_result_envelope(
            request_id="BIOLOGICAL-REQUEST-001",
            accession="GCF_002242285.1",
            split="train",
            score=0.91,
            threshold=0.60,
            head_sha256="a" * 64,
            sequence_sha256="b" * 64,
            evidence_references=["data/evidence/bundles/example.json"],
            run_reference="data/reports/example.json",
        )
        self.assertEqual(response["result_status"], "AVAILABLE")
        self.assertEqual(response["review_status"], "REVIEW_REQUIRED")
        self.assertTrue(response["record_reference"]["training_member"])
        self.assertEqual(response["output"]["decision"], "PATHOGEN_CAPACITY_HUMAN_CONTEXT")

    def test_untrained_model_has_explicit_no_result(self) -> None:
        response = no_result_envelope("SYNTHETIC-REQUEST-001")
        self.assertEqual(response["model_status"], "UNTRAINED")
        self.assertEqual(response["result_status"], "UNAVAILABLE")
        self.assertIsNone(response["output"])

    def test_no_result_cannot_become_negative_prediction(self) -> None:
        response = no_result_envelope("SYNTHETIC-REQUEST-001")
        response["output"] = {
            "score": 0.0,
            "score_semantics": "invalid placeholder",
            "decision": "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT",
            "threshold_reference": "invalid",
        }
        with self.assertRaisesRegex(ContractError, "cannot carry output"):
            validate_response(response)

    def test_missing_artifact_and_revision_mismatch_fail_closed(self) -> None:
        response = no_result_envelope("SYNTHETIC-REQUEST-001")
        response["component_identity"]["encoder_revision"] = "floating-main"
        with self.assertRaisesRegex(ContractError, "encoder revision"):
            validate_response(response)
        missing = no_result_envelope("SYNTHETIC-REQUEST-001")
        del missing["component_identity"]["environment_reference"]
        with self.assertRaisesRegex(ContractError, "missing fields"):
            validate_response(missing)

    def test_malformed_available_output_is_rejected(self) -> None:
        response = no_result_envelope("SYNTHETIC-REQUEST-001")
        response["model_status"] = "VALIDATED"
        response["result_status"] = "AVAILABLE"
        response["component_identity"].update({
            "classifier_status": "VALIDATED",
            "classifier_artifact_id": "SYNTHETIC-ARTIFACT",
            "classifier_artifact_sha256": "a" * 64,
            "feature_contract_reference": "SYNTHETIC-FEATURE-CONTRACT",
            "eligibility_ledger_reference": "SYNTHETIC-LEDGER",
            "experiment_reference": "SYNTHETIC-EXPERIMENT",
            "protocol_reference": "SYNTHETIC-PROTOCOL",
        })
        response["output"] = {"score": "not-numeric", "decision": "UNKNOWN"}
        response["evidence_completeness"] = "COMPLETE_FOR_VALIDATION"
        with self.assertRaises(ContractError):
            validate_response(response)

    def test_service_error_carries_no_output(self) -> None:
        response = no_result_envelope("SYNTHETIC-REQUEST-001", "MODEL_ARTIFACT_UNAVAILABLE")
        response["model_status"] = "ERROR"
        response["component_identity"]["classifier_status"] = "ERROR"
        response["result_status"] = "ERROR"
        validate_response(response)
        self.assertIsNone(response["output"])

    def test_untrained_kmer_baseline_contract_is_explicit(self) -> None:
        baseline = {
            "baseline_family": "KMER_LINEAR_BASELINE",
            "status": "UNTRAINED",
            "configuration_reference": None,
            "artifact_id": None,
            "artifact_sha256": None,
            "dataset_reference": None,
            "eligibility_ledger_reference": None,
            "protocol_reference": None,
        }
        validate_baseline_identity(baseline)
        baseline["baseline_family"] = "UNAPPROVED_BASELINE"
        with self.assertRaisesRegex(ContractError, "unsupported baseline"):
            validate_baseline_identity(baseline)


if __name__ == "__main__":
    unittest.main(verbosity=2)
