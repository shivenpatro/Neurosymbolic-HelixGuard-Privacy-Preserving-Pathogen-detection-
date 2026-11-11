"""Versioned biological evidence and mechanism rule-pack contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


EVENT_TYPES = {
    "RECORD_BEGIN", "REGION_BEGIN", "REGION_END", "GENE_ANNOTATION",
    "CLUSTER_BEGIN", "CLUSTER_END", "MECHANISM_BEGIN", "MECHANISM_END",
    "SOURCE_ASSERTION", "CONTEXT_ASSERTION", "CONTRADICTION",
    "EVIDENCE_UNKNOWN", "RECORD_END",
}
COORDINATE_SYSTEMS = {"0-based-half-open", "1-based-inclusive"}
RULE_STATUSES = {
    "DRAFT_REQUIRES_REAL_EVIDENCE",
    "DRAFT_REQUIRES_REVIEW",  # additive: generic drafts awaiting human biological review
    "SUPPORTED_FOR_PINNED_RESEARCH_DEMO",
    "RESEARCH_VALIDATED",  # retained for backwards compatibility with historical receipts
    "RETIRED",
}


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True)
class BiologicalEvent:
    schema_version: str
    event_id: str
    record_id: str
    event_type: str
    payload: dict[str, Any]
    source: dict[str, Any]

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "BiologicalEvent":
        required = {"schema_version", "event_id", "record_id", "event_type", "payload", "source"}
        missing = sorted(required - set(raw))
        if missing:
            raise ValueError(f"biological event missing fields: {', '.join(missing)}")
        if set(raw) != required:
            raise ValueError("biological event contains unsupported fields")
        if raw["schema_version"] != "helixguard-biological-event-v1":
            raise ValueError("unsupported biological event schema")
        event_type = _text(raw["event_type"], "event_type")
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unsupported biological event type: {event_type}")
        if not isinstance(raw["payload"], dict) or not isinstance(raw["source"], dict):
            raise ValueError("event payload and source must be objects")
        source = dict(raw["source"])
        for field in ("database", "release", "reference", "retrieved_at"):
            _text(source.get(field), f"source.{field}")
        payload = dict(raw["payload"])
        location = payload.get("genomic_location")
        if location is not None:
            if not isinstance(location, dict):
                raise ValueError("genomic_location must be an object")
            for field in ("accession", "contig_id", "coordinate_system"):
                _text(location.get(field), f"genomic_location.{field}")
            if location["coordinate_system"] not in COORDINATE_SYSTEMS:
                raise ValueError("unsupported coordinate system")
            start, end = location.get("start"), location.get("end")
            if not isinstance(start, int) or not isinstance(end, int) or start < 0 or end <= start:
                raise ValueError("genomic coordinates must satisfy 0 <= start < end")
            if location.get("strand") not in {"+", "-", "."}:
                raise ValueError("strand must be +, - or .")
        return cls(
            schema_version=raw["schema_version"],
            event_id=_text(raw["event_id"], "event_id"),
            record_id=_text(raw["record_id"], "record_id"),
            event_type=event_type,
            payload=payload,
            source=source,
        )


SUPPORTED_ROLE_ORDER_BASES = {"strand_aware_five_prime_coordinate"}
SUPPORTED_ROLE_SCOPES = {"locus", "region"}
_CONSTRAINT_KEYS = {
    "same_accession", "same_contig", "same_locus", "role_scope", "role_order", "max_region_depth",
}


@dataclass(frozen=True)
class RoleCardinality:
    """Inclusive bound on how many gene annotations may bind one mechanism role."""

    role: str
    minimum: int
    maximum: int | None


def _strict_int(value: Any, name: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _parse_cardinality(
    raw: Any, required: frozenset[str], supportive: frozenset[str]
) -> tuple[RoleCardinality, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, dict):
        raise ValueError("role_cardinality must be an object")
    entries: list[RoleCardinality] = []
    for role, spec in sorted(raw.items()):
        role = _text(role, "role_cardinality role")
        if role not in required | supportive:
            raise ValueError(f"role_cardinality names an undefined role: {role}")
        if not isinstance(spec, dict) or not spec or set(spec) - {"exact", "min", "max"}:
            raise ValueError(f"role_cardinality for {role} must use exact, min and/or max")
        if "exact" in spec:
            if set(spec) != {"exact"}:
                raise ValueError(f"role_cardinality for {role} cannot mix exact with min/max")
            count = _strict_int(spec["exact"], f"{role}.exact")
            minimum, maximum = count, count
        else:
            minimum = _strict_int(spec.get("min", 0), f"{role}.min")
            maximum = None if spec.get("max") is None else _strict_int(spec["max"], f"{role}.max")
            if maximum is not None and maximum < minimum:
                raise ValueError(f"role_cardinality for {role} has max below min")
        if role in required and minimum < 1:
            raise ValueError(f"required role {role} must have a minimum cardinality of at least 1")
        if role not in required and minimum != 0:
            raise ValueError(f"supportive role {role} must have a minimum cardinality of 0")
        entries.append(RoleCardinality(role, minimum, maximum))
    return tuple(entries)


@dataclass(frozen=True)
class BiologicalRulePack:
    rule_id: str
    rule_version: str
    domain: str
    mechanism_type: str
    organism_scope: tuple[str, ...]
    required_roles: frozenset[str]
    supportive_roles: frozenset[str]
    allowed_databases: frozenset[str]
    status: str
    citations: tuple[dict[str, Any], ...]
    # Additive relationship contract.  Defaults reproduce the original behaviour exactly.
    role_cardinality: tuple[RoleCardinality, ...] = ()
    same_accession: bool = False
    same_contig: bool = False
    same_locus: bool = False
    role_scope: tuple[tuple[str, str], ...] = ()
    role_order: tuple[str, ...] = ()
    role_order_basis: str = ""
    max_region_depth: int = 1

    def scope_for(self, role: str) -> str:
        """Container a gene of ``role`` must lie in: ``locus`` (cluster) or ``region``."""
        return dict(self.role_scope).get(role, "locus")

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "BiologicalRulePack":
        required = {
            "schema_version", "rule_id", "rule_version", "domain", "mechanism_type",
            "organism_scope", "required_roles", "supportive_roles", "source_policy",
            "status", "citations",
        }
        missing = sorted(required - set(raw))
        if missing:
            raise ValueError(f"rule pack missing fields: {', '.join(missing)}")
        if raw["schema_version"] != "helixguard-biological-rule-pack-v1":
            raise ValueError("unsupported biological rule-pack schema")
        if raw["domain"] != "bacteria":
            raise ValueError("only bacterial rule packs are enabled")
        status = _text(raw["status"], "status")
        if status not in RULE_STATUSES:
            raise ValueError("unsupported rule-pack status")
        source_policy = raw["source_policy"]
        if not isinstance(source_policy, dict) or not source_policy.get("allowed_databases"):
            raise ValueError("rule pack requires allowed evidence databases")
        citations = raw["citations"]
        if not isinstance(citations, list) or not citations:
            raise ValueError("rule pack requires at least one citation")
        normalized_citations = []
        for citation in citations:
            if not isinstance(citation, dict):
                raise ValueError("citation must be an object")
            normalized = {
                "citation_id": _text(citation.get("citation_id"), "citation_id"),
                "reference": _text(citation.get("reference"), "citation.reference"),
                "supports": _text(citation.get("supports"), "citation.supports"),
            }
            if "doi" in citation:  # additive: DOI is a string when known, otherwise explicit null
                doi = citation["doi"]
                normalized["doi"] = None if doi is None else _text(doi, "citation.doi")
            normalized_citations.append(normalized)
        required_roles = frozenset(_text(value, "required_role") for value in raw["required_roles"])
        supportive_roles = frozenset(_text(value, "supportive_role") for value in raw["supportive_roles"])
        if not required_roles:
            raise ValueError("rule pack requires at least one required role")
        if required_roles & supportive_roles:
            raise ValueError("required and supportive roles must be disjoint")
        cardinality = _parse_cardinality(raw.get("role_cardinality"), required_roles, supportive_roles)
        constraints = raw.get("constraints", {})
        if not isinstance(constraints, dict) or set(constraints) - _CONSTRAINT_KEYS:
            raise ValueError("rule-pack constraints contain unsupported fields")
        flags = {}
        for key in ("same_accession", "same_contig", "same_locus"):
            value = constraints.get(key, False)
            if not isinstance(value, bool):
                raise ValueError(f"constraint {key} must be boolean")
            flags[key] = value
        scopes_raw = constraints.get("role_scope", {})
        if not isinstance(scopes_raw, dict):
            raise ValueError("constraint role_scope must be an object")
        scopes: list[tuple[str, str]] = []
        for role, scope in sorted(scopes_raw.items()):
            if role not in required_roles | supportive_roles or scope not in SUPPORTED_ROLE_SCOPES:
                raise ValueError(f"invalid role_scope entry: {role!r}")
            scopes.append((role, scope))
        order_raw = constraints.get("role_order")
        role_order: tuple[str, ...] = ()
        order_basis = ""
        if order_raw is not None:
            if not isinstance(order_raw, dict) or set(order_raw) != {"basis", "roles"}:
                raise ValueError("role_order requires exactly basis and roles")
            order_basis = _text(order_raw["basis"], "role_order.basis")
            if order_basis not in SUPPORTED_ROLE_ORDER_BASES:
                raise ValueError("unsupported role_order basis")
            if not isinstance(order_raw["roles"], list) or len(order_raw["roles"]) < 2:
                raise ValueError("role_order.roles requires at least two roles")
            role_order = tuple(_text(value, "role_order role") for value in order_raw["roles"])
            if len(set(role_order)) != len(role_order) or not set(role_order) <= required_roles | supportive_roles:
                raise ValueError("role_order roles must be distinct and defined by the rule")
        max_region_depth = _strict_int(constraints.get("max_region_depth", 1), "max_region_depth", minimum=1)
        if max_region_depth > 2:
            raise ValueError("max_region_depth above 2 is not supported")
        return cls(
            rule_id=_text(raw["rule_id"], "rule_id"),
            rule_version=_text(raw["rule_version"], "rule_version"),
            domain="bacteria",
            mechanism_type=_text(raw["mechanism_type"], "mechanism_type"),
            organism_scope=tuple(_text(value, "organism_scope") for value in raw["organism_scope"]),
            required_roles=required_roles,
            supportive_roles=supportive_roles,
            allowed_databases=frozenset(
                _text(value, "allowed_database") for value in source_policy["allowed_databases"]
            ),
            status=status,
            citations=tuple(normalized_citations),
            role_cardinality=cardinality,
            same_accession=flags["same_accession"],
            same_contig=flags["same_contig"],
            same_locus=flags["same_locus"],
            role_scope=tuple(scopes),
            role_order=role_order,
            role_order_basis=order_basis,
            max_region_depth=max_region_depth,
        )
