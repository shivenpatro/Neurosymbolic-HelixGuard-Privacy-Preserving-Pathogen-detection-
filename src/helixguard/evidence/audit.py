"""Append-only JSON Lines review history with structural integrity checks."""

from __future__ import annotations

import json
from pathlib import Path

from .models import TransitionRecord
from .schema import AUDIT_SCHEMA_VERSION, EVIDENCE_SCHEMA_VERSION
from .state_machine import ALLOWED_TRANSITIONS


class AuditIntegrityError(ValueError):
    """Raised when review history is malformed or internally contradictory."""


class AuditTrail:
    """Store append-only local history; this is not cryptographically tamper-proof."""

    def __init__(self, path: Path):
        self.path = path

    def read(self) -> list[TransitionRecord]:
        if not self.path.exists():
            return []
        records: list[TransitionRecord] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    raise AuditIntegrityError(f"blank audit line at {line_number}")
                try:
                    records.append(TransitionRecord.from_dict(json.loads(line)))
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    raise AuditIntegrityError(f"malformed audit line {line_number}: {exc}") from exc
        self.validate(records)
        return records

    def validate(self, records: list[TransitionRecord]) -> None:
        by_subject: dict[str, list[TransitionRecord]] = {}
        for record in records:
            if record.audit_schema_version != AUDIT_SCHEMA_VERSION:
                raise AuditIntegrityError(f"unsupported audit schema: {record.audit_schema_version}")
            if record.evidence_schema_version != EVIDENCE_SCHEMA_VERSION:
                raise AuditIntegrityError(f"unsupported evidence schema: {record.evidence_schema_version}")
            if record.new_state not in ALLOWED_TRANSITIONS[record.previous_state]:
                raise AuditIntegrityError(
                    f"history contains invalid transition {record.previous_state.value} -> {record.new_state.value}"
                )
            by_subject.setdefault(record.subject_reference, []).append(record)
        for subject, subject_records in by_subject.items():
            expected_sequence = 1
            previous = None
            for record in subject_records:
                if record.sequence_number != expected_sequence:
                    raise AuditIntegrityError(
                        f"{subject} has sequence {record.sequence_number}; expected {expected_sequence}"
                    )
                if previous is not None and record.previous_state != previous.new_state:
                    raise AuditIntegrityError(
                        f"{subject} history is discontinuous at sequence {record.sequence_number}"
                    )
                expected_sequence += 1
                previous = record

    def append(self, record: TransitionRecord) -> None:
        existing = self.read()
        subject_records = [item for item in existing if item.subject_reference == record.subject_reference]
        expected_sequence = len(subject_records) + 1
        if record.sequence_number != expected_sequence:
            raise AuditIntegrityError(
                f"append sequence {record.sequence_number}; expected {expected_sequence} for {record.subject_reference}"
            )
        if subject_records and record.previous_state != subject_records[-1].new_state:
            raise AuditIntegrityError("append would create a discontinuous subject history")
        candidate = [*existing, record]
        self.validate(candidate)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record.to_dict(), sort_keys=True) + "\n")

