# HelixGuard capstone final results

**Experiment:** `helixguard-capstone-frozen-representations-v1`  
**Status:** `FINAL_TEST_EVALUATION_COMPLETE`  
**Evaluation time:** 2026-11-08T03:27:46Z  
**Post-test tuning:** prohibited

## Dataset

The source PathogenFinder2 manifest contains 1,000 bacterial assemblies. All
source accessions received a final disposition: 933 exact assemblies passed
archive and FASTA validation and 67 exact source versions were excluded because
NCBI marks them suppressed. No replacement accession was substituted and no
exact normalized-sequence duplicate was found.

| Split | Total | Pathogenic | No Pathogenic |
|---|---:|---:|---:|
| Train | 554 | 434 | 120 |
| Validation | 191 | 150 | 41 |
| Held-out test | 188 | 147 | 41 |

Original manifest SHA-256: `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`  
Acquisition receipt SHA-256: `1bb75ab8741a68d6777a09432e49aecd7f54fba7710434a73f1b7493927a15e9`  
Frozen experiment manifest SHA-256: `15a1b8fae036b351c7f8172e7c48ef22446a44cde914775171c902fe7a6625db`

## Frozen methodology

- DNABERT-S revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`, frozen; 16 deterministic windows per assembly, 2,000 target bases per window, masked token mean followed by equal window mean; 768 dimensions.
- Canonical reverse-complement 6-mer whole-assembly frequencies; 2,080 dimensions.
- Logistic heads trained on 554 records with balanced loss and train-only standardization.
- L2 and decision threshold selected once on the 191-record validation split by macro-F1.
- The 188-record test split was evaluated once after weights and thresholds were frozen.
- Confidence intervals are 1,000 stratified bootstrap replicates at 95% confidence.

## Held-out test results

| Metric | DNABERT-S + logistic | Canonical 6-mer + logistic |
|---|---:|---:|
| Accuracy | 0.8723 | 0.8670 |
| Macro-F1 | 0.8247 | 0.8067 |
| MCC | 0.6548 | 0.6136 |
| AUROC | 0.8978 | 0.8349 |
| AUPRC | 0.9632 | 0.8936 |
| Precision | 0.9424 | 0.9178 |
| Sensitivity / recall | 0.8912 | 0.9116 |
| Specificity | 0.8049 | 0.7073 |
| Brier score (lower is better) | 0.0937 | 0.1229 |
| 10-bin ECE (lower is better) | 0.0665 | 0.1285 |

## Validation versus test discrepancy

| DNABERT-S metric | Validation | Held-out test |
|---|---:|---:|
| Accuracy | 0.5340 | 0.8723 |
| Macro-F1 | 0.5222 | 0.8247 |
| MCC | 0.2702 | 0.6548 |
| AUROC | 0.7379 | 0.8978 |
| AUPRC | 0.8786 | 0.9632 |
| Sensitivity | 0.4400 | 0.8912 |
| Specificity | 0.8780 | 0.8049 |

The selected validation macro-F1 in the frozen receipt is **0.5222** (L2 0.01,
threshold 0.6; 95% bootstrap interval 0.4581–0.5832). Several nearby candidates
are approximately 0.50–0.51, which can explain a rounded or candidate-level
report of about 0.508, but 0.5222 is the selected recorded result. The large
validation/test difference is a limitation, not evidence that the test score is
the generally expected performance.

DNABERT-S confusion matrix: TP 131, TN 33, FP 8, FN 16. Its macro-F1
95% bootstrap interval is 0.7603–0.8861. The threshold frozen from validation
was 0.6.

The 6-mer confusion matrix is TP 134, TN 29, FP 12, FN 13. Its macro-F1
95% bootstrap interval is 0.7403–0.8749. The threshold frozen from validation
was 0.3.

Training receipt SHA-256: `494fe64b37c980fda0d5e130a4fcbfa72579b79b08c06a796052337909fad640`  
Test-prediction SHA-256: `605c47a14f2ea485d586f9261a56ce73f17f409985638d39a0fef77916b3673a`

Fitted-head CKKS integration: `FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED`.
It used one validation representation, not a test record; CKKS/plaintext logit
absolute error was `2.34e-6`, and the evaluation server had no secret key.

## Interpretation

Both frozen models generalize to the held-out source partition. DNABERT-S has
the stronger discrimination, calibration and negative-class specificity; the
6-mer model provides a simpler, interpretable competitive baseline. The weak
DNABERT thresholded validation result and its stronger held-out result are both
reported; the test result was not used to retune the model.

The DNABERT positive-score distribution shifts materially between validation
and test (median 0.30 versus 0.91). This is consistent with a visible taxonomic
composition shift in the original source partitions: 74/150 validation
positives are *Helicobacter*, whereas 80/147 test positives are *Escherichia*.
The training positives are led by *Klebsiella* (77) and *Streptococcus* (73).
This observation is a post-evaluation diagnostic, not a basis for changing the
model. It makes the homology/taxonomy limitation especially important and means
the held-out score should not be presented as an estimate for arbitrary future
species mixtures.

## Claim boundary

These results support a capstone-level research claim about bacterial
pathogenic-capacity classification under the PathogenFinder2 label definition
and this source cohort. They do not establish clinical safety, organism-level
causality, pathogenicity in every host context, sequence-homology-independent
generalization or external-cohort validity. The frozen split, artifact hashes,
one-time evaluation receipt and prohibition on post-test tuning are retained as
scientific reproducibility safeguards.

