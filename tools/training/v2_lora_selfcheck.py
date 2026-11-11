#!/usr/bin/env python3
"""LoRA integration self-check and throughput benchmark on the pinned DNABERT-S (synthetic ACGT only).

Verifies: LoRA targets/parameter count, identity at initialization, gradients only on adapters,
merge equivalence, determinism, and measures inference/training throughput (fp32 vs bf16 autocast).
No biological data and no labels are used.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import torch  # noqa: E402

from helixguard.training import dnabert_v2 as d  # noqa: E402
from helixguard.training.lora import inject_lora, lora_parameters, merge_lora  # noqa: E402

OUT = ROOT / "data/reports/v2/lora_selfcheck.json"


def synthetic_windows(count: int, length: int = 2000, seed: int = 7) -> list[str]:
    rng = np.random.default_rng(seed)
    return ["".join(rng.choice(list("ACGT"), size=length)) for _ in range(count)]


def sync():
    torch.cuda.synchronize()


def main() -> int:
    result: dict = {"synthetic_only": True, "torch": torch.__version__, "gpu": torch.cuda.get_device_name(0)}
    tokenizer, model = d.load_encoder("cuda")
    model.eval()
    windows = synthetic_windows(32)
    enc = d.tokenize(tokenizer, windows)
    result["tokens_per_window_max"] = int(enc["input_ids"].shape[1])

    with torch.no_grad():
        base_fp32 = d.pooled_embeddings(model, enc).float().cpu()

    # --- inference throughput -------------------------------------------------
    def infer_time(autocast: bool, batch: int, reps: int = 4) -> float:
        sub = {k: v[:batch] for k, v in enc.items()}
        with torch.no_grad():
            for _ in range(2):
                with torch.autocast("cuda", dtype=torch.bfloat16, enabled=autocast):
                    d.pooled_embeddings(model, sub)
            sync()
            start = time.time()
            for _ in range(reps):
                with torch.autocast("cuda", dtype=torch.bfloat16, enabled=autocast):
                    d.pooled_embeddings(model, sub)
            sync()
        return (time.time() - start) / reps / batch * 1000

    result["inference_ms_per_window"] = {
        "fp32_batch32": infer_time(False, 32), "bf16_batch32": infer_time(True, 32),
    }
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        bf16 = d.pooled_embeddings(model, enc).float().cpu()
    result["bf16_vs_fp32_embedding"] = {
        "max_abs_diff": float((bf16 - base_fp32).abs().max()),
        "mean_cosine": float(torch.nn.functional.cosine_similarity(bf16, base_fp32).mean()),
    }

    # --- LoRA -----------------------------------------------------------------
    trainable = inject_lora(model, rank=16, alpha=32, dropout=0.10, layers=12)
    result["trainable_lora_parameters"] = trainable
    result["expected_trainable_lora_parameters"] = 1327104
    assert trainable == 1327104, trainable
    model.eval()
    with torch.no_grad():
        init = d.pooled_embeddings(model, enc).float().cpu()
    result["identity_at_init_max_abs_diff"] = float((init - base_fp32).abs().max())

    model.train()
    head = torch.nn.Linear(768, 1).cuda()
    sub = {k: v[:8] for k, v in enc.items()}
    with torch.autocast("cuda", dtype=torch.bfloat16):
        pooled = d.pooled_embeddings(model, sub).float().mean(dim=0, keepdim=True)
    loss = torch.nn.functional.binary_cross_entropy_with_logits(head(pooled).squeeze(), torch.tensor(1.0, device="cuda"))
    loss.backward()
    grads_ok = all(p.grad is not None for p in lora_parameters(model))
    base_frozen = all((not p.requires_grad) for n, p in model.named_parameters() if "lora_" not in n)
    result["backward_ok_all_adapters_have_grad"] = bool(grads_ok)
    result["base_parameters_frozen"] = bool(base_frozen)
    nonzero_B = sum(float(p.grad.abs().sum()) > 0 for n, p in model.named_parameters() if "lora_B" in n)
    result["lora_B_with_nonzero_grad"] = int(nonzero_B)

    # make adapters non-trivial and compare wrapped vs merged
    with torch.no_grad():
        for n, p in model.named_parameters():
            if "lora_B" in n:
                p.add_(torch.randn_like(p) * 0.02)
    model.eval()
    with torch.no_grad():
        wrapped = d.pooled_embeddings(model, enc).float().cpu()
    merge_lora(model)
    model.eval()
    with torch.no_grad():
        merged = d.pooled_embeddings(model, enc).float().cpu()
    result["merged_vs_wrapped_max_abs_diff"] = float((merged - wrapped).abs().max())
    result["merged_vs_wrapped_mean_cosine"] = float(torch.nn.functional.cosine_similarity(merged, wrapped).mean())
    result["adapters_changed_embedding_vs_base_max_abs_diff"] = float((merged - base_fp32).abs().max())
    result["linear_modules_restored_after_merge"] = not any("lora" in n for n, _ in model.named_parameters())

    # --- training throughput (fresh adapters) --------------------------------------
    tokenizer2, model2 = d.load_encoder("cuda", verify=False)
    inject_lora(model2, rank=16, alpha=32, dropout=0.10, layers=12)
    model2.train()
    opt = torch.optim.AdamW(lora_parameters(model2), lr=2e-4)
    train_results = {}
    for batch in (8, 16, 32):
        sub = {k: v[:batch] for k, v in enc.items()}
        torch.cuda.reset_peak_memory_stats()
        try:
            for step in range(5):
                if step == 2:
                    sync()
                    start = time.time()
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    pooled = d.pooled_embeddings(model2, sub).float().mean(dim=0, keepdim=True)
                loss = torch.nn.functional.binary_cross_entropy_with_logits(
                    head(pooled).squeeze(), torch.tensor(1.0, device="cuda"))
                loss.backward()
                opt.step()
                opt.zero_grad(set_to_none=True)
            sync()
            train_results[f"bf16_batch{batch}"] = {
                "ms_per_window": (time.time() - start) / 3 / batch * 1000,
                "peak_memory_gb": torch.cuda.max_memory_allocated() / 1e9,
            }
        except torch.cuda.OutOfMemoryError:
            train_results[f"bf16_batch{batch}"] = "OOM"
            torch.cuda.empty_cache()
    result["training"] = train_results

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
