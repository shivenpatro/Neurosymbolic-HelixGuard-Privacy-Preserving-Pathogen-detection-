from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import assessment_v2 as a  # noqa: E402

POLICY = {"status": "POLICY_FROZEN", "positive_acceptance_threshold": 0.8, "negative_acceptance_threshold": 0.25,
          "maximum_disagreement_threshold": 0.1}


class AssessmentTests(unittest.TestCase):
    def test_size_guard(self) -> None:
        self.assertEqual(a.size_guard(4_000_000, 3_900_000, 64)["status"], "OK")
        self.assertEqual(a.size_guard(5_000, 5_000, 2)["status"], "INPUT_TOO_SMALL")
        self.assertEqual(a.size_guard(3_000_000_000, 3_000_000_000, 64)["status"], "INPUT_TOO_LARGE")
        self.assertEqual(a.size_guard(4_000_000, 100_000, 64)["status"], "INSUFFICIENT_CLEAN_SEQUENCE")
        self.assertEqual(a.size_guard(4_000_000, 3_900_000, 5)["status"], "INSUFFICIENT_CLEAN_SEQUENCE")

    def test_familiarity_bands(self) -> None:
        self.assertEqual(a.familiarity_band(0.9), "VERY_FAMILIAR")
        self.assertEqual(a.familiarity_band(0.1), "FAMILIAR")
        self.assertEqual(a.familiarity_band(0.01), "DISTANT")
        self.assertEqual(a.familiarity_band(0.001), "UNFAMILIAR")
        self.assertEqual(a.familiarity_band(0.0), "UNFAMILIAR")
        with self.assertRaises(ValueError):
            a.familiarity_band(1.5)

    def test_verdict(self) -> None:
        self.assertEqual(a.verdict(0.9, POLICY), a.VERDICT_LIKELY)
        self.assertEqual(a.verdict(0.1, POLICY), a.VERDICT_UNLIKELY)
        self.assertEqual(a.verdict(0.5, POLICY), a.VERDICT_UNCERTAIN)
        self.assertEqual(a.verdict(0.6, {"status": "ALL_ABSTAIN"}), a.VERDICT_LIKELY)
        with self.assertRaises(ValueError):
            a.verdict(1.2, POLICY)

    def test_tiers(self) -> None:
        self.assertEqual(a.confidence_tier(0.9, 0.02, POLICY, "VERY_FAMILIAR")["tier"], "HIGH")
        self.assertEqual(a.confidence_tier(0.9, 0.02, POLICY, "DISTANT")["tier"], "MEDIUM")
        self.assertEqual(a.confidence_tier(0.9, 0.02, POLICY, "UNFAMILIAR")["tier"], "LOW")
        self.assertEqual(a.confidence_tier(0.5, 0.02, POLICY, "FAMILIAR")["tier"], "LOW")
        self.assertEqual(a.confidence_tier(0.9, 0.5, POLICY, "FAMILIAR")["tier"], "LOW")
        self.assertEqual(a.confidence_tier(0.9, 0.02, {"status": "ALL_ABSTAIN"}, "FAMILIAR")["tier"], "LOW")
        self.assertTrue(a.confidence_tier(0.9, 0.02, POLICY, "FAMILIAR")["requires_review"])

    def test_assess_blocks_unsupported_input(self) -> None:
        size = a.size_guard(1_000, 1_000, 1)
        out = a.assess(0.9, 0.01, 0.5, POLICY, size)
        self.assertEqual(out["verdict"], "NO_RESULT_INPUT_NOT_SUPPORTED")
        self.assertIsNone(out["confidence"])
        ok = a.assess(0.9, 0.01, 0.5, POLICY, a.size_guard(4_000_000, 3_900_000, 64))
        self.assertEqual(ok["verdict"], a.VERDICT_LIKELY)
        self.assertEqual(ok["confidence"]["tier"], "HIGH")


if __name__ == "__main__":
    unittest.main(verbosity=2)
