# HelixGuard expedited capstone experiment protocol v1

**Frozen:** 8 November 2026, before development-feature generation or validation-result inspection.  
**Training configuration:** `configs/capstone_training_v1.json`  
**Training configuration SHA-256:** `119a66915a0f38579dbe06c5a56bd6728562a6cc13433ce164af7f6e60ff21ea`

## Academic scope

The project owner requested dataset completion, technical checking and capstone-level model training on 8 November 2026. This protocol freezes the academic experiment design and reporting boundary; it is not a clinical or production validation protocol.

The experiment is a research-prototype evaluation of the PathogenFinder2 source label for bacterial pathogenic capacity in the human context. It is not universal pathogen detection, clinical diagnosis or proof of pathogenicity.

## Population

- Preserve the original 1,000-record manifest and its 600 training / 200 validation / 200 test assignment.
- Exclude exact accessions that NCBI marks suppressed or that are unavailable at both their exact recorded RefSeq and paired GenBank paths. Do not substitute current versions.
- Retain all successfully acquired records in their original split.
- Use source labels exactly as released; do not relabel from taxonomy, VFDB, CARD or model output.
- Fit and select using training and validation only. Partition 5 remains untouched until the model, threshold and evaluation code are frozen.

## Representations and comparisons

1. Canonical reverse-complement 6-mer whole-assembly frequencies.
2. Frozen DNABERT-S revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`.
3. Sixteen deterministic windows per record where available, target 2,000 A/C/G/T bases, maximum 512 tokens including special tokens.
4. Masked mean pooling over non-special tokens, followed by equal mean pooling across record windows.
5. Regularized logistic heads for both representations using the same record identities and source labels.

## Predeclared selection and reporting

- Primary development selection metric: validation macro-F1.
- Tie-break order: AUROC, lower L2, then lower threshold, as implemented in the frozen runner.
- Report confusion matrix, accuracy, sensitivity/recall, specificity, precision, macro-F1, MCC, AUROC, AUPRC, Brier score and 10-bin ECE.
- Report 95% stratified bootstrap intervals using 1,000 resamples.
- Compare DNABERT-S against the k-mer baseline on the identical population.
- Do not describe validation metrics as final generalization performance.

## Final evaluation boundary

After the development configuration and artifacts are frozen, execute one test evaluation on the available original partition-5 records. Do not tune hyperparameters, threshold, pooling or exclusions after inspecting those results. Any later change creates a new experiment version and invalidates the one-time final-evaluation claim.

## Known limitations frozen in advance

- PathogenFinder2 source labels are operational research labels and remain context-dependent.
- NCBI-suppressed exact assemblies reduce the original population and may introduce availability bias.
- Official SpanSeq partitions are retained, but independent sequence-homology clustering is not yet established.
- Sixteen windows provide reproducible sparse genome coverage; they do not encode every locus.
- The evidence PDA remains generic unless a separately sourced biological rule pack is completed.
- CKKS protects the representation only within the documented honest-but-curious linear-head boundary.
