# Administrative rule catalogue

**Version:** `helixguard-administrative-rules-v1`

These rules test documentary consistency. They do not encode biological thresholds, eligibility algorithms or classifier decisions.

| Rule | Administrative check | Fail-closed outcome |
|---|---|---|
| ADM-000 | Typed evidence shape is valid | `INCOMPLETE` |
| ADM-001 | Demonstration subject and label agree | `CONFLICTING_EVIDENCE` |
| ADM-002 | Quarantine is visible and not represented as approval | `QUARANTINED`; conflict if contradicted |
| ADM-003 | `ACQUIRED` has a receipt reference | `INCOMPLETE` |
| ADM-004 | `VERIFIED` provenance has an approval reference | `APPROVAL_MISSING` |
| ADM-004A | `NOT_VERIFIED` provenance remains incomplete | `INCOMPLETE` |
| ADM-005 | Provenance `REVIEW_REQUIRED` is visible in review state | `REVIEW_REQUIRED` |
| ADM-006 | Approved state has decision and reviewer references | `APPROVAL_MISSING` |
| ADM-006A | Approval-pending state does not self-approve | `APPROVAL_MISSING` |
| ADM-007 | Approved state has no unresolved governance fields | `INCOMPLETE` |
| ADM-008 | Contradictory evidence is surfaced | `CONFLICTING_EVIDENCE` |
| ADM-009 | Missing/unavailable model output maps only to `NO_RESULT` | `INCOMPLETE` or `CONFLICTING_EVIDENCE` |
| ADM-010 | Evidence identifiers are unique | `CONFLICTING_EVIDENCE` |
| ADM-011 | No rule failure exists for the stated administrative scope | `CONSISTENT` |

Each finding carries the rule identifier/version, failed condition, evidence reference and outstanding administrative action. More than one category may apply. `CONSISTENT` appears only when no other finding exists.

The engine does not convert an administrative finding into a biological decision. A future rule change requires a new rule-catalogue version and corresponding evidence/review migration decision.

