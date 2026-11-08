# HelixGuard CKKS architecture specification

## Active capstone status — 8 November 2026

- `privacy_architecture_status: RESEARCH_PROTOTYPE_OPERATIONAL`
- `ckks_dependency_status: AVAILABLE_MAIN_PINNED_ENVIRONMENT`
- `ckks_demo_status: SYNTHETIC_AND_FITTED_HEAD_PASSED`
- `biological_model_integration_status: REAL_RECORD_RESEARCH_INTEGRATION_PASSED`
- `classifier_status: TRAINED_AND_HELD_OUT_EVALUATED`
- `result_status: RESEARCH_RESULT_AVAILABLE_REVIEW_REQUIRED`

The current implementation performs genuine CKKS evaluation of the actual
fitted DNABERT-S logistic head and now participates in the audited real
bacterial vertical slice for `GCF_002242285.1`. The client retains the secret
key; the separate local evaluator receives a public context and plaintext head,
returns an encrypted logit, and cannot decrypt. The reusable fitted-head
benchmark is `data/reports/ckks_fitted_head_benchmark_v1.json`; strict Review 3
reports are under `outputs/review3_demos/`.

The remaining sections preserve the original Phase 3G design snapshot and are
historical unless the active status above explicitly adopts them. In particular,
its `NOT_IMPLEMENTED`/`BLOCKED` values describe Phase 3G, not the current capstone.

> **Capstone implementation addendum — 8 November 2026:** Phase 3G text below
> is retained as historical evidence. The repository now also contains a
> separately versioned research integration, `helixguard-ckks-capstone-v1`,
> which encrypts an actual standardized DNABERT-S validation representation and
> evaluates the actual fitted logistic head in a separate local server process.
> The verified CKKS/plaintext logit error is below `1e-3`, the server has no
> secret key, and no raw vector/ciphertext/key is persisted. This is not a live
> upload service, production security claim or formal deployment authorization.
> Receipt: `data/reports/capstone_ckks_integration_receipt.json`.

**Architecture version:** `helixguard-ckks-architecture-v1`  
**Historical Phase 3G status:** Specification complete; executable demonstration was then blocked  
**Production deployment:** NOT IMPLEMENTED  
**Capstone fitted-head and real-record research integration:** PASSED

## 1. Architectural objective

The retained HelixGuard design places future representation generation on the client and a future plaintext linear classifier head on the server. The client encrypts its numerical representation, the server evaluates the linear score homomorphically, and the client decrypts the returned encrypted score.

Conceptually:

`client Enc(z)` → `server Enc(z · w + b)` → `client Dec(score)`

Here `z` is a future client-side representation and `w,b` are future server-held linear-head parameters. No such model artifact or representation is connected in Phase 3G.

## 2. Client-side input ownership

The client owns raw input, the local encoder execution environment, the plaintext representation, secret key and decrypted score. Raw input and plaintext representation must not cross the scoring boundary. Client-side preprocessing and representation identity must be versioned before encryption; encryption does not repair an unknown or incompatible feature contract.

## 3. Encoder location

The intended pretrained encoder and any approved record-level feature aggregation run on the client in plaintext. This does not mean they are implemented as a deployable client component. DNABERT-S was not loaded in Phase 3G, no feature was generated and the biological classifier remains untrained.

## 4. Representation transfer boundary

The future request should contain only:

- a ciphertext envelope;
- privacy protocol and schema versions;
- CKKS context/parameter identity;
- feature-contract and representation identity;
- linear-head artifact identity;
- dimensional and packing metadata that reveal no plaintext values;
- a minimized correlation/audit reference;
- an explicit demonstration or research-data classification.

It must not contain raw input, plaintext representation, secret key, decrypted output or an implicit biological default result.

## 5. Encryption and key custody

The client generates or loads an approved CKKS context and retains the secret decryption key. Only the public/evaluation material required for server computation may leave the client. A server-side context must be independently checked not to contain secret-key material.

Future key handling must define generation source, parameter set, context ID, per-user/per-session scope, secure storage, rotation, revocation, memory clearing, backup policy and incident response. Phase 3G generated no key and selected no production parameter set.

## 6. Server-side linear computation

The intended server performs one packed encrypted/plain linear operation:

1. validate request and context identities;
2. deserialize ciphertext using public/evaluation context only;
3. evaluate encrypted-vector/plaintext-weight dot product;
4. add plaintext bias;
5. return the encrypted scalar result and non-secret operation receipt.

The server must not decrypt. It must not substitute a head, context, dimension or feature version. A head mismatch or cryptographic evaluation error produces `NO_RESULT` with a structured error, never a class.

## 7. Encrypted result and client decryption

The response envelope should bind the request ID, context ID, head artifact ID, operation version and encrypted score. The client validates these identities before decryption. Calibration, sigmoid/decision transformation and threshold application remain client-side in the original design and require a separately trained and versioned classifier protocol.

No returned ciphertext, decrypted score, calibration or threshold exists in Phase 3G.

## 8. Approximation and parameters

CKKS uses approximate arithmetic. The Phase 0 report records polynomial modulus degree 8,192, coefficient modulus bits `[60,40,40,60]` and scale `2^40` only as documented reference candidates, not selected parameters or a security certification. No parameter security, range, precision, serialization, runtime or memory result was tested.

A future synthetic test must record:

- library and exact version;
- parameter set and security estimate/reference;
- packing dimension and value ranges;
- plaintext reference computed independently;
- decrypted result;
- absolute and relative error;
- fresh-key repetitions;
- key generation, encryption, evaluation and decryption timings;
- serialized context/ciphertext/result sizes;
- public-server context verification and secret-key exclusion;
- malformed/context-mismatch negative tests.

Tolerance must be predeclared and justified for the eventual classifier/calibration. It must not be selected using sealed-test outcomes.

## 9. Status and error contract

Current values are:

- `privacy_architecture_status: DOCUMENTED_NOT_OPERATIONAL`
- `ckks_dependency_status: UNAVAILABLE`
- `ckks_demo_status: BLOCKED`
- `encrypted_computation_performed: false`
- `biological_model_integration_status: NOT_IMPLEMENTED`
- `classifier_status: NOT_TRAINED`
- `result_status: NO_RESULT`

Future errors include dependency unavailable, context mismatch, secret-bearing server context, invalid ciphertext, feature/head identity mismatch, dimension mismatch, evaluation failure, decryption failure and numerical-tolerance failure. Every error fails closed.

## 10. Future model integration requirements

Before a biological integration can be considered, the project needs:

1. closed dataset and Feature Contract governance gates;
2. an authorized, fitted and validated linear classifier artifact;
3. a versioned representation/head compatibility contract;
4. a separately reviewed CKKS dependency and parameter set;
5. a genuine synthetic two-boundary CKKS fidelity demonstration;
6. secret-key exclusion and server inability-to-decrypt tests;
7. authenticated transport and request authorization;
8. reviewed logging, retention and incident-response controls;
9. model/evidence status integration preserving `NO_RESULT`;
10. separate authorization for any biological end-to-end test.

## 11. Unimplemented components

No CKKS library, context, key lifecycle, ciphertext serialization, server evaluator, client decryptor, network protocol, authenticated endpoint, trained head, biological representation adapter, privacy telemetry or operational frontend integration exists.

## 12. Future frontend Privacy Architecture content

The future view should present exactly these concepts without implying operation:

| Display item | Current content |
|---|---|
| Client responsibilities | Local future encoder; plaintext representation ownership; encryption; secret-key custody; response validation; client-only decryption |
| Server responsibilities | Validate identities; hold plaintext future linear head; evaluate only over ciphertext; return encrypted score; never receive secret key |
| Key ownership | Client-only secret key; required public/evaluation material may be provisioned to server |
| Encryption status | `NOT IMPLEMENTED` |
| Synthetic demonstration status | `BLOCKED — genuine CKKS dependency unavailable in existing environment` |
| Biological integration | `NOT IMPLEMENTED` |
| Current result | `NO RESULT` |
| Limitations | Metadata leakage, approximate arithmetic, honest-but-curious assumption, no malicious-server proof, no authentication/key lifecycle/telemetry implementation |

No frontend file was changed in Phase 3G.

