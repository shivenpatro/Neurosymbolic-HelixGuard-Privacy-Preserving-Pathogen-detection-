#!/usr/bin/env python3
"""Hash immutable scientific artifacts and capture the local release baseline."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/reports/nontraining_baseline_manifest_v1.json"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def describe(path: Path, category: str) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    return {
        "category": category,
        "path": path.relative_to(ROOT).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": digest(path),
    }


def command(*args: str) -> str:
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    return (result.stdout or result.stderr).strip()


def package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def main() -> int:
    model_receipt_path = ROOT / "environment/model_revision.json"
    model_receipt = json.loads(model_receipt_path.read_text(encoding="utf-8"))
    revision = model_receipt["revision"]
    model_dir = ROOT / ".model_cache/DNABERT-S" / revision
    entries = [describe(model_receipt_path, "immutable_model_identity")]
    for item in model_receipt["files"]:
        path = model_dir / item["name"]
        entry = describe(path, "immutable_model_or_tokenizer")
        if entry["bytes"] != item["bytes"] or entry["sha256"] != item["sha256"]:
            raise RuntimeError(f"pinned model receipt mismatch: {item['name']}")
        entries.append(entry)

    fixed = {
        "immutable_model_artifact": [
            "outputs/capstone_experiment_v1/dnabert_s_logistic_normalization.npy",
            "outputs/capstone_experiment_v1/dnabert_s_logistic_weights.npy",
            "configs/capstone_training_v1.json",
        ],
        "immutable_historical_evaluation": [
            "outputs/capstone_experiment_v1/training_receipt.json",
            "outputs/capstone_final_evaluation_v1/final_evaluation_receipt.json",
            "outputs/capstone_final_evaluation_v1/test_predictions.json",
            "data/manifests/bacterial_capstone_experiment_manifest.csv",
        ],
        "evidence_and_privacy_reference": [
            "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json",
            "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_receipt_v1.json",
            "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json",
            "data/reports/ckks_fitted_head_benchmark_v1.json",
        ],
        "archived_governance_record": [
            "data/governance/pretraining/training_authorization.json",
            "data/governance/experiment_readiness_register.csv",
            "data/governance/pretraining/sealed_test/custody_status.json",
        ],
    }
    for category, values in fixed.items():
        for value in values:
            path = ROOT / value
            if path.is_file():
                entries.append(describe(path, category))

    try:
        import torch
        cuda = {
            "available": torch.cuda.is_available(),
            "torch_cuda": torch.version.cuda,
            "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        }
    except Exception as exc:  # pragma: no cover - diagnostic capture
        cuda = {"available": False, "error": str(exc)}
    payload = {
        "schema_version": "helixguard-nontraining-baseline-manifest-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Current-state integrity baseline for immutable model, historical evaluation, "
            "evidence/privacy references and archived governance records"
        ),
        "not_a_claim_of": [
            "institutional authorization",
            "clinical validation",
            "a pre-implementation Git snapshot",
        ],
        "git": {
            "branch": command("git", "branch", "--show-current"),
            "head": command("git", "rev-parse", "HEAD"),
            "status_porcelain": command("git", "status", "--porcelain=v1"),
            "remote": command("git", "remote", "-v"),
        },
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "packages": {
                name: package_version(name)
                for name in ("numpy", "torch", "transformers", "tenseal", "sourmash")
            },
            "cuda": cuda,
        },
        "artifacts": sorted(entries, key=lambda item: (item["category"], item["path"])),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "artifact_count": len(entries),
        "manifest": OUTPUT.relative_to(ROOT).as_posix(),
        "manifest_sha256": digest(OUTPUT),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
