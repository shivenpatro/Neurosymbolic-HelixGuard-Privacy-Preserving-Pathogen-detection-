# HelixGuard bacterial completion plan

**Frozen scope:** bacterial pathogenic-capacity screening in the human context  
**Date:** 8 November 2026  
**Disabled routes:** viral DNA, viral RNA and fungi  
**Existing held-out experiment:** immutable; no post-test model selection

## 1. Objective

Complete a defensible bacterial vertical slice matching the locked title:

> **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**

The supported interpretation is a research prototype for context-qualified
bacterial pathogenic-capacity screening, not clinical diagnosis or universal
pathogenicity determination.

## 2. Current baseline

- 933 exact PathogenFinder2 assemblies are available: 554 train, 191 validation
  and 188 held-out test.
- Frozen DNABERT-S representations and a canonical 6-mer baseline have fitted
  logistic heads and one completed held-out evaluation.
- DNABERT-S contains approximately 117 million frozen parameters. The fitted
  downstream head contains 768 weights plus one bias. Fast fitting is expected
  because the Transformer was not fine-tuned.
- Genuine CKKS scoring has passed for the fitted 768-dimensional DNABERT-S head
  across separate local processes.
- Administrative evidence, a generic provenance PDA and synthetic reconciliation
  exist, but they are not biological mechanism validation.

## 3. Completion workstreams and acceptance gates

### Milestone status — 8 November 2026

| Workstream | Status | Evidence |
|---|---|---|
| A. Input and routing | COMPLETE | Strict FASTA/IUPAC parsing, hashes, coordinate-preserving windows and bacteria-only router; viral/fungal routes return `DISABLED_BY_SCOPE` |
| B. Biological evidence | COMPLETE FOR PINNED T3SS ROUTE | Real NCBI PGAP 6.11 annotation package, hashes, exact release/contig/gene/product mappings and 21-event bundle; the optional AMRFinderPlus control remains a draft and is not used as a pathogen label |
| C. Formal verification | COMPLETE FOR PINNED T3SS ROUTE | Full PDA plus flat/FSM/stack-disabled ablations; real bundle passes and cross-cluster perturbation is rejected only by the full PDA |
| D. Per-record pipeline | COMPLETE FOR ONE AUDITED COHORT RECORD | Actual cached DNABERT-S feature → actual fitted head over CKKS → real PGAP evidence → full PDA → reconciliation; application/API integration complete |
| E. Calibration/selective prediction | NEXT MODEL PHASE | Raw logistic scores, ECE and Brier are recorded, but no new validation-only calibrator or risk–coverage policy is yet frozen |
| F. External/robustness evaluation | NEXT MODEL PHASE | Exact duplicates checked; near-homology audit and external cohort remain outstanding |
| G. Model strengthening | NOT STARTED IN THIS MILESTONE | Begins only after this architecture closure |

The completed per-record demonstration uses a training member and is therefore
integration evidence only. A general CLI/UI path that extracts DNABERT-S
features from an arbitrary new FASTA is not claimed by this milestone; the
current application exposes audited, read-only research receipts.

### A. Bacterial input and route contract

Deliver:

- strict FASTA validation with record/hash/coordinate metadata;
- an explicit domain router that accepts only bacterial DNA for the active route;
- explicit `DISABLED_BY_SCOPE` results for viral DNA, viral RNA and fungi;
- deterministic window-coordinate manifests.

Gate: parser, invalid alphabet, empty input, duplicate ID, ambiguous-base,
coordinate and disabled-route tests pass.

### B. Biological evidence contract

Deliver:

- versioned biological event and rule-pack schemas matching the master design;
- accession/version, contig, coordinate convention, strand, source release,
  identity, coverage and provenance validation;
- source manifests that separate NCBI/AMRFinderPlus/VFDB evidence from the
  PathogenFinder2 target label.

Gate: no evidence event can be created without source identity and coordinate
semantics; a database hit is never converted into a pathogen label.

### C. Mechanism-aware formal verification

Deliver:

- nested record → region → cluster → mechanism PDA;
- flat-rule, FSM, full-PDA and stack-disabled comparators;
- missing-role, cross-region, cross-accession, contradiction and incomplete-close
  detection;
- complete transition traces and an ablation report.

Initial evidence routes:

1. one source-supported T3SS hierarchical research rule where the selected
   organism and annotations justify it;
2. one AMRFinderPlus single-gene AMR control route, explicitly not a pathogen
   label or virulence verdict.

No rule becomes `RESEARCH_VALIDATED` until real annotation evidence and exact
source versions are recorded. Synthetic fixtures remain labelled synthetic.

Gate: real curated bundles are evaluated alongside synthetic malformed controls;
the report does not claim PDA utility if it does not outperform simpler variants
on hierarchical relationship errors.

### D. Per-record neuro-symbolic pipeline

Deliver:

- bacterial FASTA → DNABERT representation → CKKS request → fitted remote head
  → client decryption;
- independently produced evidence events → verifier trace;
- reconciliation preserving neural, evidence, PDA and CKKS channels;
- strict JSON report plus a human-readable report.

Gate: four demonstrations exist—supported evidence, neural/evidence conflict,
incomplete biological bundle and CKKS fidelity—with real biological records
where biological claims are made.

### E. Calibration and selective prediction

Deliver:

- a validation-only calibration artifact;
- uncertainty categories, abstention/review policy and risk–coverage analysis;
- calibration curve data, ECE, Brier score, review rate and accepted-case error;
- explicit out-of-distribution warnings for unsupported taxonomy/domain inputs.

Gate: thresholds and calibrators use development data only. Because the current
test results have already been inspected, strengthened model variants require a
new untouched external or prospectively frozen evaluation cohort.

### F. External and robustness evaluation

Deliver:

- near-identity/homology audit across splits;
- a fully audited external cohort, with BacSPaD or the PathogenFinder2 later set
  used only after overlap and label-contract review;
- per-genus/taxon results where sample size permits;
- pooling and window-count ablations on development data.

Gate: no cohort is called independent until accession, BioSample, strain and
sequence-overlap checks pass.

### G. Model strengthening (after architecture closure)

Candidate order:

1. stronger deterministic genome coverage and pooling comparisons;
2. grouped/homology-aware development splits;
3. calibrated linear head;
4. compact MLP only if grouped validation improves;
5. PEFT/partial fine-tuning only if an untouched evaluation cohort and compute
   budget justify it.

Full DNABERT-S fine-tuning is not the default. More epochs on the current tiny
head will not fix taxonomic shift or sparse genome coverage.

## 4. Capstone-mark alignment

| Review criterion | Evidence produced by this plan |
|---|---|
| Objectives met / standards / tools | End-to-end bacterial pipeline, pinned DNABERT-S, TenSEAL, schemas and tests |
| Results and novelty | Transformer-vs-6-mer results, encrypted fitted-head scoring, verifier ablation and conflict-aware reconciliation |
| Applications | Local research console and downloadable per-record audit report |
| Presentation | Four deterministic demonstrations with visible limitations |
| Report quality | Reproducibility manifest, hashes, model card, ablation and external-evaluation sections |
| Publication potential | Narrow, measurable privacy–utility and neuro-symbolic auditability contribution without clinical overclaiming |

## 5. Claim boundary

Until all gates above close, the defensible contribution is a completed
classifier experiment plus a progressively integrated research prototype. The
project must not claim clinical diagnosis, universal pathogen detection,
homology-independent generalization, a biologically validated PDA, production
security or validated viral/fungal support without the corresponding evidence.

---

## Status addendum, 11 November 2026

The text above is the plan as written on 8 November 2026 and is left unchanged. This addendum records what happened to workstreams E, F and G and
to the AB5 route after the v2 study. Source: `configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md`, `outputs/v2_holdout_RESULT.json`, `docs/training/CAPSTONE_MODEL_CARD_V2.md`.

| Workstream | Status | Evidence and caveats |
|---|---|---|
| E. Calibration and selective prediction | **DONE, with an exploratory confidence tier** | Temperature calibrator and 0.35 operating threshold fitted on calibration data only. Twenty head-bootstrap heads give `HEAD_BOOTSTRAP_DISAGREEMENT` (head-only). The pre-declared selective policy (accepted error <= 10% per class) found no valid setting and is `ALL_ABSTAIN`. A 15% error-cap policy was then chosen on development calibration data and frozen as exploratory (coverage 0.634). Familiarity bands and an input size guard were added. On the sealed holdout calibrated Brier 0.156 vs raw 0.169 and ECE 0.110 vs raw 0.152. The tier is a heuristic and must not be presented as a validated risk-coverage guarantee. |
| F. External and robustness evaluation | **PARTIALLY DONE** | Done: FracMinHash homology grouping (ANI >= 0.98 groups, 0.90 containment exclusions), genus-disjoint selection and calibration sets, a sealed 200-genome temporal-style cohort from the later PathogenFinder2 metadata file, window-count and pooling ablations on the selection set, a taxonomy diagnostic and a learning curve. **Not done: the external BacSPaD cohort.** It is future work and needs a label-contract and overlap review first. The sealed cohort is not independent of the PathogenFinder2 labelling process, and 122 of its 200 genomes have a development neighbour at ANI >= 0.98. |
| G. Model strengthening | **DONE; result is mixed** | 64-window features, regularized heads, canonical 6-mer baseline and three pre-declared LoRA variants (A, B, C) plus a second seed of A. Variant A (seed 1, epoch 2, 1,327,104 adapter parameters) won on selection AUROC and was released. Sealed holdout decision: **NOT_PROMOTED_V1_REMAINS_ACTIVE**. The specificity gate failed (v2 0.518 vs v1 0.661; minimum 0.60); nine other gates passed. Overall unseen-genus development AUROC and the approximately 0.50 cluster-residual diagnostic are different analyses; use the corrected model card for current interpretation. |
| AB5 evidence route | **DONE** | Pinned cholera-toxin (ctxAB) NCBI PGAP bundle for `GCF_000006745.1`, 16 events, formally complete under the full PDA; the full PDA rejects synthetic hierarchy errors that role-presence comparators accept (`data/reports/AB5_PDA_ABLATION_REPORT.md`). It is annotation evidence, not a pathogen label, and covers one assembly. |

Changes to the claim boundary: calibrated probabilities, head-disagreement uncertainty and a familiarity band now exist for the optional v2 path
(`helixguard analyze --release v2`). v1 remains the promoted model. The claim that generalization to new genera is established is still not supported.

### Open items

1. External cohort (BacSPaD or another independent source) after label-contract and overlap checks.
2. Report v2 on the already-inspected report-only cohorts (PathogenFinder2 partition 5 and the v1 temporal cohort), if wanted, with the caveat that v1 saw them.
3. A holdout analysis restricted to the 49 sealed genomes whose genus is absent from training (none was run).
4. A larger non-pathogenic class; the sealed cohort has 56.
5. Reconcile minor record-keeping differences listed in `docs/V2_DELIVERABLES_INDEX.md` (config hash in receipts, planned vs actual calibration size, class shares vs the deviation log).
6. Human verification of the full text behind each entry in `docs/references/V2_CITATION_AUDIT.csv` (only metadata was checked).
7. Any future change to the model or the policy needs a new untouched cohort; the current sealed cohort was used once and must not be reused for tuning.
