#!/usr/bin/env python3
"""Build the hash-bound non-training capstone evidence-pack manifest."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/reports/capstone_evidence_pack_manifest_v1.json"

ARTIFACTS = {
    "contracts": [
        "docs/schemas/analysis_request_v1.schema.json",
        "docs/schemas/analysis_report_v1.schema.json",
        "src/helixguard/analysis/contracts.py",
    ],
    "review3_demonstrations": [
        "outputs/review3_demos/suite_receipt.json",
        *[f"outputs/review3_demos/{case}/report.json" for case in ("supported", "conflict", "incomplete", "ckks")],
        *[f"outputs/review3_demos/{case}/report.md" for case in ("supported", "conflict", "incomplete", "ckks")],
    ],
    "privacy": [
        "data/reports/ckks_fitted_head_benchmark_v1.json",
        "docs/privacy/THREAT_MODEL.md",
    ],
    "biological_evidence": [
        "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_receipt_v1.json",
        "data/evidence/bundles/GCF_000147475.1_amr_selection_manifest_v1.json",
        "data/evidence/bundles/GCF_000147475.1_amr_control_receipt_v1.json",
        "data/evidence/source_packages/GCF_000147475.1_microbigge_amr_v1.tsv",
    ],
    "homology_and_temporal": [
        "data/reports/homology_audit_v1/summary.json",
        "data/reports/temporal_candidate_freeze_v1.json",
        "data/reports/temporal_cohort_freeze_v1.json",
        "data/manifests/bacterial_temporal_evaluation_v1.csv",
        "outputs/temporal_evaluation_v1/inference_start_receipt.json",
        "outputs/temporal_evaluation_v1/evaluation_receipt.json",
        "outputs/temporal_evaluation_v1/predictions.csv",
    ],
    "documentation_and_citations": [
        "docs/ARCHITECTURE_TRUST_BOUNDARY.md",
        "docs/CAPSTONE_EVIDENCE_PACK.md",
        "docs/CAPSTONE_NONTRAINING_COMPLETION_STATUS.md",
        "docs/references/citation_audit.csv",
        "docs/application/CLI_API_GUIDE.md",
    ],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> int:
    entries = []
    for category, paths in ARTIFACTS.items():
        for relative in paths:
            path = ROOT / relative
            if not path.is_file():
                raise FileNotFoundError(relative)
            entries.append({
                "category": category, "path": relative, "bytes": path.stat().st_size,
                "sha256": sha256(path),
            })

    demo = read_json("outputs/review3_demos/suite_receipt.json")
    temporal = read_json("outputs/temporal_evaluation_v1/evaluation_receipt.json")
    homology = read_json("data/reports/homology_audit_v1/summary.json")
    ckks = read_json("data/reports/ckks_fitted_head_benchmark_v1.json")
    checks = {
        "four_review3_cases_present": set(demo["cases"]) == {"supported", "conflict", "incomplete", "ckks"},
        "all_demos_review_required": all(
            read_json(f"outputs/review3_demos/{case}/report.json")["requires_review"]
            for case in demo["cases"]
        ),
        "all_demos_not_calibrated": all(
            read_json(f"outputs/review3_demos/{case}/report.json")["model"]["calibration_status"] == "NOT_CALIBRATED"
            for case in demo["cases"]
        ),
        "ckks_30_of_30_decision_agreement": ckks["prediction_agreement_count"] == 30,
        "homology_report_only_no_model_change": homology["split_or_model_changed"] is False,
        "temporal_frozen_model_unchanged": temporal["model_changed"] is False and temporal["threshold_changed"] is False,
        "temporal_review_required": temporal["requires_review"] is True,
    }
    if not all(checks.values()):
        raise RuntimeError(f"evidence-pack acceptance check failed: {checks}")

    payload = {
        "schema_version": "helixguard-capstone-evidence-pack-manifest-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Non-training bacterial completion; frozen fitted model unchanged",
        "claim_boundary": "Academic research prototype; uncalibrated, review-required, non-clinical outputs",
        "acceptance_checks": checks,
        "headline_results": {
            "review3_dispositions": {case: value["disposition"] for case, value in demo["cases"].items()},
            "ckks_max_absolute_logit_error": ckks["maximum_absolute_logit_error"],
            "ckks_decision_agreement": f"{ckks['prediction_agreement_count']}/30",
            "homology_cross_split_pairs_ge_0_95": homology["cross_split_related_pairs_ge_0_95"],
            "homology_high_risk_pairs": homology["cross_split_high_risk_pairs"],
            "temporal_record_count": temporal["record_count"],
            "temporal_macro_f1": temporal["metrics"]["macro_f1"],
            "temporal_mcc": temporal["metrics"]["mcc"],
            "temporal_auroc": temporal["metrics"]["auroc"],
            "temporal_auprc": temporal["metrics"]["auprc"],
        },
        "artifacts": sorted(entries, key=lambda item: (item["category"], item["path"])),
        "intentional_open_items": [
            "calibration and selective prediction", "model strengthening or retraining",
            "viral and fungal routes", "AB5 rule pack", "independent prospective or clinical validation",
            "production security and deployment",
        ],
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PASS", "artifact_count": len(entries),
                      "output": OUTPUT.relative_to(ROOT).as_posix(), "sha256": sha256(OUTPUT)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
