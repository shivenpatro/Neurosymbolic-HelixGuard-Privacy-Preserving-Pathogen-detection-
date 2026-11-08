#!/usr/bin/env python3
"""Deterministic 30-record fitted-head CKKS fidelity benchmark."""

from __future__ import annotations

import csv
import ctypes
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.privacy.capstone_integration import fitted_artifacts, score_feature_vector  # noqa: E402


FEATURE_DIR = ROOT / "data/features/capstone_v1/development_dnabert_s_w16"
OUTPUT = ROOT / "data/reports/ckks_fitted_head_benchmark_v1.json"
TOLERANCE = 1e-3


def peak_working_set() -> int | None:
    """Return Windows peak working set without adding a runtime dependency."""
    if os.name != "nt":
        return None
    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    get_info = kernel32.K32GetProcessMemoryInfo
    get_info.argtypes = (ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong)
    get_info.restype = ctypes.c_int
    handle = kernel32.GetCurrentProcess()
    if not get_info(handle, ctypes.byref(counters), counters.cb):
        return None
    return int(counters.PeakWorkingSetSize)


def main() -> int:
    loaded = fitted_artifacts()
    head = loaded["head"].astype(np.float64)
    norm = loaded["normalization"].astype(np.float64)
    threshold = float(loaded["artifact"]["selected"]["threshold"])
    matrix = np.load(FEATURE_DIR / "features.npy", allow_pickle=False)
    with (FEATURE_DIR / "records.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    standardized = (matrix.astype(np.float64) - norm[0]) / norm[1]
    logits = standardized @ head[:-1] + head[-1]
    probabilities = 1 / (1 + np.exp(-np.clip(logits, -40, 40)))
    order = np.argsort(probabilities)
    low = list(order[:10])
    high = list(order[-10:])
    near = list(np.argsort(np.abs(probabilities - threshold))[:10])
    selected = [("LOW", index) for index in low] + [("THRESHOLD_NEAR", index) for index in near] + [("HIGH", index) for index in high]
    if len({index for _, index in selected}) != 30:
        raise RuntimeError("benchmark selection groups overlap; cannot freeze 30 unique records")
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    results = []
    for stratum, index in selected:
        result = score_feature_vector(matrix[index], record_id=records[index]["accession"],
                                      accession=records[index]["accession"])
        receipt = result["receipt"]
        results.append({
            "accession": records[index]["accession"], "split": records[index]["proposed_split"],
            "stratum": stratum, "plaintext_probability": receipt["plaintext_probability"],
            "ckks_probability": receipt["ckks_probability"], "absolute_logit_error": receipt["absolute_error"],
            "prediction_agreement": receipt["prediction_agreement"],
            "timing_ms": receipt["timing_ms"], "serialized_sizes_bytes": receipt["serialized_sizes_bytes"],
        })
        print(f"[{len(results)}/30] {records[index]['accession']} {stratum}")
    fixed_index = near[0]
    fresh = []
    for repetition in range(5):
        result = score_feature_vector(matrix[fixed_index], record_id=records[fixed_index]["accession"],
                                      accession=records[fixed_index]["accession"])
        fresh.append({"repetition": repetition + 1, "receipt": result["receipt"]})
        print(f"[fresh-key {repetition + 1}/5] {records[fixed_index]['accession']}")
    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    errors = np.array([row["absolute_logit_error"] for row in results], dtype=np.float64)
    end_to_end = np.array([row["timing_ms"]["end_to_end_loopback"] for row in results])
    receipt = {
        "schema_version": "helixguard-fitted-ckks-benchmark-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if float(errors.max()) < TOLERANCE and all(row["prediction_agreement"] for row in results) else "FAIL",
        "predeclared_absolute_logit_tolerance": TOLERANCE,
        "selection": "10 lowest, 10 closest to frozen threshold, 10 highest development probabilities",
        "selection_used_for_model_or_threshold_tuning": False,
        "record_count": len(results), "fresh_key_repetitions": len(fresh),
        "maximum_absolute_logit_error": float(errors.max()),
        "mean_absolute_logit_error": float(errors.mean()),
        "rmse_logit_error": float(math.sqrt(float(np.mean(errors ** 2)))),
        "prediction_agreement_count": sum(bool(row["prediction_agreement"]) for row in results),
        "latency_ms": {"median_end_to_end": float(np.median(end_to_end)),
                       "p95_end_to_end": float(np.percentile(end_to_end, 95))},
        "resource_use": {"client_cpu_seconds": cpu_seconds, "wall_seconds": wall_seconds,
                         "client_peak_working_set_bytes": peak_working_set()},
        "head_sha256": results[0] and fresh[0]["receipt"]["head_sha256"],
        "normalization_sha256": fresh[0]["receipt"]["normalization_sha256"],
        "threshold": threshold, "records": results,
        "fresh_key_results": fresh,
        "sealed_test_accessed": False,
        "claim_boundary": "Cryptographic fidelity and cost only; not biological model accuracy.",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in (
        "status", "record_count", "maximum_absolute_logit_error", "rmse_logit_error",
        "prediction_agreement_count", "latency_ms", "resource_use")}, indent=2))
    return 0 if receipt["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
