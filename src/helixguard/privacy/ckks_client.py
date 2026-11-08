"""Client-owned key generation, encryption and decryption for CKKS scoring."""

from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass
from typing import Any, Sequence

import tenseal as ts

from .protocol import (
    DATA_CLASSIFICATION,
    DIMENSION,
    HEAD_VERSION,
    PROTOCOL_VERSION,
    REQUEST_SCHEMA,
    encode_bytes,
    sha256_hex,
    validate_response,
)


@dataclass(frozen=True)
class ClientTimings:
    key_generation_ms: float
    encryption_ms: float
    decryption_ms: float | None = None


class CKKSClient:
    """Owns the private context in memory and emits public/evaluation material only."""

    poly_modulus_degree = 8192
    coeff_mod_bit_sizes = (60, 40, 40, 60)
    global_scale = 2**40

    def __init__(self) -> None:
        started = time.perf_counter()
        context = ts.context(
            ts.SCHEME_TYPE.CKKS,
            poly_modulus_degree=self.poly_modulus_degree,
            coeff_mod_bit_sizes=list(self.coeff_mod_bit_sizes),
        )
        context.global_scale = self.global_scale
        context.generate_galois_keys()
        if not context.has_secret_key():
            raise RuntimeError("client context lacks its required secret key")
        public_context = context.serialize(
            save_public_key=True,
            save_secret_key=False,
            save_galois_keys=True,
            save_relin_keys=False,
        )
        public_copy = ts.context_from(public_context)
        if public_copy.has_secret_key() or not public_copy.has_public_key() or not public_copy.has_galois_keys():
            raise RuntimeError("public/evaluation context failed the key-custody check")
        self._context = context
        self.public_context = public_context
        self.context_id = sha256_hex(public_context)
        self.key_generation_ms = (time.perf_counter() - started) * 1000

    def encrypt_request(
        self, vector: Sequence[float], *, request_id: str | None = None,
        protocol_version: str = PROTOCOL_VERSION, head_version: str = HEAD_VERSION,
        data_classification: str = DATA_CLASSIFICATION,
    ) -> tuple[dict[str, Any], float, int]:
        if len(vector) != DIMENSION:
            raise ValueError(f"vector must contain exactly {DIMENSION} values")
        values = [float(value) for value in vector]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("vector contains a non-finite value")
        if not all(isinstance(value, str) and value.strip() for value in
                   (protocol_version, head_version, data_classification)):
            raise ValueError("protocol, head and data-classification identities are required")
        started = time.perf_counter()
        encrypted = ts.ckks_vector(self._context, values)
        ciphertext = encrypted.serialize()
        encryption_ms = (time.perf_counter() - started) * 1000
        payload = {
            "schema_version": REQUEST_SCHEMA,
            "protocol_version": protocol_version,
            "request_id": request_id or str(uuid.uuid4()),
            "context_id": self.context_id,
            "head_version": head_version,
            "dimension": DIMENSION,
            "data_classification": data_classification,
            "public_context_b64": encode_bytes(self.public_context),
            "encrypted_vector_b64": encode_bytes(ciphertext),
        }
        return payload, encryption_ms, len(ciphertext)

    def decrypt_response(self, response: dict[str, Any], *, request: dict[str, Any]) -> tuple[float, float, int]:
        encrypted_score = validate_response(response, expected=request)
        started = time.perf_counter()
        try:
            score = ts.ckks_vector_from(self._context, encrypted_score).decrypt()
        except Exception as exc:
            raise ValueError("DECRYPTION_FAILED: encrypted score could not be decrypted") from exc
        decryption_ms = (time.perf_counter() - started) * 1000
        if len(score) != 1 or not math.isfinite(float(score[0])):
            raise ValueError("DECRYPTION_FAILED: response is not one finite scalar")
        return float(score[0]), decryption_ms, len(encrypted_score)
