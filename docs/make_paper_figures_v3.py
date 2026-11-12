"""Paper figures, revision 3 (post-hoc corrections), drawn at final print size (7.1 in wide, no scaling in LaTeX).

Reads frozen results plus data/reports/post_hoc_corrections/overlap_audit.json. Nothing is trained or re-evaluated;
holdout scores are recomputed from cached embeddings exactly as in make_v2_figures.py (which checks them against
outputs/v2_holdout_RESULT.json before any holdout figure is written).

Writes: figures/fig_p1_holdout.png, figures/fig_p2_diagnostics.png
Run: PYTHONPATH=src python docs/make_paper_figures_v3.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_v2_figures as m2  # noqa: E402

ROOT = m2.ROOT
FIG = m2.FIG
AUD = json.loads((ROOT / "data/reports/post_hoc_corrections/overlap_audit.json").read_text(encoding="utf-8"))
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                     "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False})
COL, SHORT = m2.COL, {"v1": "v1", "v2a": "v2 frozen", "v2": "v2 tuned"}


def main():
    y, ani, logits, probs = m2.holdout_scores()
    for m in ("v1", "v2a", "v2"):
        assert round(m2.auroc(y, logits[m]), 3) == round(m2.RES["results"]["all_200"]["models"][m]["auroc"], 3), "holdout AUROC mismatch"
    # ---- Figure P1: ROC | reliability | corrected subsets
    fig, axes = plt.subplots(1, 3, figsize=(7.1, 2.3), gridspec_kw={"width_ratios": [1, 1, 1.25]})
    ax = axes[0]
    for m in ("v1", "v2a", "v2"):
        fx, fy = m2.roc_points(y, logits[m])
        ax.plot(fx, fy, color=COL[m], lw=1.6, label=f"{SHORT[m]} ({m2.auroc(y, logits[m]):.3f})")
    ax.plot([0, 1], [0, 1], ls=":", color="k", lw=0.8)
    ax.set(xlabel="1 - specificity", ylabel="Sensitivity", title="(a) ROC (n=200)")
    ax.legend(loc="lower right", frameon=False)
    ax = axes[1]
    edges = np.linspace(0, 1, 11)
    ax.plot([0, 1], [0, 1], ls=":", color="k", lw=0.8)
    for m, lab in (("v1", "v1 (ECE 0.203)"), ("v2", "v2 tuned (ECE 0.110)")):
        p = probs[m]
        idx = np.clip(np.digitize(p, edges) - 1, 0, 9)
        xs = [p[idx == b].mean() for b in range(10) if (idx == b).any()]
        ys = [y[idx == b].mean() for b in range(10) if (idx == b).any()]
        ax.plot(xs, ys, "o-", color=COL[m], ms=3.5, lw=1.2, label=lab)
    ax.set(xlabel="Mean predicted probability", ylabel="Observed fraction", title="(b) Reliability", xlim=(0, 1), ylim=(0, 1))
    ax.set_ylim(0, 1.22); ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.legend(loc="upper left", frameon=False, fontsize=6.5)
    ax = axes[2]
    sub = AUD["holdout_subsets_corrected"]["vs_retained_development"]
    keys = [("all_200", "All"), ("ani_lt_0.95", "<0.95"), ("ani_0.95_to_0.98", "0.95-0.98"), ("ani_ge_0.98", ">=0.98")]
    w = 0.26
    for j, (m, k) in enumerate((("v1", "auroc_v1"), ("v2a", "auroc_v2a"), ("v2", "auroc_v2"))):
        v = np.array([sub[key][k] for key, _ in keys])
        ci = np.array([sub[key][k + "_ci95_group_bootstrap"] for key, _ in keys])
        x = np.arange(4) + (j - 1) * w
        ax.bar(x, v, w, color=COL[m], label=SHORT[m])
        ax.errorbar(x, v, yerr=[v - ci[:, 0], ci[:, 1] - v], fmt="none", ecolor="k", capsize=1.5, lw=0.7)
    ax.axhline(0.5, color="#777", ls=":", lw=0.8)
    ax.set_xticks(range(4))
    ax.set_xticklabels([f"{lab}\nn={sub[key]['n']}" for key, lab in keys])
    ax.set(ylim=(0.0, 1.2), yticks=[0,0.2,0.4,0.6,0.8,1.0], ylabel="AUROC", xlabel="Nearest-development ANI", title="(c) AUROC by true ANI subset")
    ax.legend(loc="upper center", ncol=3, frameon=False, columnspacing=0.8, handlelength=1)
    fig.tight_layout(w_pad=0.8)
    fig.savefig(FIG / "fig_p1_holdout.png", dpi=250)
    plt.close(fig)

    # ---- Figure P2: learning curve | familiarity (exact lookup) | LoRA epochs
    fig, axes = plt.subplots(1, 3, figsize=(7.1, 2.3))
    lc = json.loads((ROOT / "outputs/v2_learning_curve.json").read_text())
    sizes = sorted(lc, key=int)
    ax = axes[0]
    for key, lab, c in (("known", "known genera", "#2ca02c"), ("unseen", "unseen genera (calib.)", "#d62728"), ("selection", "unseen genera (sel.)", "#7f7f7f")):
        ax.errorbar([int(s) for s in sizes], [lc[s][key][0] for s in sizes], yerr=[lc[s][key][1] for s in sizes], fmt="o-", ms=3, color=c, capsize=2, lw=1.2, label=lab)
    ax.set(xscale="log", xlabel="Training genomes", ylabel="AUROC", title="(a) Learning curve", xticks=[int(s) for s in sizes])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter()); ax.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.set_ylim(0.5, 0.97)
    ax.tick_params(axis="x", labelsize=6.5)
    ax.legend(frameon=False, loc="center right", bbox_to_anchor=(1.0, 0.62))
    ax = axes[1]
    bands = AUD["familiarity_development_sets"]["bands_exact_lookup"]
    names = ["Very\nfamil.", "Familiar", "Distant", "Unfam."]
    vals = [b["auroc"] for b in bands]
    ax.bar(range(4), vals, color=["#2ca02c", "#8fbc3f", "#f2a63c", "#d62728"])
    for i, b in enumerate(bands):
        ax.text(i, vals[i] + 0.01, f"{vals[i]:.3f}\nn={b['n']}", ha="center", fontsize=7)
    ax.set(xticks=range(4), xticklabels=names, ylim=(0.5, 1.1), ylabel="AUROC", title="(b) By familiarity band (exact lookup)")
    ax.tick_params(axis="x", labelsize=6.3)
    ax = axes[2]
    series = {"A (deployed)": ("v2_lora_A", "#d62728"), "B": ("v2_lora_B", "#2ca02c"), "C": ("v2_lora_C", "#9467bd"), "A, seed 2": ("v2_lora_A_seed2", "#ff7f0e")}
    for label, (d, c) in series.items():
        log = [json.loads(line) for line in open(ROOT / "outputs" / d / "training_log.jsonl", encoding="utf-8")]
        ax.plot([r["epoch"] for r in log], [r["selection"]["auroc"] for r in log], "o-", ms=3, color=c, lw=1.2, label=label)
    ax.axhline(0.710, color="k", ls="-.", lw=0.8, label="6-mer + linear")
    ax.set(xlabel="Epoch", ylabel="Selection AUROC", xticks=[1, 2, 3, 4], title="(c) LoRA variants per epoch")
    ax.set_ylim(0.6, 0.86); ax.set_yticks([0.6, 0.65, 0.7, 0.75]); ax.legend(frameon=False, ncol=2, loc="upper center", columnspacing=0.8, handlelength=1.2, fontsize=6.3)
    fig.tight_layout(w_pad=0.8)
    fig.savefig(FIG / "fig_p2_diagnostics.png", dpi=250)
    plt.close(fig)
    print("wrote fig_p1_holdout.png fig_p2_diagnostics.png")
    return 0


if __name__ == "__main__":
    import matplotlib.ticker  # noqa: F401
    sys.exit(main())
