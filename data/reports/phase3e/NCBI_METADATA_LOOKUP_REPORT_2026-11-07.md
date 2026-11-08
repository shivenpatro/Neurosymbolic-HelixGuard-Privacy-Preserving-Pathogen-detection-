# NCBI assembly metadata lookup — 7 November 2026

**Scope:** NCBI Datasets assembly metadata only. No genome packages, FASTA, sequence reports or new sequence comparisons were requested.
**Tool:** NCBI Datasets CLI 18.41.0.
**Retrieval:** one metadata-summary command using the 1,000 accession list derived from the unchanged proposed manifest.
**Exit status:** 0.
**Classifier status:** NOT TRAINED.
**Eligibility promotion:** NONE.

## 1. Accession reconciliation

- Proposed manifest rows: 1000
- NCBI metadata JSONL records: 1000
- Matched unique accession records: 1000
- Unmatched records: 0
- Duplicate/non-unit accession matches: 0
- Records whose current accession differs from the requested accession: 12

All 1,000 requested accessions reconciled one-to-one with the returned metadata records.

## 2. Current assembly status

| NCBI assembly status | Records |
|---|---:|
| current | 928 |
| previous | 5 |
| suppressed | 67 |

## 3. BioSample, BioProject and taxonomy metadata

| Metadata field | Missing records |
|---|---:|
| BioSample accession | 0 |
| BioProject accession | 0 |
| Submitter | 0 |
| NCBI organism taxonomy ID | 0 |

### BioSample IDs shared across proposed splits

- Cross-split BioSample groups: 0
- Distinct BioSample IDs with cross-split membership are listed in `ncbi_metadata_relationships.csv`.
- Same-BioSample records across splits are metadata relationship flags requiring review; they are not automatically re-labelled or reassigned.

### BioProject IDs shared across proposed splits

- Cross-split BioProject groups: 32
- BioProject membership is a project-level relationship and is not, on its own, proof that two records are the same biological sample.

### NCBI taxonomy IDs shared across proposed splits

- Cross-split NCBI taxonomy-ID groups: 5
- These NCBI assembly taxonomy IDs are reported separately from the PathogenFinder2 source phenotype taxonomy IDs in the proposed manifest.

## 4. NCBI taxonomy-check metadata

| NCBI taxonomy check status | Records |
|---|---:|
| Failed | 29 |
| Inconclusive | 46 |
| NOT_REPORTED | 23 |
| OK | 902 |

| NCBI ANI match status (reported categorical field) | Records |
|---|---:|
| NOT_REPORTED | 23 |
| below_threshold_match | 19 |
| below_threshold_mismatch | 39 |
| derived_species_match | 97 |
| genus_match | 82 |
| low_coverage | 14 |
| mismatch | 34 |
| species_match | 670 |
| subspecies_match | 18 |
| synonym_match | 4 |

These are categorical status fields reported by NCBI. This report did not calculate ANI, compare sequences or independently validate the NCBI result. Any non-OK, missing or unexpected state must be manually reviewed; it is not an automatic label change or eligibility decision.

## 5. Generated metadata-only artifacts

- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_assembly_metadata.jsonl` — raw NCBI assembly metadata summary.
- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_by_accession.csv` — one reconciled row per proposed accession.
- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_relationships.csv` — BioSample, BioProject and NCBI taxonomy-ID group membership.
- `data/reports/phase3e/NCBI_METADATA_LOOKUP_REPORT_2026-11-07.md` — this report.

## 6. Governance interpretation

This lookup improves metadata availability for all 1,000 proposed records. It does not itself complete provenance review. In particular:
- metadata presence does not prove the original phenotype assertion;
- assembly status does not establish suitability for the proposed study;
- BioProject sharing is not equivalent to shared BioSample;
- an NCBI taxonomy check is not an independent project-side biological review;
- an NCBI-provided ANI category is not a new HelixGuard sequence-homology assessment;
- public availability does not resolve every submitter-specific right or redistribution term.

No field in the existing acquisition, provenance or eligibility ledgers was promoted by this script. The 20-acquired / 980-outstanding counts remain unchanged; no sequence archive was acquired.

## 7. Explicit non-execution statement

This script reads only the proposed metadata manifest and the NCBI JSONL assembly metadata response. It does not read or process FASTA, genome archives, sequence reports or model representations; it does not calculate sequence similarity, train/evaluate a classifier, access sealed-test performance outcomes or alter Git state.


## 8. Metadata review queue and relationship findings

A second read-only pass created `metadata_lookup_2026-11-07/ncbi_metadata_review_queue.csv`. It contains **148 unique accessions** with at least one metadata flag for human review.

| Review condition | Records |
|---|---:|
| Assembly status is not `current` | 72 |
| NCBI taxonomy check is not `OK` or is missing | 98 |
| NCBI categorical ANI status is mismatch, below-threshold mismatch, low coverage or missing | 110 |
| Current accession differs from proposed accession | 12 |
| **Unique records in review queue** | **148** |

The condition counts overlap and must not be added. By proposed split, the 148 unique queued accessions are 96 training, 26 validation and 26 sealed-test records.

Specific assembly states: 67 `suppressed`, 5 `previous`, 928 `current`. The 12 current-accession differences are recorded for review; the proposed manifest and accession versions were not silently replaced.

### Confirmed metadata relationship results

- **BioSample:** all 1,000 reports include a BioSample accession; zero BioSample accessions occur across different proposed splits. This resolves the narrow question of identical BioSample accession reuse across the 600/200/200 partition metadata. It does not prove independent isolates or exclude aliases/related submissions not represented by the same BioSample ID.
- **BioProject:** 32 BioProject accessions span more than one proposed split. BioProject is a project-level relationship and may contain distinct samples; each group requires review before deciding whether it creates a leakage concern.
- **NCBI taxonomy ID:** five NCBI taxonomy IDs cross proposed splits: 195, 33038, 40324, 550 and 61645. These exactly match the five known taxonomy intersections already retained in the original leakage register.
- **Metadata component ID:** the proposed manifest still contains 1,000 distinct component IDs and no component crossing splits.

### Interpretation

The shared-BioSample-ID check is now supported by a 1,000-record NCBI metadata lookup rather than left entirely unassessed. The BioProject relationship review, taxonomy overlap limitation, NCBI status flags, provenance validation and homology independence remain open. No sample was excluded or reassigned automatically. The 148-row queue is a review aid, not an eligibility decision.

### Additional artifact

- `data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_review_queue.csv` — 148 unique accessions with one or more NCBI metadata review flags.
