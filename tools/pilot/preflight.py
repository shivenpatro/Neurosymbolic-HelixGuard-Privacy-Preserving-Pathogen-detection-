"""Read-only preflight for the virus and fungi pilot. Runs no model and trains nothing.

Checks: (1) the bacterial release is byte-identical to the backup, (2) data present and usable, (3) scripts compile.
"""
from __future__ import annotations

import csv
import hashlib
import json
import py_compile
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKUP = ROOT.parent / "capstone-final-BACKUP-2026-11-11-v2-final"
DNA = re.compile(r"[ACGT]+")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_bases(path: Path) -> tuple[int, int]:
    total = clean = 0
    for raw in path.read_text(encoding="ascii", errors="ignore").splitlines():
        if raw.startswith(">") or not raw.strip():
            continue
        line = raw.strip().upper().replace("U", "T")
        total += len(line)
        clean += sum(len(m.group(0)) for m in DNA.finditer(line))
    return total, clean


def main():
    report = {}
    # 1. bacterial release identical to the backup
    mismatches, checked = [], 0
    for folder in ("outputs/v2_release", "outputs/capstone_experiment_v1"):
        for f in sorted((ROOT / folder).rglob("*")):
            if f.is_file():
                twin = BACKUP / f.relative_to(ROOT)
                checked += 1
                if not twin.exists() or sha(f) != sha(twin):
                    mismatches.append(str(f.relative_to(ROOT)))
    report["bacterial_release_vs_backup"] = {"files_checked": checked, "mismatches": mismatches}

    # 2. virus data
    rows = list(csv.DictReader((ROOT / "data/manifests/pilot/virus_pilot_manifest.csv").open(encoding="utf-8")))
    sizes, short = [], []
    for r in rows:
        p = ROOT / f".cache/pilot/virus_fasta/{r['virus_tax_id']}.fna"
        if not p.exists():
            short.append((r["virus_tax_id"], "missing"))
            continue
        total, clean = clean_bases(p)
        sizes.append(clean)
        if clean < 6000:
            short.append((r["virus_tax_id"], clean))
    arr = sorted(sizes)
    report["virus"] = {"manifest_rows": len(rows), "kinds": dict(Counter(r["kind"] for r in rows)),
                       "families": len({r["family"] for r in rows}), "files_present": len(sizes),
                       "usable_ge_6000_clean_bases": sum(1 for s in sizes if s >= 6000),
                       "below_threshold_or_missing": len(short),
                       "clean_bases_min_median_max": [arr[0], arr[len(arr) // 2], arr[-1]] if arr else None,
                       "largest_family_share": max(Counter(r["family"] for r in rows).values()) / len(rows)}
    pos = [r for r in rows if r["label"] == "1"]
    report["virus"]["positive_families"] = len({r["family"] for r in pos})
    report["virus"]["families_with_both_classes"] = len({r["family"] for r in pos} & {r["family"] for r in rows if r["label"] == "0"})

    # 3. fungal data
    fr = list(csv.DictReader((ROOT / "data/manifests/pilot/fungi_pilot_manifest.csv").open(encoding="utf-8")))
    present, missing = [], []
    for r in fr:
        p = ROOT / f".cache/pilot/fungi_fasta/{r['species'].replace(' ', '_')}.fna"
        (present if p.exists() and p.stat().st_size > 1_000_000 else missing).append(r)
    report["fungi"] = {"manifest_rows": len(fr), "present": len(present), "missing": [m["species"] for m in missing],
                       "positives_present": sum(1 for r in present if r["label"] == "1"),
                       "negatives_present": sum(1 for r in present if r["label"] == "0"),
                       "genera": len({r["genus"] for r in present}),
                       "genera_with_both_classes": sorted({r["genus"] for r in present if r["label"] == "1"} &
                                                            {r["genus"] for r in present if r["label"] == "0"}),
                       "total_fasta_megabytes": round(sum((ROOT / f".cache/pilot/fungi_fasta/{r['species'].replace(' ', '_')}.fna").stat().st_size
                                                          for r in present) / 1e6, 1)}

    # 4. scripts compile; encoder files present
    for script in ("prepare_virus.py", "prepare_fungi.py", "train_pilot.py"):
        py_compile.compile(str(ROOT / "tools/pilot" / script), doraise=True)
    report["scripts_compile"] = True
    report["encoder_present"] = (ROOT / ".model_cache/DNABERT-S/00e47f96cdea35e4b6f5df89e5419cbe47d490c6").is_dir()
    out = ROOT / "data/reports/pilot"
    out.mkdir(parents=True, exist_ok=True)
    (out / "preflight.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
