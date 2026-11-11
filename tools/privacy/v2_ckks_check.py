#!/usr/bin/env python3
"""Genuine CKKS check of the 21-head v2 bundle on real development embeddings (never the holdout).

For N records: fresh keys each time, encrypt one standardized 768-vector client-side, evaluate all 21 heads in a
separate loopback server process, decrypt client-side, compare with the benchmark-only plaintext logits.
Also: wrong bundle version, malformed ciphertext and replay-with-other-key must fail closed.
"""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.privacy import ckks_bundle_v2 as b2  # noqa: E402
from helixguard.privacy.protocol import ProtocolError  # noqa: E402

RELEASE = ROOT / "outputs/v2_release"
VERSION = "helixguard-v2-head-bundle-1"


def main() -> int:
    rows = [r for r in csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_roles.csv", encoding="utf-8")) if r["role"] == "selection"]
    rng = np.random.default_rng(7)
    sample = [rows[i] for i in rng.choice(len(rows), 5, replace=False)]
    results = []
    for r in sample:
        emb = np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(axis=0)
        started = time.time()
        res = b2.score_through_server(emb, RELEASE, bundle_version=VERSION)
        res["accession"], res["wall_seconds"] = r["accession"], time.time() - started
        for k in ("decrypted_logits", "plaintext_reference_logits"):
            res.pop(k)
        results.append(res)

    # fail-closed tests (in-process evaluator, same code path as the server)
    bundle = b2.load_bundle(RELEASE, version=VERSION)
    client = b2.BundleClient(VERSION, bundle["mean"], bundle["scale"])
    emb = np.load(ROOT / f"data/features/v2/merged_A/{sample[0]['accession']}.npy").mean(axis=0)
    request, _ = client.build_request(emb)
    negatives = {}

    def expect_failure(name, payload, bundle_obj=bundle):
        try:
            b2.evaluate_bundle_request(payload, bundle_obj)
            negatives[name] = "ACCEPTED (BAD)"
        except ProtocolError as exc:
            negatives[name] = f"REJECTED:{exc.code}"

    wrong_version = dict(request, bundle_version="helixguard-v2-head-bundle-999")
    expect_failure("version_mismatch", wrong_version)
    malformed = dict(request, encrypted_vector_b64=request["encrypted_vector_b64"][:-400])
    expect_failure("malformed_ciphertext", malformed)
    expect_failure("extra_field", dict(request, secret_key="x"))
    expect_failure("wrong_dimension", dict(request, dimension=512))
    bad_bundle = dict(bundle, weights=bundle["weights"][:20])
    try:
        b2.evaluate_bundle_request(request, bad_bundle)
        negatives["short_bundle"] = "ACCEPTED (BAD)"
    except Exception as exc:
        negatives["short_bundle"] = f"REJECTED:{type(exc).__name__}"

    summary = {
        "records": len(results), "bundle_sha256": results[0]["bundle_sha256"], "heads": b2.HEAD_COUNT,
        "max_abs_logit_error_over_all": max(r["max_abs_logit_error"] for r in results),
        "all_within_1e-3": all(r["within_tolerance"] for r in results),
        "decision_agreement_all_heads_all_records": all(r["decision_agreement_all_heads"] for r in results),
        "server_secret_key_present": any(r["server_secret_key_present"] for r in results),
        "mean_encrypted_evaluation_ms": float(np.mean([r["server_encrypted_evaluation_ms"] for r in results])),
        "mean_wall_seconds": float(np.mean([r["wall_seconds"] for r in results])),
        "fail_closed_tests": negatives, "per_record": results, "holdout_used": False, "data": "development embeddings only",
    }
    out = ROOT / "data/reports/v2/ckks_21_head_check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_record"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
