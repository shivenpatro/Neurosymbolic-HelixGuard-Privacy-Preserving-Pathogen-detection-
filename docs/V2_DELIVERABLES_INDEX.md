# HelixGuard publication and v2 deliverables index

Decision **NOT_PROMOTED_V1_REMAINS_ACTIVE**. The CLI defaults to v1. The bacterial web workspace and `--release v2` select the tuned research option. The Viruses and Fungi workspaces show aggregate results from the saved pilot studies.

## Current reading order

| Artifact | Purpose |
|---|---|
| [`output/presentations/helixguard_capstone_20Nov2026_CAP4001.pptx`](../output/presentations/helixguard_capstone_20Nov2026_CAP4001.pptx) | Final capstone review presentation |
| [`output/pdf/capstone_final_version.pdf`](../output/pdf/capstone_final_version.pdf) | Submitted six-page conference paper with four tables. Matching LaTeX is under `output/pdf/capstone_final_version/`. |
| `output/pdf/helixguard_dean_format_20261118.pdf` and corresponding Overleaf ZIP | Final dean-format capstone report and source, retained locally because they include personal biodata. |
| `paper/helixguard_ieee.pdf`, `.tex` | Earlier six-page research manuscript with five tables and placeholder author details |
| `paper/helixguard_supplement.pdf`, `.tex` | Development details, LoRA epochs, audit provenance and exploratory permutation diagnostics |
| `paper/FINALIZATION_NOTES.md` | Implemented plan, validation and submission-specific tasks |
| `docs/training/CAPSTONE_MODEL_CARD_V2_CORRECTED.md` | Current model interpretation and corrected metrics |
| `docs/data/V2_DATA_SHEET_CORRECTED.md` | Current roles, labels, audit and independence limits |
| `HELIXGUARD_COMPLETE_PROJECT_GUIDE.md` | Integrated project guide with corrected passages |
| `docs/references/FINAL_CITATION_CHECK.md` | Publication reference checks and limits |
| `paper/finalization_baseline.json` | SHA-256/size baseline of 220 protected artifacts |
| `paper/finalization_manifest.json` | Additive publication manifest; original manifest unchanged |

The earlier five-table manuscript covers roles, development comparison, original holdout plus post hoc strata, controlled verifier ablations, and pilot AUROC intervals. Permutation p-values appear in its supplement. Generated tables are in `paper/generated/`. The later submitted PDF omits the standalone verifier table. The report and source receipts describe the verifier experiment in detail.

## Current figures

| Artifact | Meaning |
|---|---|
| Main Fig. 1, native TikZ | Client/scorer workflow and annotation branch |
| `figures/fig_final_holdout.pdf` | Original full-cohort ROC/reliability from cached representations; AUROCs checked against original results |
| `figures/fig_final_diagnostics.pdf` | Frozen-encoder learning curve and corrected development familiarity |
| `figures/fig_final_lora.pdf` | Supplementary epoch scores; 16-window scoring differs from the 6-mer reference protocol |

See `figures/README.md` for source/interpretation. Earlier 78/122 and original familiarity figures are superseded.

## Authoritative experiment and audit files

| Artifact | Status |
|---|---|
| `outputs/v2_holdout_RESULT.json` | Original one-time full-cohort result, intervals, gates and decision |
| `outputs/v2_dev_comparison.json` | Development estimates; sets informed choices |
| `outputs/v2_v1_dev_head_to_head.json` | Different cohort/head protocol; keep its context |
| `outputs/v2_learning_curve.json`, `outputs/v2_taxonomy_diagnostic.json` | Descriptive diagnostics |
| `outputs/v2_familiarity_evidence_corrected.json` | Current post hoc band evidence |
| `data/reports/post_hoc_corrections/overlap_audit.json` | Corrected sketch estimates; retained-development reference includes unused records |
| `data/reports/pilot/pilot_permutation_null_post_hoc.json` | Current exploratory metrics and actual feature-specific permutation draw counts |
| `data/reports/neurosymbolic/mutation_study.json` | 144 self-authored event corruptions and 12 benign rewrites |
| `data/reports/v2/ckks_21_head_check.json` | Five-record development benchmark, distinct from holdout fidelity and full-example timing |
| `outputs/v2_release/`, `outputs/v2_lora_*/` | Unchanged adapters, heads, calibrator, policies and receipts |
| `data/manifests/v2/`, `configs/capstone_training_v2.json`, `configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md` | Frozen roles, custody and protocol/amendments |

## Historical records

Preserved as history, not current sources for corrected similarity/generalisation claims: `docs/training/CAPSTONE_MODEL_CARD_V2.md`, `docs/data/V2_DATA_SHEET.md`, `docs/references/V2_CITATION_AUDIT.csv`, `MODEL_COMPARISON_HOLDOUT_V2.md`, `outputs/v2_familiarity_evidence.json`, and old figure PNG/SVGs. The original `data/reports/capstone_v2_evidence_pack_manifest.json` binds its original snapshot and is not regenerated. Version history and the pre-correction backup preserve earlier documents/code. Original pilot reports with a shared per-clade-label null are superseded. Original full-cohort holdout metrics remain authoritative; the 78/122 subset interpretation is superseded.

## Publication-only reproduction

From the root in the pinned environment:

```powershell
& .\.venv\Scripts\python.exe -B tools\paper\finalize_paper.py build
& .\.venv\Scripts\python.exe -B tools\paper\build_figures.py
& .\.venv\Scripts\python.exe -B tools\paper\finalize_paper.py check
```

Compile both LaTeX files from `paper/` with the local Tectonic executable and `--keep-logs`, inspect every page, then run `finalize_paper.py seal`. Run `tools/paper/check_pdf.py` using the bundled PDF Python environment to check page/table counts, fonts and text extraction. No fitting, sequence encoding or new permutations are needed. Do not rerun the one-time sealed evaluation, regenerate original manifests or use historical figure builders for publication. A source clone lacks ignored sequence/weight/embedding caches. Exact build commands are in `paper/FINALIZATION_NOTES.md`.

App/report commands are in `docs/application/CLI_API_GUIDE.md` and `README.md`. New reports emit corrected generalisation wording; the validator accepts legacy frozen-report wording without changing schema shape or scoring.
