"""Reconciliation matrix for the neuro-symbolic layer: every neural lean against every verifier status."""
import itertools
import json
import unittest
from pathlib import Path

from helixguard.analysis import assessment_v2 as a
from helixguard.analysis.contracts_v2 import V2_DISPOSITIONS

ROOT = Path(__file__).resolve().parents[2]
VERDICTS = (a.VERDICT_LIKELY, a.VERDICT_UNLIKELY, a.VERDICT_UNCERTAIN)
STATUSES = ("FORMALLY_COMPLETE", "INCOMPLETE", "VIOLATION", "CONFLICT", "UNSUPPORTED")

EXPECTED = {
    (a.VERDICT_LIKELY, "FORMALLY_COMPLETE"): a.D_ALIGNED,
    (a.VERDICT_UNLIKELY, "FORMALLY_COMPLETE"): a.D_CONFLICT,
    (a.VERDICT_UNCERTAIN, "FORMALLY_COMPLETE"): a.D_UNCERTAIN_COMPLETE,
}


class ReconciliationMatrixTest(unittest.TestCase):
    def test_every_cell_is_defined_and_valid(self):
        for verdict, status in itertools.product(VERDICTS, STATUSES):
            disposition = a.reconcile_disposition(verdict, status)
            self.assertIn(disposition, V2_DISPOSITIONS, (verdict, status))
            self.assertIn(disposition, a.DISPOSITION_MEANING, (verdict, status))

    def test_documented_cells(self):
        for (verdict, status), disposition in EXPECTED.items():
            self.assertEqual(a.reconcile_disposition(verdict, status), disposition)
        for verdict in VERDICTS:
            self.assertEqual(a.reconcile_disposition(verdict, "VIOLATION"), a.D_CONFLICT)
            self.assertEqual(a.reconcile_disposition(verdict, "CONFLICT"), a.D_CONFLICT)
            for status in ("INCOMPLETE", "UNSUPPORTED"):
                self.assertEqual(a.reconcile_disposition(verdict, status), a.D_INCOMPLETE)

    def test_unknown_verdict_is_rejected(self):
        with self.assertRaises(ValueError):
            a.reconcile_disposition("NO_RESULT_INPUT_NOT_SUPPORTED", "FORMALLY_COMPLETE")

    def test_evidence_never_changes_the_neural_lean(self):
        # The neural verdict is computed before reconciliation and is a function of probability and policy only.
        policy = json.loads((ROOT / "outputs/v2_release/selective_policy_exploratory15.json").read_text(encoding="utf-8")) \
            if (ROOT / "outputs/v2_release/selective_policy_exploratory15.json").exists() else {"status": "NOT_FROZEN"}
        for probability in (0.02, 0.2, 0.35, 0.5, 0.8, 0.98):
            baseline = a.verdict(probability, policy)
            for status in STATUSES:
                a.reconcile_disposition(baseline, status)
                self.assertEqual(a.verdict(probability, policy), baseline)

    def test_incomplete_evidence_is_never_a_negative_result(self):
        for verdict in VERDICTS:
            self.assertNotEqual(a.reconcile_disposition(verdict, "INCOMPLETE"), a.D_ALIGNED)


if __name__ == "__main__":
    unittest.main()
