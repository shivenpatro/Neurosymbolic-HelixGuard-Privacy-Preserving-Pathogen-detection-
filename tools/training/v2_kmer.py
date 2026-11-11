#!/usr/bin/env python3
"""Vectorized canonical 6-mer frequency features (2,080 dims) for v2 records.

Identical definition to v1 (reverse-complement canonical 6-mers, record-level frequency) but computed with
numpy and a process pool so thousands of assemblies take minutes.  Caches one .npy per accession.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/features/v2/kmer6"
K = 6
LUT = np.full(256, 255, dtype=np.uint8)
for _c, _b in enumerate(b"ACGT"):
    LUT[_b] = _c


def _canonical_table() -> tuple[np.ndarray, int]:
    total = 4 ** K
    rc = np.zeros(total, dtype=np.int64)
    for code in range(total):
        x, r = code, 0
        for _ in range(K):
            r = (r << 2) | (3 - (x & 3))
            x >>= 2
        rc[code] = r
    canonical = np.minimum(np.arange(total), rc)
    unique = np.unique(canonical)
    dense = np.searchsorted(unique, canonical)
    return dense.astype(np.int64), len(unique)


DENSE, DIMENSION = _canonical_table()


def features_for(path: str) -> np.ndarray:
    counts = np.zeros(DIMENSION, dtype=np.float64)
    parts: list[bytes] = []

    def flush() -> None:
        if not parts:
            return
        codes = LUT[np.frombuffer(b"".join(parts).upper(), dtype=np.uint8)]
        n = codes.size
        if n >= K:
            valid = np.ones(n - K + 1, dtype=bool)
            index = np.zeros(n - K + 1, dtype=np.int64)
            for j in range(K):
                part = codes[j:n - K + 1 + j]
                valid &= part < 4
                index = (index << 2) | np.where(part < 4, part, 0).astype(np.int64)
            counts_local = np.bincount(DENSE[index[valid]], minlength=DIMENSION)
            counts.__iadd__(counts_local)

    with gzip.open(path, "rb") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(b">"):
                flush()
                parts = []
            else:
                parts.append(line)
        flush()
    total = counts.sum()
    if total <= 0:
        raise ValueError(f"no valid k-mers: {path}")
    return (counts / total).astype(np.float32)


def job(args: tuple[str, str]) -> str:
    accession, relative = args
    target = OUT / f"{accession}.npy"
    if not target.is_file():
        vector = features_for(str(ROOT / relative))
        temporary = target.with_suffix(".tmp.npy")
        np.save(temporary, vector, allow_pickle=False)
        temporary.replace(target)
    return accession


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--roles", type=Path, default=ROOT / "data/manifests/v2/bacterial_v2_roles.csv")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--roles-filter", default="train,selection,calibration_unseen,calibration_seen")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    wanted = set(args.roles_filter.split(","))
    with args.roles.open("r", encoding="utf-8-sig", newline="") as handle:
        jobs = [(r["accession"], r["local_path"]) for r in csv.DictReader(handle) if r["role"] in wanted]
    print(f"k-mer features for {len(jobs)} assemblies", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, _ in enumerate(pool.map(job, jobs, chunksize=4), start=1):
            if i % 250 == 0:
                print(f"{i}/{len(jobs)}", flush=True)
    print(f"done dimension={DIMENSION}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
