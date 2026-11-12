"""POST-HOC CORRECTION AUDIT (written 12 Nov 2026, after the sealed holdout was opened).

Why this exists: a review found that (1) holdout genomes with no ANI>=0.98 neighbour were recorded as nearest ANI = 0 and
later read as "ANI < 0.95", and (2) the sketch lookup credited a shared hash only to its FIRST owner, which underestimates
containment and can mis-identify the nearest genome.  The same lookup pattern is in the v2-v1 comparison of v2_group.py.

This script recomputes the affected quantities with an EXACT multi-owner count.  It reads frozen inputs only and writes
new, separately named outputs.  It does not rerun the sealed evaluation, retrain, or change any model, threshold or manifest.
All outputs are POST-HOC and must be presented as such.

Run: python tools/analysis/post_hoc_overlap_audit.py
Out: data/reports/post_hoc_corrections/overlap_audit.json (+ .md), outputs/v2_familiarity_evidence_corrected.json
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "docs"))
sys.path.insert(0, str(ROOT / "tools/data"))
SK = ROOT / ".cache/v2/sketches"
OUT = ROOT / "data/reports/post_hoc_corrections"
KSIZE = 31


# ---------------------------------------------------------------------------------------------------------------
# Exact multi-owner counting (the fix) and the old first-owner counting (kept only to reproduce "before" numbers).
# ---------------------------------------------------------------------------------------------------------------
def build_index(sketches: list[np.ndarray]) -> dict:
    sizes = np.array([s.size for s in sketches], dtype=np.int64)
    hashes = np.concatenate(sketches)
    owner = np.repeat(np.arange(len(sketches), dtype=np.int64), sizes)
    order = np.argsort(hashes, kind="stable")
    return {"hashes": hashes[order], "owner": owner[order], "sizes": sizes}


def shared_exact(index: dict, query: np.ndarray) -> np.ndarray:
    h = index["hashes"]
    left = np.searchsorted(h, query, side="left")
    right = np.searchsorted(h, query, side="right")
    cnt = right - left
    total = int(cnt.sum())
    if total == 0:
        return np.zeros(index["sizes"].size, dtype=np.int64)
    starts = np.repeat(left, cnt)
    offsets = np.arange(total) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    return np.bincount(index["owner"][starts + offsets], minlength=index["sizes"].size)


def shared_first_owner(index: dict, query: np.ndarray) -> np.ndarray:
    """The ORIGINAL (defective) lookup: only the first occurrence of each hash is credited."""
    h = index["hashes"]
    pos = np.searchsorted(h, query)
    pos[pos >= h.size] = h.size - 1
    hit = h[pos] == query
    if not hit.any():
        return np.zeros(index["sizes"].size, dtype=np.int64)
    return np.bincount(index["owner"][pos[hit]], minlength=index["sizes"].size)


def containment(index: dict, query: np.ndarray, counter=shared_exact) -> np.ndarray:
    return counter(index, query) / np.minimum(index["sizes"], query.size)


def ani_from_containment(c):
    return np.power(np.maximum(c, 0.0), 1.0 / KSIZE)


def self_test() -> None:
    idx = build_index([np.array([1, 2], dtype=np.uint64), np.array([1], dtype=np.uint64)])
    q = np.array([1, 2], dtype=np.uint64)
    assert np.allclose(containment(idx, q), [1.0, 1.0]), "exact lookup must credit every owner"
    assert np.allclose(containment(idx, q, shared_first_owner), [1.0, 0.0]), "old lookup should miss the second owner"


# ---------------------------------------------------------------------------------------------------------------
def rd(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def auroc(y: np.ndarray, s: np.ndarray) -> float:
    from scipy.stats import rankdata
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def group_bootstrap_ci(y, s, groups, n=2000, seed=20261112):
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    members = {g: np.where(groups == g)[0] for g in ug}
    vals = []
    for _ in range(n):
        idx = np.concatenate([members[g] for g in rng.choice(ug, size=len(ug), replace=True)])
        if 0 < y[idx].sum() < len(idx):
            vals.append(auroc(y[idx], s[idx]))
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def macro_f1_sens_spec(y, pred):
    tp = int(((pred == 1) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    fp = int(((pred == 1) & (y == 0)).sum()); fn = int(((pred == 0) & (y == 1)).sum())
    sens, spec = tp / max(tp + fn, 1), tn / max(tn + fp, 1)
    pp, pn = tp / max(tp + fp, 1), tn / max(tn + fn, 1)
    f1p = 2 * pp * sens / max(pp + sens, 1e-12); f1n = 2 * pn * spec / max(pn + spec, 1e-12)
    return round((f1p + f1n) / 2, 3), round(sens, 3), round(spec, 3)


def load_sketch(acc: str) -> np.ndarray:
    return np.unique(np.load(SK / f"{acc}.npy", allow_pickle=False))


def main() -> int:
    self_test()
    OUT.mkdir(parents=True, exist_ok=True)
    report: dict = {"status": "POST_HOC_CORRECTION", "written": "2026-11-12",
                    "note": "Computed after the sealed holdout was opened. Frozen results are unchanged; these are corrections.",
                    "self_test": "passed"}
    roles = rd(ROOT / "data/manifests/v2/bacterial_v2_roles.csv")
    dev = [r for r in roles if (SK / f"{r['accession']}.npy").is_file()]
    dev_ids = [r["accession"] for r in dev]
    dev_role = np.array([r["role"] for r in dev])
    index_dev = build_index([load_sketch(a) for a in dev_ids])
    is_train = dev_role == "train"
    holdout = rd(ROOT / "data/manifests/v2/bacterial_v2_promotion_cohort_SEALED.csv")
    h_ids = [r["accession"] for r in holdout]
    h_sk = [load_sketch(a) for a in h_ids]
    report["counts"] = {"development_records_indexed": len(dev), "training_records": int(is_train.sum()), "holdout": len(holdout)}

    # ---- 1. holdout vs development: true nearest ANI ----------------------------------------------------------
    rec_old = np.array([float(r["nearest_dev_ani"]) if r["nearest_dev_ani"] else 0.0 for r in holdout])
    c_dev = np.stack([containment(index_dev, q) for q in h_sk])           # holdout x dev
    c_dev_old = np.stack([containment(index_dev, q, shared_first_owner) for q in h_sk])
    best_dev = c_dev.max(1)
    best_train = np.where(is_train[None, :], c_dev, 0).max(1)
    ani_dev, ani_train = ani_from_containment(best_dev), ani_from_containment(best_train)

    def bins(a):
        return {"<0.95": int((a < 0.95).sum()), "0.95-0.98": int(((a >= 0.95) & (a < 0.98)).sum()), ">=0.98": int((a >= 0.98).sum())}

    report["holdout_nearest_ani"] = {
        "recorded_in_frozen_manifest (zeros = no edge >= 0.98 found)": bins(rec_old),
        "recomputed_vs_retained_development_exact": bins(ani_dev),
        "recomputed_vs_training_exact": bins(ani_train),
        "recomputed_vs_retained_development_with_old_first_owner_lookup": bins(ani_from_containment(c_dev_old.max(1))),
        "holdout_genomes_recorded_zero": int((rec_old == 0).sum()),
        "recorded_zero_but_true_ani_ge_0.95": int(((rec_old == 0) & (ani_dev >= 0.95)).sum()),
        "near_identical_containment_ge_0.90_to_retained_development": int((best_dev >= 0.90).sum()),
    }

    # ---- 2. subset metrics on the holdout under corrected bins (POST HOC; scores unchanged) -------------------
    from make_v2_figures import holdout_scores  # recomputes scores from cached embeddings with the frozen heads
    y, ani_rec, logits, probs = holdout_scores()
    assert np.allclose(ani_rec, rec_old)
    groups = np.array([r["group_id"] for r in holdout])
    sub_rows = {}
    for label, a in (("vs_retained_development", ani_dev), ("vs_training_only", ani_train)):
        masks = {"all_200": np.ones(len(y), bool), "ani_lt_0.95": a < 0.95, "ani_0.95_to_0.98": (a >= 0.95) & (a < 0.98),
                 "ani_ge_0.98": a >= 0.98}
        block = {}
        for name, m in masks.items():
            if m.sum() == 0 or len(set(y[m])) < 2:
                block[name] = {"n": int(m.sum()), "note": "single class or empty"}
                continue
            entry = {"n": int(m.sum()), "positives": int(y[m].sum()), "negatives": int((1 - y[m]).sum())}
            for m_name in ("v1", "v2a", "v2"):
                entry[f"auroc_{m_name}"] = round(auroc(y[m], logits[m_name][m]), 3)
                entry[f"auroc_{m_name}_ci95_group_bootstrap"] = group_bootstrap_ci(y[m], logits[m_name][m], groups[m])
            entry["macro_f1_sens_spec_v1_thr0.6"] = macro_f1_sens_spec(y[m], (probs["v1"][m] >= 0.6).astype(int))
            entry["macro_f1_sens_spec_v2_thr0.35"] = macro_f1_sens_spec(y[m], (probs["v2"][m] >= 0.35).astype(int))
            block[name] = entry
        sub_rows[label] = block
    report["holdout_subsets_corrected"] = sub_rows

    # ---- 3. v1 overlap audit (exact counts vs the original first-owner lookup) -------------------------------
    import v2_group as g  # tools/data/v2_group.py (functions only; main() is not run)
    v1 = g.load_v1_sketches()
    v1_split = {}
    receipt = ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv"
    if receipt.is_file():
        v1_split = {r["accession"]: r["proposed_split"] for r in rd(receipt)}
    v1_ids = sorted(v1)
    split_of = np.array([v1_split.get(a, "temporal_or_other") for a in v1_ids])
    index_v1 = build_index([np.unique(v1[a]) for a in v1_ids])

    def v1_summary(sketch_list, ids, tag):
        c_exact = np.stack([containment(index_v1, q) for q in sketch_list])
        c_old = np.stack([containment(index_v1, q, shared_first_owner) for q in sketch_list])
        out = {}
        for name, c in (("exact", c_exact), ("original_first_owner_lookup", c_old)):
            ani = ani_from_containment(c)
            per_split = {}
            for sp in sorted(set(split_of)):
                cols = split_of == sp
                cmax, amax = c[:, cols].max(1), ani[:, cols].max(1)
                per_split[sp] = {"ani_ge_0.98": int((amax >= 0.98).sum()), "ani_ge_0.99": int((amax >= 0.99).sum()),
                                 "near_identical_ani_ge_0.99_and_containment_ge_0.90": int(((amax >= 0.99) & (cmax >= 0.90)).sum())}
            out[name] = per_split
        return out

    report["v1_overlap_audit"] = {"holdout_vs_v1": v1_summary(h_sk, h_ids, "holdout"), "v1_assemblies_indexed": len(v1_ids),
                                  "v1_splits": dict(Counter(split_of.tolist()))}
    dev_eval = [r for r in dev if r["role"] in ("train", "selection", "calibration_seen", "calibration_unseen")]
    report["v1_overlap_audit"]["development_vs_v1"] = v1_summary([load_sketch(r["accession"]) for r in dev_eval],
                                                                 [r["accession"] for r in dev_eval], "dev")

    # ---- 4. cross-role integrity: evaluation roles vs training genomes (exact) -------------------------------
    cross = {}
    train_cols = np.flatnonzero(is_train)
    for role in ("selection", "calibration_unseen", "calibration_seen"):
        rows = [r for r in dev if r["role"] == role]
        best = []
        for r in rows:
            c = containment(index_dev, load_sketch(r["accession"]))
            best.append(c[train_cols].max())
        best = np.array(best)
        ani = ani_from_containment(best)
        cross[role] = {"n": len(rows), "ani_ge_0.98_to_a_training_genome": int((ani >= 0.98).sum()),
                       "ani_ge_0.95_to_a_training_genome": int((ani >= 0.95).sum()), "median_ani_to_training": round(float(np.median(ani)), 4)}
    report["cross_role_integrity"] = cross

    # ---- 5. familiarity: corrected nearest containment for development evaluation sets -----------------------
    import torch
    st = torch.load(ROOT / "outputs/v2_lora_A/epoch_2.pt", map_location="cpu")["head"]
    wj, bj = st["linear.weight"].numpy().astype(np.float64).reshape(-1), float(st["linear.bias"])
    mj, sj = st["mean"].numpy().astype(np.float64), st["scale"].numpy().astype(np.float64)
    rows = [r for r in dev if r["role"] in ("selection", "calibration_unseen", "calibration_seen")]
    yy = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
    x = np.stack([np.load(ROOT / f"data/features/v2/merged_A/{r['accession']}.npy").mean(0) for r in rows]).astype(np.float64)
    lg = ((x - mj) / sj) @ wj + bj
    sim_old, sim_new = [], []
    for r in rows:
        q = load_sketch(r["accession"])
        cn = containment(index_dev, q)
        co = containment(index_dev, q, shared_first_owner)
        sim_new.append(cn[train_cols].max()); sim_old.append(co[train_cols].max())
    sim_old, sim_new = np.array(sim_old), np.array(sim_new)
    bands = [("very familiar (>= 0.30)", 0.30, 9), ("familiar (0.05-0.30)", 0.05, 0.30), ("distant (0.005-0.05)", 0.005, 0.05),
             ("unfamiliar (< 0.005)", 0.0, 0.005)]

    def band_table(sim):
        tab = []
        for name, lo, hi in bands:
            m = (sim >= lo) & (sim < hi)
            e = {"band": name, "n": int(m.sum())}
            if m.sum() >= 30 and 0 < yy[m].sum() < m.sum():
                e.update({"pos": int(yy[m].sum()), "neg": int((1 - yy[m]).sum()), "auroc": round(auroc(yy[m], lg[m]), 3)})
            tab.append(e)
        return tab

    corrected = {"status": "POST_HOC_CORRECTION", "records": len(rows),
                 "note": "Band cut-offs are unchanged (not retuned); only the containment computation is corrected.",
                 "bands_original_lookup_reproduced": band_table(sim_old), "bands_exact_lookup": band_table(sim_new),
                 "median_nearest_containment_original": round(float(np.median(sim_old)), 4),
                 "median_nearest_containment_exact": round(float(np.median(sim_new)), 4),
                 "share_with_higher_exact_containment": round(float(np.mean(sim_new > sim_old + 1e-12)), 3)}
    (ROOT / "outputs/v2_familiarity_evidence_corrected.json").write_text(json.dumps(corrected, indent=2), encoding="utf-8")
    report["familiarity_development_sets"] = corrected

    # ---- 6. holdout accuracy by corrected familiarity band (operating threshold; tiers are NOT recomputed) ---
    h_sim_new = np.array([containment(index_dev, q)[train_cols].max() for q in h_sk])
    h_sim_old = np.array([containment(index_dev, q, shared_first_owner)[train_cols].max() for q in h_sk])
    pred = (probs["v2"] >= 0.35).astype(int)
    hb = {}
    for tag, sim in (("original_lookup", h_sim_old), ("exact_lookup", h_sim_new)):
        t = []
        for name, lo, hi in bands:
            m = (sim >= lo) & (sim < hi)
            t.append({"band": name, "n": int(m.sum()), "accuracy": round(float((pred[m] == y[m]).mean()), 3) if m.sum() else None})
        hb[tag] = t
    report["holdout_accuracy_by_band"] = hb
    (OUT / "overlap_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("holdout_nearest_ani", "cross_role_integrity", "holdout_accuracy_by_band")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
