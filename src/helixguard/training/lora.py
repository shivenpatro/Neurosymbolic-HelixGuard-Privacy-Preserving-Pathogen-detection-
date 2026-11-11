"""Minimal local LoRA (Hu et al., 2021) for the pinned DNABERT-S linear layers.

No PEFT dependency: the wrapper replaces target ``nn.Linear`` modules in place, trains only the low-rank
factors, and can merge them back into the base weights so inference needs no adapter code.
"""

from __future__ import annotations

import math

import torch
from torch import nn


class LoRALinear(nn.Module):
    def __init__(self, base: nn.Linear, rank: int, alpha: float, dropout: float) -> None:
        super().__init__()
        if not isinstance(base, nn.Linear):
            raise TypeError("LoRALinear wraps nn.Linear only")
        self.base = base
        self.rank = rank
        self.scaling = alpha / rank
        self.dropout = nn.Dropout(dropout) if dropout > 0 else nn.Identity()
        self.lora_A = nn.Parameter(torch.empty(rank, base.in_features, device=base.weight.device, dtype=torch.float32))
        self.lora_B = nn.Parameter(torch.zeros(base.out_features, rank, device=base.weight.device, dtype=torch.float32))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        result = self.base(x)
        update = (self.dropout(x).to(self.lora_A.dtype) @ self.lora_A.t()) @ self.lora_B.t()
        return result + (update * self.scaling).to(result.dtype)

    @torch.no_grad()
    def merged_weight(self) -> torch.Tensor:
        return self.base.weight + (self.lora_B @ self.lora_A).to(self.base.weight.dtype) * self.scaling


def inject_lora(model: nn.Module, *, targets: tuple[str, ...] = ("Wqkv", "wo"), rank: int = 16,
                alpha: float = 32.0, dropout: float = 0.10, layers: int | None = 12) -> int:
    """Freeze the model, wrap every encoder-layer module whose attribute name is in ``targets``.

    Returns the number of trainable LoRA parameters.
    """
    model.requires_grad_(False)
    replaced = 0
    for name, module in list(model.named_modules()):
        for child_name, child in list(module.named_children()):
            if child_name in targets and isinstance(child, nn.Linear) and ".layer." in f".{name}.":
                setattr(module, child_name, LoRALinear(child, rank, alpha, dropout))
                replaced += 1
    if layers is not None and replaced != layers * len(targets):
        raise RuntimeError(f"expected {layers * len(targets)} LoRA targets, wrapped {replaced}")
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def lora_parameters(model: nn.Module) -> list[nn.Parameter]:
    return [p for n, p in model.named_parameters() if p.requires_grad and ("lora_A" in n or "lora_B" in n)]


def lora_state(model: nn.Module) -> dict[str, torch.Tensor]:
    return {n: p.detach().cpu().clone() for n, p in model.named_parameters() if "lora_A" in n or "lora_B" in n}


def load_lora_state(model: nn.Module, state: dict[str, torch.Tensor]) -> None:
    params = dict(model.named_parameters())
    for name, value in state.items():
        params[name].data.copy_(value.to(params[name].device))


@torch.no_grad()
def merge_lora(model: nn.Module) -> int:
    """Fold adapters into the base weights and restore plain nn.Linear modules."""
    merged = 0
    for _, module in list(model.named_modules()):
        for child_name, child in list(module.named_children()):
            if isinstance(child, LoRALinear):
                child.base.weight.data.copy_(child.merged_weight())
                setattr(module, child_name, child.base)
                merged += 1
    return merged
