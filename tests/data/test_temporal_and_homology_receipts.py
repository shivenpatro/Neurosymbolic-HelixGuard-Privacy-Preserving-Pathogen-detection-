"""Integrity checks for the report-only homology and frozen temporal audits."""

from __future__ import annotations

import hashlib
import json
import unittest
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def sha256(relative: str) -> str:
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


class TemporalAndHomologyReceiptTests(unittest.TestCase):
    def test_candidate_selection_is_frozen_without_model_scores(self) -> None:
        receipt = load_json("data/reports/temporal_candidate_freeze_v1.json")
        self.assertEqual(receipt["seed"], "20261108")
        self.assertEqual(receipt["candidate_records"], 300)
        self.assertEqual(receipt["class_counts"], {"Pathogenic": 231, "No Pathogenic": 69})
        self.assertFalse(receipt["selection_consulted_model_scores"])
        self.assertFalse(receipt["inference_started"])
        self.assertEqual(receipt["manifest_sha256"], sha256("data/manifests/bacterial_temporal_candidate_v1.csv"))

    def test_final_manifest_was_frozen_before_single_inference(self) -> None:
        freeze = load_json("data/reports/temporal_cohort_freeze_v1.json")
        start = load_json("outputs/temporal_evaluation_v1/inference_start_receipt.json")
        result = load_json("outputs/temporal_evaluation_v1/evaluation_receipt.json")
        manifest_hash = sha256("data/manifests/bacterial_temporal_evaluation_v1.csv")
        self.assertEqual(freeze["manifest_sha256"], manifest_hash)
        self.assertEqual(start["manifest_sha256"], manifest_hash)
        self.assertEqual(result["manifest_sha256"], manifest_hash)
        self.assertLess(datetime.fromisoformat(freeze["created_at_utc"]), datetime.fromisoformat(start["created_at_utc"]))
        self.assertLess(datetime.fromisoformat(start["created_at_utc"]), datetime.fromisoformat(result["created_at_utc"]))
        self.assertFalse(freeze["model_scores_consulted"])
        self.assertFalse(start["model_changed"])
        self.assertFalse(start["threshold_changed"])
        self.assertFalse(result["model_changed"])
        self.assertFalse(result["threshold_changed"])
        self.assertEqual(result["record_count"], 200)
        self.assertEqual(result["calibration_status"], "NOT_CALIBRATED")
        self.assertEqual(result["uncertainty_status"], "NOT_AVAILABLE")
        self.assertTrue(result["requires_review"])

    def test_homology_audit_is_deterministically_bound_to_outputs(self) -> None:
        receipt = load_json("data/reports/homology_audit_v1/summary.json")
        self.assertEqual(receipt["cohort_records"], 933)
        self.assertEqual(receipt["cross_split_pairs_checked"], 245874)
        self.assertEqual(receipt["cross_split_related_pairs_ge_0_95"], 12)
        self.assertEqual(receipt["cross_split_high_risk_pairs"], 0)
        self.assertFalse(receipt["split_or_model_changed"])
        for name, expected in receipt["artifact_sha256"].items():
            self.assertEqual(expected, sha256(f"data/reports/homology_audit_v1/{name}"))


if __name__ == "__main__":
    unittest.main()
