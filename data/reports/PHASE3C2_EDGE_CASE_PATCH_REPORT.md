# HelixGuard Phase 3C.2 — Edge-Case Patch Correction Report

**Run timestamp (local):** 2026-11-06T19:11 IST (UTC 13:41)  
**QC module version:** `helixguard-phase3c-fasta-qc-v2-p3`  
**Pilot manifest SHA-256:** `83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f` (unchanged)

---

## 1. Executive summary

| Item | Result |
|---|---|
| New test suite v2p3 (38 tests) | **38 / 38 PASS** — exit code 0 |
| Regression suite v2p2 (35 tests) | **35 / 35 PASS** — exit code 0 |
| Original regression suite v2 (29 tests) | **29 / 29 PASS** — exit code 0 |
| Genuine implementation defect found | **1** |
| Defect fixed | **1** |
| Pilot genome files modified | **NO** |
| Labels / accessions / partitions modified | **NO** |
| Historical outputs overwritten | **NO** |
| Commits or pushes | **NO** |

---

## 2. Defect found and fixed

### D4 — Malformed DEFLATE payload misrouted to FAIL_EXCEPTION

| Field | Detail |
|---|---|
| **File** | `docs/data/phase3c_fasta_qc_v2.py` |
| **Function** | `analyze_gz()` |
| **Root cause** | A file with a syntactically valid gzip header but a corrupt DEFLATE payload causes CPython's `gzip.open().read()` to raise `zlib.error` (from the underlying `zlib` module). `zlib.error` was absent from the FAIL_GZIP except clause `(gzip.BadGzipFile, OSError, EOFError)`, so malformed-DEFLATE files fell through to the generic `FAIL_EXCEPTION` branch. |
| **Fix** | Added `import zlib` and added `zlib.error` to the FAIL_GZIP except clause: `except (gzip.BadGzipFile, OSError, EOFError, zlib.error)`. |
| **Test** | `TestGzipIntegrityErrors.test_malformed_deflate_returns_fail_gzip` |
| **Synthetic fixture** | `_write_malformed_deflate_gz()` — 10-byte valid gzip header + 32 bytes of garbage DEFLATE + 8-byte dummy footer. `zlib.error` is raised before the footer is reached. |

The fix is two lines total: one `import zlib` and extending the existing except tuple. No parser logic was altered.

---

## 3. Additional test strengthening

The two empty-header tests carried over from v2p2 (`test_empty_header_line`,
`test_whitespace_only_header_gives_empty_primary_id`) used `assertNotEqual(status,
"PASS_PARSE")` — necessary but not sufficient. In v2p3 these are replaced with
four separate tests that assert:

| Test | Assertion |
|---|---|
| `test_empty_header_exact_status` | `status == "PASS_PARSE_WITH_FLAGS"` (exact) |
| `test_empty_header_error_message` | `any("EMPTY_PRIMARY_ID" in e for e in errors)` |
| `test_whitespace_header_exact_status` | `status == "PASS_PARSE_WITH_FLAGS"` (exact) |
| `test_whitespace_header_error_message` | `any("EMPTY_PRIMARY_ID" in e for e in errors)` |

---

## 4. Test suite summary

**File:** `docs/data/test_phase3c_fasta_qc_v2p3.py`  
**Total tests:** 38 — **all PASS** (exit code 0)

| Class | Tests | Coverage |
|---|---|---|
| `TestInvalidCharacters` | 5 | FAIL_ALPHABET; counts preserved; IUPAC pass |
| `TestDuplicateDetection` | 4 | Duplicate headers, primary IDs, sequences; clean file |
| `TestEmptyHeaderAndId` | 5 | Empty `>` exact status + error; whitespace `>  ` exact status + error; normal header sanity |
| `TestHashes` | 5 | Names; compressed ≠ decompressed; file match; uncompressed None; order-independence |
| `TestGCCalculation` | 5 | ACGT denominator; all-bases denominator; N separates; counts; zero-denom |
| `TestErrorHandling` | 4 | FAIL_GZIP; FAIL_ENCODING; exact FAIL_STRUCTURAL; orphan sequence |
| `TestGzipIntegrityErrors` | 4 | Bad magic; truncated footer; CRC32 mismatch; **malformed DEFLATE** *(new)* |
| `TestStandardPositiveCases` | 5 | Single contig; multi-contig N50; lowercase; full IUPAC; GC |
| `TestVersionField` | 1 | Version string present; contains "v2" and "p3" |

---

## 5. Modified files

| File | Change |
|---|---|
| `docs/data/phase3c_fasta_qc_v2.py` | `import zlib`; `zlib.error` added to FAIL_GZIP clause; version → `helixguard-phase3c-fasta-qc-v2-p3`; docstring updated |
| `docs/data/test_phase3c_fasta_qc_v2p3.py` | **New** — 38-test suite |
| `data/reports/PHASE3C2_EDGE_CASE_PATCH_REPORT.md` | **New** — this report |
| `PROJECT_STATE.md` | **Appended** — checkpoint |

**Files explicitly preserved unchanged:**

`test_phase3c_fasta_qc_v2.py`, `test_phase3c_fasta_qc_v2p2.py`,
`phase3c_acquisition.py`, `phase3a_fasta_qc.py`, `test_phase3a_fasta_qc.py`,
all `bacterial_pilot20_*` manifests and CSVs (v1–v3), all `PHASE3C*` reports,
all genome archives under `data/genomes/pilot20_v1/`.

---

## 6. Scope and boundaries

- No genome files downloaded, modified or moved.
- No accessions substituted.
- No source labels changed.
- No DNABERT-S inference, embeddings or classifier training.
- No CKKS keys generated.
- No commits or pushes.
- Modelling eligibility for GCF_000176475.1 not decided.
- 8-vs-64 window extraction policy not decided.
- N-handling policy not decided.

**STOP after Phase 3C.2 edge-case patch. Awaiting owner review and explicit Phase 3D approval.**

