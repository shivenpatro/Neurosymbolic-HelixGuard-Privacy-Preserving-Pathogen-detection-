# Pilot permutation null, post-hoc correction

Global label permutation within each analysed subset, preserving total class counts, with the leave-one-clade-out pipeline repeated. Replaces the defective per-clade random-label null. Saved analyses use **100 or 200 Monte Carlo draws**, as recorded per row in the unchanged JSON: both fungi rows and the full 2,000-base DNABERT-S row use 200; all other rows use 100.

These are exploratory, unadjusted diagnostics under a global label-exchangeability assumption. Clade dependence can make unrestricted shuffling unsuitable for other hypotheses; holding out clades does not establish exchangeability. They are not exact clade-aware significance tests. A non-small p-value does not prove absence of signal, and a higher baseline point estimate does not identify the language model's signal mechanism.

| Run | Subset | Features | n | AUROC | 95% CI | Null p95 | p |
|---|---|---|---|---|---|---|---|
| fungi_all | all | dnabert_s | 52 | 0.554 | 0.355-0.776 | 0.672 | 0.343 |
| fungi_all | all | kmer4_baseline | 52 | 0.504 | 0.311-0.769 | 0.669 | 0.517 |
| virus_ge2000_primary | all | dnabert_s | 384 | 0.590 | 0.516-0.661 | 0.562 | 0.015 |
| virus_ge2000_primary | all | kmer4_baseline | 384 | 0.649 | 0.588-0.709 | 0.546 | 0.010 |
| virus_ge2000_primary | human_vs_vertebrate_negatives | dnabert_s | 307 | 0.554 | 0.487-0.619 | 0.566 | 0.099 |
| virus_ge2000_primary | human_vs_vertebrate_negatives | kmer4_baseline | 307 | 0.559 | 0.491-0.626 | 0.564 | 0.089 |
| virus_ge6000_sensitivity | all | dnabert_s | 286 | 0.541 | 0.467-0.617 | 0.580 | 0.218 |
| virus_ge6000_sensitivity | all | kmer4_baseline | 286 | 0.609 | 0.541-0.680 | 0.577 | 0.020 |
| virus_ge6000_sensitivity | human_vs_vertebrate_negatives | dnabert_s | 239 | 0.521 | 0.458-0.588 | 0.586 | 0.356 |
| virus_ge6000_sensitivity | human_vs_vertebrate_negatives | kmer4_baseline | 239 | 0.567 | 0.487-0.633 | 0.573 | 0.129 |
