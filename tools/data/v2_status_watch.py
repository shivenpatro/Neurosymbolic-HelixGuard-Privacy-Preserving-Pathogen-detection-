#!/usr/bin/env python3
"""Write .cache/v2/STATUS.md every minute: download / embedding progress, rates and ETA (read-only)."""

from __future__ import annotations

import csv
import json
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
OUT = ROOT / ".cache/v2/STATUS.md"
HISTORY = ROOT / ".cache/v2/status_history.jsonl"


def receipt_counts(name: str) -> Counter:
    path = V2 / name
    if not path.is_file():
        return Counter()
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return Counter(r["status"] for r in csv.DictReader(handle))
    except Exception:
        return Counter()


def count_files(folder: Path, pattern: str) -> int:
    return sum(1 for _ in folder.glob(pattern)) if folder.is_dir() else 0


def main() -> None:
    while True:
        now = time.time()
        dev = receipt_counts("bacterial_v2_dev_acquisition_receipt.csv")
        promo = receipt_counts("bacterial_v2_promotion_acquisition_receipt.csv")
        ext = receipt_counts("bacterial_v2_promotion_ext1_acquisition_receipt.csv")
        dev_ok = dev.get("ACQUIRED", 0) + dev.get("REUSED_V1", 0)
        dev_bad = sum(v for k, v in dev.items() if k not in ("ACQUIRED", "REUSED_V1"))
        dev_total = 9200
        emb = count_files(ROOT / "data/features/v2/base", "*.npy")
        sk = count_files(ROOT / ".cache/v2/sketches", "*.npy")
        bank = count_files(ROOT / "data/features/v2/bank", "*.npz")
        sample = {"t": now, "dev_done": dev_ok + dev_bad, "emb": emb}
        with HISTORY.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(sample) + "\n")
        rate_dl = rate_emb = None
        try:
            lines = [json.loads(x) for x in HISTORY.read_text(encoding="utf-8").splitlines()[-40:]]
            old = lines[0]
            span = sample["t"] - old["t"]
            if span > 120:
                rate_dl = (sample["dev_done"] - old["dev_done"]) / span
                rate_emb = (sample["emb"] - old["emb"]) / span
        except Exception:
            pass
        done = dev_ok + dev_bad
        eta = f"{(dev_total - done) / rate_dl / 60:.0f} min" if rate_dl and rate_dl > 0 else "n/a"
        eta_e = f"{(dev_ok - emb) / rate_emb / 60:.0f} min" if rate_emb and rate_emb > 0 and dev_ok > emb else "caught up"
        text = f"""# HelixGuard v2 data-preparation status
Updated: {datetime.now():%Y-%m-%d %H:%M:%S}

| Item | Progress |
|---|---|
| Development genomes processed (downloaded or failed) | {done} / {dev_total} ({done / dev_total:.1%}) |
| Development downloaded + validated | {dev_ok} |
| Development unavailable/failed (skipped, next-ranked used) | {dev_bad} |
| Download rate (last ~40 min) | {f'{rate_dl * 60:.1f} genomes/min' if rate_dl else 'n/a'} |
| Download ETA | {eta} |
| Holdout pool (297) acquired | {promo.get('ACQUIRED', 0) + promo.get('REUSED_V1', 0)} (failed: {sum(v for k, v in promo.items() if k not in ('ACQUIRED', 'REUSED_V1'))}) |
| Holdout extension (228) acquired | {ext.get('ACQUIRED', 0) + ext.get('REUSED_V1', 0)} (failed: {sum(v for k, v in ext.items() if k not in ('ACQUIRED', 'REUSED_V1'))}) |
| Window banks built | {bank} |
| Frozen-encoder embeddings (64 windows each) | {emb} / {dev_ok} acquired ({eta_e}) |
| Similarity sketches | {sk} |
"""
        OUT.write_text(text, encoding="utf-8")
        time.sleep(60)


if __name__ == "__main__":
    main()
