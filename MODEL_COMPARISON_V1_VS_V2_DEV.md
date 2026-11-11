# v1 vs v2 on the same development genomes (genomes v1 never saw)

v1 uses its own 16-window features, normalization, head and 0.6 threshold (uncalibrated). v2 uses 64 windows with its calibrated operating threshold. AUROC intervals are 95% biological-group bootstrap. The sealed holdout is not used.

## selection (n=1142, pathogenic 628, non-pathogenic 514)

| Model | AUROC [95% CI] | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| v1 | 0.721 [0.626, 0.796] | 0.674 | 0.654 | 0.698 | 0.674 | 0.351 |
| v2 frozen | 0.639 [0.567, 0.706] | 0.609 | 0.596 | 0.625 | 0.608 | 0.219 |
| v2 tuned | 0.727 [0.633, 0.811] | 0.635 | 0.545 | 0.745 | 0.634 | 0.293 |

v2 tuned minus v1 AUROC: +0.006 (95% CI -0.071 to +0.083); v2 better in 60% of bootstrap resamples.

## calibration_unseen (n=541, pathogenic 254, non-pathogenic 287)

| Model | AUROC [95% CI] | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| v1 | 0.749 [0.687, 0.801] | 0.682 | 0.571 | 0.780 | 0.675 | 0.360 |
| v2 frozen | 0.630 [0.546, 0.726] | 0.654 | 0.823 | 0.505 | 0.649 | 0.343 |
| v2 tuned | 0.656 [0.561, 0.733] | 0.664 | 0.823 | 0.523 | 0.660 | 0.359 |

v2 tuned minus v1 AUROC: -0.093 (95% CI -0.165 to -0.013); v2 better in 1% of bootstrap resamples.

## calibration_seen (n=572, pathogenic 434, non-pathogenic 138)

| Model | AUROC [95% CI] | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| v1 | 0.792 [0.715, 0.852] | 0.760 | 0.765 | 0.746 | 0.715 | 0.456 |
| v2 frozen | 0.929 [0.881, 0.956] | 0.879 | 0.975 | 0.580 | 0.812 | 0.648 |
| v2 tuned | 0.912 [0.850, 0.952] | 0.881 | 0.959 | 0.638 | 0.823 | 0.657 |

v2 tuned minus v1 AUROC: +0.120 (95% CI +0.075 to +0.179); v2 better in 100% of bootstrap resamples.

