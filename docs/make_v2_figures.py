#!/usr/bin/env python3
"""Build the v2 figure package into figures/ (read-only on all inputs).

Scores for the sealed-holdout figures are recomputed from the cached embeddings (.cache/v2/holdout/embeddings.npz)
with the same heads / normalizers / calibrators as tools/training/v2_sealed_holdout.py.  The script aborts before
writing any holdout figure unless the recomputed AUROCs equal outputs/v2_holdout_RESULT.json to 3 decimals.

Run:  $env:PYTHONPATH="<repo>\\src"; .venv\\Scripts\\python.exe docs\\make_v2_figures.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import rankdata  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from helixguard.training.calibration import Calibrator, sigmoid  # noqa: E402

FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
RES = json.loads((ROOT / "outputs/v2_holdout_RESULT.json").read_text(encoding="utf-8"))
RELEASE = ROOT / "outputs/v2_release"
COL = {"v1": "#7f7f7f", "v2a": "#1f77b4", "v2": "#d62728"}
NAME = {"v1": "v1 (frozen, 16 windows)", "v2a": "v2 frozen (ablation)", "v2": "v2 tuned (LoRA A, deployed model)"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 100})


def auroc(y, s):
    r = rankdata(s)
    n1, n0 = y.sum(), (1 - y).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def roc_points(y, s):
    order = np.argsort(-s, kind="mergesort")
    ys, ss = y[order], s[order]
    tps, fps = np.cumsum(ys), np.cumsum(1 - ys)
    keep = np.r_[np.flatnonzero(np.diff(ss)), len(ss) - 1]
    return np.r_[0, fps[keep] / (1 - y).sum()], np.r_[0, tps[keep] / y.sum()]


def holdout_scores():
    rows = list(csv.DictReader(open(ROOT / "data/manifests/v2/bacterial_v2_promotion_cohort_SEALED.csv", encoding="utf-8")))
    acc = [r["accession"] for r in rows]
    y = np.array([1 if r["label"] == "Pathogenic" else 0 for r in rows])
    ani = np.array([float(r["nearest_dev_ani"]) if r["nearest_dev_ani"] else 0.0 for r in rows])
    z = np.load(ROOT / ".cache/v2/holdout/embeddings.npz", allow_pickle=True)
    emb = {k: z[k].item() for k in ("v1", "v2a", "v2")}
    h1 = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_weights.npy").astype(np.float64)
    n1 = np.load(ROOT / "outputs/capstone_experiment_v1/dnabert_s_logistic_normalization.npy").astype(np.float64)
    l1 = ((np.stack([emb["v1"][a] for a in acc]).astype(np.float64) - n1[0]) / n1[1]) @ h1[:-1] + h1[-1]
    ha = np.load(ROOT / "outputs/v2_heads/base_w64_mean/primary_head.npz")
    la = ((np.stack([emb["v2a"][a] for a in acc]).astype(np.float64) - ha["mean"]) / ha["scale"]) @ ha["weight"].astype(np.float64) + float(ha["bias"])
    hp = np.load(RELEASE / "primary_head.npz")
    xt = (np.stack([emb["v2"][a] for a in acc]).astype(np.float64) - hp["mean"].astype(np.float64)) / hp["scale"].astype(np.float64)
    lt = xt @ hp["weight"].astype(np.float64) + float(hp["bias"])
    c = json.loads((RELEASE / "calibrator.json").read_text())
    cal = Calibrator(c["method"], c["slope"], c["intercept"], c.get("temperature"))
    return y, ani, {"v1": l1, "v2a": la, "v2": lt}, {"v1": sigmoid(l1), "v2": cal.apply_logits(lt)}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=200)
    plt.close(fig)
    print("wrote", name)


def main() -> int:
    y, ani, logits, probs = holdout_scores()
    check = {}
    for m in ("v1", "v2a", "v2"):
        mine = round(auroc(y, logits[m]), 3)
        ref = round(RES["results"]["all_200"]["models"][m]["auroc"], 3)
        check[m] = (mine, ref)
        print(f"AUROC check {m}: recomputed {mine:.3f} vs JSON {ref:.3f} (full {auroc(y, logits[m]):.10f} vs {RES['results']['all_200']['models'][m]['auroc']:.10f})")
    for sub, mask in (("novel_ani_lt_0.95", ani < 0.95), ("close_ani_ge_0.98", ani >= 0.98)):
        for m in ("v1", "v2a", "v2"):
            mine = round(auroc(y[mask], logits[m][mask]), 3)
            ref = round(RES["results"][sub]["models"][m]["auroc"], 3)
            print(f"AUROC check {sub} {m}: recomputed {mine:.3f} vs JSON {ref:.3f}")
            check[f"{sub}:{m}"] = (mine, ref)
    if any(a != b for a, b in check.values()):
        print("ABORT: recomputed AUROC does not match the result JSON; no holdout figure written")
        return 1
    n, npos = len(y), int(y.sum())

    # (a) ROC ---------------------------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(5.6, 5.4))
    for m in ("v1", "v2a", "v2"):
        fx, fy = roc_points(y, logits[m])
        ax.plot(fx, fy, color=COL[m], lw=2, label=f"{NAME[m]}: AUROC {RES['results']['all_200']['models'][m]['auroc']:.3f}")
    ax.plot([0, 1], [0, 1], ls=":", color="k", lw=1)
    ax.set(xlabel="False-positive rate (1 - specificity)", ylabel="True-positive rate (sensitivity)",
           title=f"Sealed holdout ROC (n={n}: {npos} pathogenic, {n - npos} non-pathogenic)")
    ax.legend(loc="lower right", fontsize=8)
    save(fig, "fig_a_roc_sealed_holdout.png")

    # (b) reliability --------------------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.6), sharey=True)
    edges = np.linspace(0, 1, 11)
    for ax, m, title in zip(axes, ("v1", "v2"), ("v1 (uncalibrated sigmoid score)", "v2 tuned (temperature-calibrated)")):
        p = probs[m]
        idx = np.clip(np.digitize(p, edges) - 1, 0, 9)
        xs, ys, cs = [], [], []
        for b in range(10):
            sel = idx == b
            if sel.any():
                xs.append(p[sel].mean()); ys.append(y[sel].mean()); cs.append(int(sel.sum()))
        ax.plot([0, 1], [0, 1], ls=":", color="k", lw=1, label="perfect calibration")
        ax.plot(xs, ys, "-", color=COL[m], lw=1.5)
        ax.scatter(xs, ys, s=[20 + 3 * c for c in cs], color=COL[m], zorder=3, alpha=0.8)
        for x_, y_, c_ in zip(xs, ys, cs):
            ax.annotate(str(c_), (x_, y_), textcoords="offset points", xytext=(5, -10), fontsize=7)
        e = RES["results"]["all_200"]["models"][m]
        ax.set(title=f"{title}\nECE(10-bin) {e['ece10']:.3f}, Brier {e['brier']:.3f}", xlabel="Mean predicted probability (10 equal-width bins)")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    axes[0].set_ylabel("Observed fraction pathogenic")
    fig.suptitle(f"Reliability on the sealed holdout (n={n}); point labels = genomes per bin", fontsize=10)
    save(fig, "fig_b_reliability_sealed_holdout.png")

    # (c) LoRA per-epoch selection AUROC -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(6.6, 4.6))
    series = {"A (seed 1, deployed)": ("v2_lora_A", "#d62728"), "B": ("v2_lora_B", "#2ca02c"), "C": ("v2_lora_C", "#9467bd"),
              "A, seed 2 (robustness run)": ("v2_lora_A_seed2", "#ff7f0e")}
    for label, (d, c) in series.items():
        log = [json.loads(line) for line in open(ROOT / "outputs" / d / "training_log.jsonl", encoding="utf-8")]
        ax.plot([r["epoch"] for r in log], [r["selection"]["auroc"] for r in log], "o-", color=c, label=label)
    win = json.loads((ROOT / "outputs/v2_lora_winner.json").read_text())
    ax.axhline(win["v2a_frozen_selection_auroc_64_windows"], color=COL["v2a"], ls="--", label=f"v2 frozen, 64 windows ({win['v2a_frozen_selection_auroc_64_windows']:.3f})")
    ax.axhline(0.597, color=COL["v2a"], ls=":", label="v2 frozen, 16 windows (0.597; protocol deviation log)")
    ax.axhline(0.710, color="k", ls="-.", label="canonical 6-mer + linear head (0.710; dev table)")
    ax.set(xlabel="Epoch", ylabel="Selection-set AUROC (1,200 genomes, never-seen genera)", xticks=[1, 2, 3, 4],
           title="LoRA variants: AUROC per epoch (epoch scoring uses 16 windows)")
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    fig.set_size_inches(6.6, 6.0)
    save(fig, "fig_c_lora_selection_auroc_per_epoch.png")

    # (d) learning curve ---------------------------------------------------------------------------------------------
    lc = json.loads((ROOT / "outputs/v2_learning_curve.json").read_text())
    sizes = sorted(lc, key=int)
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    for key, lab, c in (("known", "known genera (calibration-seen, n=600)", "#2ca02c"), ("unseen", "never-seen genera (calibration-unseen, n=552)", "#d62728"),
                        ("selection", "never-seen genera (selection, n=1,200)", "#7f7f7f")):
        ax.errorbar([int(s) for s in sizes], [lc[s][key][0] for s in sizes], yerr=[lc[s][key][1] for s in sizes], fmt="o-", color=c, capsize=3, label=lab)
    ax.set(xscale="log", xlabel="Training genomes (log scale)", ylabel="AUROC (frozen DNABERT-S + linear head)", xticks=[int(s) for s in sizes],
           title="Learning curve: mean of 3 random subsets, error bar = SD (full set: 1 fit)")
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.legend(fontsize=8)
    save(fig, "fig_d_learning_curve.png")

    # (e) familiarity bands ------------------------------------------------------------------------------------------
    fe = json.loads((ROOT / "outputs/v2_familiarity_evidence.json").read_text())
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    labels = [b["band"].replace(" (", "\n(") for b in fe["bands"]]
    vals = [b["auroc"] for b in fe["bands"]]
    bars = ax.bar(range(4), vals, color=["#2ca02c", "#8fbc3f", "#f2a63c", "#d62728"])
    for i, b in enumerate(fe["bands"]):
        ax.text(i, vals[i] + 0.01, f"{vals[i]:.3f}\nn={b['n']} ({b['pos']}+/{b['neg']}-)", ha="center", fontsize=8)
    ax.set(xticks=range(4), xticklabels=labels, ylim=(0.5, 1.08), ylabel="AUROC",
           title=f"Development AUROC by familiarity band (n={fe['records']} genomes)")
    ax.tick_params(axis="x", labelsize=8)
    save(fig, "fig_e_auroc_by_familiarity_band.png")

    # (f) AUROC bars with CI ---------------------------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    subs = [("all_200", "All 200"), ("novel_ani_lt_0.95", "Novel (ANI<0.95) 78"), ("close_ani_ge_0.98", "Close (ANI>=0.98) 122")]
    w = 0.26
    for j, m in enumerate(("v1", "v2a", "v2")):
        v = [RES["results"][s]["models"][m]["auroc"] for s, _ in subs]
        err = None
        ci = RES["bootstrap"]["auroc_ci95"][m]
        yerr = np.array([[v[0] - ci[0]], [ci[1] - v[0]]])
        ax.bar(np.arange(3) + (j - 1) * w, v, w, color=COL[m], label=NAME[m])
        ax.errorbar([0 + (j - 1) * w], [v[0]], yerr=yerr, color="k", capsize=3, lw=1)
        for i, vv in enumerate(v):
            ax.text(i + (j - 1) * w, 0.52, f"{vv:.3f}", ha="center", fontsize=7, color="white", rotation=90)
    ax.set(xticks=range(3), xticklabels=[f"{lab}" for _, lab in subs], ylim=(0.5, 1.0), ylabel="AUROC",
           title="Sealed holdout AUROC (95% group-bootstrap CI shown for the full 200 only)")
    ax.legend(fontsize=8, loc="upper right")
    save(fig, "fig_f_holdout_auroc_bars.png")
    return 0


if __name__ == "__main__":
    import matplotlib.ticker  # noqa: F401
    sys.exit(main())
