#!/usr/bin/env python3
"""Write data/reports/capstone_v2_evidence_pack_manifest.json (SHA-256 and size of the key v2 artifacts).

Read-only on every listed artifact; the only file written is the manifest. The v1 evidence-pack manifest is not touched.
Run after the figures, model card, data sheet, citation audit and deliverables index exist:
    .venv\\Scripts\\python.exe docs\\build_v2_manifest.py
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/reports/capstone_v2_evidence_pack_manifest.json"

GROUPS: dict[str, list[str]] = {
    "configs_and_protocol": ["configs/capstone_training_v2.json", "configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md"],
    "manifests_and_receipts": ["data/manifests/v2/*.json", "data/manifests/v2/*.csv"],
    "training_receipts_and_logs": [
        "outputs/v2_lora_A/training_receipt.json", "outputs/v2_lora_A/training_log.jsonl",
        "outputs/v2_lora_B/training_receipt.json", "outputs/v2_lora_B/training_log.jsonl",
        "outputs/v2_lora_C/training_receipt.json", "outputs/v2_lora_C/training_log.jsonl",
        "outputs/v2_lora_A_seed2/training_receipt.json", "outputs/v2_lora_A_seed2/training_log.jsonl",
        "outputs/v2_lora_winner.json",
    ],
    "release_bundle": ["outputs/v2_release/*"],
    "result_json": [
        "outputs/v2_holdout_RESULT.json", "outputs/v2_dev_comparison.json", "outputs/v2_v1_dev_head_to_head.json",
        "outputs/v2_learning_curve.json", "outputs/v2_familiarity_evidence.json", "outputs/v2_taxonomy_diagnostic.json",
    ],
    "comparison_reports": [
        "MODEL_COMPARISON_HOLDOUT_V2.md", "MODEL_COMPARISON_V2_DEV.md", "MODEL_COMPARISON_V1_VS_V2_DEV.md",
        "MODEL_COMPARISON_V1_HISTORICAL.md",
    ],
    "check_reports": ["data/reports/v2/ckks_21_head_check.json", "data/reports/v2/lora_selfcheck.json"],
    "ab5_evidence": [
        "data/reports/AB5_PDA_ABLATION_REPORT.md", "data/reports/AB5_PDA_ABLATION_REPORT.json",
        "configs/evidence/ab5_*.json", "data/evidence/bundles/GCF_000006745.1_ab5_ctxab_*.json",
    ],
    "figures": ["figures/*"],
    "documentation": [
        "docs/training/CAPSTONE_MODEL_CARD_V2.md", "docs/data/V2_DATA_SHEET.md", "docs/references/V2_CITATION_AUDIT.csv",
        "docs/V2_DELIVERABLES_INDEX.md", "docs/CAPSTONE_BACTERIAL_COMPLETION_PLAN.md",
        "docs/make_v2_figures.py", "docs/make_v2_architecture_svg.py", "docs/build_v2_manifest.py",
    ],
    "code_entry_points": [
        "tools/training/v2_sealed_holdout.py", "tools/training/v2_train_lora.py", "tools/training/v2_build_release.py",
        "src/helixguard/cli.py", "src/helixguard/analysis/assessment_v2.py",
    ],
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    entries, missing = [], []
    for group, patterns in GROUPS.items():
        seen = set()
        for pattern in patterns:
            matches = sorted(p for p in ROOT.glob(pattern) if p.is_file()) if any(c in pattern for c in "*?[") else [ROOT / pattern]
            if not matches:
                missing.append(pattern)
            for path in matches:
                rel = path.relative_to(ROOT).as_posix()
                if rel in seen or path == OUT:
                    continue
                seen.add(rel)
                if not path.is_file():
                    missing.append(rel)
                    continue
                entries.append({"group": group, "path": rel, "bytes": path.stat().st_size, "sha256": sha256(path)})
    manifest = {
        "schema_version": "helixguard-v2-evidence-pack-manifest-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "generator": "docs/build_v2_manifest.py",
        "release_decision": json.loads((ROOT / "outputs/v2_holdout_RESULT.json").read_text(encoding="utf-8"))["decision"],
        "note": ("Hashes were computed when this file was generated. The v1 evidence-pack manifest "
                 "(data/reports/capstone_evidence_pack_manifest_v1.json) is separate and unchanged. "
                 "This manifest does not list itself."),
        "artifact_count": len(entries),
        "missing": sorted(set(missing)),
        "artifacts": entries,
    }
    OUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(entries)} artifacts, {len(set(missing))} missing)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
