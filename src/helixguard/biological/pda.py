"""Mechanism-aware bacterial evidence verifier and ablation comparators."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .schema import BiologicalEvent, BiologicalRulePack


@dataclass(frozen=True)
class VerificationResult:
    variant: str
    status: str
    rule_id: str
    rule_version: str
    events_processed: int
    required_roles_found: tuple[str, ...]
    required_roles_missing: tuple[str, ...]
    maximum_stack_depth: int
    trace: tuple[dict[str, Any], ...]
    findings: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _events(values: Iterable[BiologicalEvent | dict[str, Any]]) -> list[BiologicalEvent]:
    return [value if isinstance(value, BiologicalEvent) else BiologicalEvent.from_dict(value) for value in values]


def _within(child: dict[str, Any], parent: dict[str, Any]) -> bool:
    return (
        child["accession"] == parent["accession"]
        and child["contig_id"] == parent["contig_id"]
        and child["coordinate_system"] == parent["coordinate_system"]
        and parent["start"] <= child["start"] < child["end"] <= parent["end"]
    )


class BiologicalPDA:
    """Validate record/region/cluster/mechanism nesting and evidence binding."""

    def __init__(self, rule_pack: BiologicalRulePack, *, allow_draft: bool = False):
        executable = {"SUPPORTED_FOR_PINNED_RESEARCH_DEMO", "RESEARCH_VALIDATED"}
        if rule_pack.status not in executable and not allow_draft:
            raise ValueError(
                "biological execution requires RESEARCH_VALIDATED or "
                "SUPPORTED_FOR_PINNED_RESEARCH_DEMO status"
            )
        self.rule_pack = rule_pack

    def _location_failure(
        self, location: dict[str, Any], role: Any, stack: list[dict[str, Any]], record_accession: str | None
    ) -> tuple[str, str] | None:
        """Return (code, message) when a gene location violates the rule's containment contract."""
        rule = self.rule_pack
        if rule.same_accession and location["accession"] != record_accession:
            return "BIO-PDA-023", "gene accession differs from the active record accession"
        if rule.same_contig:
            outer = next((frame for frame in stack if frame["kind"] == "region"), None)
            if outer is None or location["contig_id"] != outer["location"]["contig_id"]:
                return "BIO-PDA-024", "gene contig differs from the active contig"
        if len(stack) < 2 or stack[-2]["kind"] != "cluster":
            return "BIO-PDA-014", "gene coordinates are outside the active cluster"
        container = stack[-2]
        if isinstance(role, str) and rule.scope_for(role) == "region":
            container = stack[-3] if len(stack) >= 3 and stack[-3]["kind"] == "region" else None
        if container is None or not _within(location, container["location"]):
            if rule.same_locus or (isinstance(role, str) and rule.scope_for(role) == "region"):
                return "BIO-PDA-025", "gene coordinates are outside the permitted locus or region"
            return "BIO-PDA-014", "gene coordinates are outside the active cluster"
        return None

    def _relationship_findings(
        self,
        findings: list[dict[str, str]],
        role_events: dict[str, list[str]],
        bound_genes: list[tuple[str, str, dict[str, Any]]],
    ) -> None:
        """End-of-stream cardinality and role-order checks over already-bound genes."""
        rule = self.rule_pack
        for entry in rule.role_cardinality:
            observed = role_events.get(entry.role, [])
            count = len(observed)
            if count == 0:
                continue  # an absent required role is reported as BIO-PDA-022 (INCOMPLETE)
            if entry.maximum is not None and count > entry.maximum:
                findings.append({
                    "event_id": observed[entry.maximum], "code": "BIO-PDA-026",
                    "message": f"role {entry.role} bound {count} times; permitted maximum is {entry.maximum}",
                })
            elif count < entry.minimum:
                findings.append({
                    "event_id": "END_OF_STREAM", "code": "BIO-PDA-026",
                    "message": f"role {entry.role} bound {count} times; required minimum is {entry.minimum}",
                })
        if len(rule.role_order) >= 2:
            first: dict[str, tuple[str, dict[str, Any]]] = {}
            for role, event_id, location in bound_genes:
                if role in rule.role_order and role not in first:
                    first[role] = (event_id, location)
            if all(role in first for role in rule.role_order):
                strands = {first[role][1].get("strand") for role in rule.role_order}
                if len(strands) != 1 or not strands <= {"+", "-"}:
                    findings.append({
                        "event_id": first[rule.role_order[-1]][0], "code": "BIO-PDA-027",
                        "message": "ordered roles must share one defined strand",
                    })
                else:
                    sign = 1 if strands == {"+"} else -1
                    # 5' coordinate in transcription direction: start on +, end on -.
                    positions = [
                        first[role][1]["start"] if sign == 1 else -first[role][1]["end"]
                        for role in rule.role_order
                    ]
                    for index in range(1, len(positions)):
                        if positions[index] <= positions[index - 1]:
                            findings.append({
                                "event_id": first[rule.role_order[index]][0], "code": "BIO-PDA-028",
                                "message": (
                                    f"role {rule.role_order[index]} does not follow "
                                    f"{rule.role_order[index - 1]} in transcription order"
                                ),
                            })
                            break

    def verify(self, values: Iterable[BiologicalEvent | dict[str, Any]]) -> VerificationResult:
        events = _events(values)
        stack: list[dict[str, Any]] = []
        trace: list[dict[str, Any]] = []
        findings: list[dict[str, str]] = []
        roles: set[str] = set()
        role_events: dict[str, list[str]] = {}
        bound_genes: list[tuple[str, str, dict[str, Any]]] = []
        seen_event_ids: set[str] = set()
        record_id: str | None = None
        record_accession: str | None = None
        max_depth = 0
        unknown = False
        conflict = False

        def finding(code: str, message: str, event: BiologicalEvent) -> None:
            findings.append({"event_id": event.event_id, "code": code, "message": message})

        def top(kind: str) -> dict[str, Any] | None:
            return stack[-1] if stack and stack[-1]["kind"] == kind else None

        for index, event in enumerate(events):
            before = [frame["kind"] for frame in stack]
            operation = "NONE"
            event_finding_count = len(findings)
            if event.event_id in seen_event_ids:
                finding("BIO-PDA-001", "event identifiers must be unique", event)
            seen_event_ids.add(event.event_id)
            if record_id is not None and event.record_id != record_id:
                finding("BIO-PDA-002", "all events must belong to one record", event)

            payload = event.payload
            if event.event_type == "RECORD_BEGIN":
                if stack or record_id is not None:
                    finding("BIO-PDA-003", "record must open exactly once at the root", event)
                else:
                    record_id = event.record_id
                    record_accession = str(payload.get("accession", "")).strip()
                    if not record_accession:
                        finding("BIO-PDA-004", "record start requires an accession.version", event)
                    else:
                        stack.append({"kind": "record", "id": event.record_id})
                        operation = "PUSH_RECORD"
            elif event.event_type == "REGION_BEGIN":
                location = payload.get("genomic_location")
                region_depth = sum(1 for frame in stack if frame["kind"] == "region")
                if (
                    isinstance(location, dict) and top("region") is not None
                    and region_depth < self.rule_pack.max_region_depth
                ):
                    # Additive: a rule may allow one source-bounded sub-region inside a contig region.
                    parent = stack[-1]["location"]
                    if location["accession"] != record_accession:
                        finding("BIO-PDA-006", "region accession does not match the active record", event)
                    elif not _within(location, parent):
                        finding("BIO-PDA-029", "nested region coordinates are outside the enclosing region", event)
                    else:
                        stack.append({"kind": "region", "id": payload.get("region_id"), "location": location})
                        operation = "PUSH_REGION"
                elif top("record") is None or not isinstance(location, dict):
                    finding("BIO-PDA-005", "region must open directly inside a record with coordinates", event)
                elif location["accession"] != record_accession:
                    finding("BIO-PDA-006", "region accession does not match the active record", event)
                else:
                    stack.append({"kind": "region", "id": payload.get("region_id"), "location": location})
                    operation = "PUSH_REGION"
            elif event.event_type == "CLUSTER_BEGIN":
                location = payload.get("genomic_location")
                region = top("region")
                if region is None or not isinstance(location, dict):
                    finding("BIO-PDA-007", "cluster must open inside a region with coordinates", event)
                elif not _within(location, region["location"]):
                    finding("BIO-PDA-008", "cluster coordinates are outside the active region", event)
                else:
                    stack.append({"kind": "cluster", "id": payload.get("cluster_id"), "location": location})
                    operation = "PUSH_CLUSTER"
            elif event.event_type == "MECHANISM_BEGIN":
                cluster = top("cluster")
                if cluster is None:
                    finding("BIO-PDA-009", "mechanism must open inside a cluster", event)
                elif payload.get("rule_id") != self.rule_pack.rule_id:
                    finding("BIO-PDA-010", "mechanism references a different rule pack", event)
                elif payload.get("mechanism_type") != self.rule_pack.mechanism_type:
                    finding("BIO-PDA-011", "mechanism type does not match the rule pack", event)
                else:
                    stack.append({"kind": "mechanism", "id": self.rule_pack.rule_id})
                    operation = "PUSH_MECHANISM"
            elif event.event_type == "GENE_ANNOTATION":
                mechanism = top("mechanism")
                location = payload.get("genomic_location")
                role = payload.get("mechanism_role")
                database = event.source.get("database")
                if mechanism is None or not isinstance(location, dict):
                    finding("BIO-PDA-012", "gene annotation must occur inside an active mechanism", event)
                elif database not in self.rule_pack.allowed_databases:
                    finding("BIO-PDA-013", "gene evidence source is not allowed by the rule pack", event)
                elif (location_failure := self._location_failure(location, role, stack, record_accession)) is not None:
                    finding(location_failure[0], location_failure[1], event)
                elif role not in self.rule_pack.required_roles | self.rule_pack.supportive_roles:
                    finding("BIO-PDA-015", "gene mechanism role is not defined by the rule pack", event)
                else:
                    roles.add(role)
                    role_events.setdefault(role, []).append(event.event_id)
                    bound_genes.append((role, event.event_id, location))
                    operation = "BIND_GENE_ROLE"
            elif event.event_type == "SOURCE_ASSERTION":
                if top("mechanism") is None:
                    finding("BIO-PDA-016", "source assertion must be inside an active mechanism", event)
                elif event.source.get("database") not in self.rule_pack.allowed_databases:
                    finding("BIO-PDA-017", "source assertion is not allowed by the rule pack", event)
                else:
                    operation = "BIND_SOURCE"
            elif event.event_type == "CONTEXT_ASSERTION":
                if not stack:
                    finding("BIO-PDA-018", "context assertion requires an active record", event)
                else:
                    operation = "BIND_CONTEXT"
            elif event.event_type == "CONTRADICTION":
                conflict = True
                operation = "MARK_CONFLICT"
            elif event.event_type == "EVIDENCE_UNKNOWN":
                unknown = True
                operation = "MARK_INCOMPLETE"
            elif event.event_type in {"MECHANISM_END", "CLUSTER_END", "REGION_END", "RECORD_END"}:
                expected = {
                    "MECHANISM_END": "mechanism", "CLUSTER_END": "cluster",
                    "REGION_END": "region", "RECORD_END": "record",
                }[event.event_type]
                if top(expected) is None:
                    finding("BIO-PDA-019", f"{expected} close does not match the stack top", event)
                else:
                    stack.pop()
                    operation = f"POP_{expected.upper()}"
            else:
                finding("BIO-PDA-020", "unsupported biological event", event)

            max_depth = max(max_depth, len(stack))
            trace.append({
                "event_index": index,
                "event_id": event.event_id,
                "event_type": event.event_type,
                "stack_before": before,
                "operation": operation,
                "stack_after": [frame["kind"] for frame in stack],
                "outcome": "PASS" if len(findings) == event_finding_count else "FAIL",
            })

        missing = sorted(self.rule_pack.required_roles - roles)
        if stack:
            findings.append({"event_id": "END_OF_STREAM", "code": "BIO-PDA-021", "message": "event stream ended with unclosed biological scopes"})
        if missing:
            findings.append({"event_id": "END_OF_STREAM", "code": "BIO-PDA-022", "message": f"missing required roles: {', '.join(missing)}"})
        self._relationship_findings(findings, role_events, bound_genes)
        if conflict:
            status = "CONFLICT"
        elif findings:
            status = "VIOLATION" if any(item["code"] != "BIO-PDA-022" for item in findings) else "INCOMPLETE"
        elif unknown:
            status = "INCOMPLETE"
        else:
            status = "FORMALLY_COMPLETE"
        return VerificationResult(
            variant="FULL_PDA",
            status=status,
            rule_id=self.rule_pack.rule_id,
            rule_version=self.rule_pack.rule_version,
            events_processed=len(events),
            required_roles_found=tuple(sorted(roles & self.rule_pack.required_roles)),
            required_roles_missing=tuple(missing),
            maximum_stack_depth=max_depth,
            trace=tuple(trace),
            findings=tuple(findings),
        )


def _simple_variant(
    events: list[BiologicalEvent], rule_pack: BiologicalRulePack, variant: str
) -> VerificationResult:
    """Ablation comparators intentionally omit full coordinate/stack semantics."""
    roles = {
        event.payload.get("mechanism_role")
        for event in events
        if event.event_type == "GENE_ANNOTATION"
        and event.source.get("database") in rule_pack.allowed_databases
    }
    roles.discard(None)
    missing = sorted(rule_pack.required_roles - roles)
    contradiction = any(event.event_type == "CONTRADICTION" for event in events)
    unknown = any(event.event_type == "EVIDENCE_UNKNOWN" for event in events)
    findings: list[dict[str, str]] = []
    sequence = [event.event_type for event in events]
    if variant == "FSM" and sequence:
        order = {
            "RECORD_BEGIN": 0, "REGION_BEGIN": 1, "CLUSTER_BEGIN": 2,
            "MECHANISM_BEGIN": 3, "SOURCE_ASSERTION": 4, "CONTEXT_ASSERTION": 4,
            "GENE_ANNOTATION": 4, "MECHANISM_END": 5, "CLUSTER_END": 6,
            "REGION_END": 7, "RECORD_END": 8,
        }
        positions = [order.get(value, 4) for value in sequence if value not in {"CONTRADICTION", "EVIDENCE_UNKNOWN"}]
        if positions != sorted(positions):
            findings.append({"event_id": "EVENT_STREAM", "code": "BIO-FSM-001", "message": "event order violates the finite-state sequence"})
    if variant == "STACK_DISABLED":
        for begin, end in (("RECORD_BEGIN", "RECORD_END"), ("REGION_BEGIN", "REGION_END"), ("CLUSTER_BEGIN", "CLUSTER_END"), ("MECHANISM_BEGIN", "MECHANISM_END")):
            if sequence.count(begin) != sequence.count(end):
                findings.append({"event_id": "EVENT_STREAM", "code": "BIO-STACKLESS-001", "message": f"unbalanced {begin}/{end} events"})
    if missing:
        findings.append({"event_id": "END_OF_STREAM", "code": "BIO-ABLATION-002", "message": f"missing required roles: {', '.join(missing)}"})
    if contradiction:
        status = "CONFLICT"
    elif findings or unknown:
        status = "INCOMPLETE" if missing or unknown else "VIOLATION"
    else:
        status = "FORMALLY_COMPLETE"
    return VerificationResult(
        variant=variant,
        status=status,
        rule_id=rule_pack.rule_id,
        rule_version=rule_pack.rule_version,
        events_processed=len(events),
        required_roles_found=tuple(sorted(roles & rule_pack.required_roles)),
        required_roles_missing=tuple(missing),
        maximum_stack_depth=0,
        trace=(),
        findings=tuple(findings),
    )


def compare_variants(
    values: Iterable[BiologicalEvent | dict[str, Any]],
    rule_pack: BiologicalRulePack,
    *,
    allow_draft: bool = False,
) -> dict[str, VerificationResult]:
    events = _events(values)
    return {
        "FLAT_RULES": _simple_variant(events, rule_pack, "FLAT_RULES"),
        "FSM": _simple_variant(events, rule_pack, "FSM"),
        "FULL_PDA": BiologicalPDA(rule_pack, allow_draft=allow_draft).verify(events),
        "STACK_DISABLED": _simple_variant(events, rule_pack, "STACK_DISABLED"),
    }
