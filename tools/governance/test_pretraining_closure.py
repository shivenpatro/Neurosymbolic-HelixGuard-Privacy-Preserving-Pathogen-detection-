"""Focused metadata-only tests for the pre-training closure implementation."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import pretraining_closure as closure  # noqa: E402
import readiness_report as readiness  # noqa: E402


class PretrainingClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outputs = closure.build()

    def test_reconciliation_and_review_counts(self) -> None:
        summary = json.loads(self.outputs[closure.REPORT_OUT / "metadata_reconciliation_summary.json"])
        self.assertEqual(summary["counts"]["matched_exact_accession_version"], 1000)
        self.assertEqual(summary["counts"]["unmatched"], 0)
        self.assertEqual(summary["counts"]["duplicate_or_nonunit"], 0)
        self.assertEqual(summary["counts"]["review_queue"], 148)
        self.assertEqual(summary["counts"]["current_accession_version_differences"], 12)
        self.assertEqual(summary["counts"]["cross_split_biosample_groups"], 0)
        self.assertEqual(summary["counts"]["cross_split_bioproject_groups"], 32)
        self.assertEqual(set(summary["known_taxonomy_intersections"]), {"195", "33038", "40324", "550", "61645"})

    def test_outputs_are_deterministic(self) -> None:
        second = closure.build()
        self.assertEqual(set(self.outputs), set(second))
        for path in self.outputs:
            self.assertEqual(self.outputs[path], second[path], str(path))

    def test_manifest_and_source_governance_remain_unmodified(self) -> None:
        self.assertEqual(closure.digest(closure.MANIFEST), closure.MANIFEST_SHA256)
        manifest = closure.read_csv(closure.MANIFEST)
        self.assertEqual(Counter(row["proposed_split"] for row in manifest), {"train": 600, "validation": 200, "test": 200})
        ledger = closure.read_csv(closure.LEDGER)
        self.assertEqual(sum(row["eligibility_status"] == "ELIGIBLE" for row in ledger), 0)
        self.assertEqual(sum(row["eligibility_status"] == "QUARANTINED" for row in ledger), 1)
        self.assertEqual(sum(row["provenance_status"] == "NOT_VERIFIED" for row in ledger), 999)
        self.assertEqual(sum(row["provenance_status"] == "REVIEW_REQUIRED" for row in ledger), 1)

    def test_human_decisions_are_blank_and_fail_closed(self) -> None:
        queue_path = closure.OUT / "metadata_review_queue.csv"
        with queue_path.open("r", encoding="utf-8", newline="") as handle:
            queue = list(csv.DictReader(handle))
        self.assertEqual(len(queue), 148)
        self.assertTrue(all(row["review_state"] == "REVIEW_REQUIRED" for row in queue))
        self.assertNotIn("decision_status", queue[0])
        self.assertEqual(closure.read_csv(closure.DECISIONS), [])
        custody = json.loads((closure.OUT / "sealed_test/custody_status.json").read_text(encoding="utf-8"))
        self.assertEqual(custody["evaluation_custodian"], "NOT_APPOINTED")
        self.assertEqual(custody["owner_authorization"], "NOT_AVAILABLE")
        self.assertFalse(custody["test_outcomes_accessed"])

    @staticmethod
    def completed_decision(review_type: str, subject_id: str, evidence_fingerprint: str) -> dict[str, str]:
        row = closure.empty_decision(review_type, subject_id)
        row.update({
            "decision_id": "SYNTHETIC-DECISION-EVENT-001",
            "decision_status": "APPROVED",
            "reviewer": "SYNTHETIC_REVIEWER",
            "reviewer_role": "SYNTHETIC_ADMINISTRATIVE_REVIEWER",
            "rationale": "Synthetic administrative fixture decision.",
            "evidence_reference": "SYNTHETIC_FIXTURE_EVIDENCE",
            "decision_reference": "SYNTHETIC-DECISION-001",
            "decision_timestamp": "2026-11-07T00:00:00Z",
            "evidence_fingerprint": evidence_fingerprint,
        })
        return row

    def test_decision_survives_multiple_regenerations_without_duplication(self) -> None:
        evidence = {("METADATA_ACCESSION", "DEMO.1"): "a" * 64}
        source = self.completed_decision("METADATA_ACCESSION", "DEMO.1", "a" * 64)
        first, first_history = closure.reconcile_decisions([source], [], evidence)
        second, second_history = closure.reconcile_decisions(first, first_history, evidence)
        third, third_history = closure.reconcile_decisions(second, second_history, evidence)
        self.assertEqual(first, second)
        self.assertEqual(second, third)
        self.assertEqual(len(first_history), 1)
        self.assertEqual(len(second_history), 1)
        self.assertEqual(len(third_history), 1)
        self.assertEqual(third[0]["reviewer"], "SYNTHETIC_REVIEWER")

    def test_superseded_decisions_remain_traceable_and_evidence_change_flags_reassessment(self) -> None:
        evidence = {("METADATA_ACCESSION", "DEMO.1"): "a" * 64}
        original = self.completed_decision("METADATA_ACCESSION", "DEMO.1", "a" * 64)
        current, history = closure.reconcile_decisions([original], [], evidence)
        replacement = dict(current[0])
        replacement.update({
            "decision_id": "SYNTHETIC-DECISION-EVENT-002",
            "previous_decision_id": "SYNTHETIC-DECISION-EVENT-001",
            "decision_status": "REJECTED",
            "rationale": "Replacement synthetic rationale.",
            "decision_reference": "SYNTHETIC-DECISION-002",
            "decision_timestamp": "2026-11-07T01:00:00Z",
        })
        replaced, history = closure.reconcile_decisions([replacement], history, evidence)
        self.assertEqual(len(history), 2)
        captured = [json.loads(row["captured_record_json"]) for row in history]
        self.assertEqual({row["decision_reference"] for row in captured}, {"SYNTHETIC-DECISION-001", "SYNTHETIC-DECISION-002"})
        changed_evidence = {("METADATA_ACCESSION", "DEMO.1"): "b" * 64}
        reassessed, history = closure.reconcile_decisions(replaced, history, changed_evidence)
        self.assertEqual(reassessed[0]["reassessment_required"], "TRUE")
        self.assertEqual(reassessed[0]["decision_reference"], "SYNTHETIC-DECISION-002")
        self.assertGreaterEqual(len(history), 2)

    def test_invalid_or_duplicate_decisions_are_rejected(self) -> None:
        evidence = {("METADATA_ACCESSION", "DEMO.1"): "a" * 64}
        incomplete = closure.empty_decision("METADATA_ACCESSION", "DEMO.1")
        incomplete["decision_id"] = "SYNTHETIC-INCOMPLETE-EVENT-001"
        incomplete["decision_status"] = "APPROVED"
        with self.assertRaisesRegex(closure.ClosureError, "incomplete completed decision"):
            closure.reconcile_decisions([incomplete], [], evidence)
        valid = self.completed_decision("METADATA_ACCESSION", "DEMO.1", "a" * 64)
        with self.assertRaisesRegex(closure.ClosureError, "duplicate review decision"):
            closure.reconcile_decisions([valid, dict(valid)], [], evidence)

    def test_readiness_counts_synthetic_decisions_and_keeps_feature_approval_separate(self) -> None:
        queue = closure.read_csv(closure.OUT / "metadata_review_queue.csv")
        feature = closure.read_csv(closure.OUT / "feature_contract_expert_review_packet.csv")
        metadata_decision = self.completed_decision(
            "METADATA_ACCESSION",
            queue[0]["requested_accession_version"],
            queue[0]["observation_fingerprint"],
        )
        feature_decision = closure.empty_decision("FEATURE_CONTRACT", feature[0]["requirement_id"])
        feature_decision.update({
            "decision_id": "SYNTHETIC-FEATURE-EVENT-001",
            "specialist_recommendation_status": "RECOMMENDED",
            "specialist_reviewer": "SYNTHETIC_SPECIALIST",
            "specialist_role": "SYNTHETIC_ML_REVIEWER",
            "specialist_rationale": "Synthetic recommendation only.",
            "specialist_evidence_reference": "SYNTHETIC_FEATURE_EVIDENCE",
            "specialist_decision_reference": "SYNTHETIC-FC-001",
            "specialist_decision_timestamp": "2026-11-07T00:00:00Z",
            "evidence_fingerprint": feature[0]["observation_fingerprint"],
        })
        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_ADMIN_DECISIONS_") as directory:
            decision_path = Path(directory) / "review_decisions.csv"
            decision_path.write_bytes(closure.csv_bytes([metadata_decision, feature_decision], closure.DECISION_FIELDS))
            base = readiness.validate_governance(
                readiness.DEFAULTS["manifest"], readiness.DEFAULTS["ledger"],
                readiness.DEFAULTS["acquisition"], readiness.DEFAULTS["provenance"],
                readiness.DEFAULTS["leakage"], readiness.DEFAULTS["feature"],
                readiness.DEFAULTS["custody"],
            )
            integrated = readiness.integrate_pretraining_evidence(
                base,
                readiness.DEFAULTS["pretraining_summary"],
                readiness.DEFAULTS["pretraining_queue"],
                readiness.DEFAULTS["pretraining_bioproject"],
                readiness.DEFAULTS["pretraining_provenance"],
                readiness.DEFAULTS["pretraining_terms"],
                readiness.DEFAULTS["pretraining_relationships"],
                readiness.DEFAULTS["pretraining_feature"],
                readiness.DEFAULTS["pretraining_custody"],
                readiness.DEFAULTS["pretraining_evaluation"],
                decision_path,
            )
        workflows = integrated["review_workflows"]
        self.assertEqual(workflows["metadata_decisions_completed"], 1)
        self.assertEqual(workflows["metadata_decisions_pending"], 147)
        self.assertEqual(workflows["feature_specialist_decisions_completed"], 1)
        self.assertEqual(workflows["feature_owner_decisions_completed"], 0)
        self.assertEqual(workflows["feature_owner_decisions_pending"], 6)
        self.assertEqual(integrated["pretraining_outcome"], "PRETRAINING_READINESS_BLOCKED")

    def test_readiness_rejects_decision_for_unknown_stable_subject(self) -> None:
        invalid = self.completed_decision("METADATA_ACCESSION", "UNKNOWN.1", "a" * 64)
        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_INVALID_DECISION_") as directory:
            decision_path = Path(directory) / "review_decisions.csv"
            decision_path.write_bytes(closure.csv_bytes([invalid], closure.DECISION_FIELDS))
            base = readiness.validate_governance(
                readiness.DEFAULTS["manifest"], readiness.DEFAULTS["ledger"],
                readiness.DEFAULTS["acquisition"], readiness.DEFAULTS["provenance"],
                readiness.DEFAULTS["leakage"], readiness.DEFAULTS["feature"],
                readiness.DEFAULTS["custody"],
            )
            with self.assertRaisesRegex(readiness.GovernanceError, "unknown stable subject"):
                readiness.integrate_pretraining_evidence(
                    base,
                    readiness.DEFAULTS["pretraining_summary"],
                    readiness.DEFAULTS["pretraining_queue"],
                    readiness.DEFAULTS["pretraining_bioproject"],
                    readiness.DEFAULTS["pretraining_provenance"],
                    readiness.DEFAULTS["pretraining_terms"],
                    readiness.DEFAULTS["pretraining_relationships"],
                    readiness.DEFAULTS["pretraining_feature"],
                    readiness.DEFAULTS["pretraining_custody"],
                    readiness.DEFAULTS["pretraining_evaluation"],
                    decision_path,
                )

    def test_integrated_readiness_is_blocked(self) -> None:
        base = readiness.validate_governance(
            readiness.DEFAULTS["manifest"], readiness.DEFAULTS["ledger"],
            readiness.DEFAULTS["acquisition"], readiness.DEFAULTS["provenance"],
            readiness.DEFAULTS["leakage"], readiness.DEFAULTS["feature"],
            readiness.DEFAULTS["custody"],
        )
        integrated = readiness.integrate_pretraining_evidence(
            base,
            readiness.DEFAULTS["pretraining_summary"],
            readiness.DEFAULTS["pretraining_queue"],
            readiness.DEFAULTS["pretraining_bioproject"],
            readiness.DEFAULTS["pretraining_provenance"],
            readiness.DEFAULTS["pretraining_terms"],
            readiness.DEFAULTS["pretraining_relationships"],
            readiness.DEFAULTS["pretraining_feature"],
            readiness.DEFAULTS["pretraining_custody"],
            readiness.DEFAULTS["pretraining_evaluation"],
            readiness.DEFAULTS["pretraining_decisions"],
        )
        self.assertEqual(integrated["pretraining_outcome"], "PRETRAINING_READINESS_BLOCKED")
        self.assertEqual(integrated["classifier_status"], "CLASSIFIER_NOT_TRAINED")
        self.assertEqual(integrated["biological_result_status"], "BIOLOGICAL_RESULT_NO_RESULT")
        self.assertEqual(len(integrated["blocker_register"]), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
