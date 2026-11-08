# HelixGuard Phase 2 dataset finalization report

**Outcome:** `PHASE2_DATASET_FINALIZATION_BLOCKED`  
**Classifier:** `CLASSIFIER_NOT_TRAINED`  
**Boundary:** Administrative metadata and recorded receipts only; no biological archive content was opened or processed.

## Actual dataset status

| Split | Proposed | Acquired | Outstanding | Provenance verified | Eligible | Quarantined | Pathogenic acquired | No Pathogenic acquired |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 600 | 20 | 580 | 0 | 0 | 1 | 15 | 5 |
| validation | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0 |
| test | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0 |

The immutable manifest remains 1,000 records with SHA-256 `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a` and the original 600/200/200 allocation. Exact PathogenFinder2 source-row, accession, source-label, partition and project-label mapping traceability is available for all 1,000 records. This is source metadata traceability, not completed human provenance verification: verified provenance remains 0 and eligible remains 0.

## Existing 20-record pilot

All 20 recorded acquisitions match exact manifest accessions and versions, original training partitions, retrieval receipts, compressed-archive checksum receipts and independent QC receipts. These checks validate recorded administrative evidence; they do not independently prove phenotype labels or modelling eligibility.

The 1,000-row administrative register is `data/governance/dataset_administrative_register.csv`. Metadata decisions remain 0 / 148; Feature Contract specialist and owner decisions remain 0 / 6 and 0 / 6. The exportable decision template is header-only and contains no invented reviewer action.

| Accession | Source label | Metadata review | BioProject review | Provenance | Eligibility | Outcome |
|---|---|---|---|---|---|---|
| GCF_000162915.1 | No Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_000176475.1 | Pathogenic | REVIEW_REQUIRED | NO_CROSS_SPLIT_GROUP | REVIEW_REQUIRED | QUARANTINED | QUARANTINED |
| GCF_000599185.2 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_001022835.1 | Pathogenic | NO_QUEUE_FLAG | REVIEW_REQUIRED:PRJNA259658 | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_001051865.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_001143845.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_001482625.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_002216125.1 | No Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_003584065.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_013293745.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_015547765.1 | Pathogenic | NO_QUEUE_FLAG | REVIEW_REQUIRED:PRJNA637878 | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_015712265.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_016107525.1 | No Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_016428425.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_017142405.1 | Pathogenic | REVIEW_REQUIRED | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_019730595.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_020532005.1 | No Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_022856945.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_900407825.1 | Pathogenic | NO_QUEUE_FLAG | NO_CROSS_SPLIT_GROUP | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |
| GCF_902387675.1 | No Pathogenic | NO_QUEUE_FLAG | REVIEW_REQUIRED:PRJEB33885 | NOT_VERIFIED | PENDING | PROVENANCE_INCOMPLETE |

## Cohort decision

- **Option A — original 1,000:** preserved and unchanged, but only 20 training records are acquired and none are eligible.
- **Option B — smaller cohort:** not proposed or approved. The only currently acquired candidate pool is 20 training records (15 Pathogenic, 5 No Pathogenic), with zero validation records and zero eligible records. It therefore cannot presently support the intended train/validation workflow.
- No accession, label, source partition or proposed split was changed. No sample-size threshold was invented.

## Remaining requirements

- 780 development records remain NOT_ACQUIRED; sealed-test acquisition is separately controlled.
- 800 development records lack human-verified provenance in the eligibility ledger.
- 800 development records are not established as ELIGIBLE.
- Validation acquired records: 0 of 200.
- Persistent metadata, BioProject, source-terms, Feature Contract and eligibility decisions remain incomplete.
- Sequence-homology independence has not been assessed; sealed-test custody remains protected and incomplete.

## Status separation

- Software implementation: **COMPLETE**.
- Data acquisition: **INCOMPLETE**.
- Human provenance verification: **INCOMPLETE**.
- Dataset eligibility: **NOT_ESTABLISHED**.
- Training/validation population: **NOT_ESTABLISHED**.
- Phase 2: **PHASE2_DATASET_FINALIZATION_BLOCKED**.

Phase 3 must not begin until an authorized acquisition path supplies an adequate training and validation population, accountable provenance and eligibility decisions are recorded, the Feature Contract and evaluation prerequisites are closed, and the owner separately authorizes the next phase. The sealed test remains protected from development use.
