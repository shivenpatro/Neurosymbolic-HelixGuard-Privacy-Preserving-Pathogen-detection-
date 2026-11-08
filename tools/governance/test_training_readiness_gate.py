"""Tests for the evidence-driven aggregate training-readiness gate."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import training_readiness_gate as gate  # noqa: E402


class TrainingReadinessGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result, cls.register = gate.build()

    def test_gate_is_blocked_by_actual_evidence(self) -> None:
        self.assertEqual(self.result["outcome"], "TRAINING_READINESS_BLOCKED")
        self.assertEqual(self.result["readiness_classification"], "SOFTWARE_READY_BUT_DATASET_BLOCKED")
        self.assertGreater(self.result["blocking_failure_count"], 0)
        self.assertIn("TG-02", self.result["blocking_gate_ids"])
        self.assertIn("TG-05", self.result["blocking_gate_ids"])

    def test_no_training_or_test_outcome_claim(self) -> None:
        self.assertFalse(self.result["biological_training_executed"])
        self.assertFalse(self.result["sealed_test_outcomes_accessed"])
        self.assertEqual(self.result["classifier_status"], "CLASSIFIER_NOT_TRAINED")

    def test_gate_counts_match_current_evidence(self) -> None:
        counts = self.result["counts"]
        self.assertEqual((counts["proposed"], counts["acquired"], counts["outstanding"]), (1000, 20, 980))
        self.assertEqual((counts["provenance_verified"], counts["eligible"], counts["quarantined"]), (0, 0, 1))
        self.assertEqual((counts["metadata_decisions_completed"], counts["metadata_decisions_total"]), (0, 148))
        self.assertEqual((counts["feature_specialist_decisions"], counts["feature_owner_decisions"]), (0, 0))
        self.assertEqual(
            (counts["training_evaluation_requirements_approved"], counts["training_evaluation_requirements_total"]),
            (0, 7),
        )

    def test_ev01_through_ev08_are_present_and_unapproved(self) -> None:
        self.assertEqual(
            {row["Requirement_ID"] for row in self.register},
            {f"EV-{value:02d}" for value in range(1, 9)},
        )
        self.assertTrue(all(row["Current_Status"] not in {"COMPLETE", "APPROVED"} for row in self.register))

    def test_software_contracts_do_not_clear_human_gates(self) -> None:
        checks = {row["gate_id"]: row for row in self.result["gate_checks"]}
        self.assertEqual(checks["TG-07"]["status"], "PASSED")
        self.assertEqual(checks["TG-09"]["status"], "PASSED_SYNTHETIC_ONLY")
        self.assertEqual(checks["TG-03"]["status"], "FAILED")
        self.assertEqual(checks["TG-06"]["status"], "FAILED")
        self.assertFalse(checks["TG-11"]["blocks_training"])

    def test_gate_recalculates_when_development_evidence_is_complete(self) -> None:
        result, _ = self._build_with_complete_development_evidence()
        checks = {row["gate_id"]: row for row in result["gate_checks"]}
        self.assertEqual(result["outcome"], "TRAINING_READINESS_PASSED")
        self.assertEqual(result["blocking_gate_ids"], [])
        self.assertEqual(result["readiness_classification"], "TRAINING_READY_FINAL_EVALUATION_CUSTODY_PENDING")
        self.assertEqual(checks["TG-02"]["status"], "PASSED")
        self.assertEqual(checks["TG-03"]["status"], "PASSED")
        self.assertEqual(checks["TG-04"]["status"], "PASSED")
        self.assertEqual(checks["TG-05"]["status"], "PASSED")
        self.assertEqual(checks["TG-06"]["status"], "PASSED")
        self.assertEqual(checks["TG-08"]["status"], "PASSED")
        self.assertEqual(checks["TG-11"]["status"], "FAILED")
        self.assertFalse(checks["TG-11"]["blocks_training"])
        self.assertEqual(result["phase2_outcome"], "PHASE2_DATASET_FINALIZATION_BLOCKED")

    def test_feature_contract_rejection_does_not_count_as_approval(self) -> None:
        feature = self._complete_feature_rows()
        feature[0]["owner_approval_status"] = "REJECTED"
        feature[0]["final_status"] = "CLOSED_REJECTED"
        result, _ = self._build_with_synthetic_sources(feature_rows=feature)
        checks = {row["gate_id"]: row for row in result["gate_checks"]}
        self.assertEqual(checks["TG-06"]["status"], "FAILED")
        self.assertEqual(result["counts"]["feature_owner_decisions"], 5)
        self.assertEqual(result["counts"]["feature_contracts_closed"], 5)

    def test_specialist_rejection_does_not_count_as_positive_recommendation(self) -> None:
        feature = self._complete_feature_rows()
        feature[0]["specialist_recommendation_status"] = "REJECTED"
        result, _ = self._build_with_synthetic_sources(feature_rows=feature)
        checks = {row["gate_id"]: row for row in result["gate_checks"]}
        self.assertEqual(checks["TG-06"]["status"], "FAILED")
        self.assertEqual(result["counts"]["feature_specialist_decisions"], 5)

    def test_ev08_is_separate_from_pre_fitting_approval_count(self) -> None:
        result, register = self._build_with_complete_development_evidence()
        self.assertEqual(len(register), 8)
        self.assertEqual(result["counts"]["training_evaluation_requirements_approved"], 7)
        self.assertEqual(result["counts"]["training_evaluation_requirements_total"], 7)
        self.assertEqual(result["counts"]["evaluation_requirements_approved"], 7)
        self.assertEqual(result["counts"]["evaluation_requirements_total"], 8)

    def test_authorization_bound_to_stale_register_hash_does_not_pass(self) -> None:
        authorization = self._complete_authorization()
        authorization["feature_contract_register_sha256"] = "stale-feature-hash"
        result, _ = self._build_with_synthetic_sources(authorization=authorization)
        checks = {row["gate_id"]: row for row in result["gate_checks"]}
        self.assertEqual(checks["TG-12"]["status"], "FAILED")
        self.assertIn("TG-12", result["blocking_gate_ids"])

    def test_written_json_matches_current_gate(self) -> None:
        written = json.loads(gate.OUTPUT_JSON.read_text(encoding="utf-8"))
        expected = dict(self.result)
        written.pop("generated_at_utc", None)
        expected.pop("generated_at_utc", None)
        self.assertEqual(written, expected)

    def test_legacy_authorization_cannot_bypass_ledger_binding(self) -> None:
        authorization = self._complete_authorization()
        authorization.pop("eligibility_ledger_sha256")
        result, _ = self._build_with_synthetic_sources(authorization=authorization)
        self.assertIn("TG-12", result["blocking_gate_ids"])

    def test_authorization_flagged_for_reassessment_is_blocked(self) -> None:
        authorization = self._complete_authorization()
        authorization["reassessment_required"] = True
        result, _ = self._build_with_synthetic_sources(authorization=authorization)
        self.assertIn("TG-12", result["blocking_gate_ids"])

    @staticmethod
    def _complete_feature_rows() -> list[dict[str, str]]:
        return [
            {
                "requirement_id": item,
                "specialist_recommendation_status": "RECOMMENDED",
                "owner_approval_status": "APPROVED",
                "final_status": "CLOSED_APPROVED",
            }
            for item in ("FC-01", "FC-04", "FC-05", "FC-06", "FC-07", "FC-09")
        ]

    @staticmethod
    def _complete_evaluation_rows() -> list[dict[str, str]]:
        rows = []
        for index in range(1, 9):
            rows.append({
                "requirement_id": f"EV-{index:02d}",
                "requirement": f"Requirement {index}",
                "status": "COMPLETE" if index <= 7 else "NOT_APPOINTED",
                "blocks_training": "TRUE" if index <= 7 else "FALSE",
                "evidence_reference": f"evidence/EV-{index:02d}",
                "required_action": "" if index <= 7 else "Appoint the sealed-test custodian.",
            })
        return rows

    @staticmethod
    def _complete_authorization() -> dict[str, str]:
        return {
            "authorization_status": "AUTHORIZED",
            "project_owner": "Test Owner",
            "authorization_reference": "TEST-AUTH-001",
            "authorized_at_utc": "2026-11-08T00:00:00Z",
            "manifest_sha256": gate.MANIFEST_SHA256,
            "feature_contract_register_sha256": "feature-digest",
            "evaluation_protocol_tracker_sha256": "evaluation-digest",
            "eligibility_ledger_sha256": "ledger-digest",
            "approved_protocol_sha256": "protocol-digest",
            "reassessment_required": False,
        }

    def _build_with_complete_development_evidence(self):
        return self._build_with_synthetic_sources()

    def _build_with_synthetic_sources(self, feature_rows=None, authorization=None):
        feature_rows = feature_rows if feature_rows is not None else self._complete_feature_rows()
        evaluation_rows = self._complete_evaluation_rows()
        phase2 = {
            "outcome": "PHASE2_DATASET_FINALIZATION_BLOCKED",
            "manifest": {
                "sha256": gate.MANIFEST_SHA256,
                "unchanged": True,
                "records": 1000,
                "splits": {"train": 600, "validation": 200, "test": 200},
            },
            "counts": {
                "proposed": 1000,
                "acquired": 800,
                "outstanding": 200,
                "provenance_verified": 800,
                "eligible": 800,
                "quarantined": 0,
            },
            "partitions": {
                "train": {"proposed": 600, "acquired": 600, "provenance_verified": 600, "eligible": 600},
                "validation": {"proposed": 200, "acquired": 200, "provenance_verified": 200, "eligible": 200},
                "test": {"proposed": 200, "acquired": 0, "provenance_verified": 0, "eligible": 0},
            },
            "metadata_review_workflow": {
                "completed": 148, "total": 148, "pending": 0, "requiring_additional_evidence": 0,
            },
        }
        pretraining = {"input_evidence": {"manifest_sha256": gate.MANIFEST_SHA256}}
        privacy = {
            "encrypted_computation_passed": True,
            "server_secret_key_present": False,
            "biological_classifier_integration_status": "BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED",
        }
        custody = {
            "custody_status": "PROPOSED_NOT_CUSTODY_VERIFIED",
            "evaluation_custodian": "NOT_APPOINTED",
            "owner_authorization": "NOT_AVAILABLE",
            "test_outcomes_accessed": False,
        }
        authorization = authorization if authorization is not None else self._complete_authorization()

        def read_json_mock(path):
            return {
                gate.PHASE2: phase2,
                gate.PRETRAINING: pretraining,
                gate.PRIVACY: privacy,
                gate.CUSTODY: custody,
                gate.TRAINING_AUTHORIZATION: authorization,
            }[path]

        def read_csv_mock(path):
            return {
                gate.FEATURE: feature_rows,
                gate.EVALUATION: evaluation_rows,
            }[path]

        def digest_mock(path):
            return {
                gate.MANIFEST: gate.MANIFEST_SHA256,
                gate.FEATURE: "feature-digest",
                gate.EVALUATION: "evaluation-digest",
                gate.ELIGIBILITY_LEDGER: "ledger-digest",
                gate.FROZEN_PROTOCOL: "protocol-digest",
            }[path]

        with (
            patch.object(gate, "read_json", side_effect=read_json_mock),
            patch.object(gate, "read_csv", side_effect=read_csv_mock),
            patch.object(gate, "digest", side_effect=digest_mock),
            patch.object(Path, "is_file", return_value=True),
        ):
            return gate.build()


if __name__ == "__main__":
    unittest.main(verbosity=2)
