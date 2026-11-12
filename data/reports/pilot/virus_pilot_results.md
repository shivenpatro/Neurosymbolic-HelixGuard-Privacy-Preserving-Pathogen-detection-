# virus pilot results (EXPLORATORY, not part of the app or any release)

Minimum clean bases per genome: 2000 (primary (threshold fixed in advance)).
384 genomes (155 positive / 229 negative), 79 groups. Frozen DNABERT-S, mean-pooled over up to 64 windows, class-balanced ridge linear head (decision threshold 0). Cross-validated; no sealed holdout.

## dnabert_s

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 384 | 0.590 [0.516, 0.661] | 0.54 | 0.55 | 0.54 | 0.09 |
| all, random folds | 384 | 0.701 [0.624, 0.765] | 0.72 | 0.55 | 0.62 | 0.27 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 307 | 0.547 [0.472, 0.606] | 0.54 | 0.49 | 0.51 | 0.03 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 307 | 0.635 [0.539, 0.709] | 0.72 | 0.44 | 0.57 | 0.17 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 232 | 0.676 [0.567, 0.767] | 0.54 | 0.68 | 0.57 | 0.20 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 232 | 0.833 [0.746, 0.895] | 0.72 | 0.78 | 0.73 | 0.48 |

## kmer4_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 384 | 0.649 [0.588, 0.709] | 0.52 | 0.63 | 0.58 | 0.15 |
| all, random folds | 384 | 0.738 [0.668, 0.795] | 0.72 | 0.64 | 0.67 | 0.36 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 307 | 0.574 [0.500, 0.642] | 0.52 | 0.55 | 0.54 | 0.08 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 307 | 0.667 [0.594, 0.737] | 0.72 | 0.53 | 0.62 | 0.25 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 232 | 0.797 [0.714, 0.871] | 0.52 | 0.79 | 0.61 | 0.30 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 232 | 0.876 [0.796, 0.932] | 0.72 | 0.87 | 0.76 | 0.56 |

## gc_only_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen family | 384 | 0.530 [0.440, 0.619] | 0.55 | 0.48 | 0.51 | 0.04 |
| all, random folds | 384 | 0.546 [0.455, 0.631] | 0.55 | 0.48 | 0.51 | 0.03 |
| human_vs_hard_negatives(vertebrate hosts), unseen family | 307 | 0.562 [0.479, 0.638] | 0.55 | 0.55 | 0.55 | 0.11 |
| human_vs_hard_negatives(vertebrate hosts), random folds | 307 | 0.576 [0.490, 0.648] | 0.55 | 0.55 | 0.55 | 0.10 |
| human_vs_easy_negatives(non-vertebrate hosts), unseen family | 232 | 0.468 [0.341, 0.604] | 0.55 | 0.35 | 0.45 | -0.09 |
| human_vs_easy_negatives(non-vertebrate hosts), random folds | 232 | 0.486 [0.356, 0.624] | 0.55 | 0.35 | 0.45 | -0.09 |

Label-permutation null (unseen-group AUROC with labels shuffled across groups): mean 0.493, 95th percentile 0.610, 20 runs.
