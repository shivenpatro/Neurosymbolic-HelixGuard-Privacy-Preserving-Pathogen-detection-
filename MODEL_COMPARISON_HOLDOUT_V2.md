# Sealed holdout: v1 vs v2 (one-time evaluation)

Decision: **NOT_PROMOTED_V1_REMAINS_ACTIVE**

Sealed list hash matched its receipt; release artifacts matched the release manifest; nothing was tuned after seeing results. v1 uses its own 16-window features, head and 0.6 threshold; v2a/v2 use 64 windows and their calibrated operating thresholds.

## all_200 (n=200, pathogenic 144, non-pathogenic 56)

| Model | AUROC | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier | ECE |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 0.713 | 0.813 | 0.705 | 0.722 | 0.661 | 0.668 | 0.353 | 0.220 | 0.203 |
| v2a | 0.792 | 0.898 | 0.805 | 0.938 | 0.464 | 0.723 | 0.475 | 0.158 | 0.082 |
| v2 | 0.814 | 0.907 | 0.820 | 0.938 | 0.518 | 0.750 | 0.521 | 0.156 | 0.110 |

## novel_ani_lt_0.95 (n=78, pathogenic 55, non-pathogenic 23)

| Model | AUROC | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier | ECE |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 0.788 | 0.846 | 0.692 | 0.655 | 0.783 | 0.675 | 0.399 | 0.210 | 0.180 |
| v2a | 0.864 | 0.934 | 0.808 | 0.891 | 0.609 | 0.759 | 0.522 | 0.144 | 0.109 |
| v2 | 0.892 | 0.953 | 0.846 | 0.945 | 0.609 | 0.798 | 0.612 | 0.133 | 0.114 |

## close_ani_ge_0.98 (n=122, pathogenic 89, non-pathogenic 33)

| Model | AUROC | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier | ECE |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 0.662 | 0.797 | 0.713 | 0.764 | 0.576 | 0.658 | 0.322 | 0.226 | 0.229 |
| v2a | 0.747 | 0.882 | 0.803 | 0.966 | 0.364 | 0.689 | 0.446 | 0.166 | 0.101 |
| v2 | 0.758 | 0.881 | 0.803 | 0.933 | 0.455 | 0.715 | 0.456 | 0.170 | 0.137 |

## Gates

| Gate | Passed |
|---|---|
| must: paired_p_macro_f1_improves_ge_0.90 | True |
| must: macro_f1_gain_ge_0.03 | True |
| must: mcc_gain_ge_0.03 | True |
| must: specificity_ge_v1_and_ge_0.60 | False |
| must: ckks_agreement_100pct_and_error_lt_1e-3 | True |
| guard: sensitivity_loss_le_0.05 | True |
| guard: auroc_loss_le_0.02 | True |
| guard: calibrated_brier_not_worse_than_raw | True |
| guard: calibrated_ece_le_0.12_and_not_worse_than_raw | True |
| guard: novel_subset_macro_f1_not_worse_than_v1 | True |

Paired group bootstrap: P(v2 macro-F1 > v1) = 0.98; macro-F1 difference 95% CI [+0.006, +0.155].

CKKS: 200 genomes, max |logit error| 1.09e-05, all 21-head decisions agree: True, server secret key present: False.

## Accuracy by familiarity band and confidence tier (v2, operating threshold)

| Group | n | Accuracy |
|---|---|---|
| band DISTANT | 29 | 0.724 |
| band FAMILIAR | 46 | 0.783 |
| band UNFAMILIAR | 39 | 0.821 |
| band VERY_FAMILIAR | 86 | 0.872 |
| tier HIGH | 102 | 0.853 |
| tier LOW | 82 | 0.768 |
| tier MEDIUM | 16 | 0.875 |
