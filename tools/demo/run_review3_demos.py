#!/usr/bin/env python3
"""Generate the four strict, reproducible Review 3 demonstration reports."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import BacterialAnalysisPipeline  # noqa: E402
from helixguard.analysis.pipeline import (  # noqa: E402
    FrozenDNABERTEncoder,
    reconcile_prevalidated_evidence,
)
from helixguard.analysis.reporting import persist_report  # noqa: E402
from helixguard.analysis.scoring import FittedCKKSScorer  # noqa: E402
from helixguard.biological import BiologicalRulePack  # noqa: E402


SUPPORTED = ROOT / "data/reports/arbitrary_bacterial_analysis_smoke_v1/report.json"
EVENTS = ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json"
EVIDENCE_RECEIPT = ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_receipt_v1.json"
RULE = ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json"
RECORDS = ROOT / "data/features/capstone_v1/development_dnabert_s_w16/records.csv"
OUTPUT = ROOT / "outputs/review3_demos"
CONFLICT_ACCESSION = "GCF_902386685.1"


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def load_object(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected object: {path}")
    return value


def conflict_base() -> dict:
    cache = OUTPUT / "_conflict_neural_base.json"
    if cache.is_file():
        return load_object(cache)
    with RECORDS.open("r", encoding="utf-8-sig", newline="") as handle:
        row = next(item for item in csv.DictReader(handle) if item["accession"] == CONFLICT_ACCESSION)
    archive = ROOT / row["local_path"]
    with gzip.open(archive, "rt", encoding="ascii") as handle:
        fasta_text = handle.read()
    report = BacterialAnalysisPipeline(FrozenDNABERTEncoder(), FittedCKKSScorer()).analyze({
        "schema_version": "helixguard-analysis-request-v1",
        "record_id": f"review3-conflict-{CONFLICT_ACCESSION}",
        "domain": "bacteria",
        "molecule_type": "DNA",
        "host_context": "human-associated research screen",
        "fasta_text": fasta_text,
        "accession": CONFLICT_ACCESSION,
    })
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def remove_required_role(events: list[dict], role: str) -> list[dict]:
    derived = [
        item for item in events
        if not (
            item["event_type"] == "GENE_ANNOTATION"
            and item["payload"].get("mechanism_role") == role
        )
    ]
    if len(derived) == len(events):
        raise RuntimeError(f"required role was not present: {role}")
    return derived


def main() -> int:
    for path in (SUPPORTED, EVENTS, EVIDENCE_RECEIPT, RULE, RECORDS):
        if not path.is_file():
            raise FileNotFoundError(path)
    supported_base = load_object(SUPPORTED)
    events = json.loads(EVENTS.read_text(encoding="utf-8"))
    if not isinstance(events, list):
        raise ValueError("event bundle must be an array")
    rule = BiologicalRulePack.from_dict(load_object(RULE))
    manifest_id = sha256(EVIDENCE_RECEIPT)

    supported = reconcile_prevalidated_evidence(
        supported_base, events=events, rule_pack=rule, source_manifest_id=manifest_id,
        scenario_note=(
            "Real training-member Salmonella genome with its matching pinned NCBI PGAP "
            "T3SS package; integration demonstration only, not generalization evidence"
        ),
    )
    supported["analysis_id"] = "review3-supported-GCF_002242285.1-v1"
    conflict = reconcile_prevalidated_evidence(
        conflict_base(), events=events, rule_pack=rule, source_manifest_id=manifest_id,
        scenario_note=(
            "Deliberately constructed conflict: the real neural record and real T3SS package "
            "belong to different accessions; this is not a naturally observed contradiction"
        ),
    )
    conflict["analysis_id"] = f"review3-conflict-{CONFLICT_ACCESSION}-v1"
    incomplete_events = remove_required_role(events, "cytoplasmic_atpase")
    incomplete = reconcile_prevalidated_evidence(
        supported_base, events=incomplete_events, rule_pack=rule,
        source_manifest_id=manifest_id,
        scenario_note=(
            "Derived perturbation of the real T3SS package: all cytoplasmic ATPase events "
            "were removed to test incomplete-bundle rejection"
        ),
    )
    incomplete["analysis_id"] = "review3-incomplete-GCF_002242285.1-v1"
    ckks = json.loads(json.dumps(supported))
    ckks["analysis_id"] = "review3-ckks-GCF_002242285.1-v1"
    ckks["limitations"].append(
        "CKKS fidelity compares the same real frozen embedding and fitted head; it does not validate biology"
    )

    cases = {"supported": supported, "conflict": conflict, "incomplete": incomplete, "ckks": ckks}
    summary = {"schema_version": "helixguard-review3-demo-suite-v1", "cases": {}}
    for name, report in cases.items():
        hashes = persist_report(report, OUTPUT / name)
        summary["cases"][name] = {
            "analysis_id": report["analysis_id"],
            "raw_probability": report["model"]["raw_probability"],
            "threshold_decision": report["model"]["threshold_decision"],
            "pda_status": report["pda"]["status"],
            "disposition": report["disposition"],
            "prediction_agreement": report["ckks"]["prediction_agreement"],
            "report_hashes": hashes,
        }
    (OUTPUT / "suite_receipt.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
