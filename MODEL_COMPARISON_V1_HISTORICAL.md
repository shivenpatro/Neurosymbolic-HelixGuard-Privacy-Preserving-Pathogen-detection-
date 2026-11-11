# v1 (capstone) historical results, copied from `data/reports/CAPSTONE_FINAL_RESULTS.md` and the README

These were measured on DIFFERENT test sets from the v2 development tables, so they are not directly comparable. The like-for-like v1 versus v2 comparison is the sealed 200-genome holdout (run once; see `MODEL_COMPARISON_HOLDOUT_V2.md`).

| v1 model and set | n | AUROC | AUPRC | Accuracy | Sensitivity | Specificity | Macro-F1 | MCC | Brier | ECE |
|---|---|---|---|---|---|---|---|---|---|---|
| DNABERT-S + logistic, original held-out test (partition 5; one-time) | 188 | 0.898 | 0.963 | 0.872 | 0.891 | 0.805 | 0.825 | 0.655 | 0.094 | 0.067 |
| 6-mer + logistic, original held-out test | 188 | 0.835 | 0.894 | 0.867 | 0.912 | 0.707 | 0.807 | 0.614 | 0.123 | 0.129 |
| DNABERT-S + logistic, original validation (genus-shifted) | 191 | 0.738 | 0.879 | 0.534 | 0.440 | 0.878 | 0.522 | 0.270 | n/a | n/a |
| DNABERT-S + logistic, temporal 200 (overlap-reduced) | 200 | 0.747 | 0.884 | 0.830 | 0.929 | 0.500 | 0.734 | 0.480 | n/a | n/a |

v1 training data: 554 genomes, 16 windows per genome, frozen DNABERT-S (117,068,544 parameters), 769-coefficient head.
