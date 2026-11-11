#!/usr/bin/env python3
"""Build and verify the pinned AB5 cholera-toxin (ctxAB) PDA evidence demonstration.

Mirrors ``build_bacterial_pda_evidence.py`` for the T3SS pack.  Every synthetic
perturbation is derived from the real bundle and labelled synthetic.  The report
states whether the full PDA uniquely rejects a hierarchical error that the flat
comparator accepts; it never asserts a result the run did not produce.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import (  # noqa: E402
    BiologicalRulePack,
    build_pgap_mechanism_bundle,
    compare_variants,
    parse_gff3,
)

ACCESSION = "GCF_000006745.1"
ZIP_PATH = ROOT / f"data/evidence/source_packages/{ACCESSION}_annotation.zip"
EXTRACTED = ROOT / f"data/evidence/source_packages/{ACCESSION}_annotation"
GFF_PATH = EXTRACTED / f"ncbi_dataset/data/{ACCESSION}/genomic.gff"
ASSEMBLY_REPORT_PATH = EXTRACTED / "ncbi_dataset/data/assembly_data_report.jsonl"
MAPPING_PATH = ROOT / f"configs/evidence/ab5_ctxab_{ACCESSION}_mapping_v1.json"
RULE_PATH = ROOT / "configs/evidence/ab5_ctxab_vibrio_cholerae_N16961_research_v1.json"
GENERIC_DRAFT_PATH = ROOT / "configs/evidence/ab5_generic_draft_v1.json"
PF2DB_PATH = ROOT / "data/source_metadata/METADATA_PF2DB.tsv"
VERIFY_ZIP = ROOT / ".cache/ab5/verify_GCF_000006745.1.zip"
VERIFY_TIME_FILE = ROOT / ".cache/ab5/log_date.txt"
OUTPUT_DIR = ROOT / "data/evidence/bundles"
REPORT_DIR = ROOT / "data/reports"
EVENTS_NAME = f"{ACCESSION}_ab5_ctxab_events_v1.json"
RECEIPT_NAME = f"{ACCESSION}_ab5_ctxab_receipt_v1.json"
# mtime of the pinned zip (the package pre-existed this build; see receipt retrieval_provenance).
RETRIEVED_AT = "2026-11-09T22:33:33+05:30"
VARIANTS = ["FLAT_RULES", "FSM", "FULL_PDA", "STACK_DISABLED"]
OTHER_ACCESSION = "GCF_002242285.1"  # real, unrelated accession used only for the synthetic mixed-accession case
OTHER_CONTIG = "NC_002506.1"  # second real replicon of this assembly, used only for the synthetic cross-contig case


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _result_dicts(events: list[dict], rule: BiologicalRulePack) -> dict[str, dict]:
    return {name: result.to_dict() for name, result in compare_variants(events, rule).items()}


# ---- synthetic perturbations (all derived from the real bundle) -------------------------------

def _genes(events: list[dict], role: str) -> list[dict]:
    return [e for e in events if e["event_type"] == "GENE_ANNOTATION" and e["payload"].get("mechanism_role") == role]


def _remove_role(events: list[dict], role: str) -> list[dict]:
    return [e for e in copy.deepcopy(events)
            if not (e["event_type"] == "GENE_ANNOTATION" and e["payload"].get("mechanism_role") == role)]


def _mixed_accession(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    _genes(changed, "receptor_binding_b_subunit")[0]["payload"]["genomic_location"]["accession"] = OTHER_ACCESSION
    return changed


def _cross_contig(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    location = _genes(changed, "receptor_binding_b_subunit")[0]["payload"]["genomic_location"]
    length = location["end"] - location["start"]
    location["contig_id"] = OTHER_CONTIG
    location["start"], location["end"] = 500000, 500000 + length
    return changed


def _cross_locus(events: list[dict]) -> list[dict]:
    """Move ctxA inside the CTXphi-bounded region but outside the ctxAB locus."""
    changed = copy.deepcopy(events)
    cluster = next(e for e in changed if e["event_type"] == "CLUSTER_BEGIN")["payload"]["genomic_location"]
    location = _genes(changed, "catalytic_a_subunit")[0]["payload"]["genomic_location"]
    length = location["end"] - location["start"]
    location["start"] = cluster["end"] + 100
    location["end"] = location["start"] + length
    return changed


def _duplicate_ctxa(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    index = next(i for i, e in enumerate(changed) if e in _genes(changed, "catalytic_a_subunit"))
    duplicate = copy.deepcopy(changed[index])
    duplicate["event_id"] += "-SYNTHETIC-DUPLICATE"
    changed.insert(index + 1, duplicate)
    return changed


def _five_ctxb_copies(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    index = next(i for i, e in enumerate(changed) if e in _genes(changed, "receptor_binding_b_subunit"))
    for copy_number in range(1, 5):
        duplicate = copy.deepcopy(changed[index])
        duplicate["event_id"] += f"-SYNTHETIC-PENTAMER-COPY-{copy_number}"
        changed.insert(index + copy_number, duplicate)
    return changed


def _unsupported_source(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    gene = _genes(changed, "catalytic_a_subunit")[0]
    gene["source"] = dict(gene["source"], database="UNSUPPORTED_SYNTHETIC_DATABASE")
    return changed


def _incomplete_closure(events: list[dict]) -> list[dict]:
    return [e for e in copy.deepcopy(events) if e["event_type"] not in {"MECHANISM_END", "CLUSTER_END"}]


def _role_order_swap(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    a = _genes(changed, "catalytic_a_subunit")[0]["payload"]
    b = _genes(changed, "receptor_binding_b_subunit")[0]["payload"]
    a["genomic_location"], b["genomic_location"] = b["genomic_location"], a["genomic_location"]
    return changed


CASES = [
    # key, label, builder, kind
    ("real_complete_bundle", "Real complete bundle (ctxA, ctxB, zot, ace)", None, "real"),
    ("synthetic_without_supportive_zot_ace", "Synthetic: supportive zot/ace removed (real A+B only)",
     lambda e: _remove_role(e, "ctx_phage_context"), "synthetic"),
    ("synthetic_missing_ctxA", "Synthetic: missing ctxA", lambda e: _remove_role(e, "catalytic_a_subunit"), "synthetic"),
    ("synthetic_missing_ctxB", "Synthetic: missing ctxB", lambda e: _remove_role(e, "receptor_binding_b_subunit"), "synthetic"),
    ("synthetic_mixed_accession", "Synthetic: ctxB event carries a different accession", _mixed_accession, "synthetic"),
    ("synthetic_cross_contig_gene", "Synthetic: ctxB event on another contig", _cross_contig, "synthetic"),
    ("synthetic_cross_locus_gene", "Synthetic: ctxA moved outside the ctxAB locus (inside CTXphi region)", _cross_locus, "synthetic"),
    ("synthetic_duplicate_ctxA", "Synthetic: second ctxA annotation", _duplicate_ctxa, "synthetic"),
    ("synthetic_five_ctxB_gene_copies", "Synthetic: five ctxB gene annotations (wrong AB5 encoding)", _five_ctxb_copies, "synthetic"),
    ("synthetic_unsupported_source", "Synthetic: ctxA from a database the rule does not allow", _unsupported_source, "synthetic"),
    ("synthetic_incomplete_closure", "Synthetic: MECHANISM_END and CLUSTER_END missing", _incomplete_closure, "synthetic"),
    ("synthetic_role_order_swap", "Synthetic: ctxA/ctxB coordinates swapped (order violated)", _role_order_swap, "synthetic"),
]


# ---- source custody helpers ------------------------------------------------------------------

def _zip_member_hashes(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: sha256_bytes(archive.read(info.filename))
                for info in archive.infolist() if not info.is_dir()}


def _retrieval_provenance() -> dict:
    pinned = _zip_member_hashes(ZIP_PATH)
    provenance = {
        "retrieved_at": RETRIEVED_AT,
        "retrieved_at_basis": (
            "last-write time of the pinned zip in the workspace. The package pre-existed this build, so the "
            "original download time cannot be independently re-established; it is verified by re-download below."
        ),
        "tool": "NCBI Datasets CLI v18.41: datasets download genome accession GCF_000006745.1 --include gff3,genome",
        "pinned_zip_member_sha256": pinned,
    }
    if VERIFY_ZIP.is_file():
        fresh = _zip_member_hashes(VERIFY_ZIP)
        times = []
        if VERIFY_TIME_FILE.is_file():
            raw = VERIFY_TIME_FILE.read_bytes()  # PowerShell `*>` may write UTF-16
            times = (raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")).split()
        provenance["verification_download"] = {
            "started_at": times[0] if len(times) > 0 else None,
            "completed_at": times[1] if len(times) > 1 else None,
            "fresh_zip_sha256": hashlib.sha256(VERIFY_ZIP.read_bytes()).hexdigest(),
            "note": "zip container bytes differ (archive timestamps); member contents compared below",
            "all_members_identical_to_pinned_zip": fresh == pinned,
            "member_count": len(fresh),
        }
    return provenance


def _symbol_scan() -> dict:
    _, _, features = parse_gff3(GFF_PATH)
    names = ("ctxA", "ctxB", "zot", "ace")
    counts = {name: [] for name in names}
    related = []
    for feature in features:
        if feature.feature_type != "CDS":
            continue
        gene = feature.attributes.get("gene")
        product = feature.attributes.get("product", "")
        if gene in counts:
            counts[gene].append({"contig": feature.sequence_id, "start": feature.start, "end": feature.end,
                                 "locus_tag": feature.attributes.get("locus_tag")})
        if "enterotoxin" in product.lower() or "ctx" in product.lower() or "zonula" in product.lower():
            related.append({"contig": feature.sequence_id, "gene": gene, "product": product,
                            "locus_tag": feature.attributes.get("locus_tag")})
    return {
        "scope": "all CDS features on all contigs of the pinned GFF3",
        "cds_per_symbol": {name: len(items) for name, items in counts.items()},
        "cds_per_symbol_detail": counts,
        "cds_with_enterotoxin_ctx_or_zonula_in_product": related,
    }


def _training_overlap_check() -> dict:
    patterns = ["N16961", "GCF_000006745", "GCA_000006745"]
    hits = {pattern: 0 for pattern in patterns}
    taxid_hits = 0
    lines = 0
    with PF2DB_PATH.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            lines += 1
            upper = line.upper()
            for pattern in patterns:
                if pattern.upper() in upper:
                    hits[pattern] += 1
            if "243277" in line.split("\t"):
                taxid_hits += 1
    return {
        "file": rel(PF2DB_PATH),
        "lines_scanned": lines,
        "case_insensitive_substring_hits": hits,
        "exact_tab_field_taxid_243277_hits": taxid_hits,
        "interpretation": (
            "zero hits for strain name and both assembly accessions means N16961 is not a listed "
            "PathogenFinder2 database record; this is an accession/name search, not a similarity audit"
            if not any(hits.values()) else "NON-ZERO HITS: investigate before any independence claim"
        ),
    }


# ---- report -----------------------------------------------------------------------------------

def _codes(result: dict) -> list[str]:
    return sorted({item["code"] for item in result["findings"]})


def _markdown(payload: dict) -> str:
    cases = payload["cases"]
    receipt = payload["receipt"]
    real = cases["real_complete_bundle"]["results"]["FULL_PDA"]
    rows = []
    for key, entry in cases.items():
        results = entry["results"]
        rows.append(
            f"| {entry['label']} | " + " | ".join(results[name]["status"] for name in VARIANTS)
            + " | " + (", ".join(_codes(results["FULL_PDA"])) or "-") + " |"
        )
    features = "\n".join(
        f"| {item['gene']} | {item['role']} | {item['locus_tag']} | {item['protein_id']} | "
        f"{item['start']}–{item['end']} ({item['strand']}) | {item['product']} |"
        for item in receipt["selected_features"]
    )
    superiority = payload["pda_superiority_assessment"]
    return f"""# AB5 cholera-toxin (ctxAB) PDA evidence and ablation report

**Assembly:** `{receipt['assembly_accession']}` ({receipt['organism']})  
**BioSample:** `{receipt['biosample']}`  
**Annotation:** `{receipt['annotation_release']}` / PGAP `{receipt['annotation_software_version']}`  
**Rule:** `{real['rule_id']}` version `{real['rule_version']}`  
**Scope:** single-genome research demonstration of source-supported cholera-toxin annotation evidence

## Result

The real NCBI PGAP annotation bundle is **{real['status']}** under the pinned cholera-toxin
(AB5) hierarchy rule. The verifier processed {real['events_processed']} events and reached a
maximum stack depth of {real['maximum_stack_depth']}
(record, contig, source-bounded CTXphi region, ctxAB locus, mechanism).

This verifies the internal evidence hierarchy only. It is **not** a pathogen label, not a
clinical diagnosis, and says nothing about organism pathogenicity in general.

## Source custody

- NCBI source package SHA-256: `{receipt['source_package_sha256']}`
- GFF3 SHA-256: `{receipt['gff_sha256']}`
- Role mapping SHA-256: `{receipt['mapping_sha256']}`
- Rule pack SHA-256: `{receipt['rule_pack_sha256']}`
- Retrieval: `{receipt['retrieval_provenance']['retrieved_at']}` ({receipt['retrieval_provenance']['retrieved_at_basis']})
- Verification re-download: members identical to the pinned zip = `{receipt['retrieval_provenance'].get('verification_download', {}).get('all_members_identical_to_pinned_zip')}`
- Coordinates: 1-based inclusive (GFF3); contig `{receipt['contig_id']}`
- ctxAB locus: {receipt['locus_interval']['start']}–{receipt['locus_interval']['end']}
- Source-bounded CTXphi region: {receipt['enclosing_regions'][0]['start']}–{receipt['enclosing_regions'][0]['end']}
  (union of the mapped ctxA/ctxB/zot/ace CDS; derived by HelixGuard, **not** a curated prophage boundary)

## Exact annotation-to-role bindings

AB5 = one A subunit plus a B-subunit homopentamer assembled from one ctxB protein. The five
B subunits are **not** encoded as five gene annotations.

| Gene | Role | Locus tag | Protein | Coordinates | Exact PGAP product |
|---|---|---|---|---:|---|
{features}

Genome-wide scan: CDS per symbol = {receipt['genome_wide_symbol_scan']['cds_per_symbol']}.

## Ablation matrix

Row 1 is real annotation evidence. All other rows are **synthetic perturbations** of that bundle,
used only to test verifier behaviour. Last column: finding codes raised by the full PDA.

| Case | Flat rules | FSM | Full PDA | Stack disabled | Full-PDA finding codes |
|---|---|---|---|---|---|
{chr(10).join(rows)}

## Does the full PDA add anything over the flat comparator?

{superiority['statement']}

Cases accepted (`FORMALLY_COMPLETE`) by the flat comparator but rejected by the full PDA:
{', '.join('`' + c + '`' for c in superiority['flat_accepts_full_pda_rejects']) or 'none'}.

Cases rejected by the full PDA but accepted by flat rules, FSM **and** stack-disabled comparators:
{', '.join('`' + c + '`' for c in superiority['only_full_pda_rejects']) or 'none'}.

{superiority['caveat']}

## Claim boundary

{receipt['claim_boundary']}
"""


def main() -> int:
    required_paths = [ZIP_PATH, GFF_PATH, ASSEMBLY_REPORT_PATH, MAPPING_PATH, RULE_PATH, PF2DB_PATH]
    missing_paths = [str(path) for path in required_paths if not path.is_file()]
    if missing_paths:
        raise FileNotFoundError("required evidence inputs are missing: " + ", ".join(missing_paths))

    rule = BiologicalRulePack.from_dict(json.loads(RULE_PATH.read_text(encoding="utf-8")))
    extra = {
        "source_package": rel(ZIP_PATH), "gff_path": rel(GFF_PATH),
        "assembly_report_path": rel(ASSEMBLY_REPORT_PATH),
        "assembly_report_sha256": sha256_bytes(ASSEMBLY_REPORT_PATH.read_bytes()),
        "mapping_path": rel(MAPPING_PATH), "rule_pack_path": rel(RULE_PATH),
        "generic_draft_rule_path": rel(GENERIC_DRAFT_PATH),
        "generic_draft_rule_sha256": sha256_bytes(GENERIC_DRAFT_PATH.read_bytes()),
        "retrieval_provenance": _retrieval_provenance(),
        "genome_wide_symbol_scan": _symbol_scan(),
        "pathogenfinder2_training_overlap_check": _training_overlap_check(),
        "cds_per_symbol_expectation": "exactly one CDS each for ctxA, ctxB, zot and ace",
    }
    bundle = build_pgap_mechanism_bundle(
        gff_path=GFF_PATH, assembly_report_path=ASSEMBLY_REPORT_PATH, mapping_path=MAPPING_PATH,
        rule_pack_path=RULE_PATH, source_package_path=ZIP_PATH, retrieved_at=RETRIEVED_AT,
        receipt_extra=extra,
    )
    scan = bundle.receipt["genome_wide_symbol_scan"]["cds_per_symbol"]
    if scan != {"ctxA": 1, "ctxB": 1, "zot": 1, "ace": 1}:
        raise RuntimeError(f"unexpected genome-wide ctx symbol counts: {scan}")
    events = list(bundle.events)

    cases: dict[str, dict] = {}
    for key, label, builder, kind in CASES:
        derived = events if builder is None else builder(events)
        cases[key] = {"label": label, "kind": kind, "event_count": len(derived),
                      "results": _result_dicts(derived, rule)}
    real = cases["real_complete_bundle"]["results"]["FULL_PDA"]
    if real["status"] != "FORMALLY_COMPLETE":
        raise RuntimeError(f"real evidence bundle did not pass the full PDA: {real['status']}")

    complete = "FORMALLY_COMPLETE"
    synthetic = {k: v for k, v in cases.items() if v["kind"] == "synthetic"}
    flat_accepts_full_rejects = [
        k for k, v in synthetic.items()
        if v["results"]["FLAT_RULES"]["status"] == complete and v["results"]["FULL_PDA"]["status"] != complete
    ]
    only_full = [
        k for k, v in synthetic.items()
        if v["results"]["FULL_PDA"]["status"] != complete
        and all(v["results"][name]["status"] == complete for name in ("FLAT_RULES", "FSM", "STACK_DISABLED"))
    ]
    if only_full:
        statement = (
            f"Yes, within this repository's comparator definitions. {len(only_full)} synthetic hierarchy/"
            "relationship errors are accepted by the flat role-presence comparator, the FSM and the "
            "stack-disabled comparator but rejected by the full PDA. This supports the narrower claim that the "
            "full verifier enforces accession, contig, locus, cardinality and order relationships that the "
            "role-presence comparators do not check."
        )
    else:
        statement = (
            "No. In this run the full PDA did not uniquely reject any hierarchical relationship error that the "
            "flat comparator accepts, so AB5 is an additional evidence pack WITHOUT a new PDA-superiority claim."
        )
    caveat = (
        "Caveat: the flat comparator is deliberately a role-name presence check (identical to the T3SS "
        "ablation). The hierarchy has fixed depth, so an equivalent hand-written checker with the same "
        "accession/contig/coordinate/cardinality/order tests would reject the same cases; this report does not "
        "prove that an unbounded stack is necessary. It also does not establish that the perturbations occur "
        "in real annotation data."
    )
    receipt = dict(bundle.receipt)
    events_text = json.dumps(events, indent=2) + "\n"
    receipt["events_file"] = EVENTS_NAME
    receipt["events_file_sha256"] = sha256_bytes(events_text.encode("utf-8"))
    payload = {
        "report_version": "helixguard-biological-pda-ablation-v1",
        "scope": "bacterial AB5 cholera-toxin (ctxAB) evidence hierarchy research demonstration",
        "receipt": receipt,
        "events_file": EVENTS_NAME,
        "cases": cases,
        "pda_superiority_assessment": {
            "flat_accepts_full_pda_rejects": flat_accepts_full_rejects,
            "only_full_pda_rejects": only_full,
            "statement": statement,
            "caveat": caveat,
        },
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / EVENTS_NAME).write_text(events_text, encoding="utf-8")
    (OUTPUT_DIR / RECEIPT_NAME).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    (REPORT_DIR / "AB5_PDA_ABLATION_REPORT.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (REPORT_DIR / "AB5_PDA_ABLATION_REPORT.md").write_text(_markdown(payload), encoding="utf-8")
    matrix = {k: {name: v["results"][name]["status"] for name in VARIANTS} for k, v in cases.items()}
    print(json.dumps({
        "status": real["status"], "event_count": len(events),
        "selected_features": len(receipt["selected_features"]),
        "matrix": matrix,
        "flat_accepts_full_pda_rejects": flat_accepts_full_rejects,
        "only_full_pda_rejects": only_full,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
