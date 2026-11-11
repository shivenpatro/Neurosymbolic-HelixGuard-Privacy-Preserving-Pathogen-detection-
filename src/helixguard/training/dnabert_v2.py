"""Shared DNABERT-S window, tokenization and pooling utilities for HelixGuard v2.

Everything here is deterministic.  The encoder directory is the same pinned revision used by v1.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ENCODER_REVISION = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
MODEL_DIR = ROOT / ".model_cache/DNABERT-S" / ENCODER_REVISION
MODEL_REVISION_FILE = ROOT / "environment/model_revision.json"
BANK_SIZE = 64
TARGET_BASES = 2000
MINIMUM_BASES = 256
MAX_TOKENS = 512
DNA_RUN = re.compile(r"[ACGT]+")
CODE_TO_BASE = np.frombuffer(b"ACGT", dtype=np.uint8)
BASE_TO_CODE = np.full(256, 255, dtype=np.uint8)
for _code, _base in enumerate(b"ACGT"):
    BASE_TO_CODE[_base] = _code
COMPLEMENT = str.maketrans("ACGT", "TGCA")


class V2Error(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise V2Error(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def fasta_contigs(path: Path) -> list[str]:
    contigs: list[str] = []
    parts: list[str] = []
    with gzip.open(path, "rt", encoding="ascii", errors="strict") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if parts:
                    contigs.append("".join(parts).upper())
                parts = []
            else:
                parts.append(line)
    if parts:
        contigs.append("".join(parts).upper())
    require(contigs and sum(map(len, contigs)) > 0, f"empty FASTA: {path}")
    return contigs


def candidate_windows(contigs: list[str], *, target_bases: int = TARGET_BASES,
                      minimum_bases: int = MINIMUM_BASES) -> list[str]:
    """All non-overlapping A/C/G/T windows (last window per run anchored to the run end)."""
    candidates: list[str] = []
    for contig in contigs:
        for match in DNA_RUN.finditer(contig):
            run = match.group(0)
            if len(run) < minimum_bases:
                continue
            if len(run) <= target_bases:
                candidates.append(run)
                continue
            starts = list(range(0, len(run) - target_bases + 1, target_bases))
            last = len(run) - target_bases
            if starts[-1] != last:
                starts.append(last)
            candidates.extend(run[start:start + target_bases] for start in starts)
    require(candidates, "record contains no sufficiently long A/C/G/T run")
    return candidates


def select_bank(contigs: list[str], bank_size: int = BANK_SIZE) -> list[str]:
    candidates = candidate_windows(contigs)
    if len(candidates) <= bank_size:
        return candidates
    indices = np.linspace(0, len(candidates) - 1, num=bank_size, dtype=np.int64)
    return [candidates[int(i)] for i in indices]


def encode_bank(windows: list[str], width: int = TARGET_BASES) -> tuple[np.ndarray, np.ndarray]:
    codes = np.full((len(windows), width), 255, dtype=np.uint8)
    lengths = np.zeros(len(windows), dtype=np.int16)
    for i, window in enumerate(windows):
        raw = BASE_TO_CODE[np.frombuffer(window.encode("ascii"), dtype=np.uint8)]
        require(not (raw == 255).any(), "bank window contains non-ACGT symbols")
        codes[i, :raw.size] = raw
        lengths[i] = raw.size
    return codes, lengths


def decode_window(codes: np.ndarray, length: int) -> str:
    return CODE_TO_BASE[codes[:length]].tobytes().decode("ascii")


def reverse_complement(sequence: str) -> str:
    return sequence.translate(COMPLEMENT)[::-1]


def verify_model_files() -> None:
    revision = json.loads(MODEL_REVISION_FILE.read_text(encoding="utf-8"))
    require(revision.get("revision") == ENCODER_REVISION and revision.get("all_upstream_hashes_verified") is True,
            "model revision receipt is not verified")
    for item in revision["files"]:
        path = MODEL_DIR / item["name"]
        require(path.is_file() and path.stat().st_size == item["bytes"] and digest(path) == item["sha256"],
                f"model artifact integrity mismatch: {item['name']}")


def load_encoder(device: str = "cuda", *, verify: bool = True):
    """Load tokenizer and frozen DNABERT-S (fp32 weights) exactly as v1 does."""
    if verify:
        verify_model_files()
    os.environ.update({
        "HF_HOME": str(ROOT / ".hf_cache"), "TRANSFORMERS_CACHE": str(ROOT / ".hf_cache/transformers"),
        "HF_MODULES_CACHE": str(ROOT / ".hf_cache/modules"), "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1", "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
    })
    import torch
    from transformers import AutoModel, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), trust_remote_code=True, local_files_only=True)
    model, loading = AutoModel.from_pretrained(str(MODEL_DIR), trust_remote_code=True, local_files_only=True,
                                               output_loading_info=True)
    require(not loading.get("error_msgs") and not loading.get("mismatched_keys"), "DNABERT-S loading failed")
    model.requires_grad_(False)
    return tokenizer, model.to(device)


def tokenize(tokenizer, sequences: Iterable[str], device: str = "cuda") -> dict:
    encoded = tokenizer(list(sequences), padding=True, truncation=True, max_length=MAX_TOKENS,
                        return_special_tokens_mask=True, return_tensors="pt")
    require(encoded["input_ids"].shape[1] <= MAX_TOKENS, "token budget exceeded")
    require(not (encoded["input_ids"] == tokenizer.unk_token_id).any(), "unknown tokens in window")
    return {k: v.to(device) for k, v in encoded.items()}


def pooled_embeddings(model, encoded: dict):
    """Masked token mean excluding padding and special tokens -> [batch, 768]."""
    hidden = model(input_ids=encoded["input_ids"], attention_mask=encoded["attention_mask"])[0]
    keep = (encoded["attention_mask"].bool() & ~encoded["special_tokens_mask"].bool()).unsqueeze(-1)
    return (hidden * keep).sum(dim=1) / keep.sum(dim=1).clamp_min(1)
