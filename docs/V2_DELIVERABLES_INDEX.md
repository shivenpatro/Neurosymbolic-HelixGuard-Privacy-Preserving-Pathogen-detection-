# HelixGuard v2 deliverables index

Decision on record: **`NOT_PROMOTED_V1_REMAINS_ACTIVE`** (sealed holdout, specificity gate failed: v2 0.518 vs v1 0.661, minimum 0.60; nine other gates passed).
Deployed v2 model = v2 tuned (LoRA variant A, seed 1, epoch 2; 1,327,104 adapter parameters on the frozen 117,068,544-parameter DNABERT-S; jointly trained linear head).
v2 frozen is the ablation. Research prototype, not a clinical tool.

## New documents (this package)

| Path | Description |
|---|---|
| `docs/training/CAPSTONE_MODEL_CARD_V2.md` | Model card: use, data, model, training, calibration, CKKS, evaluation tables, promotion decision, limitations, hashes |
| `docs/data/V2_DATA_SHEET.md` | Data sheet: sources, licences, selection algorithm, acquisition, grouping, roles, sealed cohort, biases |
| `docs/references/V2_CITATION_AUDIT.csv` | Citation audit with `metadata_verified` and `full_text_checked` flags |
| `docs/CAPSTONE_BACTERIAL_COMPLETION_PLAN.md` | Original plan plus appended status addendum (E, F, G, AB5, open items) |
| `README.md` | Existing text plus an appended "v2 release" section (two sentences that had become false were corrected) |
| `docs/V2_DELIVERABLES_INDEX.md` | This index |
| `data/reports/capstone_v2_evidence_pack_manifest.json` | SHA-256 and size of the key v2 artifacts (v1 manifest unchanged) |

## Figures (`figures/`, captions in `figures/README.md`)

| Path | Description |
|---|---|
| `figures/fig_a_roc_sealed_holdout.png` | ROC on the sealed holdout, v1 / v2 frozen / v2 tuned |
| `figures/fig_b_reliability_sealed_holdout.png` | Reliability curves, v1 and v2 tuned |
| `figures/fig_c_lora_selection_auroc_per_epoch.png` | LoRA variants A, B, C and seed 2 per epoch, with frozen and 6-mer reference lines |
| `figures/fig_d_learning_curve.png` | Known vs never-seen genus AUROC against training size |
| `figures/fig_e_auroc_by_familiarity_band.png` | Development AUROC by familiarity band |
| `figures/fig_f_holdout_auroc_bars.png` | Holdout AUROC bars (all 200, novel 78, close 122); CI for the full 200 only |
| `figures/fig_g_architecture_workflow.svg` | Workflow diagram (FASTA to report) |

## Scripts added

| Path | Description |
|---|---|
| `docs/make_v2_figures.py` | Builds figures (a) to (f); aborts unless recomputed holdout AUROCs equal the result JSON to 3 decimals |
| `docs/make_v2_architecture_svg.py` | Writes the architecture SVG |
| `docs/build_v2_manifest.py` | Writes the evidence-pack manifest |

## Frozen results and receipts (existing, read-only)

| Path | Description |
|---|---|
| `outputs/v2_holdout_RESULT.json` | One-time sealed holdout result, gates and decision |
| `MODEL_COMPARISON_HOLDOUT_V2.md` | Holdout tables (generated from the result) |
| `MODEL_COMPARISON_V2_DEV.md` | Development tables: selection, calibration-unseen, calibration-seen |
| `MODEL_COMPARISON_V1_VS_V2_DEV.md` | v1 vs v2 on development genomes v1 never saw |
| `MODEL_COMPARISON_V1_HISTORICAL.md` | v1 results on their original test sets |
| `outputs/v2_dev_comparison.json`, `outputs/v2_v1_dev_head_to_head.json` | Machine-readable development comparisons |
| `outputs/v2_learning_curve.json` | Learning curve (known vs unseen genera) |
| `outputs/v2_familiarity_evidence.json` | AUROC by familiarity band |
| `outputs/v2_taxonomy_diagnostic.json` | Genus-prior and within-cluster diagnostic |
| `outputs/v2_lora_{A,B,C,A_seed2}/training_log.jsonl`, `training_receipt.json` | Per-epoch selection metrics and run receipts |
| `outputs/v2_lora_winner.json` | Variant choice by the declared rule |
| `outputs/v2_release/` | Released adapter, heads, calibrator, familiarity index, selective policies, `release_manifest.json` |
| `data/reports/v2/ckks_21_head_check.json` | 21-head CKKS check on 5 development genomes |
| `data/reports/v2/lora_selfcheck.json` | LoRA identity, merge and precision self-check |
| `data/manifests/v2/` | Selection, grouping, roles and sealed-cohort manifests and receipts |
| `configs/capstone_training_v2.json`, `configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md` | Frozen configuration, protocol and deviation log |
| `data/reports/AB5_PDA_ABLATION_REPORT.md` and `.json`, `configs/evidence/ab5_*.json` | AB5 cholera-toxin evidence pack and PDA ablation |
| `data/reports/CAPSTONE_FINAL_RESULTS.md` | v1 final results |

## How to run

```powershell
$env:PYTHONPATH = "$PWD\src"

# v2 analysis of a bacterial FASTA (v1 is the default without --release)
& .\.venv\Scripts\python.exe -m helixguard.cli analyze --release v2 --fasta record.fna --metadata metadata.json --out output
& .\.venv\Scripts\python.exe -m helixguard.cli verify-report output\report.json
& .\.venv\Scripts\python.exe -m helixguard.cli analyze --fasta record.fna --metadata metadata.json --out output_v1     # v1

# Local web app (loopback only)
& .\.venv\Scripts\python.exe -B .\src\helixguard\application\server.py --port 4173

# Rebuild figures and manifest (no model is run)
& .\.venv\Scripts\python.exe docs\make_v2_figures.py
& .\.venv\Scripts\python.exe docs\make_v2_architecture_svg.py
& .\.venv\Scripts\python.exe docs\build_v2_manifest.py
```

`helixguard demo --release v2` is not supported; the CLI says to use `analyze --release v2`. Do not re-run `tools/training/v2_sealed_holdout.py`; it is overwrite-protected and the result file exists.
Whether the web app exposes the v2 release was not checked here.

## Inconsistencies and open questions found while writing

1. **"8,552 genomes".** This number could not be reproduced. Role-assigned development genomes total 7,952 (5,600 + 1,200 + 600 + 552); with the sealed 200 that is 8,152; 9,067 are eligible and 1,115 of them are unused. The difference from 8,552 is exactly 600.
2. **Config hash.** The roles and sealed-cohort receipts record config SHA-256 `c29f964a...b715e1` (`c29f964a8f62948882d7cf176969934bd8bc6f49a5a69800d36f0fe9beb715e1`), while the LoRA training receipts and the holdout result record `406a4b42...17800` (`406a4b4223e5f542f3a56dd1ba8ed1721815a8160d1aca8b2192936f19d17800`), which equals the current file. The config was amended on 2026-11-10 (protocol deviation log) after roles were frozen. The roles and seal themselves are hash-checked separately.
3. **Calibration set size and class shares.** Protocol section 4 plans 1,200 calibration genomes (600 + 600); actual is 600 seen + 552 unseen = 1,152. The deviation log allows 42% (selection) and 45% (unseen calibration) non-pathogenic, but the roles receipt shows 45.3% and 52.9%.
4. **Protocol text vs deviation log.** Protocol section 6 still says 8 windows per genome per epoch; the deviation log and the training receipts say 16.
5. **Stale statement.** `MODEL_COMPARISON_V1_HISTORICAL.md` says the sealed holdout is "not yet run"; it has since been run.
6. **Different selection-set numbers for the same model.** LoRA A at epoch 2 is 0.723 in the training receipt (16 windows, epoch scoring), 0.733 on 1,200 genomes in the development table (64 windows) and 0.727 on 1,142 genomes in the v1 head-to-head. Frozen v2: 0.644 (64 windows) in `MODEL_COMPARISON_V2_DEV.md` and `outputs/v2_lora_winner.json` (0.6435), 0.639 in the head-to-head (n=1,142), 0.600 in the learning-curve file at 5,600 genomes (different head fit), and 0.597 at 16 windows in the protocol deviation log. These are different protocols, not errors, but they must be cited with their context.
7. **Second seed.** The second seed of variant A has a higher best selection AUROC (0.727 at epoch 3) than the deployed seed-1 adapter (0.723 at epoch 2). The deployed adapter follows the declared selection rule over variants A, B, C; seed 2 was not used to re-select.
8. **Bootstrap-head receipts.** `release_manifest.json` lists `bootstrap_receipts` for head indexes 1 to 3 only, and sampled record counts (for example 8,289 with multiplicity) that exceed 5,600; which records the 20 heads were drawn from was not confirmed.
9. **Key name.** `excluded_ambiguity_fraction` in the roles receipt holds the count 94; its definition is not stated.
10. **Subset intervals.** `outputs/v2_holdout_RESULT.json` has bootstrap AUROC intervals only for the full 200, so figure (f) shows no interval for the novel (78) and close (122) subsets.
11. **Citation metadata.** Two existing entries in `configs/evidence/ab5_*` have `doi: null`; one of them (PMC11610972) has a DOI in Europe PMC, the other (PMC3089046) has none. The Hugging Face model page was not verified beyond reachability. See `docs/references/V2_CITATION_AUDIT.csv`.
12. **Unanalysed subset.** 49 of the 200 sealed genomes belong to genera absent from the training genomes; no result for that subset exists in the frozen files.
