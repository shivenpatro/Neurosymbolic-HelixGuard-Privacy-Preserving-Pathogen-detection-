#!/usr/bin/env python3
"""Build and verify the pinned real-annotation bacterial PDA demonstration."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import (  # noqa: E402
    BiologicalRulePack,
    build_pgap_t3ss_bundle,
    compare_variants,
)


ZIP_PATH = ROOT / "data/evidence/source_packages/GCF_002242285.1_annotation.zip"
EXTRACTED = ROOT / "data/evidence/source_packages/GCF_002242285.1_annotation"
GFF_PATH = EXTRACTED / "ncbi_dataset/data/GCF_002242285.1/genomic.gff"
ASSEMBLY_REPORT_PATH = EXTRACTED / "ncbi_dataset/data/assembly_data_report.jsonl"
MAPPING_PATH = ROOT / "configs/evidence/t3ss_spi1_GCF_002242285.1_mapping_v1.json"
RULE_PATH = ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json"
OUTPUT_DIR = ROOT / "data/evidence/bundles"
REPORT_DIR = ROOT / "data/reports"
RETRIEVED_AT = "2026-11-08T17:58:20+05:30"


def _result_dicts(events: list[dict], rule: BiologicalRulePack) -> dict[str, dict]:
    return {
        name: result.to_dict()
        for name, result in compare_variants(events, rule).items()
    }


def _remove_role(events: list[dict], role: str) -> list[dict]:
    return [
        event for event in copy.deepcopy(events)
        if not (
            event["event_type"] == "GENE_ANNOTATION"
            and event["payload"].get("mechanism_role") == role
        )
    ]


def _cross_cluster(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    cluster = next(event for event in changed if event["event_type"] == "CLUSTER_BEGIN")
    cluster_end = cluster["payload"]["genomic_location"]["end"]
    gene = next(event for event in changed if event["event_type"] == "GENE_ANNOTATION")
    location = gene["payload"]["genomic_location"]
    location["start"] = cluster_end + 10
    location["end"] = cluster_end + 100
    return changed


def _mismatched_close(events: list[dict]) -> list[dict]:
    changed = copy.deepcopy(events)
    mechanism_end = next(event for event in changed if event["event_type"] == "MECHANISM_END")
    mechanism_end["event_type"] = "REGION_END"
    return changed


def _markdown(payload: dict) -> str:
    real = payload["cases"]["real_complete_bundle"]
    cross = payload["cases"]["synthetic_cross_cluster_perturbation"]
    missing = payload["cases"]["synthetic_missing_atpase_perturbation"]
    close = payload["cases"]["synthetic_mismatched_close_perturbation"]
    variants = ["FLAT_RULES", "FSM", "FULL_PDA", "STACK_DISABLED"]

    def row(label: str, case: dict) -> str:
        return "| " + label + " | " + " | ".join(case[name]["status"] for name in variants) + " |"

    selected = payload["receipt"]["selected_features"]
    feature_rows = "\n".join(
        f"| {item['gene']} | {item['role']} | {item['protein_id']} | "
        f"{item['start']}–{item['end']} | {item['product']} |"
        for item in selected
    )
    full = real["FULL_PDA"]
    return f"""# Biological PDA evidence and ablation report

**Generated:** 8 November 2026  
**Assembly:** `{payload['receipt']['assembly_accession']}`  
**BioSample:** `{payload['receipt']['biosample']}`  
**Annotation:** `{payload['receipt']['annotation_release']}` / PGAP `{payload['receipt']['annotation_software_version']}`  
**Rule:** `{full['rule_id']}` version `{full['rule_version']}`

## Result

The real NCBI PGAP annotation bundle is **{full['status']}** under the narrow,
pinned T3SS hierarchy rule. The verifier processed {full['events_processed']}
events, bound all four required role classes and reached a maximum stack depth
of {full['maximum_stack_depth']}.

This verifies the internal evidence hierarchy only. It does **not** turn T3SS
presence into a pathogen label, establish clinical pathogenicity, or validate
all bacterial species.

## Source custody and reproducibility

- NCBI source package SHA-256: `{payload['receipt']['source_package_sha256']}`
- GFF3 SHA-256: `{payload['receipt']['gff_sha256']}`
- Role mapping SHA-256: `{payload['receipt']['mapping_sha256']}`
- Rule pack SHA-256: `{payload['receipt']['rule_pack_sha256']}`
- Coordinate system: 1-based inclusive, as supplied by GFF3
- Contig: `{payload['receipt']['contig_id']}`
- Cluster interval: {payload['receipt']['cluster_interval']['start']}–{payload['receipt']['cluster_interval']['end']}

## Exact annotation-to-role bindings

| Gene | PDA role | Protein | Coordinates | Exact PGAP product |
|---|---|---|---:|---|
{feature_rows}

## Ablation matrix

The first row is real annotation evidence. The other rows are explicitly
synthetic perturbations of that real bundle, used only to test verifier behavior.

| Case | Flat rules | FSM | Full PDA | Stack disabled |
|---|---|---|---|---|
{row('Real complete bundle', real)}
{row('Synthetic cross-cluster gene', cross)}
{row('Synthetic missing ATPase', missing)}
{row('Synthetic mismatched close', close)}

The cross-cluster perturbation is the key structural ablation: flat rules and
the stack-disabled comparator still see all role names, while the full PDA
rejects the coordinate relationship. Full transition traces and finding codes
are retained in the JSON report.

## Claim boundary

{payload['receipt']['claim_boundary']}
"""


def main() -> int:
    required_paths = [ZIP_PATH, GFF_PATH, ASSEMBLY_REPORT_PATH, MAPPING_PATH, RULE_PATH]
    missing_paths = [str(path) for path in required_paths if not path.is_file()]
    if missing_paths:
        raise FileNotFoundError("required evidence inputs are missing: " + ", ".join(missing_paths))

    bundle = build_pgap_t3ss_bundle(
        gff_path=GFF_PATH,
        assembly_report_path=ASSEMBLY_REPORT_PATH,
        mapping_path=MAPPING_PATH,
        rule_pack_path=RULE_PATH,
        source_package_path=ZIP_PATH,
        retrieved_at=RETRIEVED_AT,
    )
    events = list(bundle.events)
    rule = BiologicalRulePack.from_dict(json.loads(RULE_PATH.read_text(encoding="utf-8")))
    cases = {
        "real_complete_bundle": _result_dicts(events, rule),
        "synthetic_cross_cluster_perturbation": _result_dicts(_cross_cluster(events), rule),
        "synthetic_missing_atpase_perturbation": _result_dicts(
            _remove_role(events, "cytoplasmic_atpase"), rule
        ),
        "synthetic_mismatched_close_perturbation": _result_dicts(_mismatched_close(events), rule),
    }
    full_real = cases["real_complete_bundle"]["FULL_PDA"]
    if full_real["status"] != "FORMALLY_COMPLETE":
        raise RuntimeError(f"real evidence bundle did not pass the full PDA: {full_real['status']}")
    full_cross = cases["synthetic_cross_cluster_perturbation"]["FULL_PDA"]
    flat_cross = cases["synthetic_cross_cluster_perturbation"]["FLAT_RULES"]
    if full_cross["status"] != "VIOLATION" or flat_cross["status"] != "FORMALLY_COMPLETE":
        raise RuntimeError("hierarchical ablation did not distinguish full PDA from flat rules")

    payload = {
        "report_version": "helixguard-biological-pda-ablation-v1",
        "scope": "bacterial T3SS evidence hierarchy research demonstration",
        "receipt": bundle.receipt,
        "events_file": "GCF_002242285.1_spi1_t3ss_events_v1.json",
        "cases": cases,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    events_path = OUTPUT_DIR / "GCF_002242285.1_spi1_t3ss_events_v1.json"
    receipt_path = OUTPUT_DIR / "GCF_002242285.1_spi1_t3ss_receipt_v1.json"
    report_json_path = REPORT_DIR / "BIOLOGICAL_PDA_ABLATION_REPORT.json"
    report_md_path = REPORT_DIR / "BIOLOGICAL_PDA_ABLATION_REPORT.md"
    events_path.write_text(json.dumps(events, indent=2) + "\n", encoding="utf-8")
    receipt_path.write_text(json.dumps(bundle.receipt, indent=2) + "\n", encoding="utf-8")
    report_json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    report_md_path.write_text(_markdown(payload), encoding="utf-8")
    print(json.dumps({
        "status": full_real["status"],
        "event_count": len(events),
        "selected_features": len(bundle.receipt["selected_features"]),
        "events_path": str(events_path),
        "report_path": str(report_md_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
