# Neuro-Symbolic HelixGuard

**Research prototype:** privacy-preserving, neuro-symbolic genomic screening architecture  
HelixGuard is a localhost research console with live bacterial screening and saved results for exploratory virus and fungi studies. The [corrected model card](docs/training/CAPSTONE_MODEL_CARD_V2_CORRECTED.md) and [data sheet](docs/data/V2_DATA_SHEET_CORRECTED.md) explain the frozen experiments and later audits.

## What is implemented

- **Capstone biological experiment:** 933 exact PathogenFinder2 assemblies were retained after availability checks; the original train/validation/test roles were preserved as 554/191/188. Frozen DNABERT-S embeddings and canonical 6-mer frequencies feed deterministic logistic heads. The one-time held-out test evaluation is complete.
- **Reproducible fitting workflow:** the active capstone runner freezes its configuration, rejects test rows during model selection and writes hash-bound training and evaluation receipts.
- **Reusable bacterial inference:** arbitrary bacterial FASTA can pass through the frozen 16-window DNABERT-S feature protocol, the unchanged 768-weight logistic head and a strict report contract. On the default v1 path every score remains `NOT_CALIBRATED`, has no uncertainty estimate and requires review (the optional v2 path adds calibration and head-bootstrap disagreement; see the v2 section below).
- **Privacy boundary:** TenSEAL CKKS client/server implementation. The trusted client owns the secret key; a separate loopback process evaluates the actual fitted linear head over an encrypted vector and returns an encrypted scalar. A 30-record benchmark and five fresh-key repeats measure fidelity and latency.
- **Evidence layer:** versioned bacterial evidence events plus a full record → region → cluster → mechanism PDA. A pinned NCBI PGAP Salmonella SPI-1 bundle binds 11 exact annotated features to T3SS roles, and the ablation suite distinguishes structural coordinate errors that flat rules miss.
- **Neuro-symbolic reconciliation:** real fitted-model, NCBI evidence, biological PDA and CKKS channels are retained separately. Conflicts and incomplete traces lead to review; missing model output remains `NO_RESULT`; mechanism evidence is never converted into the target label.
- **Application:** three domain workspaces. Bacteria accepts FASTA and optional GFF3 or AMRFinderPlus TSV evidence, runs one analysis at a time, and exports validated JSON and Markdown. Viruses and Fungi display aggregate metrics and intervals from the saved pilot receipt.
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

Open `http://127.0.0.1:4173/`. **Bacteria** runs the v2 research pipeline also available through `helixguard analyze --release v2`. It requires the separately retained model and release artifacts. **Viruses** and **Fungi** read saved cohort results and can be viewed without loading the encoder. The localhost service processes one analysis at a time and saves validated reports. Raw FASTA stays in memory during processing and is excluded from logs.

## Capstone deliverables

- [Final CAP4001 presentation](output/presentations/helixguard_capstone_20Nov2026_CAP4001.pptx).
- [Submitted six-page paper](output/pdf/capstone_final_version.pdf) and [LaTeX source](output/pdf/capstone_final_version/paper/main.tex).
- [Five-table research manuscript](paper/helixguard_ieee.pdf) and [companion supplement](paper/helixguard_supplement.pdf). These preserve the fuller experimental record, including the verifier ablation table.
- [Deliverables and evidence index](docs/V2_DELIVERABLES_INDEX.md) for the exact filenames, model artifacts and corrected evaluation sources.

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
production security or clinical utility. Virus/fungus routes remain
intentionally outside this release. (Calibration, model strengthening and the
AB5 evidence pack were originally listed here as out of scope; they were
completed afterwards and are described in the v2 section below.)

## v2 release (7,952 development genomes plus a 200-genome sealed holdout)

> Note on the title: the number 8,552 was supplied with the section name and could not be reproduced from the frozen manifests. The role-assigned
> development genomes total 7,952 (5,600 train, 1,200 selection, 552 + 600 calibration), plus a sealed holdout of 200. See
> `docs/V2_DELIVERABLES_INDEX.md` for the open question.

v2 keeps the v1 label (PathogenFinder2 operational pathogenic capacity, human context) and changes the model: 64 windows per genome instead of 16,
DNABERT-S lightly adapted with LoRA (variant A, seed 1, epoch 2; 1,327,104 adapter parameters on the frozen 117,068,544-parameter encoder), a jointly
trained linear head, temperature calibration, 20 bootstrap heads for head-disagreement, a familiarity band and a confidence tier. All 21 heads are scored
under CKKS.

**Outcome: not promoted.** v2 tuned was evaluated once on a sealed 200-genome holdout (144 pathogenic, 56 non-pathogenic). It improved AUROC, macro-F1 and MCC,
but failed the pre-declared specificity gate (0.518 against v1's 0.661; minimum 0.60). The original result records nine other passes; the old similarity-subset guard is qualified by the later audit and cannot be treated as confirmatory.
Decision recorded in `outputs/v2_holdout_RESULT.json`: `NOT_PROMOTED_V1_REMAINS_ACTIVE`. v1 stays the default model; v2 is a research option.

| Sealed holdout (n=200) | AUROC | Macro-F1 | MCC | Sensitivity | Specificity | Brier | ECE |
|---|---|---|---|---|---|---|---|
| v1 (default, uncalibrated) | 0.713 | 0.668 | 0.353 | 0.72 | 0.66 | 0.220 | 0.203 |
| v2 frozen (ablation) | 0.792 | 0.723 | 0.475 | 0.94 | 0.46 | 0.158 | 0.082 |
| v2 tuned (LoRA A) | 0.814 | 0.750 | 0.521 | 0.94 | 0.52 | 0.156 | 0.110 |

The 95% group-bootstrap AUROC intervals overlap (v1 0.615-0.805, v2 tuned 0.740-0.883). The negative class has only 56 genomes.

Read these limits with the table:

- Generalisation is taxonomy-associated and has not been independently validated. Overall unseen-genus development AUROC is 0.733 on selection and 0.662 on calibration. The cluster-residual diagnostic gives 0.495/0.503 on selected mixed-label clusters; it is a different analysis, not overall unseen-genus performance. A genus-only prior reaches 0.877 on known genera.
- On development data v2 tuned is not better than v1 on never-seen genera (AUROC 0.656 vs 0.749 on calibration-unseen) and is better on known genera (0.912 vs 0.792).
- The confidence tier uses an exploratory 15% error cap that was chosen after the pre-declared 10% cap found no valid policy.
- Head-bootstrap disagreement does not cover encoder or label uncertainty. CKKS covers the linear heads only.
- This is not a clinical or diagnostic tool; every report requires review.

Run v2 on a bacterial FASTA (same metadata file as v1):

```powershell
$env:PYTHONPATH = "$PWD\src"
& .\.venv\Scripts\python.exe -m helixguard.cli analyze --release v2 --fasta record.fna --metadata metadata.json --out output
& .\.venv\Scripts\python.exe -m helixguard.cli verify-report output\report.json
# after "pip install -e . --no-build-isolation" the same commands are: helixguard analyze --release v2 ...
```

Documents and figures:

- Current model card: `docs/training/CAPSTONE_MODEL_CARD_V2_CORRECTED.md`
- Current data sheet: `docs/data/V2_DATA_SHEET_CORRECTED.md`
- Protocol and deviation log: `configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md`
- Results: `MODEL_COMPARISON_HOLDOUT_V2.md`, `MODEL_COMPARISON_V2_DEV.md`, `MODEL_COMPARISON_V1_VS_V2_DEV.md`
- Figures and captions: `figures/README.md`
- Citation audit: `docs/references/V2_CITATION_AUDIT.csv`
- Evidence manifest (SHA-256 of key artifacts): `data/reports/capstone_v2_evidence_pack_manifest.json`
- Index of everything: `docs/V2_DELIVERABLES_INDEX.md`


## Neuro-symbolic verification and virus/fungi pilot (12 November 2026)

These additions do not change any bacterial v1 or v2 model, threshold or metric.

- **Reconciliation policy.** The v2 report combines the neural lean with the hierarchical evidence verifier (PDA) into a review outcome. The policy covers every pair of lean and verifier status, never changes the verdict or probability, and is tested in `tests/analysis/test_reconciliation_v2.py`. An UNCERTAIN lean with complete evidence now has its own outcome, `NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW`.
- **Mutation study.** Saved testing over three evidence bundles contains 144 controlled annotation-event corruptions and 12 harmless rewrites. The full verifier detected every tested corruption with no benign flags. Cases target implemented checks, and comparators deliberately omit some checks: this is fault-injection evidence, not formal soundness or independent biological validation. See `docs/NEUROSYMBOLIC_DESIGN_AND_EVIDENCE.md`.
- **Exploratory virus and fungi pilots.** The read-only pilot pages compare frozen DNABERT-S and 4-mer results with whole viral families or fungal genera held out. Primary AUROC was 0.590 for viruses and 0.554 for fungi, with 4-mer values of 0.649 and 0.504. The small, weakly labelled cohorts leave transfer uncertain. Virus and fungi analysis requests return `DISABLED_BY_SCOPE`.
- **Frontend.** The web app provides Bacteria, Viruses, and Fungi workspaces plus bacterial architecture and results pages. Local bacterial demo inputs can be generated with `python tools/demo/make_test_inputs.py`.
- **Paper.** `paper/helixguard_ieee.pdf` (6 pages, IEEE format; author names are placeholders).

The complete description of the project, datasets, training and all metrics is in `HELIXGUARD_COMPLETE_PROJECT_GUIDE.md` (section 16 covers this addendum).

## Post-hoc corrections (12 November 2026)

An external review found real bookkeeping defects. They are fixed as clearly labelled **post hoc corrections**; no model was retrained, no
threshold changed, and the sealed evaluation was not re-run, so every frozen result (AUROC 0.713 / 0.792 / 0.814, NOT_PROMOTED) is unchanged.

- Holdout "novel" subset: 78 genomes were recorded with ANI 0 because only edges with ANI >= 0.98 were stored. Corrected nearest-neighbour sketch-estimated ANI against all 9,067 retained records (including unused records):
  52 below 0.95, 30 at 0.95-0.98, 118 at >= 0.98 (see `data/reports/post_hoc_corrections/overlap_audit.json`).
- Familiarity lookup now counts every genome that shares a hash (`pipeline_v2.py::nearest`, test in `tests/analysis/test_familiarity_lookup.py`). Cut-offs unchanged; bands shift toward "familiar".
- v1 overlap audit: more near-identical v2/v1 pairs than first reported (312 vs 150 development genomes; 2 holdout genomes).
- Pilot permutation null redone per subset: `data/reports/pilot/pilot_permutation_null_post_hoc.md`.
- Full list, with before/after values: `paper/CHANGELOG_POST_HOC_CORRECTIONS.md`.
