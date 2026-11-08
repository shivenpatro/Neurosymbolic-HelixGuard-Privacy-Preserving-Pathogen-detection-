from __future__ import annotations

import hashlib
import unittest

from helixguard.evidence.pushdown import PushdownVerifier
from helixguard.evidence.reconcile import reconcile


def valid_events():
    digest = hashlib.sha256(b"synthetic source").hexdigest()
    return [
        {"event_type": "OPEN_SCOPE", "scope_type": "package", "scope_id": "P1", "parent_scope_id": None},
        {"event_type": "OPEN_SCOPE", "scope_type": "source", "scope_id": "S1", "parent_scope_id": "P1"},
        {"event_type": "OPEN_SCOPE", "scope_type": "claim", "scope_id": "C1", "parent_scope_id": "S1"},
        {"event_type": "ATTACH_EVIDENCE", "evidence_id": "E1", "claim_scope_id": "C1", "source_scope_id": "S1",
         "source_reference": "synthetic://source-1", "content_sha256": digest},
        {"event_type": "CLOSE_SCOPE", "scope_id": "C1"},
        {"event_type": "CLOSE_SCOPE", "scope_id": "S1"},
        {"event_type": "CLOSE_SCOPE", "scope_id": "P1"},
    ]


class PushdownVerifierTests(unittest.TestCase):
    def setUp(self):
        self.verifier = PushdownVerifier()

    def test_valid_nested_scope_and_evidence_binding(self):
        result = self.verifier.verify(valid_events())
        self.assertEqual(result.status, "FORMALLY_COMPLETE")
        self.assertEqual(result.evidence_bindings, 1)
        self.assertEqual(result.maximum_stack_depth, 3)
        self.assertEqual([step["operation"] for step in result.trace], ["PUSH", "PUSH", "PUSH", "BIND", "POP", "POP", "POP"])

    def test_cross_scope_evidence_binding_is_rejected(self):
        events = valid_events()
        events[3]["source_scope_id"] = "S-OTHER"
        result = self.verifier.verify(events)
        self.assertEqual(result.status, "VIOLATION")
        self.assertEqual(result.findings[0]["code"], "PDA-E007")

    def test_unclosed_scope_is_incomplete(self):
        result = self.verifier.verify(valid_events()[:-1])
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual(result.findings[0]["code"], "PDA-E012")

    def test_empty_claim_cannot_close(self):
        events = valid_events()
        events.pop(3)
        result = self.verifier.verify(events)
        self.assertEqual(result.status, "VIOLATION")
        self.assertEqual(result.findings[0]["code"], "PDA-E010")

    def test_duplicate_scope_identity_is_rejected(self):
        events = valid_events()
        events.insert(2, {"event_type": "OPEN_SCOPE", "scope_type": "claim", "scope_id": "C1", "parent_scope_id": "S1"})
        result = self.verifier.verify(events)
        self.assertEqual(result.status, "VIOLATION")
        self.assertEqual(result.findings[0]["code"], "PDA-E003")

    def test_empty_event_stream_is_incomplete(self):
        result = self.verifier.verify([])
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual(result.findings[0]["code"], "PDA-E013")


class ReconciliationTests(unittest.TestCase):
    def test_agreement_produces_demo_supported_signal(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.91, uncertainty="LOW",
                           evidence_status="CONSISTENT", pda_status="FORMALLY_COMPLETE", privacy_status="PASSED")
        self.assertEqual(result["disposition"], "DEMO_SUPPORTED_SIGNAL")

    def test_model_cannot_override_conflicting_evidence(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.91, uncertainty="LOW",
                           evidence_status="CONFLICT", pda_status="FORMALLY_COMPLETE", privacy_status="PASSED")
        self.assertEqual(result["disposition"], "CONFLICT_REVIEW")

    def test_pda_violation_forces_review(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.91, uncertainty="LOW",
                           evidence_status="CONSISTENT", pda_status="VIOLATION", privacy_status="PASSED")
        self.assertEqual(result["disposition"], "REVIEW_REQUIRED")

    def test_uncertainty_abstains(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.50, uncertainty="HIGH",
                           evidence_status="CONSISTENT", pda_status="FORMALLY_COMPLETE", privacy_status="PASSED")
        self.assertEqual(result["disposition"], "ABSTAIN_REVIEW")

    def test_missing_model_never_becomes_negative(self):
        result = reconcile(model_status="MODEL_UNAVAILABLE", score=None, uncertainty="UNAVAILABLE",
                           evidence_status="CONSISTENT", pda_status="FORMALLY_COMPLETE", privacy_status="NOT_RUN")
        self.assertEqual(result["disposition"], "NO_RESULT")
        self.assertIsNone(result["model"]["score"])

    def test_nonfinite_score_is_rejected(self):
        with self.assertRaises(ValueError):
            reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=float("nan"), uncertainty="LOW",
                       evidence_status="CONSISTENT", pda_status="FORMALLY_COMPLETE", privacy_status="PASSED")

    def test_missing_privacy_receipt_forces_no_result(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.91, uncertainty="LOW",
                           evidence_status="CONSISTENT", pda_status="FORMALLY_COMPLETE", privacy_status="NOT_RUN")
        self.assertEqual(result["disposition"], "NO_RESULT")

    def test_pda_violation_cannot_be_masked_by_uncertainty(self):
        result = reconcile(model_status="SYNTHETIC_SCORE_AVAILABLE", score=0.50, uncertainty="HIGH",
                           evidence_status="CONSISTENT", pda_status="VIOLATION", privacy_status="PASSED")
        self.assertEqual(result["disposition"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
