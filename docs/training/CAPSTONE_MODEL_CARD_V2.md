# HelixGuard capstone model card v2

Status of this release: **v2 tuned was evaluated once on a sealed holdout and was NOT promoted. The decision recorded in
`outputs/v2_holdout_RESULT.json` is `NOT_PROMOTED_V1_REMAINS_ACTIVE`.** The v2 artifacts are published with all numbers as a
mixed result. v1 (`docs/training/CAPSTONE_MODEL_CARD_V1.md`) stays the promoted capstone model; v2 is available through
`helixguard analyze --release v2` as a clearly labelled research option.

Every number below is copied from the frozen files named in the section it appears in. AUROC, MCC and F1 are given to 3 decimals and rates to 2 or 3.

## 1. Intended use

- Research-only screening aid that estimates the *operational* PathogenFinder2 label ("Pathogenic" / "No Pathogenic", human context) for one bacterial genome assembly.
- Outputs a calibrated probability, a three-way screening lean (`PATHOGEN_CAPACITY_LIKELY` / `UNLIKELY` / `UNCERTAIN`), a familiarity band and a confidence tier. Every report sets `requires_review = true`.
- Not a diagnostic or clinical tool. It makes no claim about disease, patients, treatment or biosafety. It does not apply to viruses, fungi, metagenomes, reads or plasmid-only input (the size guard rejects genomes outside 0.5-13 Mb).
- The label is a proxy: PathogenFinder2 assigns it from source metadata and literature, and it is inherited here unchanged.

## 2. Data

Full detail is in `docs/data/V2_DATA_SHEET.md`. Summary:

| Item | Value | Source |
|---|---|---|
| Development candidates acquired | 9,200 (6,400 pathogenic, 2,800 non-pathogenic; 8,771 downloaded, 429 reused from v1) | `bacterial_v2_selection_receipt.json`, `bacterial_v2_dev_acquisition_receipt.csv` |
| Promotion pool acquired | 525 (297 + 228 extension) | `bacterial_v2_grouping_summary.json` |
| Records grouped | 9,725; 3,149 groups; 709 taxon clusters; 729 genera | `bacterial_v2_grouping_summary.json` |
| After exclusions | development 9,161 (6,368 / 2,793); promotion 215 (159 / 56) | same |
| Eligible for roles | 9,067 | `bacterial_v2_roles_receipt.json` |

Role assignment (seed 20261109, `bacterial_v2_roles.csv`):

| Role | Genomes | Pathogenic | Non-pathogenic | Genera | Purpose |
|---|---|---|---|---|---|
| train | 5,600 | 3,920 | 1,680 (30.0%) | 421 | encoder adapter and heads |
| selection | 1,200 | 656 | 544 (45.3%) | 190 | genus-disjoint from training; picks the LoRA variant and epoch |
| calibration_unseen | 552 | 260 | 292 (52.9%) | 100 | genus-disjoint; calibration, operating threshold, selective policy |
| calibration_seen | 600 | 454 | 146 (24.3%) | 44 | known genera, different biological groups from training |
| unused | 1,115 | 1,035 | 80 | 27 | not used |
| sealed promotion cohort | 200 | 144 | 56 | 84 | one-time v1-vs-v2 decision (the sealed list is separate from the 9,067) |

Leakage controls:
- Records are joined into biological groups by identical BioSample, identical species + strain text, identical normalized sequence hash, or FracMinHash estimated ANI >= 0.98 (sourmash k=31, scaled=1000; ANI = max-containment^(1/31)). Taxon clusters merge genus names linked by cross-genus ANI >= 0.98 edges. No group crosses a role (integrity check true).
- Selection and unseen-calibration sets have no genus in common with training (integrity checks true).
- Exclusions recorded: 39 development records near-identical (max-containment >= 0.90) to the promotion cohort, 307 promotion group duplicates, 3 promotion records near-identical to a v1 assembly, and 94 records counted under `excluded_ambiguity_fraction` in the roles receipt (the receipt does not define the key further).
- The sealed list was hashed (SHA-256 in section 10) and sealed before any v2 inference on it. The cohort has 78 genomes whose nearest development genome has ANI < 0.95, 122 with ANI >= 0.98, and none in 0.95-0.98. The 122 close genomes are a known leakage risk and are reported separately.
- Report-only cohorts (not gated): PathogenFinder2 partition 5 (188, already inspected for v1) and the v1 temporal cohort (200). No v2 results on these two cohorts were found in the files used for this card, so none are reported.

Role definitions: *training* fits the adapter and heads. *Selection* chooses variant and epoch by AUROC. *Calibration-unseen* and *calibration-seen* fit the calibrator, operating threshold and selective policy. *Sealed promotion cohort* is used once for the promotion decision.

## 3. Model

| Component | Size | Note |
|---|---|---|
| DNABERT-S encoder (frozen) | 117,068,544 parameters, about 468 MB | revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`, Apache-2.0 per the cached README |
| LoRA adapter (variant A) | 1,327,104 trainable parameters | rank 16, alpha 32, dropout 0.10, targets `Wqkv` and `wo` in 12 layers; local implementation, merged into the base weights for inference |
| Primary linear head | 769 values (768 weights + 1 bias) | trained jointly with the adapter; the protocol said "refit", the release manifest records this as a deviation chosen on selection and unseen-calibration data only |
| Bootstrap heads | 20 | class-stratified biological-group bootstrap on the same embeddings; with the primary head, 21 heads are scored under CKKS |
| Features | 64 evenly spaced windows of about 2,000 bases (min 256, max 512 tokens), masked token-mean pooling, mean over windows | 768-d vector; fp32 deterministic embeddings |
| Calibrator | temperature scaling, T = 1.817; operating threshold 0.35 | `outputs/v2_release/calibrator.json` |

The frozen ablation ("v2 frozen", called v2a in the files) uses the same 64-window features with an L2-regularized head on the unadapted encoder (Platt scaling, threshold 0.4).

## 4. Training

- Variants declared before any run (protocol deviation log, 2026-11-10): **A** random genome order, adapters on `Wqkv` + `wo`; **B** = A plus at most 100 genomes per taxon cluster per epoch; **C** = B plus adapters on `dense` and `gated_layers` (2,949,120 parameters, LoRA learning rate 1e-4).
- Seeds: roles 20261109, promotion pool 20261110, training runs 20261111 (A, B, C) and 20261112 (A, second seed). The sealed bootstrap in the holdout script uses 20261110.
- 16 windows per genome per epoch (raised from 8 in the deviation log), 50% reverse-complement augmentation, bf16 autocast for training only, class-weighted BCE on the pooled record logit, AdamW (LoRA 2e-4, head 1e-3, weight decay 0.01), 10% warm-up then cosine decay, effective batch 8, at most 6 epochs, early stop after one non-improving epoch.
- Selection rule: selection-set AUROC, then macro-F1, then MCC. Epoch scoring uses 16 of the 64 windows for cost.

| Run | Epochs run | Best epoch | Selection AUROC at best epoch | Macro-F1 | MCC | Minutes |
|---|---|---|---|---|---|---|
| A (seed 20261111) | 3 | 2 | 0.723 | 0.664 | 0.388 | 103.0 |
| B | 2 | 1 | 0.688 | 0.635 | 0.312 | 44.5 |
| C | 2 | 1 | 0.687 | 0.657 | 0.331 | 53.1 |
| A, seed 20261112 | 4 | 3 | 0.727 | 0.577 | 0.296 | 134.3 (cumulative) |

Per-epoch selection AUROC for A: 0.680, 0.723, 0.619. For A seed 2: 0.610, 0.701, 0.727, 0.655. For B: 0.688, 0.604. For C: 0.687, 0.632 (see `figures/fig_c_lora_selection_auroc_per_epoch.png`).

Honest reading: variant A seed 1 was chosen by the pre-declared rule and its epoch-2 adapter is the deployed one (`adapter.pt`, SHA-256 in section 10). The second seed of A reached a slightly higher best AUROC (0.727 vs 0.723) at a later epoch, and epoch-to-epoch AUROC moves by up to 0.1. The epoch choice is therefore noisy, and picking the best of several epochs and variants on the selection set adds optimism that is not quantified. The frozen 64-window reference on the same set is 0.644 and the 6-mer baseline is 0.710, so the tuned encoder beats frozen DNABERT-S on never-seen genera, but is similar to the 6-mer baseline (0.733 vs 0.710, overlapping intervals) on that set.

## 5. Calibration, uncertainty and selective policy

- Temperature and Platt scaling were compared by five-fold biological-group cross-validation on the calibration sets; temperature was preferred (`TEMPERATURE_PREFERRED_WITHIN_BRIER_DELTA`). The calibrator is applied after CKKS decryption on the client.
- Uncertainty is `HEAD_BOOTSTRAP_DISAGREEMENT`: the spread of 20 bootstrap heads on one fixed embedding. It does not include encoder, adapter, label or sampling uncertainty.
- **Selective policy is exploratory.** The pre-declared policy (accepted error <= 10% per class, >= 50 accepted per class) found no valid setting, so `selective_policy.json` is `ALL_ABSTAIN`. A second policy with a 15% error cap was chosen after that failure (`selective_policy_exploratory15.json`, status `POLICY_FROZEN`, development calibration data only): positive threshold 0.625, negative threshold 0.206, maximum head disagreement 0.076, coverage 0.634 (730 of 1,152 calibration genomes: 535 positive, 195 negative), accepted error 0.148 overall.
- Tier rule (`src/helixguard/analysis/assessment_v2.py`): HIGH needs an accepted call and a VERY_FAMILIAR or FAMILIAR genome; MEDIUM is an accepted call in a DISTANT genome; LOW otherwise, and always LOW for UNFAMILIAR genomes. Tiers are heuristics tied to a cap picked after the fact. They are not guarantees.
- Familiarity bands use FracMinHash max-containment to the 5,600 training genomes: VERY_FAMILIAR >= 0.30, FAMILIAR 0.05-0.30, DISTANT 0.005-0.05, UNFAMILIAR < 0.005.
- Input guard: below 500,000 bases, above 13,000,000 bases, or fewer than 250,000 clean A/C/G/T bases or 16 windows returns `NO_RESULT_INPUT_NOT_SUPPORTED`.

## 6. CKKS scope and threat model

- Scope: only the linear heads (primary plus 20 bootstrap, 21 total) run under CKKS (TenSEAL). Encoder, windows, calibration, familiarity, tiers and PDA run on the trusted client, which holds the secret key.
- Development check (5 genomes, bundle SHA-256 in section 10): max |logit error| 2.67e-06, decisions agree for all 21 heads, mean encrypted evaluation 390 ms, server secret key absent. Five fail-closed tests were rejected as intended (version mismatch, malformed ciphertext, extra field, wrong dimension, short bundle) (`data/reports/v2/ckks_21_head_check.json`).
- Sealed holdout (200 genomes): max |logit error| 1.09e-05, all decisions agree, primary logit matches plaintext, no server secret key.
- Threat model: an honest-but-curious scoring server that sees ciphertexts and the plaintext head weights. Not covered: a malicious server returning wrong results, side channels, endpoint compromise, and leakage through the metadata or the familiarity sketch on the client.

## 7. Evaluation

### 7.1 Development sets (calibrator and threshold are fitted on the two calibration sets, so thresholded numbers there are in-sample for the calibrator)

Source: `MODEL_COMPARISON_V2_DEV.md`.

| Set | Model | n (pos/neg) | AUROC [95% CI] | Macro-F1 | MCC | Sens. | Spec. |
|---|---|---|---|---|---|---|---|
| Selection (never-seen genera) | v2 frozen | 1200 (656/544) | 0.644 [0.574, 0.713] | 0.614 | 0.230 | 0.599 | 0.632 |
| | v2 tuned | 1200 (656/544) | 0.733 [0.639, 0.812] | 0.639 | 0.300 | 0.549 | 0.748 |
| | 6-mer + linear | 1200 (656/544) | 0.710 [0.619, 0.782] | 0.627 | 0.357 | 0.422 | 0.899 |
| Calibration, never-seen genera | v2 frozen | 552 (260/292) | 0.635 [0.556, 0.730] | 0.652 | 0.349 | 0.827 | 0.507 |
| | v2 tuned | 552 (260/292) | 0.662 [0.570, 0.738] | 0.664 | 0.368 | 0.827 | 0.527 |
| | 6-mer + linear | 552 (260/292) | 0.571 [0.462, 0.705] | 0.468 | 0.012 | 0.215 | 0.795 |
| Calibration, known genera | v2 frozen | 600 (454/146) | 0.925 [0.875, 0.954] | 0.801 | 0.632 | 0.976 | 0.555 |
| | v2 tuned | 600 (454/146) | 0.907 [0.849, 0.944] | 0.815 | 0.644 | 0.960 | 0.616 |
| | 6-mer + linear | 600 (454/146) | 0.917 [0.865, 0.953] | 0.857 | 0.716 | 0.949 | 0.740 |

### 7.2 Head-to-head with v1 on development genomes v1 never saw

Source: `MODEL_COMPARISON_V1_VS_V2_DEV.md` (v1 uses its own 16-window features, head and 0.6 threshold, uncalibrated).

| Set | v1 AUROC | v2 frozen AUROC | v2 tuned AUROC | v2 tuned minus v1 (95% CI) |
|---|---|---|---|---|
| Selection (n=1,142) | 0.721 [0.626, 0.796] | 0.639 [0.567, 0.706] | 0.727 [0.633, 0.811] | +0.006 (-0.071 to +0.083) |
| Calibration-unseen (n=541) | 0.749 [0.687, 0.801] | 0.630 [0.546, 0.726] | 0.656 [0.561, 0.733] | -0.093 (-0.165 to -0.013) |
| Calibration-seen (n=572) | 0.792 [0.715, 0.852] | 0.929 [0.881, 0.956] | 0.912 [0.850, 0.952] | +0.120 (+0.075 to +0.179) |

On genera the model never saw, v2 tuned is not better than v1 on development data and is worse on calibration-unseen. The gain is on known genera.

### 7.3 Sealed holdout (200 genomes, one evaluation)

Source: `outputs/v2_holdout_RESULT.json`, `MODEL_COMPARISON_HOLDOUT_V2.md`. v1 uses threshold 0.6; v2 frozen 0.4; v2 tuned 0.35.

| Subset | Model | AUROC | AUPRC | Sens. | Spec. | Macro-F1 | MCC | Brier | ECE(10) |
|---|---|---|---|---|---|---|---|---|---|
| All 200 (144 / 56) | v1 | 0.713 | 0.813 | 0.722 | 0.661 | 0.668 | 0.353 | 0.220 | 0.203 |
| | v2 frozen | 0.792 | 0.898 | 0.938 | 0.464 | 0.723 | 0.475 | 0.158 | 0.082 |
| | **v2 tuned** | **0.814** | 0.907 | 0.938 | **0.518** | 0.750 | 0.521 | 0.156 | 0.110 |
| Novel, ANI < 0.95 (55 / 23) | v1 | 0.788 | 0.846 | 0.655 | 0.783 | 0.675 | 0.399 | 0.210 | 0.180 |
| | v2 frozen | 0.864 | 0.934 | 0.891 | 0.609 | 0.759 | 0.522 | 0.144 | 0.109 |
| | v2 tuned | 0.892 | 0.953 | 0.945 | 0.609 | 0.798 | 0.612 | 0.133 | 0.114 |
| Close, ANI >= 0.98 (89 / 33) | v1 | 0.662 | 0.797 | 0.764 | 0.576 | 0.658 | 0.322 | 0.226 | 0.229 |
| | v2 frozen | 0.747 | 0.882 | 0.966 | 0.364 | 0.689 | 0.446 | 0.166 | 0.101 |
| | v2 tuned | 0.758 | 0.881 | 0.933 | 0.455 | 0.715 | 0.456 | 0.170 | 0.137 |

95% group-bootstrap AUROC intervals (all 200 only): v1 [0.615, 0.805], v2 frozen [0.713, 0.866], v2 tuned [0.740, 0.883]. These intervals overlap. Paired bootstrap: P(v2 macro-F1 > v1) = 0.98, macro-F1 difference 95% CI [+0.006, +0.155].
Confusion at the operating thresholds, all 200: v1 TP 104, TN 37, FP 19, FN 40; v2 tuned TP 135, TN 29, FP 27, FN 9.

Accuracy of v2 tuned by familiarity band (holdout): VERY_FAMILIAR 0.872 (n=86), FAMILIAR 0.783 (46), UNFAMILIAR 0.821 (39), DISTANT 0.724 (29). By tier: HIGH 0.853 (102), MEDIUM 0.875 (16), LOW 0.768 (82). On the holdout the tiers separate accuracy only modestly (HIGH 0.853 vs LOW 0.768), and the band order does not match the development AUROC order (UNFAMILIAR beats DISTANT). Small groups, no tests were run.

Development AUROC by band (2,352 genomes): VERY_FAMILIAR 0.964 (n=103), FAMILIAR 0.907 (387), DISTANT 0.758 (718), UNFAMILIAR 0.691 (1,144). The two high bands consist almost entirely of known-genus genomes (shares 0.951 and 0.979); the two low bands almost entirely of never-seen genera (shares 0.136 and 0.022 known).

### 7.4 Promotion decision

| Gate | Result |
|---|---|
| P(macro-F1 improves) >= 0.90 | pass (0.98) |
| Macro-F1 gain >= 0.03 | pass (+0.082) |
| MCC gain >= 0.03 | pass (+0.168) |
| **Specificity >= v1 and >= 0.60** | **FAIL: v2 0.518, v1 0.661, minimum 0.60** |
| CKKS agreement 100% and error < 1e-3 | pass (1.09e-05) |
| Sensitivity loss <= 0.05 | pass (v2 sensitivity is 0.215 higher) |
| AUROC loss <= 0.02 | pass |
| Calibrated Brier no worse than raw | pass (0.156 vs 0.169) |
| Calibrated ECE <= 0.12 and no worse than raw | pass (0.110 vs 0.152) |
| Novel-subset macro-F1 not worse than v1 | pass (0.798 vs 0.675) |

Nine gates passed and the specificity must-pass gate failed, so the pre-declared rule returns `NOT_PROMOTED_V1_REMAINS_ACTIVE`. The v2 gain in macro-F1 and MCC comes with higher sensitivity (0.94 vs 0.72) and lower specificity: v2 labels more non-pathogenic genomes as pathogenic (27 of 56 false positives vs 19 of 56 for v1). Nothing was tuned after the result (`tuning_after_result: false`). The specificity shortfall was not rescued by moving the threshold.

## 8. Limitations

1. **Genus predicts the label.** In the taxonomy diagnostic (`outputs/v2_taxonomy_diagnostic.json`) 303 of 405 training clusters are purely non-pathogenic, none are purely pathogenic and 102 are mixed. On calibration-seen, a genus-prior alone gives AUROC 0.877 against the model's 0.907; after removing each cluster's mean score the model's within-cluster AUROC is 0.652 (15 clusters, 410 genomes). On never-seen genera the within-cluster AUROC is 0.495 (calibration-unseen, 9 clusters, 336 genomes) and 0.503 (selection, 16 clusters, 493 genomes), which is chance. The model's discrimination on new genera is between-genus signal, not discrimination of pathogens from non-pathogens within a genus. Within-cluster results use only clusters that contain both labels and are small.
2. **Never-seen genera are near chance in the cleanest subsets.** Development AUROC on never-seen genera is 0.644 (frozen) and 0.733 (tuned) on the selection set, and 0.635 (frozen) and 0.662 (tuned) on calibration-unseen, and the learning curve shows no gain from more data on those sets (frozen head, calibration-unseen: 0.743 at 700 genomes, 0.652 at 1,400, 0.682 at 2,800, 0.650 at 5,600; known genera rise from 0.866 to 0.922).
3. **Small negative class.** The holdout has 56 non-pathogenic genomes (23 in the novel subset, 33 in the close subset). Specificity estimates have wide uncertainty, and the failing gate rests on 29 of 56 true negatives.
4. **Holdout composition.** 122 of 200 genomes have a development neighbour at ANI >= 0.98, and 189 groups across 84 genera make the cohort smaller than 200 independent samples. Subset AUROCs have no bootstrap intervals in the result file.
5. **Confidence tier is exploratory.** The 15% cap was chosen after the pre-declared 10% cap found no valid policy. The policy and tiers were fitted on development calibration data only.
6. **Bootstrap uncertainty is head-only.** The 20 heads share one embedding and one adapter.
7. **Label proxy.** The target is the PathogenFinder2 operational label, not disease outcome. Opportunistic pathogens, host context and label noise are inherited.
8. **Sampling.** 64 windows of about 2,000 bases cover a few percent of a typical genome.
9. **Model selection optimism.** One of three variants and one of several epochs was chosen on the 1,200-genome selection set. The second seed of A ended with a different best epoch. Selection-set numbers are therefore optimistic.
10. **Calibration size.** Calibration used 1,152 genomes (600 + 552), not the 1,200 planned in the protocol.
11. **No external cohort.** BacSPaD was not used. The sealed holdout is a later-metadata file from the same source (PathogenFinder2), not an independent study.
12. **CKKS covers the linear head only** and is not a malicious-server defence.

## 9. Ethical and safety notes

- Results can be wrong in both directions. A false "unlikely" must not reassure anyone and a false "likely" must not trigger action on its own. `NO_RESULT` and `UNCERTAIN` are not negative results.
- Do not use the output for diagnosis, patient management, clinical release, biosecurity screening decisions or regulatory submissions.
- The genomes are public NCBI assemblies; no human data are used. Uploaded FASTA is not persisted by default, and raw sequence is kept out of logs.
- NCBI and PathogenFinder2 terms govern redistribution of the underlying genomes and labels. The Apache-2.0 licence on the PathogenFinder2 repository does not clear every underlying record.
- AB5 and T3SS evidence packs are annotation-evidence demonstrations for pinned assemblies. They are not pathogen labels.

## 10. Reproducibility

Hashes (SHA-256, copied from the receipts):

| Artifact | SHA-256 |
|---|---|
| `configs/capstone_training_v2.json` | `406a4b4223e5f542f3a56dd1ba8ed1721815a8160d1aca8b2192936f19d17800` (training receipts and holdout result; the roles and seal receipts record `c29f964a8f62948882d7cf176969934bd8bc6f49a5a69800d36f0fe9beb715e1`, an earlier config) |
| `bacterial_v2_roles.csv` | `b38989161fbdb20cc81727e54d33606870b7246601365919bab1ba963e5e5c18` |
| `bacterial_v2_groups.csv` | `e2186d5fa299333fd5c34030ae5d00b75f7914b7fd4202247df52f2397f62ce5` |
| `bacterial_v2_promotion_cohort_SEALED.csv` | `a9f8e512bc9d22eaabd55c004d933fc6e0d5575a8e9886605d2c6875359ed90f` |
| `bacterial_v2_dev_candidates.csv` | `729a655d63e26a7abc0b385aac0074b9cfd24572c78f25cbcadb6bd645c286d3` |
| `bacterial_v2_promotion_pool.csv` / `_ext1.csv` | `2c44a3abeb572e0ce65b2ef78049bba24c3d2ef267b3059bcf4f2ffc45d8fbbc` / `1ca76bccdbd0b42821d18ba7b78a4c4f4debbb8d5b9b2d88c0ede5bcb67f7a06` |
| `outputs/v2_release/release_manifest.json` | `13a73225540660fef698b534c37795e9df40d4899b2f5b06f5ee0170a6bfcff0` (as recorded in the holdout result) |
| `adapter.pt` | `98427cfb09f9d045fc7842889df4bcecc0256fdf278619b6d3f97477408e1df6` |
| `primary_head.npz` | `0e0a4b1e59c1f6ff8743c2e04c72451fdf0c8642c678e7be2a2287eee182f7b1` |
| `bootstrap_heads.npz` | `9a4457c2da2b979eb28b0442ec90e9ee2977eca610c201b0c4342df7e4c1c8a7` |
| `calibrator.json` | `f45002492bf0fcac0f512ba8a7ef73ff73c3746ccdb32fe22ce37ea1ebef3bf0` |
| `familiarity_index.npz` | `56a69713611d0527f47ef8540c37f059eec1327a60a6b7299c2dc956bd77efc7` |
| `selective_policy_exploratory15.json` | `d6f6b4aeacc7167acd0b4c99e2f929c11c229fc68b414f847f5d7260a600895a` |
| `selective_policy.json` (all-abstain) | `8f1f6ca43074cb4e0646182107c3f1578e42f5d0880512c2ff1558319b78bd60` |
| CKKS head bundle (21 heads) | `c4518a0502d8a475d5ca00608f5fb724dabc54aa2c9bed653be7945f8993d307` |

Environment recorded in `data/reports/v2/lora_selfcheck.json`: torch 2.14.1+cu132, NVIDIA GeForce RTX 5080 Laptop GPU, Python 3.11 venv `.venv`. The merged adapter agrees with the wrapped adapter to 4.5e-06 (max abs difference) and bf16 vs fp32 embeddings have mean cosine 0.99984.

Pipeline order (scripts under `tools/`; arguments are in each script, not re-verified here): `data/v2_convert_ncbi_metadata.py`, `data/v2_select_candidates.py`, `data/v2_acquire.py`, `data/v2_sketch.py`, `data/v2_group.py`, `data/v2_assign_roles.py`, `data/v2_seal_promotion.py`, `training/v2_embed.py`, `training/v2_fit_heads.py`, `training/v2_kmer.py`, `training/v2_train_lora.py`, `training/v2_choose_variant.py`, `training/v2_build_release.py`, `training/v2_finalize_release.py`, `training/v2_dev_table.py`, `training/v2_v1_compare_dev.py`, `training/v2_learning_curve.py`, `training/v2_taxonomy_diagnostic.py`, `training/v2_familiarity.py`, then the overwrite-protected `training/v2_sealed_holdout.py` (do not re-run; the result file exists).

Use the release:

```powershell
$env:PYTHONPATH = "$PWD\src"
& .\.venv\Scripts\python.exe -m helixguard.cli analyze --release v2 --fasta record.fna --metadata metadata.json --out output
& .\.venv\Scripts\python.exe -m helixguard.cli verify-report output\report.json
```

Figures: `docs/make_v2_figures.py`, `docs/make_v2_architecture_svg.py`. Evidence manifest: `docs/build_v2_manifest.py`.
