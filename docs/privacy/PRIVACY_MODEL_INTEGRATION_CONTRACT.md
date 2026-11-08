# Privacy/model integration contract

**Contract version:** `helixguard-privacy-model-integration-v1`  
**Status:** Research interface implemented for pinned biological DNABERT-S representations and fitted-head CKKS scoring; no production service

> The original Phase 3G future-interface tables below are retained as design
> history. The implemented capstone contract is enforced by
> `src/helixguard/model_interface/contracts.py` and
> `src/helixguard/privacy/protocol.py`: it accepts a hash-bound biological
> representation reference, forbids raw DNA/FASTA at the scoring boundary,
> binds the fitted-head identity and keeps the secret key client-side.

## 1. Component boundary

| Component | Intended input | Intended output | Current status |
|---|---|---|---|
| Client representation component | Validated bacterial FASTA and frozen feature contract | Plaintext 768-vector retained client-side | IMPLEMENTED IN LOCAL APPLICATION/CLI |
| Client encryption layer | Frozen vector plus pinned CKKS context | Ciphertext request envelope | IMPLEMENTED; TENSEAL 0.3.18 |
| Server classifier component | Ciphertext, public/evaluation context, plaintext fitted linear head | Encrypted linear score | IMPLEMENTED AS SEPARATE LOOPBACK PROCESS |
| Client decryption layer | Validated encrypted response and client secret key | Plaintext raw probability and threshold decision | IMPLEMENTED; CLIENT ONLY |
| Evidence/review subsystem | Source-bound events, identities, receipts and errors | PDA traces and review-required disposition | IMPLEMENTED; NOT A CLINICAL VERIFIER |

## 2. Artifact identities

Every future privacy request must bind immutable or content-addressed identities for:

- protocol/schema version;
- CKKS library and version;
- CKKS parameter/context ID and public/evaluation-key ID;
- representation schema, dimensionality, precision and Feature Contract version;
- encoder/model artifact and pinned revision;
- classifier-head artifact/hash and training experiment reference;
- calibration/threshold protocol identity;
- dataset manifest and eligibility-ledger version where applicable;
- client implementation and server evaluator versions;
- evidence/audit schema and correlation reference.

Missing or mismatched identity yields no computation and `NO_RESULT`. The contract never permits silent artifact, context, model, dataset, dimension, precision or device substitution.

## 3. Request envelope

A future request envelope should include:

- `schema_version`;
- `request_id` and creation timestamp;
- `data_classification`;
- `privacy_status`;
- artifact identities from section 2;
- declared packed dimension and ciphertext-part count;
- serialized ciphertext;
- minimized non-secret audit context.

It must exclude raw input, plaintext representation, secret key, decrypted score and biological ground-truth label. Ciphertext bytes must not be copied into ordinary application logs.

## 4. Server response envelope

A future response should include:

- request/correlation ID;
- protocol, context, representation and head identities;
- operation identifier and timestamps;
- encrypted score or `null`;
- result status;
- structured errors;
- non-secret audit receipt.

An encrypted score is present only after successful evaluation. The server does not emit a biological class. The client must validate response identities before decryption.

## 5. Status reporting

Privacy statuses:

- `PLANNED_NOT_IMPLEMENTED`
- `BLOCKED_DEPENDENCY_UNAVAILABLE`
- `SYNTHETIC_DEMO_ONLY`
- `READY_FOR_SEPARATE_INTEGRATION_REVIEW`
- `INTEGRATED_NOT_VALIDATED`
- `VALIDATED_FOR_STATED_SCOPE`
- `ERROR`

Result statuses remain independent: `NOT_REQUESTED`, `NO_RESULT`, `ENCRYPTED_RESULT_AVAILABLE`, `DECRYPTED_RESULT_AVAILABLE`, or `ERROR`. `NO_RESULT` never means a negative class. Phase 3G values are `BLOCKED_DEPENDENCY_UNAVAILABLE` and `NO_RESULT`.

## 6. Numerical precision contract

The eventual contract must freeze input range, representation precision, CKKS parameters, multiplicative depth, packing, head range, reference arithmetic, error metrics and acceptance tolerance. Phase 0 reference parameters are candidates only. Phase 3G records no decrypted value and no measured error.

Numerical failure near any future decision threshold must produce a review/error state defined before evaluation. It must not be resolved using sealed-test outcomes.

## 7. Error handling

Required fail-closed errors include:

- `CKKS_DEPENDENCY_UNAVAILABLE`
- `CONTEXT_ID_MISMATCH`
- `SERVER_CONTEXT_CONTAINS_SECRET_KEY`
- `UNSUPPORTED_PARAMETER_SET`
- `INVALID_CIPHERTEXT`
- `REPRESENTATION_IDENTITY_MISMATCH`
- `HEAD_IDENTITY_MISMATCH`
- `DIMENSION_MISMATCH`
- `EVALUATION_FAILED`
- `RESPONSE_IDENTITY_MISMATCH`
- `DECRYPTION_FAILED`
- `NUMERICAL_TOLERANCE_FAILED`
- `MODEL_UNTRAINED`
- `GOVERNANCE_BLOCKED`
- `REVIEW_REQUIRED`

Errors must omit keys, plaintext values, raw inputs, decrypted scores and ciphertext payloads. No error triggers plaintext fallback.

## 8. Evidence and audit references

The privacy layer may emit typed administrative evidence references for dependency identity, context identity, key-custody assertion, synthetic-demo receipt, server-evaluation receipt and numerical-comparison report. These remain administrative/engineering evidence. Phase 3F rules must continue to surface missing or conflicting evidence and preserve `NO_RESULT`.

An audit event should record component versions, non-secret key/context IDs, operation status, timings, sizes, structured error codes and actor/service identity. It must not claim cryptographic tamper-proofing unless separately implemented and reviewed.

## 9. Trust and deployment requirements

Before deployment, a separate security review must cover authentication, authorization, TLS, replay resistance, key storage/rotation/revocation, process isolation, public/evaluation-key provisioning, telemetry redaction, retention, abuse controls, dependency/supply-chain review and incident response. CKKS alone satisfies none of these operational requirements.

## 10. Current integration behavior

- The Phase 3E governance status stays `BLOCKED`.
- The Phase 3F evidence engine stays administrative and returns `NO_RESULT` for unavailable model output.
- The model stays `NOT_TRAINED`.
- CKKS stays `BLOCKED_DEPENDENCY_UNAVAILABLE`.
- The existing frontend stays unchanged and must display planned/blocked status.
- No biological prediction service or network endpoint is created by this contract.

