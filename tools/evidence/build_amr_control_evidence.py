#!/usr/bin/env python3
"""Build the pinned real MicroBIGG-E single-gene AMR control package."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import BiologicalRulePack, build_amr_control_bundle, compare_variants  # noqa: E402


ACCESSION = "GCF_000147475.1"
PAIR = "GCA_000147475.1"
EXPORT = ROOT / "data/evidence/source_packages/GCF_000147475.1_microbigge_amr_v1.tsv"
RULE = ROOT / "configs/evidence/amr_GCF_000147475.1_microbigge_research_v1.json"
RECORDS = ROOT / "data/features/capstone_v1/development_dnabert_s_w16/records.csv"
EVENTS_OUT = ROOT / "data/evidence/bundles/GCF_000147475.1_amr_control_events_v1.json"
RECEIPT_OUT = ROOT / "data/evidence/bundles/GCF_000147475.1_amr_control_receipt_v1.json"
SELECTION_OUT = ROOT / "data/evidence/bundles/GCF_000147475.1_amr_selection_manifest_v1.json"
QUERY = "GCA_000147475.1 AND type:AMR"
EXPORTED_AT = "2026-11-08T18:19:05Z"
EXPECTED_SHA256 = "309e695767568fba205ba8d4f4bb368a947f09f7004d88d8c656898cb26ee974"


def main() -> int:
    text = EXPORT.read_text(encoding="utf-8")
    actual_hash = hashlib.sha256(EXPORT.read_bytes()).hexdigest()
    if actual_hash != EXPECTED_SHA256:
        raise RuntimeError("pinned MicroBIGG-E export hash changed")
    rule = BiologicalRulePack.from_dict(json.loads(RULE.read_text(encoding="utf-8")))
    bundle = build_amr_control_bundle(
        tsv_text=text,
        accession=ACCESSION,
        software_version="4.2.7",
        database_version="2026-05-15.1",
        exported_at=EXPORTED_AT,
        source_query=QUERY,
        rule_pack=rule,
    )
    variants = compare_variants(bundle.validated_events(), rule)
    if variants["FULL_PDA"].status != "FORMALLY_COMPLETE":
        raise RuntimeError("pinned AMR control did not complete")
    with RECORDS.open("r", encoding="utf-8-sig", newline="") as handle:
        training = sorted(
            (row for row in csv.DictReader(handle) if row["proposed_split"] == "train"),
            key=lambda row: row["accession"],
        )
    if training[4]["accession"] != ACCESSION:
        raise RuntimeError("deterministic AMR selection ordering changed")
    considered = [
        {"rank": 1, "accession": "GCF_000092125.1", "paired_genbank": "GCA_000092125.1", "core_amr_hits": 0},
        {"rank": 2, "accession": "GCF_000092625.1", "paired_genbank": "GCA_000092625.1", "core_amr_hits": 0},
        {"rank": 3, "accession": "GCF_000143645.1", "paired_genbank": "GCA_000143645.1", "core_amr_hits": 0},
        {"rank": 4, "accession": "GCF_000144085.1", "paired_genbank": "GCA_000144085.1", "core_amr_hits": 0},
        {"rank": 5, "accession": ACCESSION, "paired_genbank": PAIR, "core_amr_hits": 2},
    ]
    selection = {
        "schema_version": "helixguard-amr-selection-manifest-v1",
        "algorithm": "training records only; lexical RefSeq accession; first public core AMR hit",
        "training_record_count": len(training),
        "model_scores_consulted": False,
        "query_template": "{paired_genbank_accession} AND type:AMR",
        "considered_until_first_eligible": considered,
        "selected_accession": ACCESSION,
        "selected_paired_genbank": PAIR,
        "source_query": QUERY,
        "source_url": "https://www.ncbi.nlm.nih.gov/pathogens/microbigge/",
        "exported_at": EXPORTED_AT,
        "export_sha256": actual_hash,
    }
    receipt = {
        **bundle.receipt,
        "rule_pack": json.loads(RULE.read_text(encoding="utf-8")),
        "event_count": len(bundle.events),
        "variants": {name: result.to_dict() for name, result in variants.items()},
        "selection_manifest_sha256": hashlib.sha256(
            json.dumps(selection, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "claim_boundary": (
            "Versioned AMR annotation evidence only; not a pathogen label, virulence verdict, "
            "clinical susceptibility result or treatment recommendation."
        ),
    }
    EVENTS_OUT.parent.mkdir(parents=True, exist_ok=True)
    EVENTS_OUT.write_text(json.dumps(bundle.events, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    SELECTION_OUT.write_text(json.dumps(selection, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "accession": ACCESSION,
        "selected_gene": bundle.receipt["selected_gene"],
        "pda_status": variants["FULL_PDA"].status,
        "export_sha256": actual_hash,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
