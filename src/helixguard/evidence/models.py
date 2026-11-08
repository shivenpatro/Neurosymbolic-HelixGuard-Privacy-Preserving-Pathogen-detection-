"""Typed records used by the deterministic evidence subsystem."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from .schema import (
    EVIDENCE_SCHEMA_VERSION,
    EvidenceStatus,
    EvidenceType,
    FindingCategory,
    ReviewState,
    UncertaintyStatus,
)


def _required(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")


def _timestamp(value: str, field_name: str) -> None:
    _required(value, field_name)
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 timestamp") from exc


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    schema_version: str
    subject_reference: str
    evidence_type: EvidenceType
    evidence_status: EvidenceStatus
    source_reference: str
    source_version: str
    evidence_reference: str
    reviewer_reference: str
    decision_timestamp: str
    uncertainty_status: UncertaintyStatus
    limitation_notes: str
    data_classification: str

    def validate(self) -> None:
        for name in (
            "evidence_id",
            "subject_reference",
            "source_reference",
            "source_version",
            "evidence_reference",
            "limitation_notes",
            "data_classification",
        ):
            _required(getattr(self, name), name)
        if self.schema_version != EVIDENCE_SCHEMA_VERSION:
            raise ValueError(
                f"schema_version must be {EVIDENCE_SCHEMA_VERSION}, got {self.schema_version}"
            )
        if self.decision_timestamp:
            _timestamp(self.decision_timestamp, "decision_timestamp")
        if self.evidence_status == EvidenceStatus.APPROVED:
            _required(self.reviewer_reference, "reviewer_reference")
            _timestamp(self.decision_timestamp, "decision_timestamp")
        if self.data_classification == "DEMONSTRATION DATA":
            if not self.evidence_id.startswith("DEMO-EVIDENCE-"):
                raise ValueError("demonstration evidence_id must start with DEMO-EVIDENCE-")
            if not self.subject_reference.startswith("DEMO-"):
                raise ValueError("demonstration subject_reference must start with DEMO-")

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "EvidenceRecord":
        record = cls(
            evidence_id=raw["evidence_id"],
            schema_version=raw["schema_version"],
            subject_reference=raw["subject_reference"],
            evidence_type=EvidenceType(raw["evidence_type"]),
            evidence_status=EvidenceStatus(raw["evidence_status"]),
            source_reference=raw["source_reference"],
            source_version=raw["source_version"],
            evidence_reference=raw["evidence_reference"],
            reviewer_reference=raw.get("reviewer_reference", ""),
            decision_timestamp=raw.get("decision_timestamp", ""),
            uncertainty_status=UncertaintyStatus(raw["uncertainty_status"]),
            limitation_notes=raw["limitation_notes"],
            data_classification=raw["data_classification"],
        )
        record.validate()
        return record

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        raw["evidence_type"] = self.evidence_type.value
        raw["evidence_status"] = self.evidence_status.value
        raw["uncertainty_status"] = self.uncertainty_status.value
        return raw


@dataclass(frozen=True)
class ReviewContext:
    subject_reference: str
    data_classification: str
    current_state: ReviewState
    acquisition_status: str
    acquisition_receipt_reference: str
    provenance_status: str
    provenance_approval_reference: str
    eligibility_status: str
    governance_fields: dict[str, str]
    approval_reference: str
    reviewer_reference: str
    model_output_status: str
    interpreted_result: str
    evidence_records: tuple[EvidenceRecord, ...] = field(default_factory=tuple)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ReviewContext":
        return cls(
            subject_reference=raw["subject_reference"],
            data_classification=raw["data_classification"],
            current_state=ReviewState(raw["current_state"]),
            acquisition_status=raw["acquisition_status"],
            acquisition_receipt_reference=raw.get("acquisition_receipt_reference", ""),
            provenance_status=raw["provenance_status"],
            provenance_approval_reference=raw.get("provenance_approval_reference", ""),
            eligibility_status=raw["eligibility_status"],
            governance_fields=dict(raw.get("governance_fields", {})),
            approval_reference=raw.get("approval_reference", ""),
            reviewer_reference=raw.get("reviewer_reference", ""),
            model_output_status=raw.get("model_output_status", "MISSING"),
            interpreted_result=raw.get("interpreted_result", "NO_RESULT"),
            evidence_records=tuple(EvidenceRecord.from_dict(item) for item in raw.get("evidence_records", [])),
        )


@dataclass(frozen=True)
class RuleFinding:
    rule_id: str
    rule_version: str
    category: FindingCategory
    condition: str
    evidence_reference: str
    outstanding_action: str

    def to_dict(self) -> dict[str, str]:
        raw = asdict(self)
        raw["category"] = self.category.value
        return raw


@dataclass(frozen=True)
class TransitionRecord:
    audit_schema_version: str
    sequence_number: int
    subject_reference: str
    previous_state: ReviewState
    new_state: ReviewState
    triggering_event: str
    evidence_reference: str
    actor_reference: str
    timestamp: str
    reason: str
    rule_id: str
    rule_version: str
    evidence_schema_version: str
    data_classification: str

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        raw["previous_state"] = self.previous_state.value
        raw["new_state"] = self.new_state.value
        return raw

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TransitionRecord":
        return cls(
            audit_schema_version=raw["audit_schema_version"],
            sequence_number=int(raw["sequence_number"]),
            subject_reference=raw["subject_reference"],
            previous_state=ReviewState(raw["previous_state"]),
            new_state=ReviewState(raw["new_state"]),
            triggering_event=raw["triggering_event"],
            evidence_reference=raw["evidence_reference"],
            actor_reference=raw["actor_reference"],
            timestamp=raw["timestamp"],
            reason=raw["reason"],
            rule_id=raw["rule_id"],
            rule_version=raw["rule_version"],
            evidence_schema_version=raw["evidence_schema_version"],
            data_classification=raw["data_classification"],
        )
