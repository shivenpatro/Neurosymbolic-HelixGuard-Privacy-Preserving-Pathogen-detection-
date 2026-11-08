# Typed administrative evidence specification

**Schema version:** `helixguard-evidence-v1`  
**Scope:** Administrative evidence and governance metadata only  
**Not in scope:** Biological findings, sequence evidence, predictions, classifier outputs or scientific validation

## Record contract

The normative machine-readable shape is `docs/evidence/evidence_record.schema.json`; the dependency-free runtime model is `src/helixguard/evidence/models.py`.

Every record contains:

| Field | Contract |
|---|---|
| `evidence_id` | Stable identifier unique in the review context |
| `schema_version` | Exactly `helixguard-evidence-v1` |
| `subject_reference` | Administrative subject identifier; not sequence content |
| `evidence_type` | One of the explicitly enumerated administrative types |
| `evidence_status` | Explicit state; missing and conflicting are first-class values |
| `source_reference` | Traceable local governance or synthetic-fixture source |
| `source_version` | Version of the referenced source |
| `evidence_reference` | Exact decision, receipt or record reference |
| `reviewer_reference` | Reviewer role or identifier; mandatory for approval |
| `decision_timestamp` | ISO-8601 timestamp; mandatory for approval |
| `uncertainty_status` | Explicit uncertainty classification |
| `limitation_notes` | Required explanation of scope and limitations |
| `data_classification` | `DEMONSTRATION DATA` for every Phase 3F fixture |

## Administrative evidence types

The permitted types are acquisition receipt, provenance review, source-terms review, taxonomy metadata review, BioSample metadata review, homology review status, Feature Contract approval, owner approval and experiment-record reference. These describe documentary state. They do not establish biological identity, validity, pathogenicity or model performance.

## Approval and uncertainty invariants

- `APPROVED` evidence requires both reviewer identity and decision timestamp.
- Missing evidence remains `MISSING`, `PENDING` or `REVIEW_REQUIRED`; it is never defaulted to success.
- Demonstration records require both a `DEMO-EVIDENCE-` identifier and a `DEMO-` subject.
- A typed record can support an administrative decision only for its stated scope.
- Administrative approval does not mean biological eligibility, scientific validation or a prediction.

## Phase 3E traceability

Actual project status is read from the existing Phase 3E eligibility and acquisition registers and readiness JSON. Phase 3F does not copy or mutate those decisions. The synthetic fixtures reference only their own fixture bundle and cannot be promoted into actual project evidence.

