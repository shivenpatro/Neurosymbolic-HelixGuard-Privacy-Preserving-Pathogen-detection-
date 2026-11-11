from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.calibration import (  # noqa: E402
    CalibrationError,
    apply_selective_policy,
    calibration_metrics,
    compare_calibrators_grouped_cv,
    fit_bootstrap_linear_heads,
    grouped_stratified_folds,
    probabilities_to_logits,
    search_selective_policy,
    sigmoid,
    summarize_head_disagreement,
)


def cohort() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    labels = np.tile(np.array([0, 1], dtype=np.int64), 60)
    logits = np.where(labels == 1, 1.1, -1.1) + rng.normal(0, 0.9, labels.size)
    groups = np.array([f"genus_{index // 4:02d}" for index in range(labels.size)])
    return logits, labels, groups


class CalibrationTests(unittest.TestCase):
    def test_probability_logit_round_trip_and_metrics(self) -> None:
        probabilities = np.array([0.01, 0.2, 0.5, 0.8, 0.99])
        np.testing.assert_allclose(sigmoid(probabilities_to_logits(probabilities)), probabilities, atol=1e-12)
        result = calibration_metrics(np.array([0, 0, 1, 1, 1]), probabilities)
        self.assertEqual(result["record_count"], 5)
        self.assertEqual(len(result["reliability_curve_adaptive"]), 5)
        self.assertTrue(0 <= result["ece_10_bin"] <= 1)

    def test_grouped_folds_are_deterministic_and_keep_groups_together(self) -> None:
        _, labels, groups = cohort()
        first = grouped_stratified_folds(labels, groups, seed=7)
        second = grouped_stratified_folds(labels, groups, seed=7)
        np.testing.assert_array_equal(first, second)
        for group in np.unique(groups):
            self.assertEqual(np.unique(first[groups == group]).size, 1)

    def test_calibrator_selection_uses_only_supplied_development_arrays(self) -> None:
        logits, labels, groups = cohort()
        result = compare_calibrators_grouped_cv(logits, labels, groups)
        self.assertEqual(result["selection_scope"], "DEVELOPMENT_ONLY_GROUPED_CROSS_VALIDATION")
        self.assertIn(result["selected_method"], {"TEMPERATURE_SCALING", "PLATT_SCALING"})
        self.assertEqual(set(result["candidate_metrics_out_of_fold"]), {"TEMPERATURE_SCALING", "PLATT_SCALING"})
        self.assertEqual(sum(row["validation_records"] for row in result["folds"]), labels.size)

    def test_bootstrap_heads_are_deterministic_and_explicitly_head_only(self) -> None:
        logits, labels, groups = cohort()
        features = np.column_stack((logits, logits ** 2, np.ones_like(logits))).astype(np.float32)
        first = fit_bootstrap_linear_heads(features, labels, groups, count=3, iterations=30, seed=99)
        second = fit_bootstrap_linear_heads(features, labels, groups, count=3, iterations=30, seed=99)
        np.testing.assert_array_equal(first[0], second[0])
        np.testing.assert_array_equal(first[1], second[1])
        self.assertEqual(len(first[2]), 3)
        summary = summarize_head_disagreement(0.7, np.array([0.6, 0.8, 0.4]))
        self.assertEqual(summary["uncertainty_status"], "HEAD_BOOTSTRAP_DISAGREEMENT")
        self.assertEqual(summary["bootstrap_head_count"], 3)

    def test_selective_policy_accepts_or_falls_back_to_all_abstain(self) -> None:
        labels = np.array([0] * 60 + [1] * 60)
        probabilities = np.array([0.05] * 55 + [0.95] * 5 + [0.05] * 5 + [0.95] * 55)
        disagreement = np.full(labels.size, 0.01)
        policy = search_selective_policy(probabilities, labels, disagreement)
        self.assertEqual(policy["status"], "POLICY_FROZEN")
        self.assertGreaterEqual(policy["accepted_positive_count"], 50)
        self.assertGreaterEqual(policy["accepted_negative_count"], 50)
        self.assertEqual(apply_selective_policy(0.99, 0.01, policy)["status"], "RESEARCH_POSITIVE_ACCEPT")
        self.assertEqual(apply_selective_policy(0.01, 0.01, policy, unseen_genus=True)["reason"], "UNSEEN_GENUS")
        impossible = search_selective_policy(probabilities[:80], labels[:80], disagreement[:80], minimum_per_class=70)
        self.assertEqual(impossible["status"], "ALL_ABSTAIN")
        self.assertEqual(apply_selective_policy(0.99, 0.01, impossible)["status"], "ABSTAIN_REVIEW")

    def test_selective_policy_search_scales_to_1200_records(self) -> None:
        import time

        rng = np.random.default_rng(5)
        labels = np.tile(np.array([0, 1], dtype=np.int64), 600)
        probabilities = np.clip(np.where(labels == 1, 0.8, 0.2) + rng.normal(0, 0.15, labels.size), 0, 1)
        disagreement = np.abs(rng.normal(0.05, 0.03, labels.size))
        started = time.time()
        policy = search_selective_policy(probabilities, labels, disagreement)
        self.assertLess(time.time() - started, 60)
        self.assertIn(policy["status"], {"POLICY_FROZEN", "ALL_ABSTAIN"})

    def test_invalid_calibration_input_fails_closed(self) -> None:
        with self.assertRaises(CalibrationError):
            probabilities_to_logits(np.array([0.2, 1.2]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
