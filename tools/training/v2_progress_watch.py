#!/usr/bin/env python3
"""Write TRAINING_PROGRESS.md (project root) every minute: LoRA variants A/B/C, epochs, scores, ETA. Read-only."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "TRAINING_PROGRESS.md"
REFERENCE = [
    ("Frozen DNABERT-S, 64 windows (v2a)", 0.6435, 0.4756, 0.1564),
    ("6-mer baseline", 0.7097, 0.6263, 0.3707),
]


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def epochs_for(variant: str) -> list[dict]:
    path = ROOT / f"outputs/v2_lora_{variant}/training_log.jsonl"
    rows = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def render() -> str:
    now = datetime.now()
    lines = [f"# HelixGuard v2 training progress", f"Updated: {now:%Y-%m-%d %H:%M:%S} (refreshes every minute)", ""]
    chain_done = (ROOT / ".cache/v2/chain.done").is_file()
    lines.append("## Overall")
    states = []
    for v in ("A", "B", "C"):
        if (ROOT / f".cache/v2/train_{v}.done").is_file():
            states.append(f"**{v}: finished**")
        elif epochs_for(v) or (ROOT / f"outputs/v2_lora_{v}/progress.json").is_file():
            states.append(f"**{v}: running**")
        else:
            states.append(f"{v}: waiting")
    lines.append(" | ".join(states) + (" | **chain finished**" if chain_done else ""))
    lines.append("")
    lines.append("Pass mark to be worth keeping: selection AUROC above the 6-mer baseline (0.710) on never-seen genera.")
    lines.append("")

    best_overall = None
    for v in ("A", "B", "C"):
        rows = epochs_for(v)
        progress = read_json(ROOT / f"outputs/v2_lora_{v}/progress.json")
        spec = read_json(ROOT / "configs/capstone_training_v2.json")["variants"][v]
        lines.append(f"## Variant {v}: {spec['description']}")
        lines.append(f"Adapter parameters: {spec['expected_trainable_adapter_parameters']:,} | LoRA learning rate {spec['lora_learning_rate']} | sampling: {spec['sampling']}")
        lines.append("")
        if not rows and not progress:
            lines.append("_not started yet_")
            lines.append("")
            continue
        if progress and not (ROOT / f".cache/v2/train_{v}.done").is_file():
            done, total = progress["genomes_done"], progress["genomes_total"]
            age = (time.time() - progress["updated"]) / 60
            lines.append(f"**Now:** epoch {progress['epoch']} of up to {progress['max_epochs']}, genome {done:,} / {total:,} "
                         f"({done / max(total, 1):.0%}), running training loss {progress['running_loss']:.4f} "
                         f"(updated {age:.1f} min ago)")
            lines.append("")
        elif rows and not (ROOT / f".cache/v2/train_{v}.done").is_file():
            ckpt = ROOT / f"outputs/v2_lora_{v}/last_checkpoint.pt"
            since = (time.time() - ckpt.stat().st_mtime) / 60 if ckpt.is_file() else float("nan")
            lines.append(f"**Now:** training epoch {len(rows) + 1} (finished epochs: {len(rows)}; last epoch saved {since:.0f} min ago; ~30 min per epoch)")
            lines.append("")
        lines.append("| Epoch | Genomes | Train loss | Selection AUROC | Macro-F1 | MCC | Minutes (total) | Best so far |")
        lines.append("|---|---|---|---|---|---|---|---|")
        best = max(rows, key=lambda r: (r["selection"]["auroc"], r["selection"]["macro_f1"], r["selection"]["mcc"]), default=None)
        for r in rows:
            s = r["selection"]
            mark = "BEST" if best is r else ""
            lines.append(f"| {r['epoch']} | {r.get('genomes_this_epoch', 'n/a')} | {r['train_loss']:.4f} | {s['auroc']:.4f} | "
                         f"{s['macro_f1']:.4f} | {s['mcc']:.4f} | {r['minutes']:.0f} | {mark} |")
        if best:
            if best_overall is None or best["selection"]["auroc"] > best_overall[1]:
                best_overall = (v, best["selection"]["auroc"])
        receipt = read_json(ROOT / f"outputs/v2_lora_{v}/training_receipt.json")
        if receipt:
            lines.append("")
            lines.append(f"Finished: best epoch {receipt['best']['epoch']} of {receipt['epochs_run']} run, "
                         f"total {receipt['minutes']:.0f} min.")
        lines.append("")

    lines.append("## Reference points (selection set, never-seen genera)")
    lines.append("| Model | AUROC | Macro-F1 | MCC |")
    lines.append("|---|---|---|---|")
    for name, a, f, m in REFERENCE:
        lines.append(f"| {name} | {a:.4f} | {f:.4f} | {m:.4f} |")
    if best_overall:
        lines.append(f"| **Best LoRA so far (variant {best_overall[0]})** | **{best_overall[1]:.4f}** | | |")
    lines.append("")
    winner = read_json(ROOT / "outputs/v2_lora_winner.json")
    if winner:
        lines.append(f"## Winner chosen: variant {winner['winner']}")
        for r in winner["variants"]:
            lines.append(f"- {r['variant']}: AUROC {r['selection_auroc']:.4f}, macro-F1 {r['selection_macro_f1']:.4f}, MCC {r['selection_mcc']:.4f}")
    lines.append("")
    lines.append("Notes: AUROC is measured on 1,200 never-seen-genus genomes and is used for epoch and variant choice. "
                 "The sealed holdout is not used. Epoch times are about 30 min for A, shorter for B and C.")
    return "\n".join(lines) + "\n"


def main() -> None:
    while True:
        try:
            OUT.write_text(render(), encoding="utf-8")
        except Exception as exc:  # keep running; show the error in the file
            OUT.write_text(f"# progress writer error\n{exc}\n", encoding="utf-8")
        time.sleep(60)


if __name__ == "__main__":
    main()
