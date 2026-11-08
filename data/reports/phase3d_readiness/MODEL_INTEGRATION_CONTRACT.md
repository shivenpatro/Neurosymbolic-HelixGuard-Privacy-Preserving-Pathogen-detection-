# Model integration contract

> **Capstone addendum — 8 November 2026:** The statements below describe the
> original formal-governance interface and remain true for that blocked lane. A
> separate capstone experiment now has fitted DNABERT-S and 6-mer heads, frozen
> validation/test receipts, a read-only `/api/capstone-results` endpoint and a
> fitted-head CKKS research integration receipt. This does not create an
> authorized live sequence-upload or clinical inference endpoint. See
> `docs/training/CAPSTONE_MODEL_CARD_V1.md` and
> `data/reports/capstone_ckks_integration_receipt.json`.

**Status:** Software validation contract implemented for synthetic non-biological fixtures; no live biological inference endpoint is authorized or implemented.  
**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Contract date:** 7 November 2026

## 1. Purpose and boundary

This contract defines how a future HelixGuard ML component may report identity, availability, provenance, results, evidence and review state to the surrounding application. It does not define or implement sequence upload, FASTA parsing, feature extraction, model inference, classifier fitting, CKKS operations or a network API.

The application must treat model availability, result availability and predicted class as separate concepts. An unavailable or untrained model is never equivalent to the negative class.

## 2. Component roles

| Component | Responsibility | Must not claim |
|---|---|---|
| Future ML component | Return versioned status/result envelopes backed by immutable experiment evidence | Clinical diagnosis, universal pathogenicity, species identity or a result when unavailable |
| Dataset-governance service or records | Identify manifest, provenance, eligibility and partition status | That acquired or parseable automatically means eligible |
| Evidence layer | Carry typed evidence items, provenance and completeness | Fabricated biological evidence or unsupported rules |
| Symbolic verifier | Apply only approved finite-state/rule logic to typed evidence | An unsupported PDA or biological conclusion not represented in evidence |
| Privacy layer | Eventually enforce the documented CKKS trust boundary if implemented | Operational encryption before implementation/test evidence exists |
| Frontend | Display status, provenance, uncertainty, review and limitations | Convert missing results to negative predictions or present demonstration data as biological |

## 3. Required component identity metadata

A future ML response or stored result must carry:

- component name and semantic version;
- artifact identifier and SHA-256;
- implementation commit/version reference;
- pretrained encoder identifier, pinned revision and loaded artifact hashes;
- downstream classifier family, fitted artifact identity and training experiment reference;
- software environment/package-lock identifier;
- Feature Contract version/configuration hash;
- dataset proposed-manifest hash and eligibility-ledger version/hash;
- evaluation-protocol version;
- creation timestamp and responsible run/owner identity.

If any required identity is absent, model_status cannot be READY or VALIDATED.

## 4. Status vocabulary

### 4.1 Model status

| Value | Meaning | Result permitted |
|---|---|---|
| UNTRAINED | Encoder may exist, but the downstream classifier has no genuine fitted artifact | No |
| UNAVAILABLE | Required artifact/service is not accessible or identity verification failed | No |
| BLOCKED | Governance, feature, authorization or validation gate prevents use | No |
| LOADING | Verified artifacts are being initialized | No |
| READY_FOR_VALIDATION | Fitted artifact exists but required validation is incomplete | Development-only result if separately authorized; never final claim |
| VALIDATED | Required validation evidence exists for the stated scope | Yes, with limitations and review status |
| ERROR | Execution failed | No |

Current project value: **UNTRAINED**.

### 4.2 Result status

| Value | Meaning |
|---|---|
| NOT_REQUESTED | No inference was requested |
| UNAVAILABLE | No result can be produced because the model/input/evidence is unavailable |
| INELIGIBLE_INPUT | Governance ledger excludes the exact record |
| PENDING_REVIEW | A computed development result is withheld pending required review |
| AVAILABLE | A result exists with complete required identity/provenance fields |
| ERROR | Attempt failed and an error receipt exists |

There is deliberately no implicit default class.

### 4.3 Review status

Allowed values are NOT_REVIEWED, REVIEW_REQUIRED, UNDER_REVIEW, ACCEPTED_FOR_STATED_SCOPE and REJECTED_FOR_STATED_SCOPE. Review status does not rewrite the source label or model output.

### 4.4 Evidence completeness

Allowed values are NOT_AVAILABLE, INCOMPLETE, COMPLETE_FOR_ENGINEERING, COMPLETE_FOR_VALIDATION and COMPLETE_FOR_FINAL_EVALUATION. Parser integrity alone can never be COMPLETE_FOR_VALIDATION.

## 5. Conceptual result envelope

The following is a schema description, not a live endpoint or generated biological result.

| Field | Type | Required behavior |
|---|---|---|
| schema_version | string | Fixed integration schema identifier |
| request_id | string or null | Audit correlation only; never biological identity |
| component_identity | object | Metadata listed in section 3 |
| model_status | enum | Required even when no result exists |
| result_status | enum | Required and independent from model_status |
| record_reference | object or null | Versioned accession/record ID plus manifest and ledger references; no sequence content |
| output | object or null | Null unless result_status is AVAILABLE |
| output.score | number or null | Semantics and valid range must be linked to the frozen classifier/protocol |
| output.decision | enum or null | Never populated without a frozen threshold; permitted source-mapped classes only |
| output.threshold_reference | string or null | Evaluation-protocol/config reference |
| evidence | array | Typed evidence references; no invented evidence |
| evidence_completeness | enum | Required |
| review_status | enum | Required |
| limitations | array | Required for AVAILABLE results |
| errors | array | Structured non-secret error codes/messages |
| audit | object | Timestamps, version references, run/receipt identifiers |

The output object must not exist when model_status is UNTRAINED, UNAVAILABLE, BLOCKED, LOADING or ERROR. When result_status is INELIGIBLE_INPUT, the response may state the ledger reason/reference but must not expose sequence content or fabricate a score.

## 6. Output semantics

If eventually available, the two decision values correspond only to the documented source-mapped endpoint:

- PATHOGEN_CAPACITY_HUMAN_CONTEXT
- NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT

The application must present the endpoint and limitations beside the result. It must not relabel those values as clinically pathogenic/safe, infected/uninfected, species, resistance or virulence-gene outcomes.

A continuous score, probability or calibrated estimate may be exposed only if the trained artifact and protocol define its semantics. Raw logits must not be labelled probabilities. No placeholder score is allowed.

## 7. Dataset and experiment provenance references

Every AVAILABLE result must link to:

- proposed cohort manifest identity;
- source metadata revision/hash;
- acquisition/provenance receipt version;
- record eligibility-ledger version and terminal eligibility decision;
- Feature Contract/configuration identity;
- model training experiment record;
- evaluation status and protocol version;
- known dataset/leakage limitations.

References should be immutable identifiers or hashes, not mutable latest aliases.

## 8. Typed evidence record

A future evidence item should contain at least:

| Field | Meaning |
|---|---|
| evidence_type | Approved typed category; vocabulary not yet defined |
| status | present, absent, unavailable or indeterminate as explicitly defined |
| source_component | Versioned component that produced or supplied it |
| source_receipt | Immutable artifact/report reference |
| record_reference | Versioned assembly/ledger reference without sequence payload |
| value | Typed value or null |
| units | Explicit units or null |
| uncertainty | Structured uncertainty or null |
| created_at | Timestamp |
| limitations | Evidence-specific limitations |

No biological evidence vocabulary or decision rule is approved in Phase 3D. The schema is therefore a required future design input, not an invitation to invent rule contents.

## 9. Error and unavailable-result behavior

Required error classes include, at minimum:

- MODEL_UNTRAINED
- MODEL_ARTIFACT_UNAVAILABLE
- MODEL_IDENTITY_MISMATCH
- DATASET_PROVENANCE_INCOMPLETE
- INPUT_NOT_IN_ELIGIBILITY_LEDGER
- INPUT_INELIGIBLE
- FEATURE_CONTRACT_UNRESOLVED
- FEATURE_EXTRACTION_FAILED
- RESULT_NOT_VALIDATED
- REVIEW_REQUIRED
- INTERNAL_ERROR

Errors must be structured, logged without secret values or sequence payloads, and accompanied by no biological class. Retrying policy belongs to a later operational design; failures must not trigger silent model, dataset, accession, base or device substitution.

## 10. No-result behavior in the frontend

The frontend must:

1. show model and result status prominently;
2. render UNTRAINED/UNAVAILABLE/BLOCKED/ERROR as “No result available,” never as NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT;
3. preserve uncertainty and review indicators;
4. distinguish demonstration data from genuine research records;
5. avoid showing performance metrics unless linked to a verified result report;
6. avoid exposing sealed-test record details or outcomes during development;
7. identify CKKS and symbolic components as planned until evidence proves implementation.

The existing read-only research console is connected to allowlisted governance, evidence, privacy and readiness records. It remains unconnected to biological inference, and this contract does not authorize such a connection.

## 11. Audit information

Each request/result lifecycle must eventually record:

- request/correlation ID;
- received, started and completed timestamps;
- component/artifact versions;
- dataset/eligibility/feature/experiment/protocol references;
- status transitions;
- structured error codes;
- reviewer and review timestamp if applicable;
- access-control context appropriate to the future service;
- redacted logs that contain neither sequence payloads nor credentials.

Retention, authentication, authorization and telemetry policies are not implemented and require separate security/privacy review.

## 12. CKKS and trust boundary

The retained architecture uses client-side protection of a synthetic 768-vector, server-side computation of a fictional linear head over ciphertext, and client-side secret/decryption. The isolated synthetic CKKS demonstration has verified that the server receives no secret key and cannot decrypt; its receipt is `data/reports/phase3i/ckks_demo_receipt.json`. Biological model integration, trained-head integration, authentication, TLS and production key lifecycle remain `NOT_IMPLEMENTED`. The synthetic proof must never be represented as a privacy-preserving biological prediction.

## 13. Acceptance conditions for future implementation

An implementation of this contract is acceptable only when:

- model/result/review/evidence statuses remain distinct;
- no-result cannot map to a biological class;
- all identities and hashes are traceable;
- test-set protections are enforced;
- demonstration content remains explicit;
- errors do not silently substitute artifacts or inputs;
- security review covers credentials, sequence privacy and telemetry;
- integration tests use non-biological fixtures unless a separately authorized biological test is approved.

## 14. Current status

The fail-closed software contract is implemented in `src/helixguard/model_interface/contracts.py` and verified with explicit synthetic non-biological fixtures. The typed administrative evidence verifier, GET-only research console and isolated synthetic CKKS client/server proof also exist. No fitted classifier artifact, biological representation service, biological prediction endpoint or production CKKS service exists. Current model status remains `UNTRAINED`, result status remains unavailable, and the aggregate gate remains `TRAINING_READINESS_BLOCKED`.
