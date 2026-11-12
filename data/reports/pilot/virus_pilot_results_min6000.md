# virus pilot results (EXPLORATORY, not part of the app or any release)

Minimum clean bases per genome: 6000 (sensitivity).
286 genomes (128 positive / 158 negative), 60 groups. Frozen DNABERT-S, mean-pooled over up to 64 windows, class-balanced ridge linear head (decision threshold 0). Cross-validated; no sealed holdout.

## dnabert_s

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 286 | 0.541 [0.467, 0.617] | 0.43 | 0.58 | 0.51 | 0.01 |
| all, random folds | 286 | 0.680 [0.586, 0.767] | 0.63 | 0.56 | 0.59 | 0.19 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 239 | 0.507 [0.433, 0.575] | 0.43 | 0.54 | 0.48 | -0.03 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 239 | 0.634 [0.532, 0.729] | 0.63 | 0.51 | 0.57 | 0.15 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 175 | 0.621 [0.486, 0.753] | 0.43 | 0.68 | 0.49 | 0.10 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 175 | 0.790 [0.689, 0.881] | 0.63 | 0.66 | 0.61 | 0.26 |

## kmer4_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 286 | 0.609 [0.541, 0.680] | 0.49 | 0.65 | 0.57 | 0.14 |
| all, random folds | 286 | 0.724 [0.643, 0.798] | 0.71 | 0.66 | 0.68 | 0.37 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 239 | 0.563 [0.475, 0.634] | 0.49 | 0.59 | 0.54 | 0.08 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 239 | 0.682 [0.589, 0.766] | 0.71 | 0.60 | 0.66 | 0.32 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 175 | 0.716 [0.598, 0.827] | 0.49 | 0.79 | 0.56 | 0.25 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 175 | 0.824 [0.720, 0.903] | 0.71 | 0.81 | 0.71 | 0.47 |

## gc_only_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 286 | 0.384 [0.297, 0.466] | 0.44 | 0.43 | 0.43 | -0.13 |
| all, random folds | 286 | 0.466 [0.370, 0.545] | 0.52 | 0.44 | 0.48 | -0.03 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 239 | 0.439 [0.356, 0.525] | 0.44 | 0.50 | 0.47 | -0.06 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 239 | 0.509 [0.420, 0.598] | 0.52 | 0.50 | 0.51 | 0.03 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 175 | 0.255 [0.151, 0.399] | 0.44 | 0.26 | 0.35 | -0.27 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 175 | 0.366 [0.252, 0.502] | 0.52 | 0.30 | 0.41 | -0.16 |

Label-permutation null (unseen-group AUROC with labels shuffled across groups): mean 0.474, 95th percentile 0.609, 20 runs.
