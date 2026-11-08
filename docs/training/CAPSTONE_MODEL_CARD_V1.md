# HelixGuard capstone model card v1

## Intended use

Research-only binary classification of bacterial assemblies under the
PathogenFinder2 operational labels “Pathogenic” and “No Pathogenic” in the
human context. The output is pathogenic-capacity evidence for the HelixGuard
research architecture, not a clinical diagnosis or a universal assertion of
pathogenicity.

## Models

1. Frozen DNABERT-S assembly representation (16 deterministic sampled windows,
   768-dimensional mean representation) with a trained logistic head.
2. Canonical whole-assembly 6-mer frequency representation (2,080 dimensions)
   with a trained logistic head, retained as the transparent baseline.

Training used 554 assemblies; hyperparameter and threshold selection used 191
validation assemblies; final evaluation used 188 held-out assemblies exactly
once. The original source split was preserved. Details and metrics are in
`data/reports/CAPSTONE_FINAL_RESULTS.md`.

## Performance summary

On the held-out test split, DNABERT-S logistic achieved 0.872 accuracy, 0.825
macro-F1, 0.655 MCC and 0.898 AUROC. The 6-mer baseline achieved 0.867
accuracy, 0.807 macro-F1, 0.614 MCC and 0.835 AUROC.

DNABERT validation performance was substantially weaker: 0.534 accuracy,
0.522 macro-F1 and 0.738 AUROC. The source-partition genus shift and score
distribution analysis are reported in
`data/reports/CAPSTONE_VALIDATION_SHIFT_ANALYSIS.md`; test results were not used
for post-test tuning.

On the separately frozen 200-record overlap-reduced temporal cohort, the same
DNABERT-S head and 0.6 threshold achieved 0.830 accuracy, 0.734 macro-F1,
0.480 MCC, 0.747 AUROC and 0.884 AUPRC (TP 143, TN 23, FP 23, FN 11). The
candidate manifest was frozen before inference; 14 high-risk near-identical
candidates were excluded without consulting model scores. No model parameter
or threshold was changed after this result.

## Limitations and risks

- Labels inherit the assumptions and errors of PathogenFinder2.
- The class distribution is imbalanced and the negative test class contains 41 records.
- A FracMinHash audit across all 933 assemblies found zero exact duplicate
  groups, 12 cross-split pairs with estimated ANI at least 0.95, and zero pairs
  meeting the predeclared high-risk threshold of estimated ANI at least 0.99
  plus containment at least 0.90. This reduces one leakage concern but does not
  establish biological independence.
- The original partitions have different genus composition. In particular,
  validation positives are dominated by *Helicobacter* and test positives by
  *Escherichia*; the DNABERT score distribution changes substantially between
  those splits.
- A frozen overlap-reduced temporal research cohort was evaluated separately
  without tuning. Its lower performance shows temporal/domain shift. It is not
  an independent prospective or clinical study.
- NCBI-suppressed exact source versions were excluded without substitution.
- Assembly sampling means DNABERT-S does not inspect every base.
- Scores are not calibrated and no uncertainty estimate is available; every
  result requires review. `NO_RESULT` must never be treated as a negative result.

## Privacy and symbolic boundary

The repository contains a fitted-head TenSEAL CKKS boundary that encrypts actual
frozen DNABERT-S assembly representations and evaluates the unchanged head in a
separate loopback process. A 30-record/five-fresh-key benchmark records
fidelity and latency. FASTA, plaintext embeddings and secret keys stay outside
the scorer. This is not production security or malicious-server verification.

The symbolic layer includes a pinned real NCBI PGAP Salmonella T3SS package and
a simple AMR annotation control. PDA completeness validates evidence structure;
it is not converted into the model target, a diagnosis or clinical resistance.

## Project scope

This is an academic capstone research prototype. Dataset hashes, fixed splits,
validation-only model selection and the no-post-test-tuning rule remain in place
to support honest and reproducible reporting.

