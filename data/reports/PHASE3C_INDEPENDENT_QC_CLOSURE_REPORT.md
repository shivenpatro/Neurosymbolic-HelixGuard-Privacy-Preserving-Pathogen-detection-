# HelixGuard Phase 3C.1 — Independent QC Closure Report

**Run timestamp (UTC):** 2026-11-06T12:08:48.097122+00:00  
**QC module version:** helixguard-phase3c-fasta-qc-v2  
**Pilot manifest SHA-256:** 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f  

## Executive summary

| Check | Result |
|---|---|
| Total pilot records | 20 |
| Archive files found | 20 / 20 |
| gzip integrity OK | 20 / 20 |
| PASS_PARSE (clean) | 20 |
| PASS_PARSE_WITH_FLAGS | 0 |
| FAIL_ALPHABET (invalid chars) | 0 |
| Other failures | 0 |
| Compressed SHA-256 match historical | ALL MATCH |
| QC metric discrepancies vs historical | 0 record(s) |
| Provenance REVIEW_REQUIRED | 1 record(s) |

## Compressed archive SHA-256 — independent vs historical

| # | Accession | Compressed SHA-256 (independent) | Historical match |
|---|---|---|---|
| 1 | `GCF_000176475.1` | cdac207fa973107c8162efa5aa1734fa... | MATCH |
| 2 | `GCF_017142405.1` | 401694c088a4ac1fa5bc1ccce349e89b... | MATCH |
| 3 | `GCF_001051865.1` | 4ff9dec0368167767d34efccd2cb0c2b... | MATCH |
| 4 | `GCF_001143845.1` | 581f3cbe9d94fce1b3e866c7f7c410b9... | MATCH |
| 5 | `GCF_015547765.1` | d1c5f4336fd7b54ad372a317ad961957... | MATCH |
| 6 | `GCF_000162915.1` | cb08b9eb894efc84b9b7537bfb647219... | MATCH |
| 7 | `GCF_002216125.1` | a99ce57983e44124266fcc9c7cddaae2... | MATCH |
| 8 | `GCF_022856945.1` | 452a7fc9b7051efc60b6c46be2b1be94... | MATCH |
| 9 | `GCF_000599185.2` | 48ac7fb2ca406f3d6efbe453d7d3fe56... | MATCH |
| 10 | `GCF_900407825.1` | 1348232b07f17464f04d2a4d8f34f505... | MATCH |
| 11 | `GCF_019730595.1` | 6f173307c3674e3ced79330997f6514f... | MATCH |
| 12 | `GCF_015712265.1` | dc7229c4c0700d6ca6f5f02714c4da23... | MATCH |
| 13 | `GCF_020532005.1` | 097b26726feef2dfccd778aebef88b7f... | MATCH |
| 14 | `GCF_016107525.1` | 852b998f8a3f60cf6a696e3ea7c63dca... | MATCH |
| 15 | `GCF_001022835.1` | 06616045f8042d34a8d14ef56d103c98... | MATCH |
| 16 | `GCF_003584065.1` | 3ed672393f08526899068387349b4dc4... | MATCH |
| 17 | `GCF_013293745.1` | c45702f9a14a60811175013a7d18d96e... | MATCH |
| 18 | `GCF_001482625.1` | 1ee4b053e54a0d709aaa9c0c60e625af... | MATCH |
| 19 | `GCF_016428425.1` | a4ce51b239e9e625e24da0cf37dd721f... | MATCH |
| 20 | `GCF_902387675.1` | fedd158bbcc2df2afaf8ca7853892536... | MATCH |

## Independent FASTA QC metrics (v2 module)

| # | Accession | Status | Contigs | Total bp | GC(ACGT) | GC(all) | N count | IUPAC-nonN | Invalid | N50 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `GCF_000176475.1` | PASS_PARSE | 117 | 1,606,758 | 0.4208 | 0.4208 | 31 | 0 | 0 | 265860 |
| 2 | `GCF_017142405.1` | PASS_PARSE | 13 | 5,839,544 | 0.5822 | 0.5822 | 0 | 0 | 0 | 5235632 |
| 3 | `GCF_001051865.1` | PASS_PARSE | 20 | 5,201,657 | 0.5953 | 0.5953 | 0 | 0 | 0 | 946166 |
| 4 | `GCF_001143845.1` | PASS_PARSE | 125 | 2,238,894 | 0.3962 | 0.3957 | 2519 | 0 | 0 | 61899 |
| 5 | `GCF_015547765.1` | PASS_PARSE | 105 | 6,368,231 | 0.4270 | 0.4269 | 1257 | 0 | 0 | 142162 |
| 6 | `GCF_000162915.1` | PASS_PARSE | 18 | 3,251,636 | 0.4382 | 0.4373 | 6900 | 0 | 0 | 432343 |
| 7 | `GCF_002216125.1` | PASS_PARSE | 4 | 5,600,741 | 0.3530 | 0.3530 | 0 | 0 | 0 | 5498820 |
| 8 | `GCF_022856945.1` | PASS_PARSE | 55 | 5,575,283 | 0.5782 | 0.5780 | 1944 | 0 | 0 | 375585 |
| 9 | `GCF_000599185.2` | PASS_PARSE | 73 | 5,407,695 | 0.4372 | 0.4372 | 0 | 0 | 0 | 175435 |
| 10 | `GCF_900407825.1` | PASS_PARSE | 27 | 1,767,044 | 0.3778 | 0.3778 | 0 | 0 | 0 | 184395 |
| 11 | `GCF_019730595.1` | PASS_PARSE | 44 | 5,874,171 | 0.5677 | 0.5676 | 1452 | 0 | 0 | 445356 |
| 12 | `GCF_015712265.1` | PASS_PARSE | 178 | 7,608,567 | 0.6742 | 0.6742 | 0 | 0 | 0 | 107739 |
| 13 | `GCF_020532005.1` | PASS_PARSE | 150 | 3,905,499 | 0.4585 | 0.4585 | 0 | 0 | 0 | 261886 |
| 14 | `GCF_016107525.1` | PASS_PARSE | 41 | 3,427,332 | 0.4297 | 0.4297 | 0 | 0 | 0 | 199424 |
| 15 | `GCF_001022835.1` | PASS_PARSE | 28 | 4,668,469 | 0.5569 | 0.5569 | 0 | 0 | 0 | 410780 |
| 16 | `GCF_003584065.1` | PASS_PARSE | 515 | 7,002,279 | 0.6793 | 0.6793 | 0 | 0 | 0 | 27074 |
| 17 | `GCF_013293745.1` | PASS_PARSE | 41 | 1,714,041 | 0.3169 | 0.3169 | 0 | 0 | 0 | 171977 |
| 18 | `GCF_001482625.1` | PASS_PARSE | 62 | 4,819,287 | 0.5545 | 0.5544 | 298 | 0 | 0 | 274344 |
| 19 | `GCF_016428425.1` | PASS_PARSE | 135 | 5,123,305 | 0.5476 | 0.5473 | 3025 | 0 | 0 | 191615 |
| 20 | `GCF_902387675.1` | PASS_PARSE | 51 | 3,325,234 | 0.3801 | 0.3800 | 551 | 0 | 0 | 206333 |

## Discrepancies vs historical Phase 3C QC

No discrepancies detected. Independent v2 QC metrics match historical values within tolerance.

## Provenance review

| # | Accession | Organism | Local metadata | Flag | Note |
|---|---|---|---|---|---|
| 1 | `GCF_000176475.1` | Gardnerella vaginalis AMD | Yes | **REVIEW_REQUIRED** | assembly_status=suppressed; taxonomy_check_status=Failed; ani_match=mismatch; be |
| 2 | `GCF_017142405.1` | Serratia marcescens | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 3 | `GCF_001051865.1` | Serratia marcescens | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 4 | `GCF_001143845.1` | Streptococcus pneumoniae | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 5 | `GCF_015547765.1` | Bacteroides thetaiotaomicron | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 6 | `GCF_000162915.1` | Prevotella oris F0302 | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 7 | `GCF_002216125.1` | Bacillus cereus | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 8 | `GCF_022856945.1` | Klebsiella quasipneumoniae | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 9 | `GCF_000599185.2` | Bacteroides fragilis str. 3976T8 | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 10 | `GCF_900407825.1` | Haemophilus influenzae | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 11 | `GCF_019730595.1` | Klebsiella variicola | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 12 | `GCF_015712265.1` | Burkholderia sp. 9777_1386 | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 13 | `GCF_020532005.1` | Lactiplantibacillus pentosus | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 14 | `GCF_016107525.1` | Psychrobacter aquimaris | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 15 | `GCF_001022835.1` | Enterobacter hormaechei subsp. steigerwaltii | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 16 | `GCF_003584065.1` | Burkholderia pseudomallei | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 17 | `GCF_013293745.1` | Campylobacter coli | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 18 | `GCF_001482625.1` | Enterobacter asburiae | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 19 | `GCF_016428425.1` | Enterobacter hormaechei | No | **OK** | No local NCBI metadata available; status not independently verified. |
| 20 | `GCF_902387675.1` | Enterococcus mundtii | No | **OK** | No local NCBI metadata available; status not independently verified. |

## ⚠ GCF_000176475.1 — REVIEW_REQUIRED (Gardnerella vaginalis AMD)

Local NCBI metadata (`ncbi_summary.jsonl`) confirms:

- `assembly_status`: **suppressed**
- `suppression_reason`: *This record was removed by RefSeq staff. Reason: unverified source organism.*
- `taxonomy_check_status`: **Failed**
- `ani_match_status`: **mismatch**
- Best ANI match: **Gardnerella leopoldii** (GCA_003293675.1, ANI 98.69%, category=type)
- Submitted organism: **Gardnerella vaginalis**
- Submitted ANI to Gardnerella vaginalis type: only 87.85% (25% assembly coverage)

**Interpretation**: The assembly was suppressed because the submitted organism name is incorrect.
The sequence is likely from *Gardnerella leopoldii*, not *G. vaginalis*.
The PathogenFinder2 label (Pathogenic) was assigned to the submitted organism name and may
not reflect the biology of the actual sequenced organism.

> [!CAUTION]
> **Action required from Shiven before Phase 3D:**
> Decide whether GCF_000176475.1 should be:
> 1. Excluded from modelling (recommended — suppressed, organism mismatch);
> 2. Retained with explicit uncertainty flag;
> 3. Replaced (requires separate approval and manifest update).
> The FASTA file is preserved unchanged. The source label is not modified.

## Implementation corrections in v2 QC module

| Issue | v1 (Phase 3C inline) | v2 (this audit) |
|---|---|---|
| Invalid char in contig | File still marked PASS_PARSE | File marked FAIL_ALPHABET |
| Duplicate detection | Mixed header/sequence check | Separate: duplicate_headers, duplicate_primary_ids, duplicate_sequences |
| Hash naming | compressed only, named fna_gz_sha256 | compressed_gz_sha256 AND decompressed_fasta_sha256, clearly named |
| GC denominator | ACGT only (not documented) | Both gc_fraction_acgt_denom and gc_fraction_all_denom, documented |
| Exception handling | try/except → may still mark PASS | Structured FAIL_GZIP / FAIL_ENCODING / FAIL_EXCEPTION |

Unit tests: `docs/data/test_phase3c_fasta_qc_v2.py` — 29 tests, all PASS.

## Scope and boundaries

- No data was downloaded. All validation used files already in `data/genomes/pilot20_v1/`.
- No model inference, embeddings, classifier training, CKKS keys, commits or pushes occurred.
- Original manifests, Phase 3C reports and pilot manifest are preserved byte-for-byte.
- The 20 selected records, source labels, partition assignments and selection seed are unchanged.
- For 19 of 20 records, no local NCBI metadata file was available; their detailed provenance is NOT independently verified.
- Modelling eligibility for GCF_000176475.1 is pending explicit owner decision.

## Output files

- `data/manifests/bacterial_pilot20_independent_qc_v2.csv`
- `data/manifests/bacterial_pilot20_archive_hashes_v2.csv`
- `data/manifests/bacterial_pilot20_provenance_review_v2.csv`
- `data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md` (this file)
- `data/reports/phase3c_independent_validation_v2.json`
- `docs/data/phase3c_fasta_qc_v2.py` — improved QC module
- `docs/data/test_phase3c_fasta_qc_v2.py` — 29 unit tests, all PASS

STOP after Phase 3C.1. Awaiting owner approval before Phase 3D.