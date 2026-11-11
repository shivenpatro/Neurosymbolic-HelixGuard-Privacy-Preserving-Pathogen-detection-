"""Convert pinned NCBI PGAP GFF3 annotations into biological PDA events.

The adapter is deliberately conservative: mappings are accession-, release-,
contig-, gene- and product-bound.  A missing or changed annotation fails closed
instead of being guessed from a gene name alone.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote

from .schema import BiologicalEvent, BiologicalRulePack


@dataclass(frozen=True)
class GffFeature:
    sequence_id: str
    source: str
    feature_type: str
    start: int
    end: int
    strand: str
    attributes: dict[str, str]


@dataclass(frozen=True)
class AnnotationBundle:
    events: tuple[dict[str, Any], ...]
    receipt: dict[str, Any]

    def validated_events(self) -> tuple[BiologicalEvent, ...]:
        return tuple(BiologicalEvent.from_dict(event) for event in self.events)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _attributes(raw: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for item in raw.split(";"):
        if not item:
            continue
        key, separator, value = item.partition("=")
        if not separator or not key:
            raise ValueError(f"malformed GFF3 attribute: {item!r}")
        values[unquote(key)] = unquote(value)
    return values


def _parse_gff3_lines(lines: Iterable[str]) -> tuple[dict[str, str], dict[str, tuple[int, int]], tuple[GffFeature, ...]]:
    metadata: dict[str, str] = {}
    sequence_regions: dict[str, tuple[int, int]] = {}
    features: list[GffFeature] = []
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.rstrip("\n\r")
        if not line:
            continue
        if line.startswith("##sequence-region "):
            parts = line.split()
            if len(parts) != 4:
                raise ValueError(f"invalid sequence-region pragma at line {line_number}")
            sequence_regions[parts[1]] = (int(parts[2]), int(parts[3]))
            continue
        if line.startswith("#!"):
            key, separator, value = line[2:].partition(" ")
            if separator:
                metadata[key] = value.strip()
            continue
        if line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 9:
            raise ValueError(f"GFF3 line {line_number} does not contain nine fields")
        start, end = int(fields[3]), int(fields[4])
        if start < 1 or end < start:
            raise ValueError(f"invalid 1-based inclusive interval at line {line_number}")
        features.append(GffFeature(
            sequence_id=fields[0], source=fields[1], feature_type=fields[2], start=start,
            end=end, strand=fields[6], attributes=_attributes(fields[8]),
        ))
    if not sequence_regions:
        raise ValueError("GFF3 has no sequence-region declarations")
    return metadata, sequence_regions, tuple(features)


def parse_gff3(path: Path) -> tuple[dict[str, str], dict[str, tuple[int, int]], tuple[GffFeature, ...]]:
    """Parse the GFF3 fields used by the evidence adapter."""
    with path.open("r", encoding="utf-8") as handle:
        return _parse_gff3_lines(handle)


def parse_gff3_text(text: str) -> tuple[dict[str, str], dict[str, tuple[int, int]], tuple[GffFeature, ...]]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("GFF3 text is empty")
    return _parse_gff3_lines(io.StringIO(text))


def build_explicit_t3ss_bundle(
    *, gff_text: str, accession: str, annotation_metadata: dict[str, Any],
    role_mapping: dict[str, Any], rule_pack: BiologicalRulePack,
) -> AnnotationBundle:
    """Build a draft T3SS bundle only from explicit exact role selectors.

    This path never guesses roles from product substrings.  A structurally
    complete output remains a research-review artifact unless its exact source
    package is separately pinned like the capstone Salmonella demonstration.
    """
    _, regions, features = parse_gff3_text(gff_text)
    required_metadata = {"annotation_release", "annotation_pipeline", "retrieved_at", "source_uri"}
    missing = sorted(required_metadata - set(annotation_metadata))
    if missing:
        raise ValueError(f"annotation metadata missing fields: {', '.join(missing)}")
    contig = str(role_mapping.get("contig_id", "")).strip()
    selectors = role_mapping.get("selectors")
    if not contig or contig not in regions or not isinstance(selectors, list) or not selectors:
        raise ValueError("explicit role mapping requires a declared GFF3 contig and selectors")
    cds = [feature for feature in features if feature.sequence_id == contig and feature.feature_type == "CDS"]
    selected: list[tuple[str, GffFeature]] = []
    for selector in selectors:
        if not isinstance(selector, dict) or set(selector) != {"mechanism_role", "gene", "product"}:
            raise ValueError("every role selector must contain exactly mechanism_role, gene and product")
        role, gene, product = (str(selector[key]).strip() for key in ("mechanism_role", "gene", "product"))
        if role not in rule_pack.required_roles | rule_pack.supportive_roles:
            raise ValueError(f"role is absent from the T3SS rule: {role}")
        matches = [feature for feature in cds if feature.attributes.get("gene") == gene
                   and feature.attributes.get("product") == product]
        if len(matches) != 1:
            raise ValueError(f"expected one exact GFF3 match for {gene}/{product}; found {len(matches)}")
        selected.append((role, matches[0]))
    missing_roles = sorted(rule_pack.required_roles - {role for role, _ in selected})
    if missing_roles:
        raise ValueError(f"role mapping omits required roles: {', '.join(missing_roles)}")
    selected.sort(key=lambda item: (item[1].start, item[1].end))
    region_start, region_end = regions[contig]
    cluster_start = min(feature.start for _, feature in selected)
    cluster_end = max(feature.end for _, feature in selected)
    source = {
        "database": "NCBI_PGAP", "release": str(annotation_metadata["annotation_release"]),
        "reference": str(annotation_metadata["source_uri"]),
        "retrieved_at": str(annotation_metadata["retrieved_at"]),
        "annotation_pipeline": str(annotation_metadata["annotation_pipeline"]),
        "gff_sha256": hashlib.sha256(gff_text.encode("utf-8")).hexdigest(),
    }
    record_id = f"{accession}:{contig}:T3SS-EXPLICIT"
    counter = 0

    def event(kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        nonlocal counter
        counter += 1
        return {"schema_version": "helixguard-biological-event-v1",
                "event_id": f"{record_id}:E{counter:03d}", "record_id": record_id,
                "event_type": kind, "payload": payload or {}, "source": source}

    values = [
        event("RECORD_BEGIN", {"accession": accession, "domain": "bacteria"}),
        event("REGION_BEGIN", {"region_id": contig,
              "genomic_location": _scope_location(accession, contig, region_start, region_end)}),
        event("CLUSTER_BEGIN", {"cluster_id": f"{contig}:T3SS",
              "genomic_location": _scope_location(accession, contig, cluster_start, cluster_end)}),
        event("MECHANISM_BEGIN", {"rule_id": rule_pack.rule_id,
              "mechanism_type": rule_pack.mechanism_type}),
        event("SOURCE_ASSERTION", {"assertion": "Explicit exact GFF3 role mapping"}),
    ]
    for role, feature in selected:
        values.append(event("GENE_ANNOTATION", {
            "gene_id": feature.attributes.get("ID"), "gene_symbol": feature.attributes.get("gene"),
            "product": feature.attributes.get("product"), "mechanism_role": role,
            "genomic_location": _location(accession, feature),
        }))
    values.extend([event("MECHANISM_END"), event("CLUSTER_END"),
                   event("REGION_END"), event("RECORD_END")])
    tuple(BiologicalEvent.from_dict(value) for value in values)
    return AnnotationBundle(events=tuple(values), receipt={
        "receipt_version": "helixguard-explicit-gff3-evidence-receipt-v1",
        "assembly_accession": accession, "annotation_release": source["release"],
        "annotation_pipeline": source["annotation_pipeline"], "gff_sha256": source["gff_sha256"],
        "selected_features": [{"role": role, "gene": feature.attributes.get("gene"),
                               "product": feature.attributes.get("product"), "start": feature.start,
                               "end": feature.end} for role, feature in selected],
        "claim_boundary": "Explicit source-bound T3SS evidence; not a pathogen label or clinical diagnosis.",
    })


def _load_object(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return raw


def _load_first_jsonl(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        first = handle.readline()
    if not first.strip():
        raise ValueError(f"{path} is empty")
    raw = json.loads(first)
    if not isinstance(raw, dict):
        raise ValueError(f"{path} first record must be an object")
    return raw


def _location(accession: str, feature: GffFeature) -> dict[str, Any]:
    return {
        "accession": accession,
        "contig_id": feature.sequence_id,
        "coordinate_system": "1-based-inclusive",
        "start": feature.start,
        "end": feature.end,
        "strand": feature.strand,
    }


def _scope_location(accession: str, contig: str, start: int, end: int) -> dict[str, Any]:
    return {
        "accession": accession,
        "contig_id": contig,
        "coordinate_system": "1-based-inclusive",
        "start": start,
        "end": end,
        "strand": ".",
    }


T3SS_PROFILE: dict[str, Any] = {
    "record_suffix": "SPI-1-T3SS",
    "cluster_id_suffix": "SPI-1",
    "source_assertion": "Exact NCBI PGAP CDS annotations satisfy the pinned role mapping",
    "context_assertion": "human-associated bacterial research screening",
    "evidence_basis": "curated_annotation",
    "receipt_claim_boundary": (
        "This receipt validates a source-supported T3SS annotation hierarchy. "
        "It is not by itself a pathogen label, clinical diagnosis, or universal virulence assertion."
    ),
}
_REQUIRED_PROFILE_KEYS = {
    "record_suffix", "cluster_id_suffix", "source_assertion", "context_assertion",
    "evidence_basis", "receipt_claim_boundary",
}


def build_pgap_t3ss_bundle(
    *,
    gff_path: Path,
    assembly_report_path: Path,
    mapping_path: Path,
    rule_pack_path: Path,
    source_package_path: Path,
    retrieved_at: str,
) -> AnnotationBundle:
    """Build a pinned real-annotation T3SS event bundle (thin wrapper, behaviour unchanged)."""
    return build_pgap_mechanism_bundle(
        gff_path=gff_path, assembly_report_path=assembly_report_path, mapping_path=mapping_path,
        rule_pack_path=rule_pack_path, source_package_path=source_package_path,
        retrieved_at=retrieved_at, default_profile=T3SS_PROFILE,
    )


def build_pgap_mechanism_bundle(
    *,
    gff_path: Path,
    assembly_report_path: Path,
    mapping_path: Path,
    rule_pack_path: Path,
    source_package_path: Path,
    retrieved_at: str,
    default_profile: dict[str, Any] | None = None,
    receipt_extra: dict[str, Any] | None = None,
) -> AnnotationBundle:
    """Build a pinned real-annotation event bundle for any mechanism rule pack.

    The mapping file must give exact expected gene symbols and product text (and
    may add exact ``locus_tag``/``protein_id``).  This function will not infer a
    role from a partial or fuzzy match.  Mechanism-specific wording, record/cluster
    naming and optional source-bounded enclosing regions come from the mapping's
    ``mechanism_profile`` (or ``default_profile``); nothing is hard-coded to T3SS.
    """
    mapping = _load_object(mapping_path)
    profile = {**(default_profile or {}), **(mapping.get("mechanism_profile") or {})}
    missing_profile = sorted(_REQUIRED_PROFILE_KEYS - set(profile))
    if missing_profile:
        raise ValueError(f"mechanism profile missing fields: {', '.join(missing_profile)}")
    extended = bool(profile.get("extended_receipt", False))
    enclosing_specs = profile.get("enclosing_regions") or []
    rule_raw = _load_object(rule_pack_path)
    rule = BiologicalRulePack.from_dict(rule_raw)
    if rule.status not in {"SUPPORTED_FOR_PINNED_RESEARCH_DEMO", "RESEARCH_VALIDATED"}:
        raise ValueError("real PGAP bundle requires a pinned research-supported rule pack")

    assembly = _load_first_jsonl(assembly_report_path)
    metadata, sequence_regions, features = parse_gff3(gff_path)
    accession = str(mapping["assembly_accession"])
    contig = str(mapping["contig_id"])
    expected_release = str(mapping["annotation_release"])
    actual_accession = str(assembly.get("accession", ""))
    annotation_info = assembly.get("annotationInfo", {})
    actual_release = str(annotation_info.get("name", ""))
    if actual_accession != accession:
        raise ValueError(f"assembly mismatch: expected {accession}, got {actual_accession}")
    if actual_release != expected_release:
        raise ValueError(f"annotation release mismatch: expected {expected_release}, got {actual_release}")
    if metadata.get("genome-build-accession") != f"NCBI_Assembly:{accession}":
        raise ValueError("GFF3 genome-build accession does not match the pinned assembly")
    if metadata.get("annotation-source") != f"NCBI RefSeq {expected_release}":
        raise ValueError("GFF3 annotation source does not match the pinned release")
    if contig not in sequence_regions:
        raise ValueError(f"pinned contig {contig} is absent from the GFF3")

    actual_package_hash = sha256_file(source_package_path)
    expected_package_hash = str(mapping["source_package_sha256"]).lower()
    if actual_package_hash.lower() != expected_package_hash:
        raise ValueError("source package SHA-256 does not match the pinned mapping")

    cds_by_gene: dict[str, list[GffFeature]] = {}
    for feature in features:
        gene = feature.attributes.get("gene")
        if feature.feature_type == "CDS" and gene and feature.sequence_id == contig:
            cds_by_gene.setdefault(gene, []).append(feature)

    selected: list[tuple[str, GffFeature]] = []
    observed_roles: set[str] = set()
    for selector in mapping["selectors"]:
        role = str(selector["mechanism_role"])
        gene = str(selector["gene"])
        product = str(selector["product"])
        candidates = [
            feature for feature in cds_by_gene.get(gene, [])
            if feature.attributes.get("product") == product
        ]
        if len(candidates) != 1:
            raise ValueError(
                f"expected exactly one pinned CDS for {gene!r}/{product!r}; found {len(candidates)}"
            )
        for optional in ("locus_tag", "protein_id"):  # additive exact-identity pins
            if optional in selector and candidates[0].attributes.get(optional) != str(selector[optional]):
                raise ValueError(f"pinned {optional} for {gene!r} does not match the GFF3 feature")
        for optional, actual in (("start", candidates[0].start), ("end", candidates[0].end),
                                 ("strand", candidates[0].strand)):
            if optional in selector and selector[optional] != actual:
                raise ValueError(f"pinned {optional} for {gene!r} does not match the GFF3 feature")
        if role not in rule.required_roles | rule.supportive_roles:
            raise ValueError(f"mapping role {role!r} is absent from the rule pack")
        selected.append((role, candidates[0]))
        observed_roles.add(role)
    missing = sorted(rule.required_roles - observed_roles)
    if missing:
        raise ValueError(f"mapping omits required roles: {', '.join(missing)}")

    selected.sort(key=lambda item: (item[1].start, item[1].end, item[0]))

    def interval(roles: Iterable[str] | None) -> tuple[int, int]:
        chosen = [feature for role, feature in selected if roles is None or role in set(roles)]
        if not chosen:
            raise ValueError("an interval derivation selects no mapped features")
        return min(feature.start for feature in chosen), max(feature.end for feature in chosen)

    cluster_start, cluster_end = interval(profile.get("locus_roles"))
    region_start, region_end = sequence_regions[contig]
    enclosing: list[dict[str, Any]] = []
    for spec in enclosing_specs:
        if not isinstance(spec, dict) or not {"region_id_suffix", "region_kind", "derivation_note"} <= set(spec):
            raise ValueError("enclosing region specs require region_id_suffix, region_kind and derivation_note")
        start, end = interval(spec.get("derived_from_roles"))
        enclosing.append({
            "region_id": f"{contig}:{spec['region_id_suffix']}", "region_kind": spec["region_kind"],
            "derivation_note": spec["derivation_note"], "start": start, "end": end,
        })
    source = {
        "database": "NCBI_PGAP",
        "release": expected_release,
        "reference": f"https://www.ncbi.nlm.nih.gov/datasets/genome/{accession}/",
        "retrieved_at": retrieved_at,
        "evidence_basis": profile["evidence_basis"],
        "annotation_pipeline": str(annotation_info.get("pipeline", "")),
        "annotation_software_version": str(annotation_info.get("softwareVersion", "")),
        "source_package_sha256": actual_package_hash,
        "gff_sha256": sha256_file(gff_path),
    }
    record_id = f"{accession}:{contig}:{profile['record_suffix']}"
    counter = 0

    def event(event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        nonlocal counter
        counter += 1
        return {
            "schema_version": "helixguard-biological-event-v1",
            "event_id": f"{record_id}:E{counter:03d}",
            "record_id": record_id,
            "event_type": event_type,
            "payload": payload or {},
            "source": source,
        }

    contig_payload: dict[str, Any] = {
        "region_id": contig,
        "genomic_location": _scope_location(accession, contig, region_start, region_end),
    }
    if enclosing:
        contig_payload["region_kind"] = "contig"
    cluster_payload: dict[str, Any] = {
        "cluster_id": f"{contig}:{profile['cluster_id_suffix']}",
        "genomic_location": _scope_location(accession, contig, cluster_start, cluster_end),
    }
    if profile.get("cluster_label"):
        cluster_payload["cluster_label"] = profile["cluster_label"]
    if profile.get("locus_roles"):
        cluster_payload["interval_derivation"] = (
            "union of the mapped annotations whose roles are: " + ", ".join(profile["locus_roles"])
        )

    events = [
        event("RECORD_BEGIN", {
            "accession": accession,
            "domain": "bacteria",
            "organism": assembly.get("organism", {}).get("organismName"),
            "tax_id": assembly.get("organism", {}).get("taxId"),
            "biosample": assembly.get("assemblyInfo", {}).get("biosample", {}).get("accession"),
        }),
        event("REGION_BEGIN", contig_payload),
    ]
    for region in enclosing:
        events.append(event("REGION_BEGIN", {
            "region_id": region["region_id"],
            "region_kind": region["region_kind"],
            "interval_derivation": region["derivation_note"],
            "genomic_location": _scope_location(accession, contig, region["start"], region["end"]),
        }))
    events.extend([
        event("CLUSTER_BEGIN", cluster_payload),
        event("MECHANISM_BEGIN", {
            "rule_id": rule.rule_id,
            "mechanism_type": rule.mechanism_type,
        }),
        event("SOURCE_ASSERTION", {
            "assertion": profile["source_assertion"],
            "mapping_file": mapping_path.name,
        }),
        event("CONTEXT_ASSERTION", {
            "context": profile["context_assertion"],
            "host_metadata": assembly.get("assemblyInfo", {}).get("biosample", {}).get("attributes", []),
        }),
    ])
    for role, feature in selected:
        events.append(event("GENE_ANNOTATION", {
            "gene_id": feature.attributes.get("ID"),
            "gene_symbol": feature.attributes.get("gene"),
            "locus_tag": feature.attributes.get("locus_tag"),
            "protein_id": feature.attributes.get("protein_id"),
            "product": feature.attributes.get("product"),
            "annotation_inference": feature.attributes.get("inference"),
            "mechanism_role": role,
            "genomic_location": _location(accession, feature),
        }))
    events.extend([event("MECHANISM_END"), event("CLUSTER_END")])
    events.extend(event("REGION_END") for _ in enclosing)
    events.extend([event("REGION_END"), event("RECORD_END")])
    validated = tuple(BiologicalEvent.from_dict(value) for value in events)
    receipt = {
        "receipt_version": "helixguard-pgap-evidence-receipt-v1",
        "record_id": record_id,
        "assembly_accession": accession,
        "biosample": assembly.get("assemblyInfo", {}).get("biosample", {}).get("accession"),
        "organism": assembly.get("organism", {}).get("organismName"),
        "tax_id": assembly.get("organism", {}).get("taxId"),
        "annotation_release": expected_release,
        "annotation_pipeline": annotation_info.get("pipeline"),
        "annotation_software_version": annotation_info.get("softwareVersion"),
        "annotation_release_date": annotation_info.get("releaseDate"),
        "source_package": str(source_package_path),
        "source_package_sha256": actual_package_hash,
        "gff_path": str(gff_path),
        "gff_sha256": source["gff_sha256"],
        "mapping_path": str(mapping_path),
        "mapping_sha256": sha256_file(mapping_path),
        "rule_pack_path": str(rule_pack_path),
        "rule_pack_sha256": sha256_file(rule_pack_path),
        "retrieved_at": retrieved_at,
        "contig_id": contig,
        "cluster_interval": {
            "coordinate_system": "1-based-inclusive",
            "start": cluster_start,
            "end": cluster_end,
        },
        "event_count": len(validated),
        "selected_features": [
            {
                "role": role,
                "gene": feature.attributes.get("gene"),
                "protein_id": feature.attributes.get("protein_id"),
                "product": feature.attributes.get("product"),
                "start": feature.start,
                "end": feature.end,
                "strand": feature.strand,
            }
            for role, feature in selected
        ],
        "claim_boundary": profile["receipt_claim_boundary"],
    }
    if extended:
        receipt["mechanism_type"] = rule.mechanism_type
        receipt["rule_id"] = rule.rule_id
        receipt["rule_status"] = rule.status
        receipt["locus_interval"] = receipt["cluster_interval"]
        receipt["enclosing_regions"] = [
            {key: region[key] for key in ("region_id", "region_kind", "start", "end", "derivation_note")}
            | {"coordinate_system": "1-based-inclusive"}
            for region in enclosing
        ]
        for item, (_, feature) in zip(receipt["selected_features"], selected, strict=True):
            item["locus_tag"] = feature.attributes.get("locus_tag")
            item["gene_id"] = feature.attributes.get("ID")
    if receipt_extra:
        receipt.update(receipt_extra)
    return AnnotationBundle(events=tuple(events), receipt=receipt)


def event_dicts(events: Iterable[BiologicalEvent]) -> list[dict[str, Any]]:
    return [
        {
            "schema_version": event.schema_version,
            "event_id": event.event_id,
            "record_id": event.record_id,
            "event_type": event.event_type,
            "payload": event.payload,
            "source": event.source,
        }
        for event in events
    ]
