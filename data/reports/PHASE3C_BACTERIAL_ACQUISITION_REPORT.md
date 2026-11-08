# HelixGuard Phase 3C — Bacterial Genome Acquisition Pilot Report

**Run timestamp (UTC):** 2026-11-06T10:03:44.290246+00:00  
**Pilot manifest SHA-256:** 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f  
**Pilot size:** 20 records (15 Pathogenic / 5 No Pathogenic)  
**Source:** NCBI FTP via HTTPS  
**File type:** *_genomic.fna.gz  

## Summary

| Outcome | Count |
|---|---:|
| SUCCESS (downloaded + QC run) | 20 |
| SUPPRESSED / NOT FOUND | 0 |
| FAILED (network/download) | 0 |
| NOT ATTEMPTED | 0 |
| **Total** | **20** |

Phase 3C passes only for records with verified sequence files. The count of verified retrievals is **20** of 20.

## Per-record retrieval status

| # | Accession | Organism | Label | Partition | Status | Size (bytes) | SHA-256 (first 16) | QC |
|---|---|---|---|---|---|---|---|---|
| 1 | `GCF_000176475.1` | Gardnerella vaginalis AMD | PATHOGEN | 1 | SUCCESS | 478,861 | cdac207fa973107c... | PASS_PARSE |
| 2 | `GCF_017142405.1` | Serratia marcescens | PATHOGEN | 1 | SUCCESS | 1,700,617 | 401694c088a4ac1f... | PASS_PARSE |
| 3 | `GCF_001051865.1` | Serratia marcescens | PATHOGEN | 1 | SUCCESS | 1,524,632 | 4ff9dec036816776... | PASS_PARSE |
| 4 | `GCF_001143845.1` | Streptococcus pneumoniae | PATHOGEN | 1 | SUCCESS | 660,634 | 581f3cbe9d94fce1... | PASS_PARSE |
| 5 | `GCF_015547765.1` | Bacteroides thetaiotaomicron | PATHOGEN | 1 | SUCCESS | 1,909,189 | d1c5f4336fd7b54a... | PASS_PARSE |
| 6 | `GCF_000162915.1` | Prevotella oris F0302 | NON | 1 | SUCCESS | 964,593 | cb08b9eb894efc84... | PASS_PARSE |
| 7 | `GCF_002216125.1` | Bacillus cereus | NON | 1 | SUCCESS | 1,635,358 | a99ce57983e44124... | PASS_PARSE |
| 8 | `GCF_022856945.1` | Klebsiella quasipneumoniae | PATHOGEN | 2 | SUCCESS | 1,649,613 | 452a7fc9b7051efc... | PASS_PARSE |
| 9 | `GCF_000599185.2` | Bacteroides fragilis str. 3976T8 | PATHOGEN | 2 | SUCCESS | 1,616,748 | 48ac7fb2ca406f3d... | PASS_PARSE |
| 10 | `GCF_900407825.1` | Haemophilus influenzae | PATHOGEN | 2 | SUCCESS | 521,370 | 1348232b07f17464... | PASS_PARSE |
| 11 | `GCF_019730595.1` | Klebsiella variicola | PATHOGEN | 2 | SUCCESS | 1,738,300 | 6f173307c3674e3c... | PASS_PARSE |
| 12 | `GCF_015712265.1` | Burkholderia sp. 9777_1386 | PATHOGEN | 2 | SUCCESS | 2,154,655 | dc7229c4c0700d6c... | PASS_PARSE |
| 13 | `GCF_020532005.1` | Lactiplantibacillus pentosus | NON | 2 | SUCCESS | 1,168,303 | 097b26726feef2df... | PASS_PARSE |
| 14 | `GCF_016107525.1` | Psychrobacter aquimaris | NON | 2 | SUCCESS | 1,025,026 | 852b998f8a3f60cf... | PASS_PARSE |
| 15 | `GCF_001022835.1` | Enterobacter hormaechei subsp. steigerwaltii | PATHOGEN | 4 | SUCCESS | 1,387,704 | 06616045f8042d34... | PASS_PARSE |
| 16 | `GCF_003584065.1` | Burkholderia pseudomallei | PATHOGEN | 4 | SUCCESS | 1,976,391 | 3ed672393f085268... | PASS_PARSE |
| 17 | `GCF_013293745.1` | Campylobacter coli | PATHOGEN | 4 | SUCCESS | 491,649 | c45702f9a14a6081... | PASS_PARSE |
| 18 | `GCF_001482625.1` | Enterobacter asburiae | PATHOGEN | 4 | SUCCESS | 1,433,731 | 1ee4b053e54a0d70... | PASS_PARSE |
| 19 | `GCF_016428425.1` | Enterobacter hormaechei | PATHOGEN | 4 | SUCCESS | 1,529,522 | a4ce51b239e9e625... | PASS_PARSE |
| 20 | `GCF_902387675.1` | Enterococcus mundtii | NON | 4 | SUCCESS | 985,409 | fedd158bbcc2df2a... | PASS_PARSE |

## QC summary — successfully retrieved records

| Accession | Contigs | Total bp | GC | N50 | N count | Ambiguity | QC status |
|---|---:|---:|---:|---:|---:|---:|---|
| `GCF_000176475.1` | 117 | 1,606,758 | 0.4208 | 265860 | 31 | 0 | PASS_PARSE |
| `GCF_017142405.1` | 13 | 5,839,544 | 0.5822 | 5235632 | 0 | 0 | PASS_PARSE |
| `GCF_001051865.1` | 20 | 5,201,657 | 0.5953 | 946166 | 0 | 0 | PASS_PARSE |
| `GCF_001143845.1` | 125 | 2,238,894 | 0.3957 | 61899 | 2519 | 0 | PASS_PARSE |
| `GCF_015547765.1` | 105 | 6,368,231 | 0.4269 | 142162 | 1257 | 0 | PASS_PARSE |
| `GCF_000162915.1` | 18 | 3,251,636 | 0.4373 | 432343 | 6900 | 0 | PASS_PARSE |
| `GCF_002216125.1` | 4 | 5,600,741 | 0.3530 | 5498820 | 0 | 0 | PASS_PARSE |
| `GCF_022856945.1` | 55 | 5,575,283 | 0.5780 | 375585 | 1944 | 0 | PASS_PARSE |
| `GCF_000599185.2` | 73 | 5,407,695 | 0.4372 | 175435 | 0 | 0 | PASS_PARSE |
| `GCF_900407825.1` | 27 | 1,767,044 | 0.3778 | 184395 | 0 | 0 | PASS_PARSE |
| `GCF_019730595.1` | 44 | 5,874,171 | 0.5676 | 445356 | 1452 | 0 | PASS_PARSE |
| `GCF_015712265.1` | 178 | 7,608,567 | 0.6743 | 107739 | 0 | 0 | PASS_PARSE |
| `GCF_020532005.1` | 150 | 3,905,499 | 0.4585 | 261886 | 0 | 0 | PASS_PARSE |
| `GCF_016107525.1` | 41 | 3,427,332 | 0.4297 | 199424 | 0 | 0 | PASS_PARSE |
| `GCF_001022835.1` | 28 | 4,668,469 | 0.5569 | 410780 | 0 | 0 | PASS_PARSE |
| `GCF_003584065.1` | 515 | 7,002,279 | 0.6793 | 27074 | 0 | 0 | PASS_PARSE |
| `GCF_013293745.1` | 41 | 1,714,041 | 0.3169 | 171977 | 0 | 0 | PASS_PARSE |
| `GCF_001482625.1` | 62 | 4,819,287 | 0.5544 | 274344 | 298 | 0 | PASS_PARSE |
| `GCF_016428425.1` | 135 | 5,123,305 | 0.5473 | 191615 | 3025 | 0 | PASS_PARSE |
| `GCF_902387675.1` | 51 | 3,325,234 | 0.3800 | 206333 | 551 | 0 | PASS_PARSE |

## Boundaries and limitations

- No accession was substituted for any unavailable or suppressed record.
- Source labels, partition assignments, and pilot manifest remain unchanged.
- Raw genome files are stored under `data/genomes/pilot20_v1/` (gitignored).
- No model embeddings, classifier training, CKKS keys, commits or pushes occurred.
- Retrieval used NCBI public FTP via HTTPS. No mirror, alternate account or workaround was used.
- Two taxonomy IDs appear across train/test in the full 1,000-record cohort (pre-existing limitation).
- Species-disjointness and sequence homology have not been verified.
- University synopsis has not been verified in project records.

## Outputs

- `data/manifests/bacterial_pilot20_retrieval_receipt.csv`
- `data/manifests/bacterial_pilot20_sequence_qc.csv`
- `data/manifests/bacterial_pilot20_sequence_hashes.csv`
- `data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md` (this file)

STOP after pilot acquisition. Next authorized action requires owner review and explicit approval.