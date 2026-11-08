# Genuine CKKS synthetic scoring implementation

**Phase:** 3I  
**Date:** 2026-11-07  
**Data classification:** `SYNTHETIC_TEST_DATA`  
**Outcome:** `SYNTHETIC_CKKS_DEMONSTRATION_PASSED`  
**Biological integration:** `BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED`

## Verified dependency

| Field | Recorded value |
|---|---|
| Package | TenSEAL 0.3.18 |
| License | Apache-2.0, from embedded wheel metadata and license file |
| Python | CPython 3.11.9, 64-bit AMD64 |
| Platform wheel | `tenseal-0.3.18-cp311-cp311-win_amd64.whl` |
| Official package index | `https://pypi.org/project/tenseal/0.3.18/` |
| Official file URL | `https://files.pythonhosted.org/packages/05/f4/fc6e0165c4b441aedb9c2034c78ecb788ec55cdff636ec372e64f7d0e885/tenseal-0.3.18-cp311-cp311-win_amd64.whl` |
| PyPI SHA-256 | `5d04d777f030f6d0c02efac1bae548e04f60e1b5b2a83b60a8b257f12bc9c6a8` |
| Local SHA-256 | `5d04d777f030f6d0c02efac1bae548e04f60e1b5b2a83b60a8b257f12bc9c6a8` |
| Digest verification | PASS |
| Publisher provenance/attestation | NOT ESTABLISHED: the selected PyPI file entry exposed no provenance/attestation field and recorded `has_sig: false` |

The wheel declares one runtime dependency, NumPy. Pip resolved the compatible Windows CPython 3.11 wheel `numpy-2.4.6-cp311-cp311-win_amd64.whl`, SHA-256 `1e254a00cdf42b1e4d5b3d68d33af63268d41340d8885df2ab6470f2e1500147`.

Both packages were installed from verified local wheels into `.venv-ckks`. No source distribution was built. The existing `.venv` and inference lock were not modified.

Reproduce the synthetic benchmark from the repository root:

```powershell
$env:PYTHONPATH = 'src'
.\.venv-ckks\Scripts\python.exe -B -m helixguard.privacy.synthetic_demo --repetitions 3 --receipt data\reports\phase3i\ckks_demo_receipt.json
```

Run the focused tests with:

```powershell
$env:PYTHONPATH = 'src'
.\.venv-ckks\Scripts\python.exe -B -m unittest discover -s tests\privacy -v
```

## Implemented boundary

The client creates a fresh private CKKS context in memory, generates the required Galois keys, and serializes a public/evaluation-only context with the secret key excluded. It encrypts a deterministic fictional 768-value vector and sends only fixed protocol metadata, the public context, and ciphertext.

A separate Python process accepts one connection on an ephemeral `127.0.0.1` port. It validates exact protocol, schema, dimension, context hash, data classification and head version; confirms the deserialized context has no secret key; confirms a decryption attempt fails; evaluates `encrypted_vector.dot(plaintext_synthetic_weights) + bias`; and returns only an encrypted score plus non-secret metadata.

The client validates response identities and the server key-custody receipt before decrypting. No plaintext fallback exists.

## Parameters exercised

- Scheme: CKKS.
- Polynomial modulus degree: 8,192.
- Coefficient modulus bits: `[60, 40, 40, 60]`.
- Global scale: `2^40`.
- Packed dimension: 768.
- Galois keys: generated.
- Relinearization keys: not generated because the single operation uses encrypted/plain multiplication and rotation/summation, not ciphertext/ciphertext multiplication.
- Fresh-key repetitions: 3.

Successful execution demonstrates that TenSEAL/Microsoft SEAL accepted this configuration for the exercised operation. It is not a formal parameter-security certification.

## Measured results

Values come from `ckks_demo_receipt.json` and were not extrapolated.

| Measurement | Result |
|---|---:|
| Maximum absolute score error | `5.922347889777968e-06` |
| Mean absolute error | `3.2138920177994987e-06` |
| RMSE | `3.7413343903672206e-06` |
| Mean key generation | `531.4874333174279 ms` |
| Mean encryption | `4.434066669394572 ms` |
| Mean encrypted evaluation | `17.291200017401327 ms` |
| Mean decryption | `1.3056666357442737 ms` |
| Mean local-loopback round trip | `402.73963334038854 ms` |
| Public context size range | `33,892,945–33,899,904 bytes` |
| Encrypted vector size range | `330,906–331,663 bytes` |
| Full request payload range | `45,633,197–45,642,197 bytes` |
| Encrypted response size range | `235,055–235,135 bytes` |
| Full response payload range | `314,000–314,108 bytes` |

Each observation used a fresh client context/key set and a distinct server process. The public server context had no secret key, and the negative server-side decryption attempt failed in every repetition.

## Fail-closed behavior

The implementation rejects context hash/version mismatch, protocol mismatch, head mismatch, dimensions other than 768, unsupported data classification, missing evaluation keys, malformed context/ciphertext, secret-bearing server context, failed server decryption boundary, response identity mismatch, and invalid encrypted results. Errors never trigger plaintext scoring.

## Scientific and security limits

- The vector, weights and bias are fictional deterministic numbers unrelated to DNA, DNABERT-S or any model artifact.
- The synthetic plaintext reference exists only in the benchmark harness.
- No trained classifier, calibration, threshold, class result or biological inference is connected.
- The demonstration is local loopback only and does not implement authentication, TLS, replay defense, authorization or production telemetry.
- Secret keys are ephemeral in client process memory; persistent storage, secure erasure, rotation and revocation are not implemented.
- CKKS does not protect metadata, sizes, timing or access patterns and does not prove server correctness.
- No formal security certification or complete HelixGuard privacy claim is made.
