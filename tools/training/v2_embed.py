#!/usr/bin/env python3
"""Window bank + per-window DNABERT-S embeddings for HelixGuard v2 (fp32, deterministic).

Modes
  base    frozen pretrained DNABERT-S
  merged  DNABERT-S with a merged LoRA adapter (--adapter path to the adapter state file)

For every assembly the script
  1. builds a 64-window sequence bank (cached once under data/features/v2/bank/<acc>.npz) and
  2. writes per-window pooled embeddings [windows, 768] float32 under data/features/v2/<tag>/<acc>.npy.

--watch keeps polling the acquisition receipts so embedding overlaps with downloading.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch  # noqa: E402

from helixguard.training import dnabert_v2 as d  # noqa: E402

V2 = ROOT / "data/manifests/v2"
FEATURES = ROOT / "data/features/v2"
BANK = FEATURES / "bank"
SETS = {
    "dev": ("bacterial_v2_dev_candidates.csv", "bacterial_v2_dev_acquisition_receipt.csv"),
    "promo": ("bacterial_v2_promotion_pool.csv", "bacterial_v2_promotion_acquisition_receipt.csv"),
    "promo_ext": ("bacterial_v2_promotion_pool_ext1.csv", "bacterial_v2_promotion_ext1_acquisition_receipt.csv"),
}
OK = {"ACQUIRED", "REUSED_V1"}
ROLES_FILTER: set[str] | None = None


def read(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def ready_records(scope: str) -> tuple[list[dict], int]:
    candidates_file, receipt_file = SETS[scope]
    order = {r["accession"]: i for i, r in enumerate(read(V2 / candidates_file))}
    receipt = V2 / receipt_file
    rows = [r for r in (read(receipt) if receipt.is_file() else [])
            if r["status"] in OK and r["gzip_fasta_status"] == "PASS"]
    rows.sort(key=lambda r: order.get(r["accession"], 10**9))
    if ROLES_FILTER is not None:
        rows = [r for r in rows if r["accession"] in ROLES_FILTER]
        return rows, len(ROLES_FILTER)
    return rows, len(order)


def build_bank(row: dict) -> str:
    target = BANK / f"{row['accession']}.npz"
    if target.is_file():
        return row["accession"]
    windows = d.select_bank(d.fasta_contigs(ROOT / row["local_path"]))
    codes, lengths = d.encode_bank(windows)
    BANK.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, codes=codes, lengths=lengths)
    temporary.replace(target)
    return row["accession"]


def load_bank(accession: str) -> list[str]:
    with np.load(BANK / f"{accession}.npz") as data:
        return [d.decode_window(data["codes"][i], int(data["lengths"][i])) for i in range(len(data["lengths"]))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=sorted(SETS), default="dev")
    parser.add_argument("--mode", choices=("base", "merged"), default="base")
    parser.add_argument("--tag", default=None)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--variant", choices=("A", "B", "C"), default="A")
    parser.add_argument("--roles-only", action="store_true", help="embed only genomes with a non-unused role")
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--idle-minutes", type=int, default=45)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--bank-only", action="store_true")
    args = parser.parse_args()

    global ROLES_FILTER
    if args.roles_only:
        ROLES_FILTER = {r["accession"] for r in read(V2 / "bacterial_v2_roles.csv") if r["role"] != "unused"}
    tag = args.tag or ("base" if args.mode == "base" else "merged")
    out_dir = FEATURES / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    BANK.mkdir(parents=True, exist_ok=True)

    tokenizer = model = None
    if not args.bank_only:
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.manual_seed(20261111)
        tokenizer, model = d.load_encoder("cuda")
        if args.mode == "merged":
            from helixguard.training.lora import inject_lora, load_lora_state, merge_lora

            d.require(args.adapter is not None and args.adapter.is_file(), "--adapter is required for merged mode")
            state = torch.load(args.adapter, map_location="cpu")
            spec = json.loads((ROOT / "configs/capstone_training_v2.json").read_text(encoding="utf-8"))["variants"][args.variant]
            count = inject_lora(model, targets=tuple(spec["targets"]), rank=spec["rank"], alpha=spec["alpha"],
                                dropout=0.0, layers=12)
            d.require(count == spec["expected_trainable_adapter_parameters"], "adapter parameter count mismatch")
            load_lora_state(model, state)
            merge_lora(model)
        model.eval()

    pool = ThreadPoolExecutor(max_workers=4)
    idle_since = time.time()
    done_count = 0
    started = time.time()
    while True:
        rows, total = ready_records(args.scope)
        todo = [r for r in rows if not (out_dir / f"{r['accession']}.npy").is_file()]
        if args.limit:
            todo = todo[: args.limit]
        if not todo:
            if not args.watch or len(rows) >= total:
                break
            if time.time() - idle_since > args.idle_minutes * 60:
                print("idle timeout", flush=True)
                break
            time.sleep(60)
            continue
        idle_since = time.time()
        # prefetch banks in worker threads while the GPU processes earlier records
        futures = {r["accession"]: pool.submit(build_bank, r) for r in todo[:200]}
        for row in todo[:200]:
            accession = row["accession"]
            futures[accession].result()
            if args.bank_only:
                done_count += 1
                continue
            windows = load_bank(accession)
            vectors = []
            with torch.no_grad():
                for offset in range(0, len(windows), args.batch):
                    encoded = d.tokenize(tokenizer, windows[offset:offset + args.batch])
                    vectors.append(d.pooled_embeddings(model, encoded).float().cpu().numpy())
            matrix = np.concatenate(vectors).astype(np.float32)
            d.require(matrix.shape[1] == 768 and np.isfinite(matrix).all(), f"invalid embeddings for {accession}")
            temporary = (out_dir / f"{accession}.tmp.npy")
            np.save(temporary, matrix, allow_pickle=False)
            temporary.replace(out_dir / f"{accession}.npy")
            done_count += 1
            if done_count % 50 == 0:
                rate = done_count / (time.time() - started)
                print(f"{tag}/{args.scope}: {done_count} genomes embedded, {rate:.2f}/s", flush=True)
    receipt = {"tag": tag, "scope": args.scope, "mode": args.mode, "records_embedded_this_run": done_count,
               "seconds": time.time() - started, "model_revision": d.ENCODER_REVISION, "precision": "fp32_no_tf32",
               "bank_size": d.BANK_SIZE, "target_bases": d.TARGET_BASES, "max_tokens": d.MAX_TOKENS}
    (out_dir / f"run_{args.scope}.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
