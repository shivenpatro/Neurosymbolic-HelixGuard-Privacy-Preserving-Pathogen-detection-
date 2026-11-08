# Neuro-Symbolic HelixGuard

**Research prototype:** privacy-preserving, neuro-symbolic genomic screening architecture  
**Current implementation status:** frozen academic capstone experiment plus a reusable bacteria-only localhost analysis prototype. Model training is unchanged; non-training integration, evidence, privacy and overlap evaluation are versioned separately.

## What is implemented

- **Capstone biological experiment:** 933 exact PathogenFinder2 assemblies were retained after availability checks; the original train/validation/test roles were preserved as 554/191/188. Frozen DNABERT-S embeddings and canonical 6-mer frequencies feed deterministic logistic heads. The one-time held-out test evaluation is complete.
- **Reproducible fitting workflow:** the active capstone runner freezes its configuration, rejects test rows during model selection and writes hash-bound training and evaluation receipts.
- **Reusable bacterial inference:** arbitrary bacterial FASTA can pass through the frozen 16-window DNABERT-S feature protocol, the unchanged 768-weight logistic head and a strict report contract. Every score remains `NOT_CALIBRATED`, has no uncertainty estimate and requires review.
- **Privacy boundary:** TenSEAL CKKS client/server implementation. The trusted client owns the secret key; a separate loopback process evaluates the actual fitted linear head over an encrypted vector and returns an encrypted scalar. A 30-record benchmark and five fresh-key repeats measure fidelity and latency.
- **Evidence layer:** versioned bacterial evidence events plus a full record → region → cluster → mechanism PDA. A pinned NCBI PGAP Salmonella SPI-1 bundle binds 11 exact annotated features to T3SS roles, and the ablation suite distinguishes structural coordinate errors that flat rules miss.
- **Neuro-symbolic reconciliation:** real fitted-model, NCBI evidence, biological PDA and CKKS channels are retained separately. Conflicts and incomplete traces lead to review; missing model output remains `NO_RESULT`; mechanism evidence is never converted into the target label.
- **Application:** localhost-only research prototype with historical read endpoints and one bounded synchronous bacterial analysis endpoint. It accepts FASTA plus optional source-bound GFF3 or AMRFinderPlus TSV evidence, does not persist raw FASTA by default, and produces strict downloadable JSON/Markdown reports.
- **Separation audit:** FracMinHash sketches were generated for all 933 available assemblies. The audit found 12 cross-split pairs at estimated ANI at least 0.95, zero exact sequence duplicates and zero pairs meeting the predeclared high-risk threshold of ANI at least 0.99 plus containment at least 0.90. Splits and model artifacts were not changed.

## Run the integrated synthetic demonstration

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = "$PWD\src"
& .\.venv-ckks\Scripts\python.exe -B .\tools\demo\run_synthetic_vertical_slice.py
```

The command generates:

`data/demo/integrated/synthetic_vertical_slice_receipt.json`

It performs a genuine CKKS computation across separate local processes, then demonstrates the generic provenance PDA and five reconciliation cases. All vector values and head weights are synthetic. This command does not load DNA/FASTA, run DNABERT-S or produce biological predictions.

## Rebuild the real bacterial evidence and vertical slice

The source annotation package is pinned by SHA-256. Rebuild the real PGAP event
bundle and PDA ablation report, then run the fitted-model/CKKS integration:

```powershell
& .\.venv\Scripts\python.exe -B .\tools\evidence\build_bacterial_pda_evidence.py
& .\.venv-ckks\Scripts\python.exe -B .\tools\demo\run_bacterial_vertical_slice.py
```

The second command processes the cached DNABERT-S representation for
`GCF_002242285.1`, evaluates the actual fitted head through CKKS, verifies the
independent NCBI PGAP T3SS hierarchy, and writes a channel-preserving report.
This accession is a training member, so the result demonstrates integration,
not model performance.

## Analyze a bacterial FASTA

```powershell
& .\.venv\Scripts\python.exe -m pip install -e . --no-build-isolation
helixguard analyze --fasta record.fna --metadata metadata.json --out output
helixguard verify-report output\report.json
helixguard demo --case supported
```

The metadata JSON must supply `record_id` and `host_context`; see
`docs/application/CLI_API_GUIDE.md`. Virus and fungus requests remain explicitly
`DISABLED_BY_SCOPE`.

## Run the localhost research prototype

In another PowerShell window:

```powershell
& .\.venv\Scripts\python.exe -B .\src\helixguard\application\server.py --port 4173
```

Open `http://127.0.0.1:4173/`. **Analyze FASTA** runs the same reusable pipeline
as the CLI. The service accepts one synchronous analysis at a time, binds only
to loopback, suppresses raw sequence from logs and persists reports rather than
uploaded FASTA. It is not designed for network exposure or multi-user use.

## Focused verification

```powershell
$env:PYTHONPATH = "$PWD\src"
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\evidence -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\application -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\training -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\biological -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\model_interface -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\analysis -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\privacy -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s .\tests\data -v
node --check .\frontend\app.js
node .\frontend\smoke-check.mjs
```

TenSEAL is pinned in the main `.venv`; the older `.venv-ckks` remains a
historical environment.

## Reproduce the capstone experiment

The frozen dataset snapshot and results are documented in
`data/reports/CAPSTONE_DATASET_SNAPSHOT.md` and
`data/reports/CAPSTONE_FINAL_RESULTS.md`. Large genomes, feature matrices and
runtime outputs remain intentionally ignored by Git.

```powershell
# Development feature generation (never reads the test split)
& .\.venv\Scripts\python.exe -B .\tools\data\build_feature_bundles.py kmer --scope development --k 6
& .\.venv\Scripts\python.exe -B .\tools\data\build_feature_bundles.py dnabert --scope development --windows 16 --target-bases 2000 --batch-size 8

# Frozen fitting and validation selection
& .\.venv\Scripts\python.exe -B .\tools\training\run_capstone_experiment.py

# Test features and the overwrite-protected one-time evaluation
& .\.venv\Scripts\python.exe -B .\tools\data\build_feature_bundles.py kmer --scope test --k 6
& .\.venv\Scripts\python.exe -B .\tools\data\build_feature_bundles.py dnabert --scope test --windows 16 --target-bases 2000 --batch-size 8
& .\.venv\Scripts\python.exe -B .\tools\training\evaluate_capstone_test_once.py
```

## Current experimental boundary

The source cohort contains 1,000 records in the original 600/200/200 design. Exact source versions were resolved for all records: 933 were usable and 67 source versions were suppressed by NCBI and excluded without substitution. No exact normalized-sequence duplicates were found. The frozen available cohort contains 554 train, 191 validation and 188 test assemblies.

The held-out results are: DNABERT-S logistic accuracy 0.872, macro-F1 0.825, MCC 0.655, AUROC 0.898 and AUPRC 0.963; canonical 6-mer logistic accuracy 0.867, macro-F1 0.807, MCC 0.614, AUROC 0.835 and AUPRC 0.894. These are academic capstone results, not clinical or production validation. Sequence-homology risk has now been measured with a frozen FracMinHash audit; it is reduced but not equivalent to independent prospective validation.

DNABERT validation macro-F1 is 0.522, materially below its held-out test
macro-F1 of 0.825. The original partitions have a strong genus-composition
shift; the discrepancy and the prohibition on post-test tuning are documented
in `data/reports/CAPSTONE_VALIDATION_SHIFT_ANALYSIS.md`.

The separately frozen 200-record overlap-reduced temporal cohort produced
accuracy 0.830, macro-F1 0.734, MCC 0.480, AUROC 0.747 and AUPRC 0.884 at the
unchanged 0.6 threshold (TP 143, TN 23, FP 23, FN 11). This lower result is the
more realistic evidence about temporal shift; it was not used for tuning.

This is not a validated clinical pathogen detector or proof of pathogenicity.
The real bacterial vertical slice establishes that the fitted neural head,
encrypted evaluation, source-bound T3SS evidence and mechanism-aware PDA can be
executed together. It does not establish external generalization, production
security, malicious-server correctness or clinical utility.

## Research claim discipline

A defensible current claim is that HelixGuard implements a reproducible
bacterial pathogenic-capacity research experiment over the PathogenFinder2
cohort, including a frozen split, two model families, a one-time held-out
evaluation, encrypted fitted-head scoring, real NCBI-derived mechanism evidence,
hierarchical PDA verification and channel-preserving reconciliation. The PDA
utility claim is narrow: it detects relationship/coordinate errors in the pinned
T3SS case that flat role rules miss. The project does not establish
homology-independent generalization, independent prospective validity,
production security or clinical utility. Calibration, model strengthening,
virus/fungus routes and AB5 remain intentionally outside this release.
