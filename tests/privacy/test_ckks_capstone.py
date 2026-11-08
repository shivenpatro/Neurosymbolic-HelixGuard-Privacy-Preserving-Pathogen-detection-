"""Checks for the fitted-head CKKS integration receipt."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RECEIPT = ROOT / "data/reports/capstone_ckks_integration_receipt.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CapstoneCKKSIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_actual_fitted_head_and_feature_artifacts_are_bound(self) -> None:
        identity = self.receipt["artifact_identity"]
        self.assertEqual(identity["head_sha256"], digest(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_weights.npy"))
        self.assertEqual(identity["normalization_sha256"], digest(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_normalization.npy"))
        self.assertEqual(identity["feature_matrix_sha256"], digest(ROOT / "data/features/capstone_v1/development_dnabert_s_w16/features.npy"))

    def test_encrypted_score_matches_plaintext_and_server_has_no_secret(self) -> None:
        self.assertEqual(self.receipt["status"], "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED")
        self.assertLess(self.receipt["absolute_error"], 1e-3)
        self.assertTrue(self.receipt["prediction_agreement"])
        self.assertFalse(self.receipt["server_secret_key_present"])
        self.assertEqual(self.receipt["server_decryption_attempt"], "REJECTED_NO_SECRET_KEY")

    def test_validation_only_and_no_sensitive_payload_persisted(self) -> None:
        self.assertEqual(self.receipt["record"]["split"], "validation")
        self.assertFalse(self.receipt["record"]["test_record"])
        self.assertFalse(self.receipt["sealed_test_accessed"])
        self.assertFalse(self.receipt["secret_or_raw_vector_persisted"])
        rendered = RECEIPT.read_text(encoding="utf-8")
        self.assertNotIn("encrypted_vector_b64", rendered)
        self.assertNotIn("public_context_b64", rendered)

    def test_profile_is_not_mislabeled_synthetic(self) -> None:
        self.assertEqual(self.receipt["protocol_version"], "helixguard-ckks-capstone-v1")
        self.assertEqual(self.receipt["data_classification"], "BIOLOGICAL_DNABERT_S_REPRESENTATION")
        self.assertEqual(self.receipt["dimension"], 768)


if __name__ == "__main__":
    unittest.main(verbosity=2)

