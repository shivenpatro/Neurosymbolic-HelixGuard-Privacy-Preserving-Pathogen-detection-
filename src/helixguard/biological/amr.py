"""Conservative AMRFinderPlus/MicroBIGG-E TSV evidence adapter.

The adapter never converts an AMR hit into a pathogenicity, virulence or
clinical-resistance verdict.  It accepts a pinned result row and emits a simple
control bundle for comparison with the hierarchical T3SS PDA route.
"""

from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from typing import Any

from .schema import BiologicalEvent, BiologicalRulePack


@dataclass(frozen=True)
class AMRBundle:
    events: tuple[dict[str, Any], ...]
    receipt: dict[str, Any]

    def validated_events(self) -> tuple[BiologicalEvent, ...]:
        return tuple(BiologicalEvent.from_dict(event) for event in self.events)


def _first(row: dict[str, str], *names: str) -> str | None:
    normalized = {key.strip().lower().replace(" ", "_"): value.strip() for key, value in row.items() if key}
    for name in names:
        value = normalized.get(name.lower().replace(" ", "_"))
        if value:
            return value
    return None


def _number(value: str | None, label: str) -> float | None:
    if value is None or value in {"-", "NA", "N/A"}:
        return None
    try:
        result = float(value.rstrip("%"))
    except ValueError as exc:
        raise ValueError(f"invalid AMRFinderPlus {label}: {value!r}") from exc
    if "%" in value or result > 1:
        result /= 100.0
    if not 0 <= result <= 1:
        raise ValueError(f"AMRFinderPlus {label} must be between 0 and 1")
    return result


def build_amr_control_bundle(
    *,
    tsv_text: str,
    accession: str,
    software_version: str,
    database_version: str,
    exported_at: str,
    source_query: str,
    rule_pack: BiologicalRulePack,
) -> AMRBundle:
    """Build a one-hit AMR control bundle from an explicitly pinned export."""
    if rule_pack.mechanism_type != "single_gene_amr_control":
        raise ValueError("AMR adapter requires the single-gene AMR control rule")
    if "NCBI_AMRFINDERPLUS" not in rule_pack.allowed_databases:
        raise ValueError("AMR rule does not allow NCBI_AMRFINDERPLUS evidence")
    if not all(isinstance(value, str) and value.strip() for value in
               (tsv_text, accession, software_version, database_version, exported_at, source_query)):
        raise ValueError("AMRFinderPlus export identity fields are required")
    reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
    rows = list(reader)
    if not reader.fieldnames or not rows or any(None in row for row in rows):
        raise ValueError("AMRFinderPlus TSV is empty or malformed")
    eligible: list[dict[str, str]] = []
    for row in rows:
        category = (_first(row, "element_subtype", "subtype", "element_type", "type") or "").upper()
        gene = _first(row, "gene_symbol", "gene", "symbol", "element_symbol")
        contig = _first(row, "contig_id", "contig", "sequence_name")
        start = _first(row, "start", "start_position")
        end = _first(row, "stop", "end", "end_position")
        if gene and contig and start and end and (not category or "AMR" in category or "CORE" in category):
            eligible.append(row)
    if not eligible:
        raise ValueError("AMRFinderPlus TSV contains no coordinate-bound core AMR element")
    eligible.sort(key=lambda row: (
        _first(row, "gene_symbol", "gene", "symbol", "element_symbol") or "",
        _first(row, "contig_id", "contig", "sequence_name") or "",
        int(_first(row, "start", "start_position") or 0),
    ))
    row = eligible[0]
    gene = _first(row, "gene_symbol", "gene", "symbol", "element_symbol")
    contig = _first(row, "contig_id", "contig", "sequence_name")
    start = int(_first(row, "start", "start_position") or 0)
    end = int(_first(row, "stop", "end", "end_position") or 0)
    if start < 1 or end < start:
        raise ValueError("AMRFinderPlus coordinates must be 1-based inclusive")
    strand = _first(row, "strand") or "."
    if strand not in {"+", "-", "."}:
        raise ValueError("AMRFinderPlus strand must be +, - or .")
    identity = _number(_first(row, "%_identity", "%_identity_to_reference", "percent_identity", "identity"), "identity")
    coverage = _number(_first(row, "%_coverage_of_reference_sequence", "%_coverage_of_reference", "percent_coverage", "coverage"), "coverage")
    evidence_assembly = _first(row, "assembly")
    source = {
        "database": "NCBI_AMRFINDERPLUS", "release": database_version,
        "reference": "https://www.ncbi.nlm.nih.gov/pathogens/antimicrobial-resistance/AMRFinder/",
        "retrieved_at": exported_at, "software_version": software_version,
        "source_query": source_query,
        "export_sha256": hashlib.sha256(tsv_text.encode("utf-8")).hexdigest(),
    }
    if evidence_assembly:
        source["evidence_assembly_accession"] = evidence_assembly
    record_id = f"{accession}:AMR-CONTROL"
    location = {"accession": accession, "contig_id": contig, "coordinate_system": "1-based-inclusive",
                "start": start, "end": end, "strand": strand}
    scope = {**location, "start": 1, "end": max(end, 1), "strand": "."}
    counter = 0

    def event(kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        nonlocal counter
        counter += 1
        return {"schema_version": "helixguard-biological-event-v1",
                "event_id": f"{record_id}:E{counter:03d}", "record_id": record_id,
                "event_type": kind, "payload": payload or {}, "source": source}

    events = (
        event("RECORD_BEGIN", {"accession": accession, "domain": "bacteria"}),
        event("REGION_BEGIN", {"region_id": contig, "genomic_location": scope}),
        event("CLUSTER_BEGIN", {"cluster_id": f"{contig}:{gene}", "genomic_location": location}),
        event("MECHANISM_BEGIN", {"rule_id": rule_pack.rule_id, "mechanism_type": rule_pack.mechanism_type}),
        event("SOURCE_ASSERTION", {"assertion": "Versioned AMRFinderPlus core AMR annotation"}),
        event("GENE_ANNOTATION", {
            "gene_id": _first(row, "protein_identifier", "element_symbol", "gene_symbol") or gene,
            "gene_symbol": gene, "product": _first(row, "element_name", "name") or gene,
            "method": _first(row, "method") or "NOT_REPORTED", "mechanism_role": "amr_gene",
            "identity": identity, "coverage": coverage, "genomic_location": location,
        }),
        event("MECHANISM_END"), event("CLUSTER_END"), event("REGION_END"), event("RECORD_END"),
    )
    tuple(BiologicalEvent.from_dict(value) for value in events)
    return AMRBundle(events=events, receipt={
        "receipt_version": "helixguard-amrfinderplus-evidence-receipt-v1",
        "assembly_accession": accession, "software_version": software_version,
        "evidence_assembly_accession": evidence_assembly,
        "database_version": database_version, "exported_at": exported_at,
        "source_query": source_query, "export_sha256": source["export_sha256"],
        "selected_gene": gene, "selected_contig": contig, "selected_start": start,
        "selected_end": end, "identity": identity, "coverage": coverage,
        "claim": "AMR annotation evidence", "not_a_pathogen_label": True,
        "not_a_virulence_verdict": True, "not_a_clinical_resistance_verdict": True,
    })
