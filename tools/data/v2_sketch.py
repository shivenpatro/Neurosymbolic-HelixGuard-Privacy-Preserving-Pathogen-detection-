#!/usr/bin/env python3
"""FracMinHash sketches (sourmash, k=31, scaled=1000) for all acquired v2 assemblies.

Idempotent: a sketch is computed once and cached as a sorted uint64 .npy array.
Can be re-run while downloads are still in progress.
"""

from __future__ import annotations

import csv
import gzip
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
CACHE = ROOT / ".cache/v2/sketches"
KSIZE, SCALED = 31, 1000
RECEIPTS = [V2 / "bacterial_v2_promotion_acquisition_receipt.csv", V2 / "bacterial_v2_dev_acquisition_receipt.csv",
            V2 / "bacterial_v2_promotion_ext1_acquisition_receipt.csv"]
OK = {"ACQUIRED", "REUSED_V1"}


def sketch_file(args: tuple[str, str]) -> tuple[str, int]:
    accession, relative = args
    import sourmash

    target = CACHE / f"{accession}.npy"
    if target.is_file():
        return accession, -1
    mh = sourmash.MinHash(n=0, ksize=KSIZE, scaled=SCALED)
    parts: list[str] = []
    with gzip.open(ROOT / relative, "rt", encoding="ascii") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if parts:
                    mh.add_sequence("".join(parts).upper(), force=True)
                parts = []
            else:
                parts.append(line)
        if parts:
            mh.add_sequence("".join(parts).upper(), force=True)
    hashes = np.sort(np.fromiter(mh.hashes, dtype=np.uint64))
    if hashes.size == 0:
        raise ValueError(f"empty sketch: {accession}")
    temporary = target.with_suffix(".tmp.npy")
    np.save(temporary, hashes, allow_pickle=False)
    temporary.replace(target)
    return accession, int(hashes.size)


def main() -> int:
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = []
    for path in RECEIPTS:
        if not path.is_file():
            continue
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if row["status"] in OK and row["gzip_fasta_status"] == "PASS" and not (CACHE / f"{row['accession']}.npy").is_file():
                    jobs.append((row["accession"], row["local_path"]))
    print(f"sketching {len(jobs)} assemblies", flush=True)
    done = failed = 0
    workers = 14
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(sketch_file, job): job for job in jobs}
        for future in as_completed(futures):
            try:
                future.result()
                done += 1
            except Exception as exc:
                failed += 1
                print(f"FAILED {futures[future][0]}: {exc}", flush=True)
            if (done + failed) % 200 == 0:
                print(f"{done + failed}/{len(jobs)} done={done} failed={failed}", flush=True)
    print(f"finished done={done} failed={failed}", flush=True)
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
