#!/usr/bin/env python3
"""Genome-level multi-window LoRA fine-tuning of the pinned DNABERT-S (HelixGuard v2b).

* Only roles train/selection from data/manifests/v2/bacterial_v2_roles.csv are read.
  Calibration, promotion, partition-5 and temporal records are never opened.
* One BCE loss per GENOME after mean-pooling its windows (never per window).
* LoRA rank 16 / alpha 32 / dropout 0.10 on Wqkv and wo of all 12 layers (1,327,104 parameters).
* Epoch choice on the genus-disjoint selection set (macro-F1, then MCC, then AUROC); no retraining.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch  # noqa: E402

from helixguard.training import dnabert_v2 as d  # noqa: E402
from helixguard.training.logistic import metrics as score_metrics  # noqa: E402
from helixguard.training.lora import inject_lora, load_lora_state, lora_parameters, lora_state  # noqa: E402

V2 = ROOT / "data/manifests/v2"
BANK = ROOT / "data/features/v2/bank"
BASE_EMB = ROOT / "data/features/v2/base"
CONFIG = ROOT / "configs/capstone_training_v2.json"
OUT = ROOT / "outputs/v2_lora"


def read(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_bank(accession: str) -> list[str]:
    with np.load(BANK / f"{accession}.npz") as data:
        return [d.decode_window(data["codes"][i], int(data["lengths"][i])) for i in range(len(data["lengths"]))]


class TempHead(torch.nn.Module):
    """Fixed input standardization (from frozen base training embeddings) + linear layer."""

    def __init__(self, mean: np.ndarray, scale: np.ndarray) -> None:
        super().__init__()
        self.register_buffer("mean", torch.as_tensor(mean, dtype=torch.float32))
        self.register_buffer("scale", torch.as_tensor(scale, dtype=torch.float32))
        self.linear = torch.nn.Linear(768, 1)
        torch.nn.init.zeros_(self.linear.weight)
        torch.nn.init.zeros_(self.linear.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.linear((x.float() - self.mean) / self.scale).squeeze(-1)


def window_choice(accession: str, count: int, epoch: int, seed: int, n_windows: int) -> list[int]:
    """Seeded permutation of the bank; epochs consume consecutive slices (cyclic once exhausted)."""
    rng = np.random.default_rng(int(hashlib.sha256(f"{seed}|{accession}".encode()).hexdigest()[:12], 16))
    permutation = rng.permutation(n_windows)
    start = (epoch * count) % n_windows
    return [int(permutation[(start + i) % n_windows]) for i in range(min(count, n_windows))]


def evaluate_selection(model, head, tokenizer, records: list[dict], windows_per_genome: int = 16) -> dict:
    model.eval()
    head.eval()
    scores, labels = [], []
    with torch.no_grad():
        for row in records:
            windows = load_bank(row["accession"])
            step = max(len(windows) // windows_per_genome, 1)
            picked = windows[::step][:windows_per_genome]
            encoded = d.tokenize(tokenizer, picked)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                pooled = d.pooled_embeddings(model, encoded).float().mean(dim=0, keepdim=True)
            scores.append(float(torch.sigmoid(head(pooled))[0]))
            labels.append(1 if row["label"] == "Pathogenic" else 0)
    y, s = np.array(labels), np.array(scores)
    return score_metrics(y, s, 0.5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-train", type=int, default=0, help="smoke tests only")
    parser.add_argument("--max-select", type=int, default=0, help="smoke tests only")
    parser.add_argument("--epochs", type=int, default=0, help="override maximum epochs (smoke tests only)")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--variant", choices=("A", "B", "C"), default="A")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--roles", type=Path, default=V2 / "bacterial_v2_roles.csv")
    args = parser.parse_args()

    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    tr = cfg["training"]
    spec = cfg["variants"][args.variant]
    if args.output is None:
        args.output = ROOT / f"outputs/v2_lora_{args.variant}"
    seed = args.seed if args.seed is not None else cfg["seeds"]["training"]
    max_epochs = args.epochs or tr["maximum_epochs"]
    roles = read(args.roles)
    train = [r for r in roles if r["role"] == "train"]
    select = [r for r in roles if r["role"] == "selection"]
    if args.max_train:
        train = train[: args.max_train]
    if args.max_select:
        select = select[: args.max_select]
    d.require(train and select, "roles file has no train/selection records")
    args.output.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)
    tokenizer, model = d.load_encoder("cuda")
    trainable = inject_lora(model, targets=tuple(spec["targets"]), rank=spec["rank"], alpha=spec["alpha"],
                            dropout=cfg["lora"]["dropout"], layers=cfg["lora"]["layers"])
    d.require(trainable == spec["expected_trainable_adapter_parameters"],
              f"LoRA parameter count mismatch: {trainable} != {spec['expected_trainable_adapter_parameters']}")

    # fixed standardization from cached frozen embeddings of TRAIN records only
    means = []
    for r in train:
        path = BASE_EMB / f"{r['accession']}.npy"
        d.require(path.is_file(), f"missing frozen base embedding for {r['accession']}")
        means.append(np.load(path).mean(axis=0))
    means = np.stack(means)
    head = TempHead(means.mean(axis=0), np.maximum(means.std(axis=0), 1e-6)).cuda()

    lora_params = lora_parameters(model)
    optimizer = torch.optim.AdamW(
        [{"params": lora_params, "lr": spec["lora_learning_rate"], "weight_decay": tr["weight_decay"]},
         {"params": head.parameters(), "lr": tr["head_learning_rate"], "weight_decay": 0.0}])
    accumulation = tr["effective_batch_genomes"]

    clusters: dict[str, list[int]] = {}
    for i, r in enumerate(train):
        clusters.setdefault(r.get("taxon_cluster", r["genus"]), []).append(i)
    for members in clusters.values():
        members.sort(key=lambda i: hashlib.sha256(f"{seed}|{train[i]['accession']}".encode()).hexdigest())

    def epoch_order(epoch: int) -> np.ndarray:
        """random: every genome once.  cluster_capped: at most `cluster_cap` genomes per taxon cluster,
        rotating through each cluster's members across epochs (all genomes of small clusters every epoch)."""
        if spec["sampling"] == "random":
            return rng.permutation(len(train))
        cap = spec["cluster_cap"]
        picked = []
        for members in clusters.values():
            if len(members) <= cap:
                picked.extend(members)
            else:
                start = (epoch * cap) % len(members)
                picked.extend(members[(start + k) % len(members)] for k in range(cap))
        return rng.permutation(np.array(picked, dtype=np.int64))

    steps_per_epoch = math.ceil(len(epoch_order(0)) / accumulation)
    total_steps = steps_per_epoch * max_epochs
    warmup = max(int(tr["warmup_fraction"] * total_steps), 1)

    def lr_factor(step: int) -> float:
        if step < warmup:
            return (step + 1) / warmup
        progress = (step - warmup) / max(total_steps - warmup, 1)
        return 0.5 * (1 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    positives = sum(r["label"] == "Pathogenic" for r in train)
    negatives = len(train) - positives
    class_weight = {1: len(train) / (2 * positives), 0: len(train) / (2 * negatives)}

    history, best, best_key, bad_epochs, start_epoch, global_step = [], None, None, 0, 0, 0
    checkpoint_path = args.output / "last_checkpoint.pt"
    if args.resume and checkpoint_path.is_file():
        ck = torch.load(checkpoint_path, map_location="cpu")
        load_lora_state(model, ck["lora"])
        head.load_state_dict(ck["head"])
        optimizer.load_state_dict(ck["optimizer"])
        scheduler.load_state_dict(ck["scheduler"])
        history, best, best_key, bad_epochs = ck["history"], ck["best"], ck["best_key"], ck["bad_epochs"]
        start_epoch, global_step = ck["epoch"] + 1, ck["global_step"]
        print(f"resumed after epoch {ck['epoch']}", flush=True)

    log = (args.output / "training_log.jsonl").open("a", encoding="utf-8")
    windows_per_genome = tr["windows_per_genome_per_epoch"]
    started = time.time()
    for epoch in range(start_epoch, max_epochs):
        model.train()
        head.train()
        order = epoch_order(epoch)
        epoch_loss, seen = 0.0, 0
        optimizer.zero_grad(set_to_none=True)
        for count, index in enumerate(order, start=1):
            row = train[index]
            windows = load_bank(row["accession"])
            chosen = window_choice(row["accession"], windows_per_genome, epoch, seed, len(windows))
            batch = []
            for j in chosen:
                sequence = windows[j]
                flip = np.random.default_rng(int(hashlib.sha256(f"{seed}|{row['accession']}|{epoch}|{j}".encode()).hexdigest()[:12], 16)).random() < tr["reverse_complement_fraction"]
                batch.append(d.reverse_complement(sequence) if flip else sequence)
            encoded = d.tokenize(tokenizer, batch)
            label = 1.0 if row["label"] == "Pathogenic" else 0.0
            with torch.autocast("cuda", dtype=torch.bfloat16):
                pooled = d.pooled_embeddings(model, encoded).float().mean(dim=0, keepdim=True)
            logit = head(pooled)[0]
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                logit, torch.tensor(label, device="cuda")) * class_weight[int(label)]
            (loss / accumulation).backward()
            epoch_loss += float(loss.detach())
            seen += 1
            if count % accumulation == 0 or count == len(order):
                torch.nn.utils.clip_grad_norm_(lora_params + list(head.parameters()), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                global_step += 1
            if count % 25 == 0 or count == len(order):
                (args.output / "progress.json").write_text(json.dumps({
                    "variant": args.variant, "epoch": epoch + 1, "max_epochs": max_epochs, "genomes_done": count,
                    "genomes_total": int(len(order)), "running_loss": epoch_loss / max(seen, 1),
                    "elapsed_minutes": (time.time() - started) / 60, "updated": time.time()}), encoding="utf-8")
            if count % 400 == 0:
                print(f"epoch {epoch + 1} {count}/{len(order)} loss={epoch_loss / seen:.4f} "
                      f"elapsed={(time.time() - started) / 60:.1f}m", flush=True)
        selection = evaluate_selection(model, head, tokenizer, select)
        key = (round(selection["auroc"], 6), round(selection["macro_f1"], 6), round(selection["mcc"], 6))
        record = {"epoch": epoch + 1, "variant": args.variant, "genomes_this_epoch": int(len(order)),
                  "train_loss": epoch_loss / max(seen, 1), "selection": selection,
                  "minutes": (time.time() - started) / 60}
        history.append(record)
        log.write(json.dumps(record) + "\n")
        log.flush()
        print(f"EPOCH {epoch + 1}: train_loss={record['train_loss']:.4f} selection macro_f1={selection['macro_f1']:.4f} "
              f"mcc={selection['mcc']:.4f} auroc={selection['auroc']:.4f}", flush=True)
        torch.save({"lora": lora_state(model), "head": head.state_dict()}, args.output / f"epoch_{epoch + 1}.pt")
        improved = best_key is None or key > best_key
        if improved:
            best_key, best, bad_epochs = key, {"epoch": epoch + 1, "selection": selection}, 0
            torch.save(lora_state(model), args.output / "best_adapter.pt")
        else:
            bad_epochs += 1
        torch.save({"lora": lora_state(model), "head": head.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": scheduler.state_dict(), "history": history, "best": best, "best_key": best_key,
                    "bad_epochs": bad_epochs, "epoch": epoch, "global_step": global_step}, checkpoint_path)
        if epoch + 1 >= tr["minimum_epochs"] and bad_epochs >= tr["early_stopping_patience"]:
            print("early stopping", flush=True)
            break

    receipt = {
        "schema_version": "helixguard-v2-lora-training-receipt-v1", "seed": seed,
        "config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        "roles_sha256": hashlib.sha256(args.roles.read_bytes()).hexdigest(),
        "variant": args.variant, "variant_spec": spec,
        "trainable_lora_parameters": trainable, "train_genomes": len(train), "selection_genomes": len(select),
        "train_label_counts": {"positive": positives, "negative": negatives},
        "windows_per_genome_per_epoch": windows_per_genome, "epochs_run": len(history), "best": best,
        "history": history, "minutes": (time.time() - started) / 60,
        "best_adapter_sha256": hashlib.sha256((args.output / "best_adapter.pt").read_bytes()).hexdigest(),
        "calibration_promotion_partition5_records_used": False,
    }
    (args.output / "training_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"best": best, "epochs_run": len(history)}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
