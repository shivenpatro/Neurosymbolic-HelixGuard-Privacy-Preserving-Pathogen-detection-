# HelixGuard Phase 3C.2 — Final QC and Provenance Corrections Closure Report

**Run timestamp (local):** 2026-11-06T18:58 IST (UTC 13:28)  
**QC module version:** `helixguard-phase3c-fasta-qc-v2-p2`  
**Pilot manifest SHA-256:** `83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f`

---

## 1. Executive summary

| Item | Result |
|---|---|
| Test suite v2p2 (35 tests) | **35 / 35 PASS** — exit code 0 |
| Test suite v2 regression (29 tests) | **29 / 29 PASS** — exit code 0 |
| Genuine implementation defects found | **3** |
| Defects fixed | **3** |
| Pilot genome files modified | **NO** |
| Labels / accessions / partitions modified | **NO** |
| Historical outputs overwritten | **NO** |
| Commits or pushes | **NO** |

---

## 2. Implementation defects found and fixed

Three genuine defects were exposed by the new test suite. Only the minimum targeted code was changed; the rest of the working parser is untouched.

### D1 — Truncated gzip stream misrouted to FAIL_EXCEPTION

| Field | Detail |
|---|---|
| **File** | `docs/data/phase3c_fasta_qc_v2.py` |
| **Function** | `analyze_gz()` |
| **Root cause** | CPython's `gzip.open().read()` raises `EOFError` when the stream is truncated before the end-of-stream marker. `EOFError` was absent from the except clause `(gzip.BadGzipFile, OSError)`, so truncated files fell through to the generic `FAIL_EXCEPTION` branch. |
| **Fix** | Added `EOFError` to the FAIL_GZIP except clause: `except (gzip.BadGzipFile, OSError, EOFError)`. Error message now includes the exception type name for traceability. |
| **Test** | `TestGzipIntegrityErrors.test_truncated_gz_returns_fail_gzip` |

### D2/D3 — Empty / whitespace-only FASTA header silently PASS_PARSE

| Field | Detail |
|---|---|
| **File** | `docs/data/phase3c_fasta_qc_v2.py` |
| **Function** | `_commit_contig()` |
| **Root cause** | A header of `>` (empty after stripping `>`) or `>  ` (whitespace only) produces `primary_id = ""` because `header.split()` returns `[]`. The parser did not flag this anomaly; the file received a silent `PASS_PARSE`. |
| **Fix** | After computing `primary`, emit `EMPTY_PRIMARY_ID:contig_index_N` into the shared `errors` list when `primary == ""`. The existing status logic promotes the file from `PASS_PARSE` to `PASS_PARSE_WITH_FLAGS` whenever `errors` is non-empty. |
| **Tests** | `TestEmptyHeaderAndId.test_empty_header_line`, `TestEmptyHeaderAndId.test_whitespace_only_header_gives_empty_primary_id` |

> [!NOTE]
> Both D2 and D3 share the same one-line fix inside `_commit_contig()`. They are numbered separately because they were exposed by distinct test inputs.

---

## 3. Test suite — Phase 3C.2 (v2p2)

**File:** `docs/data/test_phase3c_fasta_qc_v2p2.py`  
**Total tests:** 35 — **all PASS** (exit code 0)

| Class | Tests | Coverage |
|---|---|---|
| `TestInvalidCharacters` | 5 | FAIL_ALPHABET; invalid chars preserved; IUPAC pass |
| `TestDuplicateDetection` | 4 | Duplicate headers, primary IDs, sequences; clean file |
| `TestEmptyHeaderAndId` *(new)* | 3 | Empty header `>`; whitespace-only header `>  `; normal header sanity |
| `TestHashes` | 5 | Hash names; compressed ≠ decompressed; file match; uncompressed None; order-independence |
| `TestGCCalculation` | 5 | ACGT denominator; all-bases denominator; N separates fractions; counts; zero-denominator |
| `TestErrorHandling` | 4 | FAIL_GZIP; FAIL_ENCODING; empty FASTA **exact FAIL_STRUCTURAL** (not loose check); orphan sequence |
| `TestGzipIntegrityErrors` *(new)* | 3 | Truncated footer → FAIL_GZIP; CRC32 mismatch → FAIL_GZIP; bad magic → FAIL_GZIP |
| `TestStandardPositiveCases` | 5 | Single contig; multi-contig N50; lowercase; full IUPAC; GC hand-calc |
| `TestVersionField` | 1 | Version string present; contains "v2" |

**Improvements over v2 test suite:**

| Issue | v2 test | v2p2 test |
|---|---|---|
| Empty FASTA status check | Loose: `assertIn(status, ("FAIL_STRUCTURAL", ...))` | Exact: `assertEqual(status, "FAIL_STRUCTURAL")` |
| Empty/whitespace header | Not tested | `TestEmptyHeaderAndId` — 3 tests |
| Truncated gzip | Not tested | `test_truncated_gz_returns_fail_gzip` |
| CRC-error gzip | Not tested | `test_crc_error_gz_returns_fail_gzip` |
| Malformed records → not PASS_PARSE | Implicit | Explicit `assertNotEqual(status, "PASS_PARSE")` added in every FAIL test |

---

## 4. Regression — original v2 test suite

**File:** `docs/data/test_phase3c_fasta_qc_v2.py` (unchanged)  
**Result:** 29 / 29 PASS — exit code 0  
No regression introduced by the Phase 3C.2 patches.

---

## 5. Provenance CSV correction

The Phase 3C.1 `bacterial_pilot20_provenance_review_v2.csv` assigned `provenance_flag=OK` to the 19 records for which no local NCBI metadata file was available. This conflated "no finding" with "finding of OK". The v3 file corrects this.

| File | Action | SHA-256 |
|---|---|---|
| `bacterial_pilot20_provenance_review_v2.csv` | **Preserved unchanged** | `CC13CBA75B351C8F90B208F32E3D9EC9E0ED80E1D64F53AC8219D80AB9F00ED7` |
| `bacterial_pilot20_provenance_review_v3.csv` | **New** | (see file) |

**Changes in v3:**
- 19 records with no local metadata: `provenance_flag` changed from `OK` → `NOT_VERIFIED`; `provenance_note` updated to state explicitly that provenance status has NOT been independently confirmed.
- `GCF_000176475.1` (`provenance_flag` remains `REVIEW_REQUIRED`): `provenance_note` expanded to:
  - Report the exact recorded NCBI metadata values (assembly_status, taxonomy_check_status, ani_match_status, ANI percentages, coverage).
  - Explicitly state these values come from the local `ncbi_summary.jsonl` obtained in Phase 3A and represent NCBI-computed metadata.
  - Distinguish this from an independent species identification performed within this project.
  - Confirm source label is not modified; modelling eligibility pending owner decision.

---

## 6. ⚠ GCF_000176475.1 — REVIEW_REQUIRED (unchanged)

The following facts are recorded in `data/genomes/pilot20_v1/pf2_GCF_000176475.1/ncbi_summary.jsonl` (obtained Phase 3A from NCBI datasets API):

| Field | Value |
|---|---|
| `assembly_status` | `suppressed` |
| `suppression_reason` | *"This record was removed by RefSeq staff … Reason: unverified source organism"* |
| `taxonomy_check_status` | `Failed` |
| `ani_match_status` | `mismatch` |
| Best ANI match (NCBI-recorded) | Gardnerella leopoldii — GCA_003293675.1, 98.69% ANI, type-strain category |
| Submitted ANI to G. vaginalis type | 87.85% (25% assembly coverage) |

**Important distinction:** The ANI values above are recorded in the NCBI-provided metadata file. This project has not independently computed ANI or performed its own species identification. The NCBI metadata indicates the submitted organism name is inconsistent with the assembly sequence; it does not constitute a definitive independent species identification by this project.

The PathogenFinder2 label (`Pathogenic`) was assigned based on the submitted organism name. The FASTA file is preserved byte-for-byte. The source label is not modified.

> [!CAUTION]
> **Owner decision required before Phase 3D:**  
> Decide whether GCF_000176475.1 should be:  
> 1. **Excluded from modelling** (recommended — NCBI-recorded metadata indicates assembly suppressed, organism name inconsistency);  
> 2. **Retained with explicit uncertainty flag**;  
> 3. **Replaced** (requires separate manifest amendment and explicit owner approval).

---

## 7. DNABERT-S compatibility status

> [!IMPORTANT]
> The following facts are stated for record-keeping. No action is taken in Phase 3C.2.

**FASTA QC pass/fail is not equivalent to DNABERT-S wrapper acceptance.**

| Fact | Detail |
|---|---|
| This module's acceptance criterion | IUPAC alphabet (ACGTNRYSWKMBDHV) + no structural errors |
| Phase 2B tested DNABERT-S wrapper | Rejects N bases during tokenisation |
| Pilot records containing N bases | **9 of 20** |
| Records with N | GCF_000176475.1 (31), GCF_001143845.1 (2,519), GCF_015547765.1 (1,257), GCF_000162915.1 (6,900), GCF_022856945.1 (1,944), GCF_019730595.1 (1,452), GCF_001482625.1 (298), GCF_016428425.1 (3,025), GCF_902387675.1 (551) |
| Original sequences | Preserved unchanged |
| Authorized N-handling policy | **None** — no masking, replacement or exclusion policy is authorized in Phase 3C.2. Policy must be decided explicitly before Phase 3D window extraction. |

---

## 8. Modified files (complete list)

| File | Change | Exit code |
|---|---|---|
| `docs/data/phase3c_fasta_qc_v2.py` | Targeted patch: EOFError → FAIL_GZIP; empty primary_id → PASS_PARSE_WITH_FLAGS. Version → `helixguard-phase3c-fasta-qc-v2-p2` | — |
| `docs/data/test_phase3c_fasta_qc_v2p2.py` | **New** — 35-test suite, Phase 3C.2 | exit 0 |
| `data/manifests/bacterial_pilot20_provenance_review_v3.csv` | **New** — 19 records NOT_VERIFIED; GCF_000176475.1 note expanded | — |
| `data/reports/phase3c2_validation.json` | **New** — machine-readable validation record | — |
| `data/reports/PHASE3C2_FINAL_CLOSURE_REPORT.md` | **New** — this report | — |
| `PROJECT_STATE.md` | **Appended** — Phase 3C.2 checkpoint | — |

**Files explicitly preserved unchanged:**

- `docs/data/test_phase3c_fasta_qc_v2.py`
- `docs/data/phase3c_acquisition.py`
- `docs/data/phase3a_fasta_qc.py`
- `docs/data/test_phase3a_fasta_qc.py`
- `data/manifests/bacterial_pilot20_manifest.csv`
- `data/manifests/bacterial_pilot20_retrieval_receipt.csv`
- `data/manifests/bacterial_pilot20_sequence_qc.csv`
- `data/manifests/bacterial_pilot20_sequence_hashes.csv`
- `data/manifests/bacterial_pilot20_independent_qc_v2.csv`
- `data/manifests/bacterial_pilot20_archive_hashes_v2.csv`
- `data/manifests/bacterial_pilot20_provenance_review_v2.csv`
- `data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md`
- `data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md`
- `data/reports/phase3c_independent_validation_v2.json`
- All genome files under `data/genomes/pilot20_v1/`

---

## 9. Scope and boundaries

- No genome files downloaded, modified or moved.
- No accessions substituted.
- No source labels changed.
- No DNABERT-S inference, embeddings or classifier training.
- No CKKS keys generated.
- No commits or pushes.
- Modelling eligibility for GCF_000176475.1 not decided.
- 8-vs-64 window extraction policy not decided.

**STOP after Phase 3C.2. Awaiting owner review and explicit Phase 3D approval.**

