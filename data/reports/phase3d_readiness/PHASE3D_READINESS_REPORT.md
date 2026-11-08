# Phase 3D readiness report

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Assessment date:** 7 November 2026, Asia/Calcutta  
**Phase outcome:** **COMPLETE WITHIN THE AUTHORIZED DOCUMENTATION-ONLY SCOPE**  
**Training readiness:** **BLOCKED**  
**Biological execution performed:** **NONE**

## Executive finding

Phase 3D now has an evidence-linked governance, experiment, evaluation and integration specification. It does not create a biological model, a training dataset, an embedding set or a performance result. The intended 1,000-record cohort remains a proposed manifest: 20 training-pilot assemblies are recorded as acquired, 980 are outstanding, and no acquired record is presently established as eligible modelling evidence.

The fastest defensible route is therefore not to call the manifest a ready dataset. It is to freeze the remaining feature rules, complete authorized full-cohort acquisition/provenance/eligibility work, and only then conduct a separately approved experiment using 600 training, 200 validation and 200 sealed-test records subject to documented exclusions. Using all 1,000 records does not mean fitting on all 1,000: the 200 sealed-test records must remain evaluation-only.

## Authorized boundary and non-execution declaration

This phase created documentation and metadata-governance artifacts only. It did not open, hash, scan, parse, decompress or transform a genome archive or FASTA file. It did not load DNABERT-S or its tokenizer, generate embeddings, fit a classifier, run a k-mer baseline, access test outcomes, generate predictions, implement CKKS, or change Git state. Existing manifests, source data, model files, code, frontend files and historical reports were not modified.

## Authoritative evidence chronology

| Date/order | Evidence | Controlling significance |
|---|---|---|
| Phase 0 | PHASE0_BACTERIA_DATA_AUDIT.md; PHASE0_MODEL_AND_CKKS_FEASIBILITY.md | Established the context-qualified bacterial target, proposed frozen DNABERT-S plus linear/logistic head, k-mer comparator, 512-token concern, provisional windowing ideas, typed evidence/FSM direction and CKKS as architecture only. |
| Phase 1 | PHASE1_REPOSITORY_DATA_CONTRACT.md; docs/data/BACTERIAL_DATA_CONTRACT.md; docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md | Created the deterministic proposed 1,000-record metadata manifest and fixed source-partition mapping. It did not acquire genomes or authorize training. |
| Phase 2B | environment/PHASE2B_MODEL_SMOKE_REPORT.md | Verified the pinned frozen encoder on synthetic ACGT-only inputs in the locked CUDA environment, including 512 total tokens and 768-dimensional outputs. It supplied no biological classifier evidence. |
| Phase 3C–3C.2 | data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md; data/reports/PHASE3C2_FINAL_CLOSURE_REPORT.md; data/reports/PHASE3C2_EDGE_CASE_PATCH_REPORT.md | Recorded a 20-assembly engineering pilot, corrected parser edge cases and established 19 NOT_VERIFIED plus one REVIEW_REQUIRED provenance flags. |
| Owner checkpoint, 7 Nov | data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md; PROJECT_STATE.md lines 349–365 | Recorded quarantine, base preservation, provisional 64-window cap, reference orientation, simple typed-evidence/FSM direction, planned CKKS status and access-history clarification. |
| Current Phase 3D instruction | Owner instruction dated 7 November 2026 | Explicitly authorizes this documentation-only Phase 3D and supplies the FC-01–FC-12 positions. It does not authorize biological feature extraction or training. |

Newer owner decisions supersede older recommendations only where the conflict is explicit. Historical text remains evidence of what was known at the time.

## Discrepancy register

| ID | Earlier statement | Current resolution | Classification |
|---|---|---|---|
| DR-01 | Phase 1 and the 6 Nov readiness assessment say 8 versus 64 windows is unresolved. | Owner decision D3 records up to 64 evenly spaced windows as a provisional sampled-coverage cap. The exact contig/window/tail/aggregation implementation remains open. | Superseded proposal; partial technical closure |
| DR-02 | The 6 Nov readiness assessment lists strand policy as undecided. | Owner decision D4 selects reference orientation only and forbids an invariance claim. | Superseded by owner-approved principle |
| DR-03 | Phase 3C.1/3C.2 records GCF_000176475.1 eligibility as pending. | Owner decision D1 provisionally quarantines it without replacement, relabelling or manifest change. Ledger enforcement remains unimplemented. | Superseded decision; implementation pending |
| DR-04 | PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md reports an unavailable original restriction notice. | Owner decision D7 clarifies the warning originated from ChatGPT guardrails, not a documented NCBI denial or institutional restriction. This does not resolve source-specific terms or institutional obligations. | Historical uncertainty clarified; separate reviews remain |
| DR-05 | PROJECT_STATE.md line 266 described Phase 3D as real pilot window extraction/embedding. | The current controlling instruction defines Phase 3D as readiness documentation and explicitly forbids biological processing. | Superseded phase scope |
| DR-06 | Older reports sometimes describe the 20 files as QC-passing. | Current governance distinguishes archive/parser integrity from provenance verification, feature compatibility and modelling eligibility. | Terminology refinement, not a data contradiction |
| DR-07 | Phase 0 suggested comparing simple and length-weighted record aggregation on validation. | FC-09 remains open; no comparison may be run until a versioned experiment protocol and feature specification authorize it without using sealed-test outcomes. | Recommendation, never owner-approved final contract |

## Feature Contract status

The authoritative row-level register is FEATURE_CONTRACT_REGISTER.csv.

| Status | Items | Meaning |
|---|---|---|
| Owner-approved principle | FC-02, FC-05, FC-11, FC-12; strand policy POL-02 | Direction is frozen, although implementation receipts may still be absent. |
| Synthetically validated | FC-03, FC-10 | Compatibility was demonstrated only with synthetic inputs in Phase 2B. |
| Provisional | FC-08; 64-window policy POL-01 | Usable as the proposed starting choice but not biologically validated or completely specified. |
| Implementation specification open | FC-01, FC-04, FC-06, FC-07, FC-09 | Exact deterministic rules are required before relevant biological execution. |

No bioinformatics or ML faculty specialist review is evidenced. In particular, FC-01, FC-04, FC-06, FC-07 and FC-09 require qualified review before the feature extractor or classifier is treated as scientifically defensible. FC-05 also needs an exact coverage formula in that implementation specification.

## Dataset-governance audit

### Counts and availability

| Split | Source partitions | Proposed | Positive | Negative | Acquired | Provenance verified | Eligible established | Outstanding |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Training | 1, 2, 4 | 600 | 462 | 138 | 20 | 0 | 0 | 580 |
| Validation | 3 | 200 | 154 | 46 | 0 | 0 | 0 | 200 |
| Sealed test | 5 | 200 | 154 | 46 | 0 | 0 | 0 | 200 |
| Total | 1–5 | 1,000 | 770 | 230 | 20 | 0 | 0 | 980 |

The counts were recomputed from data/manifests/bacterial_cohort_proposed.csv and data/manifests/bacterial_pilot20_manifest.csv without accessing sequence files. The proposed manifest SHA-256 remains 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a. The pilot manifest SHA-256 remains 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f.

### State distinctions

1. **Proposed** means selected in the deterministic metadata manifest; it does not mean acquired.
2. **Acquired** means a recorded local assembly artifact exists; it does not mean provenance verified.
3. **Provenance verified** requires evidence beyond archive/hash/parser integrity. Current v3 flags establish zero of the pilot records in that state.
4. **Eligible** requires an approved feature/eligibility contract and a versioned ledger. No pilot record currently has that status.
5. **Fitted** requires a genuine downstream training run on admitted training records. No such run exists.
6. **Evaluated** requires a predeclared protocol, validation evidence and later sealed-test execution. None exists.

### Leakage and independence

Selected training and validation share taxonomy IDs 33038, 40324 and 61645. Selected training and test share 195 and 550. Validation and test have no taxonomy-ID intersection in the proposed CSV, but that is not proof of independence. Full BioSample, alias/group and sequence-homology evidence is missing. The project therefore cannot claim a species-disjoint or independent biological evaluation.

GCF_000176475.1 remains in the original manifest with its original label and partition, but is provisionally quarantined from modelling. Existing NCBI-derived metadata reports suppression, a failed taxonomy check and an ANI discrepancy; this project has not independently established biological identity.

## Model and surrounding architecture readiness

| Component | Current status | Smallest dependency before meaningful use |
|---|---|---|
| DNABERT-S encoder | Existing external component; pinned and synthetically validated; frozen | Approved real-input feature contract and eligible data |
| Downstream classifier | Intended team component; not implemented or trained | Record-level features, admitted training/validation data and approved experiment protocol |
| k-mer baseline | Intended comparator; not implemented | Predeclared baseline representation/tuning contract and same admitted splits |
| Dataset-governance ledger | Principle approved; schema/instance absent | Versioned provenance and eligibility decisions |
| Typed evidence schema | Research direction retained; concrete schema absent | Approved evidence fields and provenance semantics |
| Symbolic verifier | Simplest finite-state/rule-based form recommended; not implemented | Typed evidence schema and justified non-fabricated rules |
| CKKS architecture | Planned only | A later cryptographic implementation/test phase; no operational claim permitted |
| Client/server integration | Conceptual only | Stable model integration contract, artifact versioning and unavailable-state behavior |
| Frontend | Static Sprint 1 shell implemented | Future read-only API integration using explicit model/data status; no inference endpoint exists |
| Experiment tracking | Templates created in this phase | Completed immutable records from genuine runs |
| Evaluation reporting | Template created in this phase | Approved protocol and genuine validation/test results |

## Training blockers

1. Acquire the remaining 580 training and 200 validation assemblies under a separately authorized data phase; prepare the 200 test assemblies under sealed handling.
2. Resolve provenance for admitted records and implement the versioned eligibility ledger.
3. Freeze FC-01, FC-04, FC-05 formula, FC-06, FC-07 and FC-09 after qualified review.
4. Complete BioSample/group/homology leakage evidence and predeclare handling of known taxonomy intersections.
5. Freeze the k-mer baseline and statistical evaluation protocol.
6. Obtain separate owner authorization for feature extraction and classifier fitting.

## Evaluation readiness

The evaluation template defines development roles and protects the sealed test, but no statistical protocol is yet approved and every metric is NOT AVAILABLE. Training uses only source partitions 1/2/4. Validation partition 3 may support regularization, threshold and permitted model-choice decisions under a predeclared protocol. Test partition 5 must not influence those choices and should be accessed only after the model, features, threshold and reporting protocol are frozen.

## Phase 3D acceptance assessment

| Criterion | Result | Evidence |
|---|---|---|
| All twelve FC decisions have explicit status | PASS | FEATURE_CONTRACT_REGISTER.csv |
| Unresolved scientific assumptions are visible | PASS | Feature register, readiness matrices and this report |
| Dataset picture matches available evidence | PASS | Recomputed metadata-only counts and hashes; DATASET_READINESS_MATRIX.csv |
| Original architecture preserved | PASS | MODEL_EXPERIMENT_SPECIFICATION.md and MODEL_CARD_DRAFT.md |
| Training matrix uses evidence-based statuses | PASS | TRAINING_READINESS_MATRIX.csv |
| Sealed test protected in templates | PASS | EVALUATION_PROTOCOL_TEMPLATE.md and EXPERIMENT_RECORD_TEMPLATE.json |
| No trained-classifier claim | PASS | Model card and all templates state untrained/not available |
| Software boundaries documented | PASS | MODEL_INTEGRATION_CONTRACT.md |
| New files internally consistent | PASS after local schema/content validation | PHASE3D_CHANGELOG.md |
| No biological data/model/training execution | PASS | Command scope and non-execution declaration |
| No existing source/data component altered | PASS for this phase | Git status/diff path check recorded in PHASE3D_CHANGELOG.md |

Phase 3D is complete as a readiness-documentation phase. It does **not** mean training-ready, biologically validated or approved for Phase 3E execution.

## Recommended Phase 3E scope

Phase 3E should be a separately authorized **dataset completion and feature-contract closure** phase, not an immediate 1,000-record fit. Its minimum outcome should be: authorized acquisition and receipts for the exact outstanding manifest records; source-term review; provenance/BioSample/group/homology evidence; a versioned eligibility ledger; specialist-reviewed FC-01/04/05/06/07/09 specification; and sealed-test custody. Only after those gates pass should a later experiment phase generate frozen-encoder features, fit the linear/logistic head and k-mer comparator on admitted training data, select only on validation data, then perform one locked test evaluation.

## Evidence paths

- PROJECT_STATE.md
- PHASE0_BACTERIA_DATA_AUDIT.md
- PHASE0_MODEL_AND_CKKS_FEASIBILITY.md
- PHASE1_REPOSITORY_DATA_CONTRACT.md
- docs/data/BACTERIAL_DATA_CONTRACT.md
- docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md
- docs/data/DATA_SOURCE_PROVENANCE.md
- environment/PHASE2B_MODEL_SMOKE_REPORT.md
- data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md
- data/reports/PHASE3C2_FINAL_CLOSURE_REPORT.md
- data/reports/PHASE3C2_EDGE_CASE_PATCH_REPORT.md
- data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md
- data/reports/PHASE3D_NEXT_STAGE_READINESS_REVIEW_2026-11-07.md
- data/reports/PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md
- data/manifests/bacterial_cohort_proposed.csv
- data/manifests/bacterial_pilot20_manifest.csv
- data/manifests/bacterial_pilot20_provenance_review_v3.csv
- frontend/README.md
