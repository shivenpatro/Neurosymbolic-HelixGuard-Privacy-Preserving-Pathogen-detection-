"""Figure for the paper: (a) mutation-study detection by verifier, (b) virus and fungi pilot AUROC against the shuffled-label null.

Reads only frozen result files; trains and evaluates nothing.
Run: python docs/make_neurosymbolic_figures.py   ->   figures/fig_h_neurosymbolic_and_pilot.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
study = json.loads((ROOT / "data/reports/neurosymbolic/mutation_study.json").read_text(encoding="utf-8"))
pilot = ROOT / "data/reports/pilot"

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.5), gridspec_kw={"width_ratios": [1.05, 1.0]})

# (a) mutation study
classes = [("completeness", "Missing\nparts"), ("order_balance", "Order and\nbalance"),
           ("hierarchy_binding", "Hierarchy and\nbinding")]
variants = [("FLAT_RULES", "Flat rules", "#9aa5b1"), ("FSM", "Order only", "#7fa8c9"),
            ("STACK_DISABLED", "Count only", "#e0b25c"), ("FULL_PDA", "Full PDA", "#1f7a6d")]
x = np.arange(len(classes))
width = 0.2
for k, (key, label, color) in enumerate(variants):
    values = []
    for cls, _ in classes:
        hits, total = study["overall"][cls][key]
        values.append(100 * hits / total)
    bars = ax1.bar(x + (k - 1.5) * width, values, width, label=label, color=color)
    for rect, v in zip(bars, values):
        ax1.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.0f}", ha="center", fontsize=5.5)
ax1.set_xticks(x)
ax1.set_xticklabels([f"{name}\n(n={study['overall'][cls]['FULL_PDA'][1]})" for cls, name in classes], fontsize=7)
ax1.set_ylabel("Corruptions flagged (%)", fontsize=8)
ax1.set_ylim(0, 140)
ax1.set_yticks([0, 20, 40, 60, 80, 100])
ax1.set_title("(a) Hierarchical verifier vs weaker checks", fontsize=10)
ax1.legend(fontsize=6.5, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.02), columnspacing=1.0)
fa = study["overall_benign_false_alarms"]["FULL_PDA"]
ax1.set_xlabel(f"Harmless rewrites wrongly flagged: {fa[0]} of {fa[1]} (every verifier)", fontsize=7, color="#444")

# (b) pilot
def load(name):
    return json.loads((pilot / name).read_text(encoding="utf-8"))

sets = []
fungi = load("fungi_pilot_results.json")
NULL = load("pilot_permutation_null_post_hoc.json")   # post-hoc: full label permutation within each subset
sets.append(("Fungi\n(52)", fungi, "all", "fungi_all", "all"))
virus = load("virus_pilot_results.json")
sets.append(("Virus\n(384)", virus, "all", "virus_ge2000_primary", "all"))
sets.append(("Virus,\nvertebrate\nnegatives\n(307)", virus, "human_vs_hard_negatives(vertebrate hosts)", "virus_ge2000_primary", "human_vs_vertebrate_negatives"))
virus6 = load("virus_pilot_results_min6000.json")
sets.append(("Virus\n>=6000 b\n(286)", virus6, "all", "virus_ge6000_sensitivity", "all"))
xs = np.arange(len(sets))
for i, (label, res, subset, run, subset_key) in enumerate(sets):
    # matching analyses: AUROC, CI and null all come from the post-hoc per-subset run
    d = dict(NULL["runs"][run][f"{subset_key}|dnabert_s"]); d["auroc"] = d["auroc_unseen_clade"]
    k4 = dict(NULL["runs"][run][f"{subset_key}|kmer4_baseline"]); k4["auroc"] = k4["auroc_unseen_clade"]
    lo, hi = d["auroc_ci95_group_bootstrap"]
    ax2.bar(i - 0.17, d["auroc"], 0.32, color="#1f7a6d", label="DNABERT-S" if i == 0 else None)
    ax2.errorbar(i - 0.17, d["auroc"], yerr=[[d["auroc"] - lo], [hi - d["auroc"]]], color="k", capsize=3, lw=1)
    ax2.bar(i + 0.17, k4["auroc"], 0.32, color="#e0b25c", label="4-mer baseline" if i == 0 else None)
    p95 = NULL["runs"][run][f"{subset_key}|dnabert_s"]["null_p95"]
    ax2.plot([i - 0.38, i + 0.38], [p95, p95], color="#b33a3a", lw=1.8, label="Permutation null, 95th pct" if i == 0 else None)
ax2.axhline(0.5, color="#777", ls=":", lw=1)
ax2.set_xticks(xs)
ax2.set_xticklabels([s[0] for s in sets], fontsize=7)
ax2.set_ylim(0.3, 0.85)
ax2.set_ylabel("AUROC, clade held out", fontsize=8)
ax2.set_title("Virus and fungi pilot: held-out clade", fontsize=9)
ax2.legend(fontsize=7, loc="upper right", frameon=False)
plt.tight_layout()
out = ROOT / "figures/fig_h_neurosymbolic_and_pilot.png"
fig.savefig(out, dpi=250)
# single-column crop of panel (b) for the paper (1:1 print size)
bb = ax2.get_tightbbox(fig.canvas.get_renderer()).transformed(fig.dpi_scale_trans.inverted())
bb = bb.padded(0.05)
out_b = ROOT / "figures/fig_p3_pilot.png"
fig.savefig(out_b, dpi=250, bbox_inches=bb)
print("wrote", out_b)
print("wrote", out)
