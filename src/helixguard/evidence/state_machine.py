"""Explicit finite-state machine for administrative evidence review."""

from __future__ import annotations

from datetime import datetime

from .models import TransitionRecord
from .schema import (
    AUDIT_SCHEMA_VERSION,
    EVIDENCE_SCHEMA_VERSION,
    RULE_CATALOGUE_VERSION,
    ReviewState,
)


class TransitionError(ValueError):
    """Raised when a requested state transition violates an explicit rule."""

    def __init__(self, rule_id: str, message: str):
        super().__init__(f"{rule_id}: {message}")
        self.rule_id = rule_id
        self.message = message


ALLOWED_TRANSITIONS: dict[ReviewState, frozenset[ReviewState]] = {
    ReviewState.DRAFT: frozenset({ReviewState.EVIDENCE_PENDING}),
    ReviewState.EVIDENCE_PENDING: frozenset({
        ReviewState.PROVENANCE_REVIEW,
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.PROVENANCE_REVIEW: frozenset({
        ReviewState.GOVERNANCE_REVIEW,
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.GOVERNANCE_REVIEW: frozenset({
        ReviewState.ELIGIBILITY_PENDING,
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.ELIGIBILITY_PENDING: frozenset({
        ReviewState.APPROVAL_PENDING,
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.APPROVAL_PENDING: frozenset({
        ReviewState.APPROVED_FOR_STATED_SCOPE,
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.APPROVED_FOR_STATED_SCOPE: frozenset({
        ReviewState.REVIEW_REQUIRED,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.REVIEW_REQUIRED: frozenset({
        ReviewState.EVIDENCE_PENDING,
        ReviewState.PROVENANCE_REVIEW,
        ReviewState.GOVERNANCE_REVIEW,
        ReviewState.ELIGIBILITY_PENDING,
        ReviewState.APPROVAL_PENDING,
        ReviewState.QUARANTINED,
        ReviewState.REJECTED,
    }),
    ReviewState.QUARANTINED: frozenset({ReviewState.REVIEW_REQUIRED, ReviewState.REJECTED}),
    ReviewState.REJECTED: frozenset(),
}


class StateMachine:
    """Create deterministic transition records without changing source ledgers."""

    def transition(
        self,
        *,
        sequence_number: int,
        subject_reference: str,
        previous_state: ReviewState,
        new_state: ReviewState,
        triggering_event: str,
        evidence_reference: str,
        actor_reference: str,
        timestamp: str,
        reason: str,
        rule_id: str,
        data_classification: str,
        explicit_approval: bool = False,
    ) -> TransitionRecord:
        if new_state not in ALLOWED_TRANSITIONS[previous_state]:
            raise TransitionError(
                "FSM-001",
                f"transition {previous_state.value} -> {new_state.value} is not allowed",
            )
        required = {
            "subject_reference": subject_reference,
            "triggering_event": triggering_event,
            "evidence_reference": evidence_reference,
            "actor_reference": actor_reference,
            "timestamp": timestamp,
            "reason": reason,
            "rule_id": rule_id,
            "data_classification": data_classification,
        }
        missing = [name for name, value in required.items() if not value.strip()]
        if missing:
            raise TransitionError("FSM-002", f"transition fields are missing: {', '.join(missing)}")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise TransitionError("FSM-003", "timestamp must be ISO-8601") from exc
        if sequence_number < 1:
            raise TransitionError("FSM-004", "sequence_number must be positive")
        if new_state == ReviewState.APPROVED_FOR_STATED_SCOPE and not explicit_approval:
            raise TransitionError(
                "FSM-005",
                "APPROVED_FOR_STATED_SCOPE requires an explicit recorded approval",
            )
        return TransitionRecord(
            audit_schema_version=AUDIT_SCHEMA_VERSION,
            sequence_number=sequence_number,
            subject_reference=subject_reference,
            previous_state=previous_state,
            new_state=new_state,
            triggering_event=triggering_event,
            evidence_reference=evidence_reference,
            actor_reference=actor_reference,
            timestamp=timestamp,
            reason=reason,
            rule_id=rule_id,
            rule_version=RULE_CATALOGUE_VERSION,
            evidence_schema_version=EVIDENCE_SCHEMA_VERSION,
            data_classification=data_classification,
        )

