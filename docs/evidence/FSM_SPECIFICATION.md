# Administrative review finite-state machine

**Rule catalogue:** `helixguard-administrative-rules-v1`  
**History schema:** `helixguard-review-history-v1`

## Purpose and boundary

The finite-state machine records administrative review progress. It is deterministic, finite-state and explainable. It is not a biological classifier, a pushdown automaton or an autonomous approval mechanism.

## States

`DRAFT`, `EVIDENCE_PENDING`, `PROVENANCE_REVIEW`, `GOVERNANCE_REVIEW`, `ELIGIBILITY_PENDING`, `APPROVAL_PENDING`, `APPROVED_FOR_STATED_SCOPE`, `REVIEW_REQUIRED`, `QUARANTINED`, and `REJECTED`.

`APPROVED_FOR_STATED_SCOPE` means only that an explicit administrative approval record exists for the named scope. It does not establish biological validity or scientific validation.

## Normal progression

`DRAFT` → `EVIDENCE_PENDING` → `PROVENANCE_REVIEW` → `GOVERNANCE_REVIEW` → `ELIGIBILITY_PENDING` → `APPROVAL_PENDING` → `APPROVED_FOR_STATED_SCOPE`

At review stages, an explicit transition may instead lead to `REVIEW_REQUIRED`, `QUARANTINED` or `REJECTED`. `REVIEW_REQUIRED` can re-enter a named review stage. `QUARANTINED` can move only to `REVIEW_REQUIRED` or `REJECTED`. `REJECTED` is terminal in version 1.

## Transition requirements

Every accepted transition records previous/new state, event, evidence reference, actor, ISO-8601 timestamp, reason, rule identifier, rule version, evidence schema version and data classification. Empty fields, non-positive sequence numbers and malformed timestamps are rejected.

An approval transition requires:

1. the previous state to be `APPROVAL_PENDING`;
2. the transition to be explicitly marked as an approval event;
3. non-empty evidence, actor and reason fields;
4. subsequent rule validation of the complete review context.

The state machine never changes `data/governance/eligibility_ledger.csv`. It creates transition records only when called by an authorized surrounding workflow.

## Invalid-transition behavior

`FSM-001` rejects disallowed state edges; `FSM-002` rejects missing transition fields; `FSM-003` rejects malformed timestamps; `FSM-004` rejects invalid sequence numbers; and `FSM-005` rejects an approval transition without an explicit approval flag. The CLI demonstrates `DRAFT` → `APPROVED_FOR_STATED_SCOPE` being rejected.

