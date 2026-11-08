# Phase 3F implementation report

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Date:** 7 November 2026, Asia/Calcutta  
**Phase outcome:** COMPLETE WITHIN THE AUTHORIZED ADMINISTRATIVE EVIDENCE SCOPE  
**Governance readiness:** BLOCKED  
**Classifier status:** NOT_TRAINED

## 1. Architecture implemented

Phase 3F implements a dependency-free Python subsystem for typed administrative evidence, deterministic review transitions, explainable consistency rules and append-only local review history.

The implementation consists of:

- a versioned typed record model, `helixguard-evidence-v1`;
- an explicit ten-state finite-state machine;
- a named/versioned administrative rule catalogue;
- fail-closed validation with explicit findings and outstanding actions;
- an append-only JSON Lines audit utility with structural integrity checks;
- a read-only Phase 3E governance adapter;
- five fictional administrative fixtures and a three-event synthetic history;
- a synthetic-only CLI and twelve focused tests;
- schema, FSM, rule and future-integration documentation.

The subsystem does not contain a biological decision rule, model endpoint, sequence parser, prediction score or automatic eligibility promotion.

## 2. Files created

### Runtime package

- `src/helixguard/__init__.py`
- `src/helixguard/evidence/__init__.py`
- `src/helixguard/evidence/schema.py`
- `src/helixguard/evidence/models.py`
- `src/helixguard/evidence/state_machine.py`
- `src/helixguard/evidence/rules.py`
- `src/helixguard/evidence/validator.py`
- `src/helixguard/evidence/audit.py`
- `src/helixguard/evidence/governance.py`

### Synthetic demonstrations and tooling

- `data/demo/evidence/synthetic_evidence_fixtures.json`
- `data/demo/evidence/synthetic_review_history.jsonl`
- `tools/evidence/evidence_cli.py`
- `tests/evidence/test_evidence_engine.py`

### Documentation

- `docs/evidence/evidence_record.schema.json`
- `docs/evidence/TYPED_EVIDENCE_SPECIFICATION.md`
- `docs/evidence/FSM_SPECIFICATION.md`
- `docs/evidence/RULE_CATALOGUE.md`
- `docs/evidence/INTEGRATION_CONTRACT.md`
- `data/reports/phase3f/PHASE3F_IMPLEMENTATION_REPORT.md`

## 3. Existing files modified

None. Phase 3E registers, manifests, historical reports, model/environment files, frontend files and `PROJECT_STATE.md` were not edited.

## 4. Typed evidence contract

Every evidence record includes evidence ID, schema version, subject, administrative type/status, source and evidence references, reviewer, timestamp, uncertainty, limitations and data classification. Approved evidence requires a reviewer and ISO-8601 decision timestamp. Synthetic records require `DEMO-EVIDENCE-` and `DEMO-` prefixes plus the exact `DEMONSTRATION DATA` label.

Permitted evidence categories are limited to the administrative categories specified in the Phase 3F instruction. The record contract explicitly excludes biological findings and predictions.

## 5. FSM summary

States:

1. `DRAFT`
2. `EVIDENCE_PENDING`
3. `PROVENANCE_REVIEW`
4. `GOVERNANCE_REVIEW`
5. `ELIGIBILITY_PENDING`
6. `APPROVAL_PENDING`
7. `APPROVED_FOR_STATED_SCOPE`
8. `REVIEW_REQUIRED`
9. `QUARANTINED`
10. `REJECTED`

The normal path proceeds through the first seven states in order. Review states can explicitly branch to `REVIEW_REQUIRED`, `QUARANTINED` or `REJECTED`. Quarantine cannot transition directly to approval. Rejection is terminal in version 1.

Every transition includes the previous/new state, event, evidence reference, actor, timestamp, reason, rule ID/version, evidence version and data classification. `APPROVED_FOR_STATED_SCOPE` requires an explicit approval transition from `APPROVAL_PENDING`; the state machine cannot approve an accession or change the Phase 3E ledger.

The deliberate CLI transition `DRAFT -> APPROVED_FOR_STATED_SCOPE` was rejected by `FSM-001` with category `INVALID_TRANSITION`.

## 6. Rule catalogue

The versioned catalogue `helixguard-administrative-rules-v1` implements:

- typed record validation;
- demonstration-label separation;
- quarantine protection;
- acquisition-receipt consistency;
- provenance approval and not-verified handling;
- visible review-required status;
- explicit approval/reviewer requirements;
- unresolved-governance detection;
- conflicting-evidence detection;
- fail-closed `NO_RESULT` behavior for missing model output;
- unique evidence identifiers;
- a scoped `CONSISTENT` result only when no other finding exists.

Findings use only `CONSISTENT`, `INCOMPLETE`, `REVIEW_REQUIRED`, `INVALID_TRANSITION`, `CONFLICTING_EVIDENCE`, `QUARANTINED` and `APPROVAL_MISSING`. Each finding identifies the condition, evidence reference, rule and required administrative action.

## 7. Audit history

`AuditTrail` reads and appends JSON Lines records without replacing existing events. Before an append it validates schema versions, permitted transitions, per-subject sequence numbers and state continuity. Malformed JSON, blank lines, invalid transitions and contradictory history raise explicit errors.

The storage is deliberately described as append-only local history and **not** as cryptographically tamper-proof. The committed synthetic history is read-only demonstration material; unit tests exercise append behavior only in a temporary directory.

## 8. Synthetic demonstration results

Five fixtures are unmistakably marked `DEMONSTRATION DATA`:

| Fixture | Demonstrated result |
|---|---|
| `DEMO-COMPLETE-001` | Internally consistent administrative approval for a fictional stated scope |
| `DEMO-MISSING-PROVENANCE-002` | `INCOMPLETE`; provenance is not verified and no model result exists |
| `DEMO-CONFLICT-003` | `CONFLICTING_EVIDENCE`; contradictory source-terms evidence and invalid negative interpretation of missing output |
| `DEMO-QUARANTINED-004` | `QUARANTINED`; use remains blocked and no result exists |
| `DEMO-APPROVAL-PENDING-005` | `APPROVAL_MISSING`; no automatic approval and no result exists |

These fixtures are fictional administrative examples. They are not biological evidence, training/evaluation data or HelixGuard predictions.

## 9. Current Phase 3E integration

The read-only adapter reproduced the existing status exactly:

| Status | Count |
|---|---:|
| Proposed | 1,000 |
| Acquired | 20 |
| Outstanding | 980 |
| Provenance NOT_VERIFIED | 999 |
| Provenance REVIEW_REQUIRED | 1 |
| Eligibility NOT_ASSESSED | 980 |
| Eligibility PENDING | 19 |
| Eligibility QUARANTINED | 1 |
| Eligibility ELIGIBLE | 0 |

`GCF_000176475.1` remains the sole quarantined accession. The adapter reports `BLOCKED`, `NOT_TRAINED`, `NOT_RUN` and `NO_RESULT`; it makes no biological-validation claim. It fails rather than normalizing changed counts or quarantine identity.

## 10. CLI

Default command:

```powershell
.\.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py
```

Available commands are `summary`, `validate`, `history`, `invalid-transition` and `governance-summary`. The default and all validation demonstrations use only the fixed synthetic bundle. The CLI exposes no biological inference command and accepts no sequence/model path.

## 11. Checks performed

No dependency was installed.

| Command | Exit | Result |
|---|---:|---|
| `.venv\Scripts\python.exe -B -m unittest discover -s tests\evidence -v` | 0 | 12/12 focused tests passed |
| `.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py summary` | 0 | Five synthetic scenarios and Phase 3E summary displayed |
| `.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py validate --fixture-id DEMO-CONFLICT-003` | 0 | Both conflicts explained by named rules |
| `.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py history` | 0 | Three-event synthetic history validated/displayed |
| `.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py invalid-transition` | 0 | Invalid direct approval rejected by `FSM-001` |
| `.venv\Scripts\python.exe -B tools\evidence\evidence_cli.py governance-summary` | 0 | 1,000/20/980/0 and quarantine invariants preserved |
| `.venv\Scripts\python.exe -B tools\governance\build_governance_records.py check` | 0 | Five Phase 3E registers match deterministic rebuild |
| `.venv\Scripts\python.exe -B tools\governance\readiness_report.py --check` | 0 | Saved Phase 3E output agrees: `BLOCKED`, 1,000/20/0 |

Tests cover valid/invalid transitions, explicit approval requirements, missing provenance, conflicting evidence, quarantine protection, approval pending, no-result behavior, audit append/integrity, demonstration separation and unchanged Phase 3E governance.

## 12. Frontend status

The existing frontend was not modified or redesigned. `docs/evidence/INTEGRATION_CONTRACT.md` defines a future read-only mapping for model status, evidence completeness, review state, governance summary and demonstration indicators. It prohibits interpreting an unavailable model as a negative prediction.

## 13. Limitations and remaining work

- The audit format detects structural contradictions but is not cryptographically tamper-proof.
- No authenticated reviewer identity or authorization service exists.
- No persistent application database or concurrent-write coordinator was introduced.
- No live frontend/backend integration exists.
- Phase 3E external evidence, specialist review and approvals remain outstanding.
- The 980 proposed records remain unacquired; zero records are eligible.
- The classifier, k-mer baseline, symbolic biological rules, CKKS operations and client/server service remain unimplemented.
- Administrative consistency does not establish biological validity, scientific performance or readiness to train.

## 14. Acceptance assessment

| Criterion | Result |
|---|---|
| Versioned typed evidence schema | PASS |
| Deterministic FSM | PASS |
| Invalid transitions rejected | PASS |
| Missing/conflicting evidence explicit | PASS |
| No automatic approval | PASS |
| Phase 3E eligibility unchanged | PASS |
| Quarantined accession preserved | PASS |
| Audit history inspectable and integrity-checked | PASS |
| CLI demonstration works | PASS |
| Synthetic fixtures clearly non-biological | PASS |
| No biological/model/GPU/test-outcome access | PASS |
| No classifier-training claim | PASS |
| Existing frontend preserved | PASS |
| Git commit/index/remote unchanged | PASS; verified at handoff |

Phase 3F is complete as a software implementation phase within its administrative evidence boundary. It does not change overall governance readiness, authorize Phase 3E.1 evidence acquisition, or authorize biological feature generation or training.

## 15. Recommended next phase

The next phase should be a narrow software-integration sprint that exposes the Phase 3F summary and findings to the existing frontend through a read-only, no-inference interface, adds authenticated reviewer/authorization boundaries, and keeps all actual governance decisions human-controlled. External evidence and Feature Contract closure remain separate prerequisites; their absence must continue to block any biological execution or classifier fitting.

## 16. Non-execution declaration

Phase 3F did not open, parse, scan, decompress or transform genome archives or FASTA files. It did not load DNABERT-S or its tokenizer, use the GPU, generate embeddings or predictions, train/evaluate a classifier, inspect sealed-test outcomes, install dependencies, implement CKKS, change source manifests/labels/partitions, or stage/commit/push changes.
