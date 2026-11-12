# fungi pilot results (EXPLORATORY, not part of the app or any release)

52 genomes (24 positive / 28 negative), 42 groups. Frozen DNABERT-S, mean-pooled over up to 64 windows, class-balanced ridge linear head (decision threshold 0). Cross-validated; no sealed holdout.

## dnabert_s

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen genus | 52 | 0.554 [0.355, 0.776] | 0.33 | 0.71 | 0.51 | 0.05 |
| all, random folds | 52 | 0.732 [0.510, 0.878] | 0.62 | 0.75 | 0.69 | 0.38 |

## kmer4_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen genus | 52 | 0.504 [0.311, 0.769] | 0.33 | 0.68 | 0.50 | 0.01 |
| all, random folds | 52 | 0.679 [0.484, 0.850] | 0.58 | 0.75 | 0.67 | 0.34 |

## gc_only_baseline

| Scenario | n | AUROC [95% group bootstrap] | Sens | Spec | Macro-F1 | MCC |
|---|---|---|---|---|---|---|
| all, unseen genus | 52 | 0.588 [0.416, 0.751] | 0.46 | 0.64 | 0.55 | 0.10 |
| all, random folds | 52 | 0.618 [0.423, 0.792] | 0.46 | 0.64 | 0.55 | 0.10 |

Label-permutation null (unseen-group AUROC with labels shuffled across groups): mean 0.454, 95th percentile 0.693, 20 runs.
