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
    citations: tuple[dict[str, str], ...]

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
            normalized_citations.append({
                "citation_id": _text(citation.get("citation_id"), "citation_id"),
                "reference": _text(citation.get("reference"), "citation.reference"),
                "supports": _text(citation.get("supports"), "citation.supports"),
            })
        required_roles = frozenset(_text(value, "required_role") for value in raw["required_roles"])
        supportive_roles = frozenset(_text(value, "supportive_role") for value in raw["supportive_roles"])
        if not required_roles:
            raise ValueError("rule pack requires at least one required role")
        if required_roles & supportive_roles:
            raise ValueError("required and supportive roles must be disjoint")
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
        )
