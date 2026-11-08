# Data requirements and provenance

## Research dataset and label semantics

Source: genomicepidemiology/PathogenFinder2, pinned repository commit 3837caf6710da5da3038f5d1246dd82ab26e003a. The source format supplies metadata and phenotype labels; it does not mean HelixGuard reuses the PathogenFinder2 protein encoder or classifier. Exact local provenance is in docs/data/DATA_SOURCE_PROVENANCE.md and phase1_source_receipt.json.

| Local source | Recorded rows | Recorded SHA-256 | Role |
|---|---:|---|---|
| data/source_metadata/METADATA_PF2DB.tsv | 21,179 | a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645 | Primary source metadata |
| data/source_metadata/METADATA_2024strain.tsv | 3,877 | 7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc | Later cohort provenance/overlap audit only |

The source main counts are 16,297 Pathogenic and 4,882 No Pathogenic; later counts are 3,703 and 174. Fourteen assemblies overlap the sources, so the later set is not automatically independent. BacSPaD is not part of this cohort.

| Raw PathoPhenotype | Preserved project label | Interpretation |
|---|---|---|
| Pathogenic | PATHOGEN_CAPACITY_HUMAN_CONTEXT | Source-defined bacterial pathogenic capacity in its human context |
| No Pathogenic | NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT | Source-defined comparison category; not universal harmlessness |
| Missing, unrecognized or unresolved assertion | UNCERTAIN_OR_CONFLICTING eligibility disposition | Never silently convert to negative; no invented uncertain examples |

CARD/VFDB hits, taxonomy and model predictions do not supply or overwrite ground truth. Raw labels remain intact even when a record/group is quarantined.

The recorded repository license is Apache-2.0. It is not blanket clearance of all underlying genome/phenotypic-data redistribution rights. Attribution and source-specific usage/redistribution terms remain review items. This package performs no new license or legal verification.

## Original source schema

The main TSV has these exact columns, in order:

Species_DBs; Strain_DBs; Origin DB; Taxonomy ID; Species abb.; Assembly Accession Genbank; FTP path genbank; Assembly Accession RefSeq; FTP path refseq; TaxID refseq; Organism Name Refseq; Infraspecific Name Refseq; version_status_refseq; assembly_level_refseq; seq_rel_date_refseq; Partition; Protein Count; PathoPhenotype.

The later TSV omits Partition and Protein Count and uses assembly_accession_genbank and assembly_accession_refseq for its accession columns. Do not assume identical schemas. CSV/TSV quoting, missing strings, historical taxonomy formatting and logical source-row numbering must be preserved.

The derived manifest fields are listed exactly below. record_id is pf2_ plus a versioned RefSeq accession. Original accession.version identifiers are required; a newer assembly is not an implicit substitute. proposed_split is a role, not a new official partition. Empty strings are missing/not applicable, never negative labels. live_genome_resolution_status and sequence_leakage_status in the original manifest are historical snapshot fields, not refreshed live certifications.

## Fixed cohort and pilot

The proposed 1,000-record manifest is data/manifests/bacterial_cohort_proposed.csv, seed 20261106, SHA-256 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a.

| Role | Original partitions | Positive | Negative | Records |
|---|---|---:|---:|---:|
| Train | 1, 2, 4 | 462 | 138 | 600 |
| Validation | 3 | 154 | 46 | 200 |
| Sealed test | 5 | 154 | 46 | 200 |

The fixed pilot is data/manifests/bacterial_pilot20_manifest.csv, algorithm helixguard-phase3a-pilot20-v1, seed 20261107, SHA-256 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f. It contains 20 existing training records: partition 1 has 5 positive/2 negative; partition 2 has 5/2; partition 4 has 5/1. No validation/test assembly is selected. Ranking uses SHA-256 over algorithm, seed, original partition, mapped label and record ID, with no sequence, model score or retrieval-success input. No record is replaced or reselected here.

**Acquisition-status correction:** the pilot was not acquired at the earlier proposal/software-audit stage. Current later repository reports record all 20 acquired and QC'd; these documents cannot truthfully describe the current records simply as “not downloaded.” This documentation task accesses metadata/reports only and performs no sequence verification or acquisition.

Later QC reports retain GCF_000176475.1 as REVIEW_REQUIRED because saved metadata says suppressed, taxonomy check failed and organism identity is questionable. Its source label is preserved; model eligibility is unresolved. For the other 19, the later report says detailed local NCBI summary metadata was unavailable. Gzip/hash/parse success is not independent validation of assembly identity, paired versions or biological phenotype.

## Required data-handling evidence before further use

Any separately authorized use needs original artifacts preserved; exact requested/returned versions and pairs; provenance/status/organism checks; explicit failures; compression/file integrity; clear compressed versus decompressed hashes; raw and normalized sequence hashes; ambiguity and contig metrics; and duplicate/group review. Do not infer those checks merely from a file's presence.

Preserve N/IUPAC characters; do not delete or replace them to satisfy the encoder. The 512-token A/C/G/T smoke wrapper does not make every FASTA model-ready. Real windowing, ambiguity handling, full/sparse coverage and assembly aggregation need review. Exact hashes cannot prove homology or species independence.

## Evidence and review boundary

Prepared from local records on 6 November 2026. Recorded results below are attributed to their reports, not newly reproduced experiments. This documentation task made no external request, read no genome archive/sequence, ran no model or classifier, and changed no existing project artifact. The package is not an access permit or a compliance certification.

Primary records: [project state](<D:/complete CSE/projects/capstone-final/PROJECT_STATE.md>); [Phase 1 contract](<D:/complete CSE/projects/capstone-final/docs/data/BACTERIAL_DATA_CONTRACT.md>); [Phase 2B report](<D:/complete CSE/projects/capstone-final/environment/PHASE2B_MODEL_SMOKE_REPORT.md>); [Phase 3A audit](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3A_METADATA_AND_CODE_AUDIT_v2.md>); [Phase 3B software report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3B_SYNTHETIC_FASTA_QC_REPORT_v2.md>); [Phase 3C blocker](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md>); [later acquisition report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md>); [later independent QC report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md>). Chronology matters: early pending/not-acquired statements do not erase later recorded acquisition, and later acquisition does not establish clearance.

## Exact derived CSV column order

The following lists are read from the current local header rows. UTF-8 CSV quoting is required; boolean values in the Phase 1 contract are lowercase true/false.

### Original proposed manifest

1. record_id
2. genbank_accession_version
3. refseq_accession_version
4. organism
5. strain
6. taxonomy_id
7. source_phenotype
8. mapped_project_label
9. original_partition
10. proposed_split
11. sampling_seed
12. later_cohort_overlap
13. source_repository_revision
14. source_metadata_sha256
15. exclusion_uncertainty_reason
16. source_metadata_file
17. source_row_number
18. strain_source_dbs
19. strain_refseq
20. organism_source_dbs
21. phenotypic_taxonomy_id
22. origin_db
23. assembly_level_refseq
24. metadata_component_id
25. metadata_group_partitions
26. metadata_group_label_conflict
27. selection_status
28. sampling_rank
29. live_genome_resolution_status
30. sequence_leakage_status

### Additional pilot columns after the original columns

1. pilot_sha256_rank
2. pilot_index
3. pilot_version
4. pilot_seed
5. pilot_source_manifest_sha256
6. pilot_requested_accession
7. pilot_original_ftp_refseq
8. pilot_original_ftp_genbank
9. pilot_original_metadata_json

pilot_original_metadata_json retains the original TSV row, including both source FTP-path fields. Those fields are provenance, not permission to execute a retrieval. Original sampling_seed and pilot_seed have different roles and remain 20261106 and 20261107 respectively.

Additional historical basis: [Phase 0 repository audit](<D:/complete CSE/projects/capstone-final/PHASE0_REPOSITORY_AUDIT.md>), [bacterial audit](<D:/complete CSE/projects/capstone-final/PHASE0_BACTERIA_DATA_AUDIT.md>), [encoder/CKKS feasibility](<D:/complete CSE/projects/capstone-final/PHASE0_MODEL_AND_CKKS_FEASIBILITY.md>), [critical path](<D:/complete CSE/projects/capstone-final/PHASE0_SOLO_CRITICAL_PATH.md>), [Phase 1 report](<D:/complete CSE/projects/capstone-final/PHASE1_REPOSITORY_DATA_CONTRACT.md>) and [data provenance](<D:/complete CSE/projects/capstone-final/docs/data/DATA_SOURCE_PROVENANCE.md>). Historical plans and approvals are limited to their documented phase scope.
