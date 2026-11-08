"""Generic typed-provenance pushdown verifier for synthetic software demonstrations.

This grammar verifies nested package/source/claim scopes and evidence bindings.
It is deliberately domain-neutral: it is NOT a biological rule pack and does
not establish biological validity or pathogenicity.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable


GRAMMAR_ID = "helixguard-generic-provenance-pda-v1"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SCOPE_TYPES = {"package", "source", "claim"}


@dataclass(frozen=True)
class PDAResult:
    status: str
    grammar_id: str
    data_classification: str
    events_processed: int
    evidence_bindings: int
    maximum_stack_depth: int
    trace: tuple[dict[str, Any], ...]
    findings: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "grammar_id": self.grammar_id,
            "data_classification": self.data_classification,
            "events_processed": self.events_processed,
            "evidence_bindings": self.evidence_bindings,
            "maximum_stack_depth": self.maximum_stack_depth,
            "trace": list(self.trace),
            "findings": list(self.findings),
        }


class PushdownVerifier:
    """Verify properly nested provenance scopes with parent-bound evidence."""

    def verify(self, events: Iterable[dict[str, Any]]) -> PDAResult:
        materialized = list(events)
        if len(materialized) > 10_000:
            raise ValueError("event stream exceeds the 10,000-event safety limit")
        if not materialized:
            return PDAResult(
                status="INCOMPLETE",
                grammar_id=GRAMMAR_ID,
                data_classification="DEMONSTRATION DATA",
                events_processed=0,
                evidence_bindings=0,
                maximum_stack_depth=0,
                trace=(),
                findings=({
                    "event_index": "0",
                    "code": "PDA-E013",
                    "message": "an empty event stream cannot establish a complete provenance structure",
                },),
            )

        stack: list[dict[str, Any]] = []
        seen_scopes: set[str] = set()
        seen_evidence: set[str] = set()
        claim_bindings: dict[str, int] = {}
        trace: list[dict[str, Any]] = []
        findings: list[dict[str, str]] = []
        max_depth = 0
        processed = 0

        def fail(code: str, message: str, index: int) -> None:
            findings.append({"event_index": str(index), "code": code, "message": message})

        for index, event in enumerate(materialized):
            if not isinstance(event, dict):
                fail("PDA-E001", "event must be an object", index)
                break
            event_type = event.get("event_type")
            before = [frame["scope_id"] for frame in stack]
            operation = "NONE"
            outcome = "PASS"
            message = "Event accepted under the generic provenance grammar."

            if event_type == "OPEN_SCOPE":
                scope_type = event.get("scope_type")
                scope_id = event.get("scope_id")
                parent_id = event.get("parent_scope_id")
                if scope_type not in _SCOPE_TYPES or not isinstance(scope_id, str) or not scope_id.strip():
                    fail("PDA-E002", "scope type or scope identifier is invalid", index)
                elif scope_id in seen_scopes:
                    fail("PDA-E003", "scope identifiers must be globally unique", index)
                else:
                    expected_parent = {"package": None, "source": "package", "claim": "source"}[scope_type]
                    actual_parent = stack[-1]["scope_type"] if stack else None
                    actual_parent_id = stack[-1]["scope_id"] if stack else None
                    if actual_parent != expected_parent or parent_id != actual_parent_id:
                        fail("PDA-E004", "scope is not nested under its declared parent type and identifier", index)
                    else:
                        frame = {"scope_type": scope_type, "scope_id": scope_id, "parent_scope_id": parent_id}
                        stack.append(frame)
                        seen_scopes.add(scope_id)
                        if scope_type == "claim":
                            claim_bindings[scope_id] = 0
                        operation = "PUSH"
                        max_depth = max(max_depth, len(stack))
            elif event_type == "ATTACH_EVIDENCE":
                if len(stack) != 3 or stack[-1]["scope_type"] != "claim":
                    fail("PDA-E005", "evidence must be attached inside a claim nested in a source and package", index)
                else:
                    evidence_id = event.get("evidence_id")
                    claim_id = event.get("claim_scope_id")
                    source_id = event.get("source_scope_id")
                    source_ref = event.get("source_reference")
                    digest = event.get("content_sha256")
                    active_claim = stack[-1]["scope_id"]
                    active_source = stack[-2]["scope_id"]
                    if not isinstance(evidence_id, str) or not evidence_id.strip() or evidence_id in seen_evidence:
                        fail("PDA-E006", "evidence identifier is missing or duplicated", index)
                    elif claim_id != active_claim or source_id != active_source:
                        fail("PDA-E007", "evidence references a claim/source outside the active stack scope", index)
                    elif not isinstance(source_ref, str) or not source_ref.strip() or not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                        fail("PDA-E008", "evidence source reference or SHA-256 digest is invalid", index)
                    else:
                        seen_evidence.add(evidence_id)
                        claim_bindings[active_claim] += 1
                        operation = "BIND"
                        message = "Evidence bound to the active claim and its active source scope."
            elif event_type == "CLOSE_SCOPE":
                scope_id = event.get("scope_id")
                if not stack or stack[-1]["scope_id"] != scope_id:
                    fail("PDA-E009", "scope close does not match the top of the stack", index)
                elif stack[-1]["scope_type"] == "claim" and claim_bindings.get(scope_id, 0) == 0:
                    fail("PDA-E010", "claim cannot close without at least one valid evidence binding", index)
                else:
                    stack.pop()
                    operation = "POP"
                    message = "Top scope closed in last-in-first-out order."
            else:
                fail("PDA-E011", "unsupported event type", index)

            if findings:
                outcome = "REJECT"
                message = findings[-1]["message"]
            processed = index + 1
            trace.append({
                "event_index": index,
                "event_type": str(event_type),
                "operation": operation,
                "stack_before": before,
                "stack_after": [frame["scope_id"] for frame in stack],
                "outcome": outcome,
                "message": message,
            })
            if findings:
                break

        if not findings and stack:
            findings.append({
                "event_index": str(processed),
                "code": "PDA-E012",
                "message": "event stream ended with one or more unclosed scopes",
            })
        if findings:
            status = "VIOLATION" if findings[0]["code"] != "PDA-E012" else "INCOMPLETE"
        else:
            status = "FORMALLY_COMPLETE"

        return PDAResult(
            status=status,
            grammar_id=GRAMMAR_ID,
            data_classification="DEMONSTRATION DATA",
            events_processed=processed,
            evidence_bindings=len(seen_evidence),
            maximum_stack_depth=max_depth,
            trace=tuple(trace),
            findings=tuple(findings),
        )
