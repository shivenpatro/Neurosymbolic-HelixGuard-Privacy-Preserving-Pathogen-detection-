# Phase 3E metadata-only review — 7 November 2026

**Scope:** Metadata, existing governance records and public source-policy documentation only.
**Outcome:** PARTIAL FINDINGS RECORDED; no biological eligibility promotion.
**Classifier status:** NOT TRAINED.
**Overall dataset readiness:** BLOCKED.

## 1. Reproducible local manifest facts

A read-only Python standard-library inspection of `data/manifests/bacterial_cohort_proposed.csv` returned:

| Check | Result |
|---|---:|
| Proposed rows | 1,000 |
| Training / validation / test | 600 / 200 / 200 |
| Blank `metadata_component_id` values | 0 |
| Distinct metadata component IDs | 1,000 |
| Components represented in more than one split | 0 |
| Rows with recorded metadata-group label conflict | 0 |
| BioSample/sample identifier columns in this manifest | 0 |

Interpretation: the existing metadata-component grouping used by the proposal does not cross the declared split boundaries. This is a useful metadata-level check, not proof of biological independence. The source manifest does not contain a BioSample identifier column, and these results do not establish BioSample, isolate, assembly-submission or sequence-homology independence.

No accession, source label, partition, proposed split, source metadata file or original manifest byte was changed.

## 2. Acquisition and eligibility remain distinct

The latest Phase 3E readiness output remains authoritative:

| State | Count |
|---|---:|
| Proposed | 1,000 |
| Acquired | 20 |
| Outstanding | 980 |
| Provenance VERIFIED | 0 |
| Provenance NOT_VERIFIED | 999 |
| Provenance REVIEW_REQUIRED | 1 |
| Eligible | 0 |
| Pending | 19 |
| Not assessed | 980 |
| Quarantined | 1 |

The 999 NOT_VERIFIED entries comprise 19 acquired pilot records and 980 records with no acquired assembly. The 980 are not evidence of 980 failed provenance reviews; they have not yet been acquired or reviewed.

The 20 pilot archive receipts and QC records remain historical evidence. This review did not open or inspect genome archives or FASTA content.

## 3. Public source-policy review

### PathogenFinder2 repository

The local pinned upstream repository license is Apache License 2.0. The upstream README describes the project and points users to its dataset documentation. The repository software licence must not be treated as a universal rights determination for every third-party sequence, phenotype annotation or submitter contribution contained in the upstream dataset.

### NCBI molecular data policy

NCBI states that it places no restrictions on use or distribution of molecular data in its databases. NCBI also states that original submitters or countries of origin may assert intellectual-property rights in some or all submitted data, that NCBI does not assess the validity of those claims, and that NCBI cannot provide unrestricted permission for copying or distribution. NCBI separately directs users to examine licensing restrictions on linked pages and obtain necessary permissions.

Consequently, the available public policy documentation supports a cautious distinction:
- NCBI's own general policy does not impose a blanket use restriction on its molecular databases.
- That statement is not a blanket warranty or grant of rights from every submitter.
- The PathogenFinder2 Apache-2.0 repository licence does not, by itself, prove that every underlying genome record and phenotype annotation may be redistributed in a publication, project release or bundled dataset.

### Current decision

**Source-terms clearance remains OPEN / NOT_REVIEWED at record level.** No source-terms field in the acquisition or eligibility registers is promoted by this document. A per-record source/submitter review and a project-owner decision on intended use and redistribution remain necessary. This document is not legal advice or institutional clearance.

## 4. Specific unresolved evidence

| Item | What this review establishes | What it does not establish |
|---|---|---|
| Metadata-component split grouping | 1,000 distinct IDs; no cross-split component | BioSample or isolate independence |
| BioSample | Manifest has no BioSample column | BioSample joins or shared-sample exclusions |
| Sequence homology | No sequence data processed in this review | Near-duplicate or homology independence |
| Source terms | NCBI and upstream repository policies reviewed at general level | Per-submitter rights or redistribution clearance for all 1,000 records |
| Pilot provenance | Existing 19 NOT_VERIFIED and one REVIEW_REQUIRED states retained | Independent identity/provenance for the 20 pilot records |
| Full-cohort acquisition | Existing 20/1,000 count reconciled | Acquisition of the remaining 980 |
| Sealed-test custody | Existing policy document reviewed | Named custodian, access controls or authorization |

## 5. No status promotion

This review intentionally does not:
- mark any record provenance VERIFIED;
- mark any record ELIGIBLE;
- remove the provisional quarantine on `GCF_000176475.1`;
- change source labels, accessions or split assignments;
- assert species-, BioSample- or sequence-homology independence;
- assign an Evaluation Custodian or fabricate reviewer approval;
- authorize biological sequence processing, feature generation, classifier fitting or sealed-test access.

## 6. Remaining gates before the classifier-training phase

The following remain real blockers, not administrative wording gaps:

1. The remaining 980 proposed assemblies are not acquired.
2. Record-level provenance and source-term review are incomplete.
3. The six Feature Contract items FC-01, FC-04, FC-05, FC-06, FC-07 and FC-09 remain OPEN pending qualified review and subsequent owner approval.
4. BioSample/assembly-group relationships and sequence-homology independence are not established.
5. Sealed-test custody has no assigned custodian or authorization record.
6. The evaluation protocol is still unpopulated.
7. No biological feature matrix, fitted classifier, k-mer baseline or biological evaluation result exists.

The existing owner-approved principles (preserve original bases, provisional maximum of 64 windows, reference orientation initially, and no fabricated observations) remain recorded. They do not resolve the detailed feature rules.

## 7. Actions intentionally not performed

This metadata-only review did not retrieve additional genome assemblies, inspect/decompress sequence files, perform sequence comparison, generate biological representations or embeddings, load the encoder, fit/evaluate a biological classifier, access sealed-test outcomes, or alter any Git state.

## 8. References checked

- NCBI, *NCBI Website and Data Usage Policies and Disclaimers*: https://www.ncbi.nlm.nih.gov/home/about/policies/
- NCBI, *Genome assembly versioning and status*: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/policies-annotation/genome-processing/version-status/
- PathogenFinder2 pinned repository README: https://github.com/genomicepidemiology/PathogenFinder2/blob/3837caf6710da5da3038f5d1246dd82ab26e003a/README.md
- Local pinned upstream licence: `data/source_metadata/LICENSE.PathogenFinder2.txt`
- Local upstream dataset description: `data/source_metadata/DataPF2.md`
- Existing governance summary: `data/reports/phase3e/DATASET_READINESS_SUMMARY.md`

---

**Conclusion:** This review closes a narrow metadata-grouping and general source-policy documentation task. It does not close the data, provenance, feature-contract, leakage, custody or authorization gates. The project is **not ready to enter classifier training**.


## 9. Follow-up NCBI assembly metadata reconciliation

A metadata-only NCBI Datasets lookup was subsequently performed for all 1,000 accession versions in the unchanged proposal. The command returned 1,000 JSONL assembly metadata records with a one-to-one accession reconciliation and no unmatched/duplicate records. No genome package or sequence file was requested.

The detailed results and review artifacts are in `data/reports/phase3e/NCBI_METADATA_LOOKUP_REPORT_2026-11-07.md`. Key findings:
- all 1,000 records have a BioSample accession and no BioSample accession is shared across proposed splits;
- 32 BioProject IDs span proposed splits and require human relationship review;
- the five NCBI taxonomy IDs crossing proposed splits are 195, 33038, 40324, 550 and 61645;
- 67 assemblies are marked suppressed, 5 previous, and 12 have a current accession different from the proposed accession;
- 98 records have failed, inconclusive or missing NCBI taxonomy-check status;
- a 148-record metadata review queue was created, with overlapping flags.

This closes only the metadata lookup and identical-BioSample-ID cross-split check. It does not establish source phenotype truth, per-submitter rights, independent isolate identity, sequence-homology independence or final eligibility. No ledger status, source accession, label or split was promoted or changed.
