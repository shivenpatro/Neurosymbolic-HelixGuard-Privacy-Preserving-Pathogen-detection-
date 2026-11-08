# HelixGuard privacy threat model

**Version:** `helixguard-privacy-threat-model-v2`  
**Scope:** local separate-process honest-but-curious scorer  
**Status:** implemented and measured for the fitted DNABERT-S logistic head;
production security is not established

## Security objective

The trusted client keeps FASTA, the plaintext 768-dimensional embedding, the
CKKS secret key and decrypted score. A separate loopback process receives an
encrypted embedding, public/evaluation context, CKKS parameter ID, feature
schema, fitted-head identity and non-secret request metadata. It evaluates the
plaintext linear head over ciphertext and returns an encrypted scalar.

This boundary is intended to hide the numerical representation and score from
an honest-but-curious scorer. It does not protect the client from itself, hide
model weights from the scorer, authenticate transport, prove correct server
execution, prevent traffic analysis or establish clinical privacy.

## Measured implementation

- TenSEAL `0.3.18`, CKKS polynomial modulus degree 8192, coefficient modulus
  bits `[60, 40, 40, 60]`, global scale `2^40`.
- Separate client/server processes; the server context is serialized without
  the secret key.
- Server-side decryption is attempted as a negative control and rejected.
- The fitted 768-weight logistic head and bias are hash-bound.
- A 30-record deterministic benchmark (10 low, 10 threshold-near, 10 high)
  plus five fresh-key repeats records error, decision agreement, timing and
  serialized sizes.
- Measured maximum absolute logit error is `8.595264156197047e-06`
  (RMSE `3.853176455533656e-06`); all 30 encrypted/plaintext decisions agree.
- Median/p95 end-to-end scorer latency is `545.21 / 611.79 ms`; measured
  client peak working set is `317,071,360` bytes. These are local prototype
  measurements, not production service guarantees.

Authoritative receipt:
`data/reports/ckks_fitted_head_benchmark_v1.json`.

## Visibility matrix

| Asset | Trusted client | Loopback scorer |
|---|---|---|
| FASTA | plaintext | never sent |
| Frozen encoder | plaintext/local | not present |
| Embedding | plaintext before encryption | ciphertext only |
| Secret key | client memory | absent |
| Public/evaluation context | present | present |
| Linear weights and bias | identity/benchmark copy | plaintext |
| Score | plaintext after decryption | ciphertext only |
| Request metadata and sizes | visible | visible |

## Implemented fail-closed controls

- Parameter, feature schema, dimension and head identities are checked.
- Non-finite vectors and malformed payloads are rejected.
- Replayed request identifiers are rejected within a scorer process.
- API request bodies are capped at 64 MiB and the service binds to loopback.
- Raw sequence, embeddings and secret keys are excluded from application logs
  and persisted reports.

## Residual threats

- A malicious scorer can return a wrong or selectively malformed ciphertext;
  CKKS does not provide verifiable computation.
- Loopback is not TLS/authentication and must not be treated as a production
  network protocol.
- Ciphertext sizes, timing, identifiers and request frequency leak metadata.
- Secret-key lifecycle, rotation, revocation, crash-dump protection and
  multi-user isolation are not implemented.
- Large contexts/ciphertexts can cause denial of service; the prototype has no
  quotas, worker isolation or production circuit breakers.
- The scorer knows the linear head. Output queries may permit model extraction
  or membership inference; these risks are not evaluated.
- The client learns and can retain the raw decrypted probability.
- CKKS arithmetic fidelity does not validate biology, model calibration,
  generalization or clinical utility.

## Claim boundary

The supported claim is: the project demonstrates genuine approximate
homomorphic evaluation of its unchanged fitted linear head while keeping FASTA,
the plaintext embedding and secret key outside the scorer process, with measured
fidelity on cached research records. It does not demonstrate end-to-end
production security, malicious-server integrity or clinical privacy.

The original Phase 3G blocked/unavailable statements remain historical records
in the project state and command logs; they are not the current runtime status.
