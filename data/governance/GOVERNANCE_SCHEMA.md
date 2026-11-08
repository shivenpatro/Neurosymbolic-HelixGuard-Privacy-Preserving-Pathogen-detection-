# HelixGuard dataset-governance schema

**Schema version:** helixguard-governance-register-v1  
**Eligibility-ledger version:** helixguard-eligibility-ledger-v1  
**Scope:** Metadata-only governance for the unchanged PathogenFinder2-derived 1,000-record proposal

## Core invariants

1. The source manifest remains data/manifests/bacterial_cohort_proposed.csv with SHA-256 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a.
2. Every proposed RefSeq accession.version appears exactly once in the eligibility and acquisition registers.
3. Source labels, mapped labels, accessions, original partitions and proposed splits must equal the source manifest.
4. Training remains partitions 1, 2 and 4; validation remains partition 3; sealed test remains partition 5.
5. Acquisition, provenance verification and modelling eligibility are separate states.
6. Archive presence, integrity or parser success cannot create VERIFIED provenance or ELIGIBLE status.
7. ELIGIBLE requires acquired data, VERIFIED provenance, completed required reviews, an applicable closed Feature Contract and an explicit traceable decision.
8. Unknown or missing evidence stays NOT_VERIFIED, NOT_ASSESSED or PENDING. It never defaults to approval.
9. Exclusions and quarantines live in the derived ledger. They do not rewrite the source manifest.
10. The registers contain no sequence content and are not an authorization to access biological files.

## Eligibility ledger

Path: data/governance/eligibility_ledger.csv

| Field | Meaning |
|---|---|
| accession | Exact proposed RefSeq accession.version; unique key |
| source_label | Exact PathogenFinder2 source phenotype |
| mapped_project_label | Existing context-qualified project mapping |
| original_partition | Unchanged source partition 1–5 |
| proposed_split | train, validation or test from the source manifest |
| acquisition_status | Current acquisition state from the acquisition register |
| acquisition_receipt_id | Exact acquisition/status register key |
| provenance_status | Record-level evidence status, independent of acquisition |
| provenance_evidence_reference | Traceable local metadata/report reference or blank when unavailable |
| source_terms_review_status | Status of source-specific terms/usage review |
| taxonomy_review_status | Taxonomy evidence review status |
| biosample_review_status | BioSample/group relationship review status |
| homology_review_status | Sequence-homology evidence review status; no sequence work occurs in Phase 3E |
| feature_contract_version | Applicable Feature Contract reference; the initial version remains open |
| eligibility_status | Separate modelling eligibility decision |
| exclusion_or_quarantine_reason | Required for INELIGIBLE or QUARANTINED |
| reviewer | Reviewer role/name when a decision exists |
| approval_reference | Immutable decision evidence; required for terminal exclusion/quarantine or eligibility |
| decision_timestamp | Documented date/time only; blank if none exists |
| required_approval | Human-readable missing approval/evidence gate |
| manifest_sha256 | Source-manifest identity bound to the row |
| ledger_version | Version of the derived eligibility record |

## Acquisition register

Path: data/governance/acquisition_register.csv

One row exists for every proposed accession. A NOT_ACQUIRED row is a status record, not a retrieval receipt. ACQUIRED rows point to the existing Phase 3C metadata receipt without opening the archive in Phase 3E. Absolute machine paths are not copied into the new register.

## Provenance receipts

Path: data/governance/provenance_receipts.csv

Only records with documented evidence receive a provenance-receipt row. The initial file contains the 20 pilot records. Nineteen retain NOT_VERIFIED and GCF_000176475.1 retains REVIEW_REQUIRED. A receipt records evidence; it does not approve eligibility.

## Partition and leakage register

Path: data/governance/partition_leakage_register.csv

Each row records a split-pair risk or a documented lack of taxonomy-ID intersection. BioSample, assembly-group and homology fields remain independently statused. FALSE in independence_claim_permitted means the current evidence does not support an independence claim; it is not a biological similarity result.

## Feature Contract closure register

Path: data/governance/feature_contract_closure_register.csv

The machine-readable register covers FC-01, FC-04, FC-05, FC-06, FC-07 and FC-09. OPEN means the owner-approved principle is insufficient to execute the biological feature policy. CLOSED requires the necessary qualified review, exact specification and owner approval.

## Allowed status values

### Acquisition status

- NOT_ACQUIRED: no documented artifact acquisition.
- ACQUIRED: a documented acquisition receipt exists.
- ACQUISITION_EVIDENCE_INCOMPLETE: an artifact may be reported, but required acquisition evidence is incomplete.

### Provenance status

- NOT_VERIFIED: evidence does not establish provenance.
- REVIEW_REQUIRED: recorded evidence raises a question requiring review.
- VERIFIED: required provenance evidence has been explicitly reviewed and accepted.
- REJECTED: reviewed evidence fails the provenance requirement.

### Eligibility status

- NOT_ASSESSED: no explicit modelling-eligibility review has occurred.
- PENDING: review is active or blocked on identified evidence.
- ELIGIBLE: every required prerequisite and explicit decision is documented.
- INELIGIBLE: an explicit documented decision excludes modelling use.
- QUARANTINED: use is suspended pending specified evidence and a new decision.

### Source-terms status

- NOT_REVIEWED
- REVIEW_REQUIRED
- APPROVED
- REJECTED

### Taxonomy, BioSample and homology review status

- NOT_ASSESSED
- REVIEW_REQUIRED
- COMPLETE
- REJECTED

COMPLETE means the required review for the stated protocol was performed. It does not itself assert independence or identity.

### Feature Contract closure status

- OPEN
- READY_FOR_SPECIALIST_REVIEW
- READY_FOR_OWNER_APPROVAL
- CLOSED

### Relationship assessment status

- NOT_ASSESSED
- NO_RELATIONSHIP_FOUND
- RELATIONSHIP_FOUND
- REVIEW_REQUIRED

## Initial ledger interpretation

| Population | Acquisition | Provenance | Eligibility |
|---|---|---|---|
| 19 ordinary pilot records | ACQUIRED | NOT_VERIFIED | PENDING |
| GCF_000176475.1 | ACQUIRED | REVIEW_REQUIRED | QUARANTINED |
| Remaining 980 proposal records | NOT_ACQUIRED | NOT_VERIFIED | NOT_ASSESSED |

No initial row is VERIFIED or ELIGIBLE. This is evidence-faithful outcome A: governance infrastructure exists while dataset and Feature Contract approvals remain outstanding.

## Deterministic maintenance

tools/governance/build_governance_records.py regenerates the five CSVs from the unchanged source manifest and existing metadata receipts. Its check command compares the saved bytes with a fresh in-memory build. It refuses to overwrite derived outputs unless a future authorized operator explicitly uses its replacement option.

tools/governance/readiness_report.py validates required columns, unique accessions, status vocabularies, manifest alignment, eligibility prerequisites, known leakage risks and custody status. It rejects genome/archive input paths and emits no model-readiness score.
