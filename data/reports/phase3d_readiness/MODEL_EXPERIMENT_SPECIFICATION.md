# Model experiment specification

**Status:** Planning specification only; no classifier has been trained.  
**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Specification date:** 7 November 2026

## 1. Research endpoint

The intended binary endpoint is the PathogenFinder2 source-defined contrast:

- **Reference-annotation-positive:** raw source phenotype Pathogenic, mapped to PATHOGEN_CAPACITY_HUMAN_CONTEXT.
- **Selected housekeeping/control comparison:** raw source phenotype No Pathogenic, mapped to NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT.

The prediction unit is a versioned bacterial assembly record admitted by a future eligibility ledger. The operational target is source-defined bacterial pathogenic capacity in the human context. Source labels are preserved, not independently re-adjudicated clinical truth.

This endpoint is not clinical diagnosis, universal pathogen detection, species identification, antimicrobial-resistance prediction, direct virulence-gene detection, or proof that an organism caused disease in an individual human. A negative project label is not proof of universal harmlessness.

## 2. Fixed project architecture

| Component | Identity and role | Provenance | Implementation/evidence state | Blocking condition |
|---|---|---|---|---|
| Pretrained encoder | Frozen DNABERT-S; 768-dimensional hidden representation | zhihan1996/DNABERT-S revision 00e47f96cdea35e4b6f5df89e5419cbe47d490c6; checkpoint receipt in environment/PHASE2B_MODEL_SMOKE_REPORT.md | External component exists; exact local checkpoint and synthetic CUDA behavior verified; no biological feature dataset generated | Eligible data and complete feature contract |
| Downstream classifier | Task-specific regularized linear/logistic classifier over one record-level vector | Intended HelixGuard team component | Not implemented, fitted or validated | FC-09 aggregation, admitted train/validation data, approved training/evaluation protocol and authorization |
| Comparator | Original k-mer baseline using the same admitted records and split roles | Intended HelixGuard team component | Not implemented or evaluated; exact representation/tuning protocol open | Predeclared baseline contract and admitted data |
| Record-level output | One assembly-level score plus status/provenance/evidence metadata | Intended HelixGuard integration contract | Conceptually specified only; no prediction exists | Exact aggregation, trained classifier, calibrated decision policy and evidence schema |
| Symbolic layer | Typed evidence with simplest justified finite-state/rule-based verifier | Original project architecture; owner decision D5 | Not implemented; no biological rule pack approved | Typed evidence schema and justified non-fabricated rules |
| Privacy layer | CKKS client/server design around the intended 768-vector/linear-head boundary | Original project architecture; owner decision D6 | Planned, not operational or tested | Separate cryptographic implementation and verification phase |

The pretrained encoder must never be described as a classifier trained by this project. The downstream classifier must never be described as trained until a genuine fitting receipt and artifact exist.

## 3. Dataset roles

| Role | Original source partitions | Proposed records | Permitted use |
|---|---|---:|---|
| Training | 1, 2 and 4 | 600 | Fit the regularized downstream classifier and baseline using only admitted records. |
| Validation | 3 | 200 | Predeclared regularization/model choice, thresholding and permitted error analysis; never merge into training without a separately approved final-refit protocol that preserves test independence. |
| Sealed test | 5 | 200 | One locked independent evaluation after all choices are frozen; never used for feature, hyperparameter, threshold or model selection. |

Current availability is 20 acquired pilot records from training only, with 19 NOT_VERIFIED and one REVIEW_REQUIRED/provisionally quarantined. No record is presently established as eligible modelling evidence. The remaining 980 proposed records are outstanding.

## 4. Feature Contract dependency

The future experiment must reference a versioned specification that closes, at minimum:

1. Original-base preservation and deterministic N-affected eligibility.
2. Zero-based half-open coordinate receipts.
3. Maximum 512 total tokens including special tokens and no silent truncation.
4. Label-independent contig allocation and exact window-selection/tie-breaking rules.
5. Sampled-coverage formula distinct from whole-record coverage.
6. Non-inventive short-tail treatment.
7. Fewer-than-64 valid-window eligibility and aggregation behavior.
8. Masked-mean token pooling with explicit attention/special-token masks.
9. A single deterministic record-level aggregation formula.
10. float32/PyTorch CUDA environment identity.
11. Versioned eligibility ledger.
12. Pilot-as-engineering-only boundary.

The 64-window cap and reference-orientation-only policy are recorded owner choices. They are not substitutes for the missing implementation rules and do not support a reverse-complement invariance claim.

## 5. Planned experiment families

No procedure in this section is executed by this document.

### 5.1 Frozen-encoder classifier

The intended development experiment uses precomputed record-level representations from the frozen pinned DNABERT-S encoder and fits a regularized linear/logistic classifier. Exact regularization candidates, optimizer/solver, class weighting, threshold rule, calibration policy and random seeds must be declared in the approved experiment configuration before fitting. They are deliberately not invented here.

### 5.2 k-mer comparator

The original k-mer baseline is retained as a comparator on the same admitted records and split roles. Its k values, normalization, vocabulary/hashing policy, regularization and tuning range are not yet approved. The baseline must not receive more permissive eligibility or test access than the DNABERT-S feature model.

### 5.3 Record-level reporting

Future output must identify whether a result is available, the exact model artifact/version, feature specification, dataset/eligibility versions, score semantics, decision threshold/protocol, evidence completeness and review status. An unavailable model produces no result; it must never be interpreted as a negative prediction.

## 6. Evidence required for scientific claims

### Claim: a classifier has been trained

Required evidence:

- Approved immutable training configuration and authorization.
- Exact admitted training-record ledger and manifest hashes.
- Versioned feature specification and feature artifact receipts.
- Command/run log with exit status, environment identity and seeds.
- Fitted classifier artifact hash and training summary.
- Confirmation that no validation/test record was fitted unless a separately predeclared final-refit protocol explicitly allows validation and still preserves the sealed test.

Current status: **NOT ESTABLISHED**.

### Claim: validation has been completed

Required evidence:

- Predeclared validation protocol and frozen metric definitions.
- Exact partition-3 admitted-record ledger.
- Linked prediction receipt and metric computation record.
- Record of every model/threshold decision informed by validation.
- Uncertainty, class-wise results and failure/exclusion accounting.

Current status: **NOT ESTABLISHED**.

### Claim: a baseline comparison has been performed

Required evidence:

- Frozen k-mer baseline specification.
- Same split, eligibility and evaluation protocol as the primary model.
- Fitted baseline artifact/receipt and linked metrics.
- Comparison that does not use sealed-test outcomes for iteration.

Current status: **NOT ESTABLISHED**.

### Claim: biological performance has been established

Required evidence:

- Genuine eligible biological inputs and predictions.
- Validation and, for final claims, sealed-test results under the approved protocol.
- Confidence intervals, class-wise metrics, error/exclusion analysis and dataset limitations.
- Leakage/provenance assessment sufficient to qualify the independence claim.
- Clear endpoint language that does not generalize beyond source labels.

Current status: **NOT ESTABLISHED**. Synthetic model and parser tests do not satisfy this claim.

### Claim: independent test evaluation has been completed

Required evidence:

- Frozen model artifact, feature contract, threshold and report plan before test access.
- Exact admitted partition-5 ledger and an access/run receipt.
- Evidence that test outcomes were not used for iterative changes.
- One immutable evaluation report plus any deviations disclosed.

Current status: **NOT ESTABLISHED**.

## 7. Reproducibility record requirements

Every eventual experiment record must include:

- Experiment identifier, date/time and responsible owner.
- Objective and declared development or final-evaluation role.
- Proposed cohort manifest path/version/hash.
- Source-data repository revision and exact source metadata hashes.
- Acquisition receipt collection/version.
- Provenance-review version and eligibility-ledger version/hash.
- Feature Contract version and extraction configuration identifier.
- DNABERT-S identifier, revision and every loaded artifact hash.
- Frozen/unfrozen parameter state.
- Software environment identifier and package-lock hash.
- Hardware/device, numeric precision and determinism settings.
- Training, validation and test partition identities and admitted record counts.
- Class counts after eligibility decisions.
- Classifier/baseline configuration identifiers and seeds.
- Evaluation-protocol version, threshold/calibration rule and metric definitions.
- Result-report reference and prediction/artifact hashes.
- Known limitations, exclusions, deviations and unresolved assumptions.
- Approvals and reviewer identities appropriate to the phase.

EXPERIMENT_RECORD_TEMPLATE.json is the machine-readable starting structure. Unknown fields remain null; no placeholder metric may be treated as a result.

## 8. Leakage and governance constraints

Known taxonomy intersections are training/validation 33038, 40324 and 61645, and training/test 195 and 550. BioSample, aliases and sequence-homology independence are unresolved. Any leakage policy must be predeclared and applied through versioned derived ledgers without rewriting source accessions, labels or partitions. Test metadata may be audited for grouping/leakage without consulting test performance outcomes, but the test results remain sealed from model selection.

## 9. Stop conditions

The experiment must not begin if exact input manifests/hashes differ, required data are unavailable, eligibility decisions are absent, the feature specification is incomplete, model/checkpoint verification fails, sealed-test protections are not in force, or separate owner authorization is absent. A failure causes an explicit stop/receipt, never silent record substitution, CPU/model substitution, base replacement or metric omission.

## 10. Current conclusion

The architecture is specified, the external encoder environment has synthetic compatibility evidence, and governance/reporting templates now exist. The proposed dataset, downstream classifier, baseline and biological evaluation are not ready. This document is an audit specification, not an implementation or training record.
