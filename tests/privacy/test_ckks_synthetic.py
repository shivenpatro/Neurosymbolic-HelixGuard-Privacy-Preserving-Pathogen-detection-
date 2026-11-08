"""Focused synthetic-only tests for the Phase 3I CKKS boundary."""

from __future__ import annotations

import base64
import copy
import math
import os
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import tenseal as ts  # noqa: E402

from helixguard.privacy.ckks_client import CKKSClient  # noqa: E402
from helixguard.privacy.ckks_server import SyntheticLinearHead, evaluate_encrypted_request  # noqa: E402
from helixguard.privacy.protocol import (  # noqa: E402
    DIMENSION,
    ProtocolError,
    decode_bytes,
    validate_response,
)
from helixguard.privacy.synthetic_demo import (  # noqa: E402
    execute_local_roundtrip,
    plaintext_reference,
    synthetic_vector,
)


class SyntheticCKKSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vector = synthetic_vector()
        cls.client = CKKSClient()
        cls.request, cls.encryption_ms, cls.ciphertext_bytes = cls.client.encrypt_request(cls.vector)
        cls.response = evaluate_encrypted_request(cls.request)

    def test_client_encryption_and_successful_client_decryption(self) -> None:
        self.assertGreater(self.ciphertext_bytes, 0)
        self.assertGreater(self.encryption_ms, 0)
        score, decryption_ms, response_bytes = self.client.decrypt_response(self.response, request=self.request)
        self.assertTrue(math.isfinite(score))
        self.assertGreater(decryption_ms, 0)
        self.assertGreater(response_bytes, 0)

    def test_genuine_encrypted_linear_operation_matches_reference(self) -> None:
        score, _, _ = self.client.decrypt_response(self.response, request=self.request)
        reference = plaintext_reference(self.vector, SyntheticLinearHead.create())
        self.assertLess(abs(score - reference), 1e-3)

    def test_server_context_cannot_decrypt(self) -> None:
        public_bytes = decode_bytes(
            self.request["public_context_b64"], field="public_context_b64", maximum=48 * 1024 * 1024
        )
        server_context = ts.context_from(public_bytes)
        self.assertFalse(server_context.has_secret_key())
        self.assertEqual(self.response["server_decryption_attempt"], "REJECTED_NO_SECRET_KEY")
        self.assertFalse(self.response["server_context_has_secret_key"])

    def test_context_and_protocol_version_mismatch_fail_closed(self) -> None:
        bad_context = copy.deepcopy(self.request)
        bad_context["context_id"] = "0" * 64
        with self.assertRaisesRegex(ProtocolError, "does not match context_id"):
            evaluate_encrypted_request(bad_context)
        bad_response = copy.deepcopy(self.response)
        bad_response["protocol_version"] = "unsupported-version"
        with self.assertRaisesRegex(ProtocolError, "unsupported response"):
            validate_response(bad_response, expected=self.request)

    def test_incorrect_vector_dimension_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, f"exactly {DIMENSION}"):
            self.client.encrypt_request(self.vector[:-1])
        bad_dimension = copy.deepcopy(self.request)
        bad_dimension["dimension"] = DIMENSION - 1
        with self.assertRaisesRegex(ProtocolError, "dimension must be exactly"):
            evaluate_encrypted_request(bad_dimension)

    def test_malformed_ciphertext_fails_closed(self) -> None:
        malformed = copy.deepcopy(self.request)
        malformed["encrypted_vector_b64"] = base64.b64encode(b"not-a-tenseal-ciphertext").decode("ascii")
        with self.assertRaisesRegex(ProtocolError, "could not be deserialized"):
            evaluate_encrypted_request(malformed)

    def test_actual_loopback_process_boundary(self) -> None:
        observation = execute_local_roundtrip(self.vector)
        self.assertNotEqual(observation["server_process_id"], os.getpid())
        self.assertFalse(observation["server_context_has_secret_key"])
        self.assertEqual(observation["server_decryption_attempt"], "REJECTED_NO_SECRET_KEY")
        self.assertLess(observation["absolute_error"], 1e-3)

    def test_secret_key_material_absent_from_server_payload_and_artifacts(self) -> None:
        self.assertNotIn("secret_key", self.request)
        self.assertNotIn("private_key", self.request)
        public_bytes = decode_bytes(
            self.request["public_context_b64"], field="public_context_b64", maximum=48 * 1024 * 1024
        )
        self.assertFalse(ts.context_from(public_bytes).has_secret_key())
        forbidden_suffixes = {".key", ".pem", ".p12", ".pfx", ".der", ".ciphertext"}
        roots = [ROOT / "src" / "helixguard" / "privacy", ROOT / "data" / "reports" / "phase3i"]
        for root in roots:
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_file():
                    self.assertNotIn(path.suffix.lower(), forbidden_suffixes, str(path))
                    self.assertNotIn(b"-----BEGIN PRIVATE KEY-----", path.read_bytes(), str(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
