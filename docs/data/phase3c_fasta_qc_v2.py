"""
HelixGuard Phase 3C.1 — Improved FASTA QC utility (v2).
Phase 3C.2 targeted corrections (see PHASE3C2_FINAL_CLOSURE_REPORT.md):
  - Truncated gzip streams raise EOFError in CPython; added EOFError to the
    FAIL_GZIP catch branch so they are not misrouted to FAIL_EXCEPTION.
  - Empty or whitespace-only FASTA headers produce primary_id="".  Such
    contigs now emit an EMPTY_PRIMARY_ID error so the file receives
    PASS_PARSE_WITH_FLAGS instead of a silent PASS_PARSE.
Phase 3C.2 edge-case patch (see PHASE3C2_EDGE_CASE_PATCH_REPORT.md):
  - zlib.error is raised by CPython when the DEFLATE payload inside a
    structurally valid gzip header is corrupt.  Added zlib.error to the
    FAIL_GZIP except clause so malformed-DEFLATE files are not misrouted
    to FAIL_EXCEPTION.

Corrections over the inline analyzer used in phase3c_acquisition.py:

A. Invalid character handling
   - PASS_PARSE is returned only when ALL contig sequences contain only
     the allowed IUPAC alphabet (ACGTNRYSWKMBDHV).
   - If any invalid character is found the record-level status is
     FAIL_ALPHABET and the file-level status is FAIL_ALPHABET.
   - Counts, raw bytes and invalid characters are always preserved.

B. Duplicate detection — two separate flags:
   - duplicate_headers       : identical full FASTA header lines
   - duplicate_primary_ids   : identical first-word IDs with different descriptions
   - duplicate_sequences     : identical uppercase sequence content (different IDs)

C. Hashes — clearly named:
   - compressed_gz_sha256    : SHA-256 of the .fna.gz file on disk
   - decompressed_fasta_sha256 : SHA-256 of the raw decompressed bytes
   - ordered_sequence_sha256 : hash committing to contig order and content
   - unordered_sequence_multiset_sha256 : order-independent content hash

D. GC calculation — explicit denominator reporting:
   - gc_count                : G + C bases
   - gc_fraction_acgt_denom  : gc / (A+C+G+T)   — strict denominator
   - gc_fraction_all_denom   : gc / total_bases  — includes N and IUPAC ambiguity
   - base_counts dict includes every character seen

E. Error handling
   - During gzip decompression, gzip.BadGzipFile, OSError, EOFError and
     zlib.error                         -> FAIL_GZIP
   - UnicodeDecodeError during ASCII decoding -> FAIL_ENCODING
   - OSError while reading the compressed/plain file before parsing
                                           -> FAIL_EXCEPTION
   - Any other unexpected Exception during gzip decompression
                                           -> FAIL_EXCEPTION
   - Failed files are never marked PASS_PARSE.
   - Raw bytes of the compressed file are never altered.

Status values (file-level):
   PASS_PARSE          : all contigs parse; no IUPAC violations; no structural errors
   PASS_PARSE_WITH_FLAGS : parsed with legal IUPAC sequence content but has one
                           or more non-fatal parser flags, including
                           EMPTY_PRIMARY_ID, duplicate headers/primary IDs/
                           sequences, empty sequence records or sequence-before-
                           header structural flags
   FAIL_ALPHABET       : parsed but invalid non-IUPAC character found in at least one contig
   FAIL_GZIP           : gzip integrity check or decompression failed
   FAIL_ENCODING       : decompressed bytes are not valid ASCII
   FAIL_EXCEPTION      : unexpected error; details in errors list
   FAIL_STRUCTURAL     : empty file, no records, or sequence before first header
"""

import gzip
import hashlib
import math
import re
import statistics
import zlib
from collections import Counter
from pathlib import Path

# ── alphabet definitions ───────────────────────────────────────────────────
STRICT_ACGT   = frozenset("ACGT")
N_SYMBOL      = frozenset("N")
IUPAC_AMBIG   = frozenset("RYSWKMBDHV")          # non-N IUPAC
IUPAC_ALL     = STRICT_ACGT | N_SYMBOL | IUPAC_AMBIG   # full legal set

LONG_RUN_MIN  = 10          # descriptive threshold, not a quality cutoff
VERSION       = "helixguard-phase3c-fasta-qc-v2-p3"


# ── public entry point ─────────────────────────────────────────────────────

def analyze_gz(gz_path: Path) -> dict:
    """
    Analyze a gzip-compressed FASTA file.

    Returns a dict with:
      - file_path, compressed_gz_sha256, compressed_gz_bytes
      - decompressed_fasta_sha256, decompressed_fasta_bytes
      - status, errors
      - contig_count, total_bases, base_counts
      - gc_count, gc_fraction_acgt_denom, gc_fraction_all_denom
      - n_count, iupac_nonN_count, invalid_count, invalid_character_counts
      - n50, min_contig_length, max_contig_length, median_contig_length
      - duplicate_headers (list), duplicate_primary_ids (list),
        duplicate_sequences (dict: sha256 -> [contig_id, ...])
      - ordered_sequence_sha256, unordered_sequence_multiset_sha256
      - records (list of per-contig dicts)
    """
    gz_path = Path(gz_path)
    result = _empty_result(gz_path)

    # 1. compressed-file hash (always, even if decompression fails)
    try:
        raw_gz_bytes = gz_path.read_bytes()
        result["compressed_gz_bytes"]  = len(raw_gz_bytes)
        result["compressed_gz_sha256"] = hashlib.sha256(raw_gz_bytes).hexdigest()
        del raw_gz_bytes
    except OSError as e:
        result["status"] = "FAIL_EXCEPTION"
        result["errors"].append(f"Cannot read compressed file: {e}")
        return result

    # 2. gzip integrity + decompress
    try:
        with gzip.open(gz_path, "rb") as fh:
            raw_decompressed = fh.read()
        result["decompressed_fasta_bytes"]  = len(raw_decompressed)
        result["decompressed_fasta_sha256"] = hashlib.sha256(raw_decompressed).hexdigest()
    except (gzip.BadGzipFile, OSError, EOFError, zlib.error) as e:
        # EOFError  : truncated stream — footer missing or incomplete.
        # zlib.error: valid gzip header but corrupt DEFLATE payload.
        result["status"] = "FAIL_GZIP"
        result["errors"].append(f"{type(e).__name__}: {e}")
        return result
    except Exception as e:
        result["status"] = "FAIL_EXCEPTION"
        result["errors"].append(f"{type(e).__name__}: {e}")
        return result

    # 3. ASCII decode
    try:
        fasta_text = raw_decompressed.decode("ascii")
        del raw_decompressed
    except UnicodeDecodeError as e:
        result["status"] = "FAIL_ENCODING"
        result["errors"].append(f"UnicodeDecodeError: {e}")
        return result

    # 4. parse FASTA
    _parse_fasta(fasta_text, result)
    return result


def analyze_fasta(fasta_path: Path) -> dict:
    """
    Analyze a plain (uncompressed) FASTA file.
    compressed_gz_sha256 and compressed_gz_bytes are set to None.
    decompressed_fasta_sha256 is the SHA-256 of the raw file bytes.
    """
    fasta_path = Path(fasta_path)
    result = _empty_result(fasta_path)
    result["compressed_gz_sha256"] = None
    result["compressed_gz_bytes"]  = None

    try:
        raw = fasta_path.read_bytes()
        result["decompressed_fasta_bytes"]  = len(raw)
        result["decompressed_fasta_sha256"] = hashlib.sha256(raw).hexdigest()
        fasta_text = raw.decode("ascii")
        del raw
    except UnicodeDecodeError as e:
        result["status"] = "FAIL_ENCODING"
        result["errors"].append(f"UnicodeDecodeError: {e}")
        return result
    except OSError as e:
        result["status"] = "FAIL_EXCEPTION"
        result["errors"].append(f"Cannot read file: {e}")
        return result

    _parse_fasta(fasta_text, result)
    return result


# ── internal helpers ───────────────────────────────────────────────────────

def _empty_result(path: Path) -> dict:
    return {
        "version": VERSION,
        "file_path": str(path),
        "status": "UNKNOWN",
        "errors": [],
        "compressed_gz_bytes": None,
        "compressed_gz_sha256": None,
        "decompressed_fasta_bytes": None,
        "decompressed_fasta_sha256": None,
        "contig_count": 0,
        "total_bases": 0,
        "base_counts": {},
        "gc_count": 0,
        "gc_fraction_acgt_denom": None,
        "gc_fraction_all_denom": None,
        "strict_acgt_count": 0,
        "n_count": 0,
        "iupac_nonN_count": 0,
        "invalid_count": 0,
        "invalid_character_counts": {},
        "n50": None,
        "min_contig_length": None,
        "max_contig_length": None,
        "median_contig_length": None,
        "has_sequence_before_header": False,
        "duplicate_headers": [],
        "duplicate_primary_ids": [],
        "duplicate_sequences": {},
        "ordered_sequence_sha256": None,
        "unordered_sequence_multiset_sha256": None,
        "records": [],
    }


def _parse_fasta(fasta_text: str, result: dict) -> None:
    """Parse FASTA text and populate result in-place."""
    errors        = result["errors"]
    records       = []
    seen_headers  = {}      # full header -> [indices]
    seen_ids      = {}      # primary id  -> [indices]

    all_base_counts   = Counter()
    all_invalid       = Counter()
    ordered_hasher    = hashlib.sha256()
    contig_sha_list   = []
    has_invalid       = False

    current_header = None
    current_parts  = []
    orphan_lines   = []

    def _commit_contig():
        nonlocal has_invalid
        seq = "".join(current_parts).upper()
        primary = current_header.split()[0] if current_header.split() else ""

        # Flag empty primary identifiers (empty or whitespace-only header).
        # This is a structural anomaly that must surface as PASS_PARSE_WITH_FLAGS
        # rather than a silent PASS_PARSE.
        if primary == "":
            errors.append(f"EMPTY_PRIMARY_ID:contig_index_{len(records) + 1}")

        # duplicate tracking
        idx = len(records)
        if current_header in seen_headers:
            seen_headers[current_header].append(idx)
        else:
            seen_headers[current_header] = [idx]

        if primary in seen_ids:
            seen_ids[primary].append(idx)
        else:
            seen_ids[primary] = [idx]

        # character analysis
        char_counts = Counter(seq)
        invalid     = {c: n for c, n in char_counts.items() if c not in IUPAC_ALL}
        if invalid:
            has_invalid = True
        all_base_counts.update(char_counts)
        all_invalid.update(invalid)

        # per-contig hash
        enc = seq.encode("ascii")
        seq_sha = hashlib.sha256(enc).hexdigest()
        ordered_hasher.update(len(enc).to_bytes(8, "big"))
        ordered_hasher.update(enc)
        contig_sha_list.append(seq_sha)

        # ambiguity runs
        non_acgt_runs = [
            {"start_1based": m.start() + 1, "end_1based_incl": m.end(), "length": len(m.group())}
            for m in re.finditer(r"[^ACGT]+", seq)
        ]
        long_non_acgt = [r for r in non_acgt_runs if r["length"] >= LONG_RUN_MIN]
        longest_non_acgt = max((r["length"] for r in non_acgt_runs), default=0)
        n_runs = re.findall(r"N+", seq)
        longest_n_run = max((len(x) for x in n_runs), default=0)

        records.append({
            "contig_index": idx + 1,
            "header": current_header,
            "primary_id": primary,
            "length": len(seq),
            "strict_acgt_count": sum(char_counts.get(c, 0) for c in "ACGT"),
            "n_count": char_counts.get("N", 0),
            "iupac_nonN_count": sum(char_counts.get(c, 0) for c in IUPAC_AMBIG),
            "invalid_count": sum(invalid.values()),
            "invalid_characters": dict(sorted(invalid.items())),
            "gc_count": char_counts.get("G", 0) + char_counts.get("C", 0),
            "character_counts": dict(sorted(char_counts.items())),
            "uppercase_sequence_sha256": seq_sha,
            "long_non_acgt_runs": long_non_acgt,
            "longest_non_acgt_run": longest_non_acgt,
            "longest_n_run": longest_n_run,
            "n_run_count": len(n_runs),
            "has_invalid_chars": bool(invalid),
            "is_empty_sequence": len(seq) == 0,
        })

    # scan lines
    for lineno, raw_line in enumerate(fasta_text.splitlines(), 1):
        line = raw_line.rstrip("\r\n")
        if not line:
            continue
        if line.startswith(">"):
            if current_header is not None:
                _commit_contig()
            elif orphan_lines:
                result["has_sequence_before_header"] = True
                errors.append(f"SEQUENCE_BEFORE_FIRST_HEADER_AT_LINE_{lineno}")
            current_header = line[1:]
            current_parts = []
        elif current_header is None:
            orphan_lines.append(line)
        else:
            current_parts.append(line)

    if current_header is not None:
        _commit_contig()

    if not records:
        errors.append("NO_RECORDS_FOUND")
        result["status"] = "FAIL_STRUCTURAL"
        return

    # --- aggregate stats ---
    lengths = [r["length"] for r in records]
    total   = sum(lengths)

    # duplicate headers (full line)
    dup_headers = [h for h, idxs in seen_headers.items() if len(idxs) > 1]
    # duplicate primary IDs
    dup_ids = [pid for pid, idxs in seen_ids.items() if len(idxs) > 1]
    # duplicate sequences
    from collections import defaultdict
    sha_to_ids = defaultdict(list)
    for r in records:
        sha_to_ids[r["uppercase_sequence_sha256"]].append(r["primary_id"])
    dup_seqs = {sha: ids for sha, ids in sha_to_ids.items() if len(ids) > 1}

    if dup_headers:
        errors.append(f"DUPLICATE_HEADERS:{dup_headers}")
    if dup_ids:
        errors.append(f"DUPLICATE_PRIMARY_IDS:{dup_ids}")
    if dup_seqs:
        errors.append(f"DUPLICATE_SEQUENCES:{list(dup_seqs.keys())}")

    # empty sequence records
    for r in records:
        if r["is_empty_sequence"]:
            errors.append(f"EMPTY_SEQUENCE:{r['primary_id']}")

    # sequence before header
    if result["has_sequence_before_header"]:
        errors.append("HAS_ORPHAN_SEQUENCE_BEFORE_FIRST_HEADER")

    # GC / base counts
    gc      = all_base_counts.get("G", 0) + all_base_counts.get("C", 0)
    strict  = sum(all_base_counts.get(c, 0) for c in "ACGT")
    n_count = all_base_counts.get("N", 0)
    iupac_nonN = sum(all_base_counts.get(c, 0) for c in IUPAC_AMBIG)

    # N50
    n50 = 0
    cum = 0
    for ln in sorted(lengths, reverse=True):
        cum += ln
        if cum * 2 >= total:
            n50 = ln
            break

    # hashes
    sorted_shas = sorted(contig_sha_list)
    unordered_hash = hashlib.sha256(
        "\n".join(sorted_shas).encode("ascii")
    ).hexdigest()

    # populate result
    result["contig_count"]           = len(records)
    result["total_bases"]            = total
    result["base_counts"]            = dict(sorted(all_base_counts.items()))
    result["gc_count"]               = gc
    result["gc_fraction_acgt_denom"] = round(gc / strict, 8) if strict else None
    result["gc_fraction_all_denom"]  = round(gc / total,  8) if total  else None
    result["strict_acgt_count"]      = strict
    result["n_count"]                = n_count
    result["iupac_nonN_count"]       = iupac_nonN
    result["invalid_count"]          = sum(all_invalid.values())
    result["invalid_character_counts"] = dict(sorted(all_invalid.items()))
    result["n50"]                    = n50
    result["min_contig_length"]      = min(lengths)
    result["max_contig_length"]      = max(lengths)
    result["median_contig_length"]   = statistics.median(lengths)
    result["duplicate_headers"]      = dup_headers
    result["duplicate_primary_ids"]  = dup_ids
    result["duplicate_sequences"]    = dup_seqs
    result["ordered_sequence_sha256"]              = ordered_hasher.hexdigest()
    result["unordered_sequence_multiset_sha256"]   = unordered_hash
    result["records"]                = records

    # determine status
    if has_invalid:
        result["status"] = "FAIL_ALPHABET"
    elif errors:
        result["status"] = "PASS_PARSE_WITH_FLAGS"
    else:
        result["status"] = "PASS_PARSE"

