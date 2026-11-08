#!/usr/bin/env python3
"""Synthetic-only CLI for the HelixGuard administrative evidence engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from helixguard.evidence.audit import AuditTrail  # noqa: E402
from helixguard.evidence.governance import governance_summary  # noqa: E402
from helixguard.evidence.models import ReviewContext  # noqa: E402
from helixguard.evidence.schema import ReviewState  # noqa: E402
from helixguard.evidence.state_machine import StateMachine, TransitionError  # noqa: E402
from helixguard.evidence.validator import EvidenceValidator  # noqa: E402


FIXTURES = ROOT / "data/demo/evidence/synthetic_evidence_fixtures.json"
HISTORY = ROOT / "data/demo/evidence/synthetic_review_history.jsonl"


def fixture_payload() -> dict:
    payload = json.loads(FIXTURES.read_text(encoding="utf-8"))
    if payload.get("data_classification") != "DEMONSTRATION DATA":
        raise ValueError("synthetic fixture bundle lacks the required DEMONSTRATION DATA label")
    return payload


def contexts() -> dict[str, ReviewContext]:
    return {
        raw["fixture_id"]: ReviewContext.from_dict(raw)
        for raw in fixture_payload()["fixtures"]
    }


def command_validate(fixture_id: str | None) -> dict:
    selected = contexts()
    if fixture_id:
        if fixture_id not in selected:
            raise ValueError(f"unknown demonstration fixture: {fixture_id}")
        selected = {fixture_id: selected[fixture_id]}
    validator = EvidenceValidator()
    return {
        "data_classification": "DEMONSTRATION DATA",
        "results": {key: validator.validate(value).to_dict() for key, value in selected.items()},
    }


def command_summary() -> dict:
    validation = command_validate(None)
    return {
        "data_classification": "DEMONSTRATION DATA",
        "notice": "Fictional administrative software demonstration; no biological result exists.",
        "fixture_count": len(validation["results"]),
        "current_states": {
            key: context.current_state.value for key, context in contexts().items()
        },
        "validation": validation["results"],
        "governance": governance_summary(ROOT),
    }


def command_history() -> dict:
    records = AuditTrail(HISTORY).read()
    return {
        "data_classification": "DEMONSTRATION DATA",
        "storage": "append-only JSON Lines; not cryptographically tamper-proof",
        "records": [record.to_dict() for record in records],
    }


def command_invalid_transition() -> dict:
    try:
        StateMachine().transition(
            sequence_number=1,
            subject_reference="DEMO-SUBJECT-INVALID-TRANSITION",
            previous_state=ReviewState.DRAFT,
            new_state=ReviewState.APPROVED_FOR_STATED_SCOPE,
            triggering_event="DEMO_DIRECT_APPROVAL_ATTEMPT",
            evidence_reference="DEMO-EVIDENCE-INVALID",
            actor_reference="DEMO-REVIEWER-ROLE",
            timestamp="2026-11-07T12:30:00+00:00",
            reason="Deliberate invalid transition demonstration.",
            rule_id="FSM-001",
            data_classification="DEMONSTRATION DATA",
            explicit_approval=True,
        )
    except TransitionError as exc:
        return {
            "data_classification": "DEMONSTRATION DATA",
            "category": "INVALID_TRANSITION",
            "rule_id": exc.rule_id,
            "explanation": exc.message,
            "outstanding_action": "Follow the explicit review path and record required evidence.",
        }
    raise RuntimeError("invalid transition was unexpectedly accepted")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Validate fictional administrative evidence; performs no biological inference."
    )
    result.add_argument(
        "command",
        nargs="?",
        default="summary",
        choices=("summary", "validate", "history", "invalid-transition", "governance-summary"),
    )
    result.add_argument("--fixture-id", help="Optional DEMO fixture identifier for validate")
    return result


def main() -> int:
    args = parser().parse_args()
    try:
        if args.command == "summary":
            output = command_summary()
        elif args.command == "validate":
            output = command_validate(args.fixture_id)
        elif args.command == "history":
            output = command_history()
        elif args.command == "invalid-transition":
            output = command_invalid_transition()
        else:
            output = governance_summary(ROOT)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "result": "NO_RESULT"}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

