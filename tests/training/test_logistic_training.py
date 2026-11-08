"""Synthetic unit tests for the capstone logistic trainer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.training.logistic import TrainingError, fit_and_select, validate_config  # noqa: E402


def config() -> dict:
    return {
        "schema_version": "helixguard-linear-training-config-v1",
        "experiment_id": "SYNTHETIC-TRAINING-TEST",
        "seed": 7,
        "optimizer": "ADAM",
        "learning_rate": 0.05,
        "max_iterations": 120,
        "l2_candidates": [0.0, 0.01],
        "threshold_candidates": [0.4, 0.5, 0.6],
        "class_weight": "BALANCED",
        "selection_metric": "macro_f1",
        "standardize": True,
        "bootstrap_samples": 20,
        "confidence_level": 0.95,
        "device": "cpu",
    }


class LogisticTrainingTests(unittest.TestCase):
    def test_synthetic_signal_is_fitted_and_selected(self) -> None:
        rng = np.random.default_rng(4)
        train_x = rng.normal(size=(80, 12)).astype(np.float32)
        validation_x = rng.normal(size=(30, 12)).astype(np.float32)
        train_y = (train_x[:, 0] + 0.6 * train_x[:, 1] > 0).astype(np.int64)
        validation_y = (validation_x[:, 0] + 0.6 * validation_x[:, 1] > 0).astype(np.int64)
        result = fit_and_select(train_x, train_y, validation_x, validation_y, config())
        self.assertGreaterEqual(result["metrics"]["accuracy"], 0.85)
        self.assertEqual(result["weight"].shape, (12,))
        self.assertEqual(len(result["candidate_summary"]), 6)
        self.assertIsNotNone(result["confidence_intervals"]["macro_f1"])
        self.assertIn("mcc", result["metrics"])
        self.assertIn("auprc", result["metrics"])
        self.assertIn("brier_score", result["metrics"])
        self.assertIn("ece_10_bin", result["metrics"])

    def test_nonfinite_or_single_class_inputs_fail_closed(self) -> None:
        x = np.ones((8, 3), dtype=np.float32)
        with self.assertRaises(TrainingError):
            fit_and_select(x, np.zeros(8, dtype=np.int64), x, np.array([0, 1] * 4), config())
        x[0, 0] = np.nan
        with self.assertRaises(TrainingError):
            fit_and_select(
                x,
                np.array([0, 1] * 4),
                np.ones((8, 3), dtype=np.float32),
                np.array([0, 1] * 4),
                config(),
            )

    def test_real_run_rejects_cpu_configuration(self) -> None:
        with self.assertRaisesRegex(TrainingError, "requires the approved CUDA"):
            validate_config(config(), real_run=True)

    def test_unknown_configuration_field_is_rejected(self) -> None:
        candidate = config()
        candidate["unreviewed_tuning_option"] = True
        with self.assertRaisesRegex(TrainingError, "unsupported fields"):
            validate_config(candidate, real_run=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
