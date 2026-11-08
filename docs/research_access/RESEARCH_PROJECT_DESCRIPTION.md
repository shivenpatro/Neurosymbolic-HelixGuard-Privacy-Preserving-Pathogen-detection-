# Research project description

## Identity and capstone context

The repository's locked project title is **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**. The latest documentation request uses **HELIOS-GUARD** and **Neural-Symbolic Sequence Classifier: Privacy-Preserving Computational Feature Screening**. These are recorded here as requested documentation names, not evidence of an institutionally approved rename. No repository title or research objective is changed.

The owner describes a university research capstone with defensive detection/classification intent and no wet-lab work, synthesis, pathogen engineering, growth, modification or dissemination. The operative workflow in the records is one operator and one Codex workspace with sequential approvals. Earlier four-member-team language was superseded by that workflow. The inspected records do not establish a university name, supervisor, team roster, qualifications, biosafety training, approved synopsis or institutional clearance. Those details must be supplied by their actual owners rather than inferred.

## Actual research question

The intended question is whether a frozen pretrained DNABERT-S representation, combined with a small supervised head and defensible grouped evaluation, can support **source-defined bacterial pathogenic-capacity screening in the human context** using PathogenFinder2 source phenotypes.

The prediction unit is an accession-versioned bacterial assembly/record, with windows grouped within the biological record. This is a bacterial pathogen-capacity classification study. Generic “metadata and feature screening” language does not remove that biological purpose. It is not ordinary species identification, taxonomy prediction, AMR classification, virulence-hit detection alone, a universal pathogen/safety verdict or clinical diagnosis.

Source phenotypes are context-qualified research labels, not independently adjudicated clinical truth. No biological predictive performance is established by the current synthetic encoder tests.

## Intended architecture and present implementation

1. Preserve source metadata, versions, labels and original partitions; assess record identity, sequence quality and leakage before eligibility decisions.
2. After separate authorization and an approved ambiguity/window policy, perform local plaintext tokenization and frozen DNABERT-S encoding. The tested harness uppercases A/C/G/T, rejects unsupported/empty inputs and enforces 512 total tokens without silent truncation.
3. Use explicitly masked pooling excluding padding and special tokens to produce 768-dimensional window representations. Assembly-level window selection and aggregation remain undecided.
4. Later compare a regularized linear supervised head and a k-mer baseline under a fixed training/validation/test protocol. Neither is currently trained in the reviewed reports.
5. Investigate a client/server privacy boundary: the client retains the plaintext encoder and secret key; a server evaluates a plaintext linear head over a CKKS-encrypted record vector and returns an encrypted score. Client-side decryption/calibration is intended. This is a design, not implemented encrypted inference.
6. Investigate separately curated evidence and rules/FSM; any PDA contribution needs justified hierarchical evidence and ablations. No biological evidence engine or application is established.

The pinned encoder is zhihan1996/DNABERT-S revision 00e47f96cdea35e4b6f5df89e5419cbe47d490c6. Phase 2B records 117,068,544 loaded parameters, 12 layers, 12 heads per layer, finite 768-dimensional outputs and frozen/eval CUDA execution. The model, weights and inference lock are not changed by this package.

## Access status and factual conflicts

The 20-record pilot was originally proposed and not acquired during the Phase 3A/3B local software audit and Phase 3C authorization assessment. However, the current state and later Phase 3C/3C.1 reports now record 20/20 acquisition and local QC. Therefore “not yet acquired or downloaded” is accurate only for that earlier proposal stage, not an accurate unqualified current statement. This package preserves both stages and does not independently verify sequence possession or integrity.

The owner reported a previous platform biological-safety restriction. The original decision notice, issuer, exact scope and clearance mechanism were not present in the inspected authorization assessment. That assessment explicitly did not observe a new NCBI denial or automatic review rejection. Later successful-transfer reports are not proof of restriction resolution, university approval, Trusted Access approval or lawful clearance. This package neither reinterprets the restriction nor authorizes a retry or alternative route.

Stop after documentation. Any next execution step requires review of the actual applicable access decision and the unresolved scientific gates.

## Evidence and review boundary

Prepared from local records on 6 November 2026. Recorded results below are attributed to their reports, not newly reproduced experiments. This documentation task made no external request, read no genome archive/sequence, ran no model or classifier, and changed no existing project artifact. The package is not an access permit or a compliance certification.

Primary records: [project state](<D:/complete CSE/projects/capstone-final/PROJECT_STATE.md>); [Phase 1 contract](<D:/complete CSE/projects/capstone-final/docs/data/BACTERIAL_DATA_CONTRACT.md>); [Phase 2B report](<D:/complete CSE/projects/capstone-final/environment/PHASE2B_MODEL_SMOKE_REPORT.md>); [Phase 3A audit](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3A_METADATA_AND_CODE_AUDIT_v2.md>); [Phase 3B software report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3B_SYNTHETIC_FASTA_QC_REPORT_v2.md>); [Phase 3C blocker](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md>); [later acquisition report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md>); [later independent QC report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md>). Chronology matters: early pending/not-acquired statements do not erase later recorded acquisition, and later acquisition does not establish clearance.

Additional historical basis: [Phase 0 repository audit](<D:/complete CSE/projects/capstone-final/PHASE0_REPOSITORY_AUDIT.md>), [bacterial audit](<D:/complete CSE/projects/capstone-final/PHASE0_BACTERIA_DATA_AUDIT.md>), [encoder/CKKS feasibility](<D:/complete CSE/projects/capstone-final/PHASE0_MODEL_AND_CKKS_FEASIBILITY.md>), [critical path](<D:/complete CSE/projects/capstone-final/PHASE0_SOLO_CRITICAL_PATH.md>), [Phase 1 report](<D:/complete CSE/projects/capstone-final/PHASE1_REPOSITORY_DATA_CONTRACT.md>) and [data provenance](<D:/complete CSE/projects/capstone-final/docs/data/DATA_SOURCE_PROVENANCE.md>). Historical plans and approvals are limited to their documented phase scope.
