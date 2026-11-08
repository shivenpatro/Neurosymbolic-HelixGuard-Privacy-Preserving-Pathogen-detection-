# Capstone validation-to-test shift analysis

**Priority:** high  
**Status:** documented; no post-test tuning performed

## What changed across splits

The frozen DNABERT-S head selected on validation achieved macro-F1 0.5222 on
191 validation assemblies and 0.8247 on the 188-record held-out test. This is a
large difference and must be stated in the report and viva. It is not appropriate
to quote only the test score as expected general performance.

Positive-class DNABERT score distributions differ strongly:

| Split | N positive | Mean | Q1 | Median | Q3 |
|---|---:|---:|---:|---:|---:|
| Validation | 150 | 0.48 | 0.13 | 0.30 | 0.90 |
| Test | 147 | 0.83 | 0.82 | 0.91 | 0.95 |

Negative distributions are more similar: validation median 0.10 and test median
0.21. The recall difference therefore comes mainly from positive assemblies.

## Taxonomic composition evidence

The original PathogenFinder2 partitions are not genus-balanced:

- Training positives: *Klebsiella* 77, *Streptococcus* 73, *Pseudomonas* 33.
- Validation positives: *Helicobacter* 74/150, then *Bacteroides* 11 and *Citrobacter* 8.
- Test positives: *Escherichia* 80/147, then *Enterobacter* 11 and *Streptococcus* 8.

This supports a distribution-shift explanation and also warns that both the
transformer and 6-mer models may exploit genus-associated sequence structure.
Exact duplicates were removed, but homology independence was not established.

## What was checked

- Development and test bundles use identical schemas and frozen feature rules.
- DNABERT and 6-mer populations agree by accession, label and sequence hash.
- Test weights, normalization and thresholds come from the development receipt.
- No exact normalized-sequence duplicate crosses splits.
- The final evaluation refuses overwrite, and no post-test tuning was performed.

No pipeline-alignment defect was found.

## Defensible viva statement

“Our frozen DNABERT head achieved macro-F1 0.522 on validation and 0.825 on the
one-time source test partition. We report both. The source partitions have a
large genus-composition shift—validation positives are dominated by
*Helicobacter*, while test positives are dominated by *Escherichia*. Therefore
the test result is evidence for this partition, not a claim of species-independent
generalization. A future v2 study should use group-aware or species-stratified
splits and a new untouched external test cohort.”

## Next scientifically valid improvement

Because the current test has been opened, model redesign or retuning must be a
new experiment version. Recommended v2 work is grouped cross-validation by
species/BioProject, homology clustering before splitting, calibration inside
development folds, and a newly acquired external test cohort. The current test
must not be recycled as a tuning set.

