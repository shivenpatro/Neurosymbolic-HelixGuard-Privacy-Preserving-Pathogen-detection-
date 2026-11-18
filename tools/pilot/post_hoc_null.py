"""POST-HOC CORRECTION of the pilot permutation null (written 2026-11-12).

The original null in train_pilot.py::permutation_null drew a random 0/1 label per clade. That does not
permute the observed labels, and one all-virus null was reused for every subset. This script replaces it:

  * each reported row is analysed independently (train and evaluate on that subset only);
  * the null permutes observed labels across ALL genomes of that subset, preserving total class counts,
    and repeats the grouped leave-one-clade-out pipeline; saved analyses use 100 or 200 draws;
  * p = (1 + #{null >= observed}) / (1 + runs).

A global exchangeability assumption is required; held-out clades do not establish it. Clade dependence
can invalidate unrestricted shuffling for other hypotheses. These are exploratory, unadjusted Monte
Carlo diagnostics, not exact clade-aware tests. A non-small p-value does not prove no signal.
The original sealed pilot results are NOT modified; output is written to *_post_hoc.json / .md.
No retraining of any release, no threshold changes. Run: python tools/pilot/post_hoc_null.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_pilot as tp  # noqa: E402

ROOT = tp.ROOT
import os
RUNS = int(os.environ.get('NULL_RUNS', '200'))
PARTIAL = ROOT / 'data/reports/pilot/pilot_permutation_null_post_hoc.partial.json'


def load(domain: str):
    _, items, _ = tp.load_manifest(domain)
    z = np.load(ROOT / f".cache/pilot/emb_{domain}.npz", allow_pickle=True)
    row = {k: i for i, k in enumerate(z["ids"])}
    kept = [i for i in items if i["id"] in row]
    idx = np.array([row[i["id"]] for i in kept])
    clean = z["clean"][idx] if "clean" in z.files else np.full(len(idx), 10 ** 9)
    return kept, z["emb"][idx], z["kmer"][idx], clean


def analyse(X, y, g, rng):
    obs_scores = tp.grouped_oof(X, y, g)
    obs = tp.auroc(y, obs_scores)
    ci = tp.group_bootstrap_auc(y, obs_scores, g)
    null = []
    for _ in range(RUNS):
        ys = rng.permutation(y)
        null.append(tp.auroc(ys, tp.grouped_oof(X, ys, g)))
    null = np.array(null)
    return {"n": int(len(y)), "positives": int(y.sum()), "groups": int(len(set(g))), "auroc_unseen_clade": obs,
            "auroc_ci95_group_bootstrap": ci, "null_mean": float(null.mean()), "null_p95": float(np.percentile(null, 95)),
            "null_p99": float(np.percentile(null, 99)), "permutations": RUNS,
            "p_value_label_permutation": float((1 + (null >= obs).sum()) / (1 + RUNS))}


def main():
    out = {"status": "POST_HOC_CORRECTION", "written": "2026-11-12",
           "supersedes": "permutation_null_unseen_group_auroc in data/reports/pilot/*_pilot_results*.json (defective: random label per clade)",
           "method": __doc__.strip().splitlines()[0:1], "runs": {}}
    if os.environ.get('NULL_RESUME') and PARTIAL.exists():
        out.update(json.loads(PARTIAL.read_text(encoding='utf-8')))
    configs = [("fungi", 0, "fungi_all"), ("virus", 2000, "virus_ge2000_primary"), ("virus", 6000, "virus_ge6000_sensitivity")]
    for domain, min_bases, name in configs:
        items, X, K, clean = load(domain)
        keep = clean >= (min_bases or 0)
        items = [i for i, k in zip(items, keep) if k]
        X, K = X[keep], K[keep]
        y = np.array([i["label"] for i in items]); g = np.array([i["group"] for i in items])
        kinds = np.array([i["kind"] for i in items])
        subsets = {"all": np.ones(len(y), bool)}
        if domain == "virus":
            subsets["human_vs_vertebrate_negatives"] = (kinds == "human") | (kinds == "hard_negative")
        out["runs"].setdefault(name, {})
        for sname, mask in subsets.items():
            for fname, F in (("dnabert_s", X), ("kmer4_baseline", K)):
                if f'{sname}|{fname}' in out['runs'][name]:
                    continue
                rng = np.random.default_rng(tp.SEED + 7)
                res = analyse(F[mask], y[mask], g[mask], rng)
                out["runs"][name][f"{sname}|{fname}"] = res
                print(name, sname, fname, f"AUROC {res['auroc_unseen_clade']:.3f} null p95 {res['null_p95']:.3f} p {res['p_value_label_permutation']:.3f}", flush=True)
                (ROOT / "data/reports/pilot/pilot_permutation_null_post_hoc.partial.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    d = ROOT / "data/reports/pilot"
    (d / "pilot_permutation_null_post_hoc.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    lines = ["# Pilot permutation null, post-hoc correction", "",
             "Global label permutation within each analysed subset, preserving total class counts; the same leave-one-clade-out pipeline is repeated. Saved analyses have 100 or 200 Monte Carlo draws; inspect each JSON row's permutations field. This exploratory diagnostic assumes global label exchangeability and is not an exact clade-aware test. Replaces the defective per-clade random-label null.", "",
             "| Run | Subset | Features | n | AUROC | 95% CI | Null p95 | p |", "|---|---|---|---|---|---|---|---|"]
    for name, rows in out["runs"].items():
        for key, r in rows.items():
            s, f = key.split("|")
            lo, hi = r["auroc_ci95_group_bootstrap"]
            lines.append(f"| {name} | {s} | {f} | {r['n']} | {r['auroc_unseen_clade']:.3f} | {lo:.3f}-{hi:.3f} | {r['null_p95']:.3f} | {r['p_value_label_permutation']:.3f} |")
    (d / "pilot_permutation_null_post_hoc.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
