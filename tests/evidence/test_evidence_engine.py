"""Focused synthetic tests for the Phase 3F administrative evidence engine."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from helixguard.evidence.audit import AuditIntegrityError, AuditTrail  # noqa: E402
from helixguard.evidence.governance import governance_summary  # noqa: E402
from helixguard.evidence.models import ReviewContext  # noqa: E402
from helixguard.evidence.schema import ReviewState  # noqa: E402
from helixguard.evidence.state_machine import StateMachine, TransitionError  # noqa: E402
from helixguard.evidence.validator import EvidenceValidator  # noqa: E402


FIXTURES = ROOT / "data/demo/evidence/synthetic_evidence_fixtures.json"


def load_contexts() -> dict[str, ReviewContext]:
    payload = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return {row["fixture_id"]: ReviewContext.from_dict(row) for row in payload["fixtures"]}


def transition(sequence: int, previous: ReviewState, new: ReviewState, explicit: bool = False):
    return StateMachine().transition(
        sequence_number=sequence,
        subject_reference="DEMO-SUBJECT-AUDIT",
        previous_state=previous,
        new_state=new,
        triggering_event="DEMO_EVENT",
        evidence_reference="DEMO-EVIDENCE-001",
        actor_reference="DEMO-REVIEWER-ROLE",
        timestamp=f"2026-11-07T12:{sequence:02d}:00+00:00",
        reason="Synthetic transition used in a focused unit test.",
        rule_id="FSM-001",
        data_classification="DEMONSTRATION DATA",
        explicit_approval=explicit,
    )


class EvidenceEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contexts = load_contexts()
        cls.validator = EvidenceValidator()

    def test_valid_transition_requires_full_record(self) -> None:
        record = transition(1, ReviewState.DRAFT, ReviewState.EVIDENCE_PENDING)
        self.assertEqual(record.new_state, ReviewState.EVIDENCE_PENDING)

    def test_invalid_transition_is_rejected(self) -> None:
        with self.assertRaisesRegex(TransitionError, "FSM-001"):
            transition(1, ReviewState.DRAFT, ReviewState.APPROVED_FOR_STATED_SCOPE, explicit=True)

    def test_approval_requires_explicit_record(self) -> None:
        with self.assertRaisesRegex(TransitionError, "FSM-005"):
            transition(
                1,
                ReviewState.APPROVAL_PENDING,
                ReviewState.APPROVED_FOR_STATED_SCOPE,
                explicit=False,
            )

    def test_complete_administrative_fixture_is_consistent(self) -> None:
        result = self.validator.validate(self.contexts["DEMO-COMPLETE-001"])
        self.assertTrue(result.consistent)
        self.assertEqual(result.categories, ("CONSISTENT",))

    def test_missing_evidence_fails_closed(self) -> None:
        result = self.validator.validate(self.contexts["DEMO-MISSING-PROVENANCE-002"])
        self.assertIn("INCOMPLETE", result.categories)
        self.assertTrue(any(f.rule_id == "ADM-004A" for f in result.findings))
        self.assertFalse(result.consistent)

    def test_approval_pending_is_not_auto_approved(self) -> None:
        result = self.validator.validate(self.contexts["DEMO-APPROVAL-PENDING-005"])
        self.assertIn("APPROVAL_MISSING", result.categories)
        self.assertTrue(any(f.rule_id == "ADM-006A" for f in result.findings))

    def test_conflicting_evidence_and_no_result_rule(self) -> None:
        result = self.validator.validate(self.contexts["DEMO-CONFLICT-003"])
        self.assertIn("CONFLICTING_EVIDENCE", result.categories)
        self.assertTrue(any(f.rule_id == "ADM-008" for f in result.findings))
        self.assertTrue(any(f.rule_id == "ADM-009" for f in result.findings))

    def test_quarantine_is_visible_and_not_approved(self) -> None:
        result = self.validator.validate(self.contexts["DEMO-QUARANTINED-004"])
        self.assertIn("QUARANTINED", result.categories)
        self.assertNotEqual(
            self.contexts["DEMO-QUARANTINED-004"].current_state,
            ReviewState.APPROVED_FOR_STATED_SCOPE,
        )

    def test_missing_model_output_cannot_be_negative(self) -> None:
        base = self.contexts["DEMO-APPROVAL-PENDING-005"]
        result = self.validator.validate(replace(base, interpreted_result="NEGATIVE"))
        self.assertIn("CONFLICTING_EVIDENCE", result.categories)
        self.assertTrue(any(f.rule_id == "ADM-009" for f in result.findings))

    def test_append_only_history_and_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trail = AuditTrail(Path(directory) / "history.jsonl")
            first = transition(1, ReviewState.DRAFT, ReviewState.EVIDENCE_PENDING)
            second = transition(2, ReviewState.EVIDENCE_PENDING, ReviewState.PROVENANCE_REVIEW)
            trail.append(first)
            trail.append(second)
            self.assertEqual(len(trail.read()), 2)
            with self.assertRaises(AuditIntegrityError):
                trail.append(replace(second, sequence_number=3, previous_state=ReviewState.DRAFT))

    def test_demonstration_fixture_separation(self) -> None:
        for context in self.contexts.values():
            self.assertEqual(context.data_classification, "DEMONSTRATION DATA")
            self.assertTrue(context.subject_reference.startswith("DEMO-"))
            for record in context.evidence_records:
                self.assertEqual(record.data_classification, "DEMONSTRATION DATA")
                self.assertTrue(record.evidence_id.startswith("DEMO-EVIDENCE-"))

    def test_phase3e_governance_remains_unchanged(self) -> None:
        summary = governance_summary(ROOT)
        self.assertEqual(summary["counts"]["proposed"], 1000)
        self.assertEqual(summary["counts"]["eligible"], 0)
        self.assertEqual(summary["counts"]["quarantined"], 1)
        self.assertEqual(summary["quarantined_accession"], "GCF_000176475.1")
        self.assertEqual(summary["classifier_status"], "CLASSIFIER_NOT_TRAINED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
