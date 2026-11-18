# HelixGuard v2: corrected publication model card

Publication revision, 13 November 2026. This card supersedes the interpretation in `CAPSTONE_MODEL_CARD_V2.md`; that file and the original evidence manifest remain historical records. No weights, thresholds, calibrators, roles or original scores were changed for this revision.

## Intended use and release

Research screening of human-context bacterial pathogenic capacity under PathogenFinder2's operational labels. This does not establish diagnosis, patient risk, clinical resistance or annotation function. The router uses the declared domain. Viral/fungal routes remain disabled; their pilots have different targets.

The original decision remains **`NOT_PROMOTED_V1_REMAINS_ACTIVE`**: specificity 0.518 fails against v1's 0.661 and the minimum 0.60. The CLI defaults to v1. `--release v2` and the v2 web endpoint explicitly select the tuned research option; the web screen uses that endpoint. Availability of this option is not promotion.

## Data, model and selection

There are 7,952 active development records: 5,600 training, 1,200 selection, 552 unseen-genus and 600 seen-genus calibration. Another 1,115 retained records are unused. The separate holdout has 200 records (144 positive/56 negative), spanning 84 genera. See the corrected data sheet for source and grouping limits.

DNABERT-S revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6` has 117,068,544 base parameters. Tuned v2 uses LoRA A (1,327,104 parameters), seed 1, epoch 2, and a joint linear head. Frozen v2 refits a head on unadapted features. v1 uses 554 training assemblies and 16 windows; v2 uses 5,600 and up to 64. The whole v1-to-v2 gain cannot be attributed to LoRA.

Windows target 2,000 clean bases with a 512-token cap. Masked token means and window means give 768 dimensions, standardised using training statistics, not unit-length normalisation. Training/epoch scoring uses 16 windows; final scoring uses 64-window banks. Selection chose variant/epoch; unseen calibration also informed later head choice, and pooled calibration informed calibration/policy. These are development results, not independent tests of all choices. The supplement and frozen receipts specify training, seed variation and protocol amendments.

## Original full holdout: unchanged

Source: `outputs/v2_holdout_RESULT.json`. Frozen v2 is `v2a`; tuned v2 is `v2` in that JSON.

| Metric | v1 | Frozen v2 | Tuned v2 |
|---|---:|---:|---:|
| AUROC [original 95% CI] | 0.713 [0.615,0.805] | 0.792 [0.713,0.866] | 0.814 [0.740,0.883] |
| AUPRC | 0.813 | 0.898 | 0.907 |
| Accuracy | 0.705 | 0.805 | 0.820 |
| Sensitivity | 0.722 | 0.938 | 0.938 |
| Specificity | 0.661 | 0.464 | 0.518 |
| Macro-F1 | 0.668 | 0.723 | 0.750 |
| MCC | 0.353 | 0.475 | 0.521 |
| Brier | 0.220 | 0.158 | 0.156 |
| ECE(10) | 0.203 | 0.082 | 0.110 |
| Operating threshold | 0.60 | 0.40 | 0.35 |
| TP/TN/FP/FN | 104/37/19/40 | 135/26/30/9 | 135/29/27/9 |

Original intervals use 5,000 group-bootstrap draws without class stratification, unlike the written protocol. The paired macro-F1 difference CI is [0.005851,0.155299]; 0.9814 of resamples favour v2. This is a bootstrap fraction, not a posterior probability. Separate AUROC intervals are not a paired difference test.

## Post hoc similarity and familiarity

Missing edges in the original ANI-at-least-0.98 graph were stored as zero. The old 78-record "novel" subset did not establish estimated ANI below 0.95. A second defect credited a shared hash to its first owner. The fixed lookup changes familiarity/tiers, not neural scores or leans.

The corrected audit reference is **all 9,067 retained development records, including unused records**, not training alone. ANI is sketch-estimated, not exact whole-genome alignment ANI.

| Estimated ANI | n (P/N) | v1 AUROC | Frozen v2 | Tuned v2 [95% CI] |
|---|---:|---:|---:|---:|
| Below 0.95 | 52 (33/19) | 0.872 | 0.887 | 0.923 [0.842,0.984] |
| 0.95 to below 0.98 | 30 (25/5) | 0.536 | 0.856 | 0.816 [0.551,1.000] |
| At least 0.98 | 118 (86/32) | 0.652 | 0.735 | 0.750 [0.641,0.859] |

Strata and their later 2,000-resample intervals are descriptive. Differences were not tested. Against training alone counts are 82/30/88. Two holdout records and 312 active development records are near-identical to v1 training under estimated ANI >=0.99 plus containment >=0.90 (previous development count: 150). Hash sealing is not biological independence or external custody. The old subset guard loses confirmatory interpretation; the failed specificity condition remains.

Corrected development familiarity (`outputs/v2_familiarity_evidence_corrected.json`):

| Band | Containment lower bound | n | AUROC |
|---|---:|---:|---:|
| Very familiar | 0.30 | 235 | 0.968 |
| Familiar | 0.05 | 331 | 0.917 |
| Distant | 0.005 | 818 | 0.760 |
| Unfamiliar | 0.0 | 968 | 0.674 |

Cut-offs are unchanged. Corrected holdout counts are 112/25/32/31 with binary-threshold accuracies 0.821/0.920/0.750/0.806: not monotonic. **Old holdout confidence-tier accuracies are withdrawn**, with no new tier evaluation. Audit columns called "original lookup reproduced" used a broader index than the original release and do not faithfully reproduce its bands.

## Generalisation, calibration and uncertainty

Overall tuned development AUROC is 0.733/0.662/0.907 on selection/unseen/seen calibration. A known-genus prior reaches 0.877. Subtracting each selected mixed-label cluster's mean logit and pooling residuals gives 0.652/0.495/0.503 on known/unseen/selection. That diagnostic is neither pure same-cluster pairwise AUROC nor overall unseen-genus performance. Do not equate all unseen-genus performance with chance. The learning curve has three smaller subsamples and one full-size fit; its trend does not show that more data cannot help. No separate result for the 49 absent-genus holdout records is established here.

Temperature is 1.8169; binary threshold 0.35. Three-way cut-offs are 0.205786/0.624840. The strict 10% accepted-error policy was infeasible. The later exploratory 15% policy accepts 730/1,152 calibration cases (0.633681 coverage), with 0.147945 error and maximum disagreement 0.076223. These in-sample choices are not an out-of-sample error guarantee. Twenty bootstrap heads measure head disagreement, excluding encoder, label and distributional uncertainty.

## Privacy and annotation evidence

Only linear scoring is encrypted. Encoding, calibration, familiarity and evidence remain plaintext on the trusted client, which owns the secret key. A separate loopback scorer holds plaintext weights and public/evaluation material. The threat model is honest-but-curious; malicious-server integrity, authenticated transport and endpoint compromise are not addressed.

TenSEAL 0.3.18 uses CKKS degree 8,192, modulus [60,40,40,60], scale 2^40. Holdout max logit error is 1.09e-5. The agreement flag checks signs at zero, not every calibrated cut-off. Five-record development means are 390.093 ms encrypted compute and 1.753 s scorer wall time. A full example took about 11.4 s on an RTX 5080 Laptop GPU; the scopes differ.

The verifier detects all 144 controlled annotation-event corruptions with no flags on 12 benign rewrites over three bundles. Comparators omit checks and cases target implemented rules. This is software fault injection, not formal soundness, general PDA superiority or independent biological validation. Uploaded annotations are not authenticated against FASTA sequence identity. Completeness does not prove function or pathogenicity. Review routing never changes the probability/lean.

## Publication and preservation

The main manuscript has five source-generated tables; the separate supplement holds development details, LoRA epochs and exploratory permutation diagnostics. `tools/paper/finalize_paper.py check` verifies table consistency and 220 protected hashes. The finalisation manifest is additive; the original evidence manifest remains historical. Large ignored sequence/weight caches need separate access. Mock authors are retained at the owner's request.
