"""
Unit tests for phase3c_fasta_qc_v2.py  — Phase 3C.2 edge-case patch (v2p3)

Changes over v2p2:
  - TestGzipIntegrityErrors.test_malformed_deflate_returns_fail_gzip
      A file with a syntactically valid gzip header but an invalid DEFLATE
      payload raises zlib.error.  Must yield FAIL_GZIP (not FAIL_EXCEPTION),
      and compressed_gz_sha256 must still be populated.
  - The two prior empty-header test methods were strengthened into four tests:
      exact PASS_PARSE_WITH_FLAGS status and EMPTY_PRIMARY_ID error assertions
      for both empty and whitespace-only headers.

The v2p2 suite contains 35 tests.  Replacing two empty-header tests with four
strengthened tests adds two, and the malformed-DEFLATE test adds one: a net
increase of three.  The v2p3 suite therefore contains 38 tests.  The original
v2 suite contains 29 tests and remains a separate regression suite.

Run:
    cd docs/data
    python -B -m unittest test_phase3c_fasta_qc_v2p3 -v
  or
    python -B test_phase3c_fasta_qc_v2p3.py
"""

import gzip
import hashlib
import struct
import sys
import tempfile
import zlib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from phase3c_fasta_qc_v2 import analyze_gz, analyze_fasta, IUPAC_ALL, VERSION


# ── helpers ────────────────────────────────────────────────────────────────

def _write_fna_gz(tmpdir: Path, text: str, name: str = "test.fna.gz") -> Path:
    p = tmpdir / name
    p.write_bytes(gzip.compress(text.encode("ascii")))
    return p

def _write_fna(tmpdir: Path, text: str, name: str = "test.fna") -> Path:
    p = tmpdir / name
    p.write_bytes(text.encode("ascii"))
    return p

def _write_bad_gz(tmpdir: Path) -> Path:
    """Not a valid gzip stream at all."""
    p = tmpdir / "bad.fna.gz"
    p.write_bytes(b"\x00" * 64)
    return p

def _write_non_ascii_gz(tmpdir: Path) -> Path:
    """Valid gzip but decompressed bytes contain non-ASCII."""
    p = tmpdir / "nonascii.fna.gz"
    p.write_bytes(gzip.compress(b">a\nACGT\xff\n"))
    return p

def _write_truncated_gz(tmpdir: Path) -> Path:
    """
    Truncated gzip: valid compressed stream with its last 8 bytes (footer)
    removed.  CPython raises EOFError when the footer is unreadable.
    """
    valid = gzip.compress(b">a\nACGTACGT\n")
    p = tmpdir / "truncated.fna.gz"
    p.write_bytes(valid[:-8])
    return p

def _write_crc_error_gz(tmpdir: Path) -> Path:
    """
    Valid gzip with the CRC32 footer byte flipped.
    CPython raises OSError on CRC mismatch.
    """
    valid = gzip.compress(b">b\nACGTACGT\n")
    corrupted = bytearray(valid)
    corrupted[-8] ^= 0xFF
    p = tmpdir / "crc_error.fna.gz"
    p.write_bytes(bytes(corrupted))
    return p

def _write_malformed_deflate_gz(tmpdir: Path) -> Path:
    """
    Syntactically valid gzip header followed by a completely invalid DEFLATE
    block.  CPython's zlib raises zlib.error when it encounters the corrupted
    DEFLATE data.

    Gzip member layout:
      Bytes 0-1   : magic  \\x1f\\x8b
      Byte  2     : CM=8   (DEFLATE)
      Byte  3     : FLG=0  (no extra fields)
      Bytes 4-7   : MTIME  (4 LE bytes, set to 0)
      Byte  8     : XFL=0
      Byte  9     : OS=255 (unknown)
      Bytes 10-.. : DEFLATE payload  (replaced with garbage)
      Bytes -8..-1: CRC32 + ISIZE   (irrelevant; error raised before footer)
    """
    # 10-byte gzip header
    header = bytes([
        0x1f, 0x8b,   # magic
        0x08,          # CM = DEFLATE
        0x00,          # FLG
        0x00, 0x00, 0x00, 0x00,  # MTIME
        0x00,          # XFL
        0xff,          # OS = unknown
    ])
    # Garbage DEFLATE payload — not a valid DEFLATE stream
    garbage_deflate = b"\xff\xfe\xfd\xfc\xfb\xfa\xf9\xf8" * 4
    # Dummy footer (CRC32=0, ISIZE=0) — zlib.error is raised before this
    footer = struct.pack("<II", 0, 0)
    p = tmpdir / "malformed_deflate.fna.gz"
    p.write_bytes(header + garbage_deflate + footer)
    return p


# ── A. Invalid character handling ─────────────────────────────────────────

class TestInvalidCharacters(unittest.TestCase):
    """A. Invalid characters must yield FAIL_ALPHABET, never PASS_PARSE."""

    def test_single_invalid_char_fails(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGX\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_ALPHABET", r["errors"])
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIn("X", r["invalid_character_counts"])
        self.assertEqual(r["invalid_character_counts"]["X"], 1)
        self.assertEqual(r["invalid_count"], 1)

    def test_space_hyphen_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACG T-\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_ALPHABET")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIn(" ", r["invalid_character_counts"])
        self.assertIn("-", r["invalid_character_counts"])

    def test_invalid_in_second_contig_fails_file(self):
        """Even if the first contig is clean, one invalid contig fails the file."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">clean\nACGT\n>dirty\nACGX\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_ALPHABET")
        self.assertNotEqual(r["status"], "PASS_PARSE")

    def test_pure_iupac_passes(self):
        """All 15 IUPAC letters are legal; file must PASS_PARSE."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGTNRYSWKMBDHV\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE", r["errors"])
        self.assertEqual(r["invalid_count"], 0)

    def test_invalid_chars_preserved_in_counts(self):
        """Invalid characters are counted, never silently dropped."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAAXXX---\n")
            r = analyze_gz(p)
        self.assertEqual(r["total_bases"], 9)
        self.assertEqual(r["invalid_count"], 6)
        self.assertNotEqual(r["status"], "PASS_PARSE")


# ── B. Duplicate detection ─────────────────────────────────────────────────

class TestDuplicateDetection(unittest.TestCase):
    """B. Duplicate headers, primary IDs, and sequences reported separately."""

    def test_duplicate_full_headers(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">dup description\nACGT\n>dup description\nGGCC\n")
            r = analyze_gz(p)
        self.assertIn("dup description", r["duplicate_headers"])
        self.assertEqual(r["duplicate_sequences"], {})

    def test_duplicate_primary_id_different_descriptions(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">seq1 desc_a\nACGT\n>seq1 desc_b\nGGCC\n")
            r = analyze_gz(p)
        self.assertIn("seq1", r["duplicate_primary_ids"])
        self.assertEqual(r["duplicate_headers"], [])

    def test_duplicate_sequences_distinct_ids(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">alpha\nACGT\n>beta\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(len(r["duplicate_sequences"]), 1)
        self.assertEqual(r["duplicate_headers"], [])
        self.assertEqual(r["duplicate_primary_ids"], [])

    def test_no_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">alpha\nACGT\n>beta\nGGCC\n")
            r = analyze_gz(p)
        self.assertEqual(r["duplicate_headers"], [])
        self.assertEqual(r["duplicate_primary_ids"], [])
        self.assertEqual(r["duplicate_sequences"], {})


# ── B2. Empty headers and primary IDs (strengthened) ──────────────────────

class TestEmptyHeaderAndId(unittest.TestCase):
    """
    Empty / whitespace-only FASTA headers produce primary_id="".
    Strengthened assertions: exact status PASS_PARSE_WITH_FLAGS and
    presence of EMPTY_PRIMARY_ID in the errors list.
    """

    def test_empty_header_exact_status(self):
        """
        A header of '>' (nothing after '>') must yield exactly
        PASS_PARSE_WITH_FLAGS — not PASS_PARSE, not FAIL_*.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(
            r["status"], "PASS_PARSE_WITH_FLAGS",
            f"Empty header must yield PASS_PARSE_WITH_FLAGS; got {r['status']} "
            f"errors={r['errors']}"
        )

    def test_empty_header_error_message(self):
        """EMPTY_PRIMARY_ID must appear in the errors list for an empty header."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">\nACGT\n")
            r = analyze_gz(p)
        self.assertTrue(
            any("EMPTY_PRIMARY_ID" in e for e in r["errors"]),
            f"Expected EMPTY_PRIMARY_ID in errors; got errors={r['errors']}"
        )

    def test_whitespace_header_exact_status(self):
        """
        A header of '>  ' (whitespace only after '>') must yield exactly
        PASS_PARSE_WITH_FLAGS.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">  \nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(
            r["status"], "PASS_PARSE_WITH_FLAGS",
            f"Whitespace-only header must yield PASS_PARSE_WITH_FLAGS; "
            f"got {r['status']} errors={r['errors']}"
        )

    def test_whitespace_header_error_message(self):
        """EMPTY_PRIMARY_ID must appear in the errors list for a whitespace header."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">  \nACGT\n")
            r = analyze_gz(p)
        self.assertTrue(
            any("EMPTY_PRIMARY_ID" in e for e in r["errors"]),
            f"Expected EMPTY_PRIMARY_ID in errors; got errors={r['errors']}"
        )

    def test_normal_header_has_nonempty_primary_id(self):
        """Sanity: a normal header must yield PASS_PARSE and a non-empty primary_id."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">contig1 some description\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE", r["errors"])
        self.assertEqual(r["records"][0]["primary_id"], "contig1")


# ── C. Hashes ──────────────────────────────────────────────────────────────

class TestHashes(unittest.TestCase):
    """C. Compressed and decompressed hashes distinct and correctly named."""

    def test_hash_names_present(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            r = analyze_gz(p)
        self.assertIn("compressed_gz_sha256",        r)
        self.assertIn("decompressed_fasta_sha256",   r)
        self.assertIn("ordered_sequence_sha256",     r)
        self.assertIn("unordered_sequence_multiset_sha256", r)

    def test_compressed_differs_from_decompressed(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            r = analyze_gz(p)
        self.assertNotEqual(r["compressed_gz_sha256"], r["decompressed_fasta_sha256"])

    def test_compressed_sha256_matches_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            expected = hashlib.sha256(p.read_bytes()).hexdigest()
            r = analyze_gz(p)
        self.assertEqual(r["compressed_gz_sha256"], expected)

    def test_uncompressed_fasta_has_no_gz_hash(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna(Path(td), ">a\nACGT\n")
            r = analyze_fasta(p)
        self.assertIsNone(r["compressed_gz_sha256"])
        self.assertIsNotNone(r["decompressed_fasta_sha256"])

    def test_order_independent_hash_matches_reordered(self):
        fasta_a = ">x\nACGT\n>y\nGGCC\n"
        fasta_b = ">p\nGGCC\n>q\nACGT\n"
        with tempfile.TemporaryDirectory() as td:
            ra = analyze_gz(_write_fna_gz(Path(td), fasta_a, "a.fna.gz"))
            rb = analyze_gz(_write_fna_gz(Path(td), fasta_b, "b.fna.gz"))
        self.assertEqual(
            ra["unordered_sequence_multiset_sha256"],
            rb["unordered_sequence_multiset_sha256"],
        )
        self.assertNotEqual(ra["ordered_sequence_sha256"], rb["ordered_sequence_sha256"])


# ── D. GC calculation ─────────────────────────────────────────────────────

class TestGCCalculation(unittest.TestCase):
    """D. GC fractions with explicit denominators."""

    def test_gc_acgt_denom(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCNN\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_acgt_denom"], 4 / 6, places=6)

    def test_gc_all_denom(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCNN\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_all_denom"], 4 / 8, places=6)

    def test_denominators_differ_when_n_present(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nGCNN\n")
            r = analyze_gz(p)
        self.assertNotAlmostEqual(
            r["gc_fraction_acgt_denom"], r["gc_fraction_all_denom"], places=6
        )

    def test_n_and_iupac_counted_separately(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGTNNRY\n")
            r = analyze_gz(p)
        self.assertEqual(r["n_count"],          2)
        self.assertEqual(r["iupac_nonN_count"], 2)
        self.assertEqual(r["strict_acgt_count"], 4)
        self.assertEqual(r["total_bases"],       8)
        self.assertEqual(r["invalid_count"],     0)

    def test_no_gc_when_no_strict_bases(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nNNNN\n")
            r = analyze_gz(p)
        self.assertIsNone(r["gc_fraction_acgt_denom"])
        self.assertIsNotNone(r["gc_fraction_all_denom"])


# ── E. Exception → structured error ───────────────────────────────────────

class TestErrorHandling(unittest.TestCase):
    """E. Exceptions become structured FAIL statuses; failed records never PASS."""

    def test_bad_gzip_returns_fail_gzip(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_bad_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertTrue(len(r["errors"]) > 0)
        self.assertIsNotNone(r["compressed_gz_sha256"])

    def test_non_ascii_decompressed_returns_fail_encoding(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_non_ascii_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_ENCODING")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertTrue(any("UnicodeDecodeError" in e for e in r["errors"]))

    def test_empty_gzip_no_records_exact_status(self):
        """Empty decompressed content → exactly FAIL_STRUCTURAL."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), "")
            r = analyze_gz(p)
        self.assertEqual(
            r["status"], "FAIL_STRUCTURAL",
            f"Empty FASTA must yield FAIL_STRUCTURAL, got {r['status']}; "
            f"errors={r['errors']}"
        )
        self.assertNotEqual(r["status"], "PASS_PARSE")

    def test_sequence_before_header_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), "ACGT\n>a\nACGT\n")
            r = analyze_gz(p)
        self.assertTrue(r["has_sequence_before_header"])
        self.assertNotEqual(r["status"], "PASS_PARSE")


# ── E2. Gzip integrity: all failure modes ─────────────────────────────────

class TestGzipIntegrityErrors(unittest.TestCase):
    """
    Every gzip-integrity failure mode must yield FAIL_GZIP (not
    FAIL_EXCEPTION), and compressed_gz_sha256 must still be populated
    because the file bytes were readable even though the stream was corrupt.
    """

    def test_bad_gzip_magic_returns_fail_gzip(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_bad_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIsNotNone(r["compressed_gz_sha256"])

    def test_truncated_gz_returns_fail_gzip(self):
        """Truncated footer (last 8 bytes removed) → FAIL_GZIP."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_truncated_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP",
                         f"Truncated gz must yield FAIL_GZIP, got {r['status']}; "
                         f"errors={r['errors']}")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIsNotNone(r["compressed_gz_sha256"])
        self.assertTrue(len(r["errors"]) > 0)

    def test_crc_error_gz_returns_fail_gzip(self):
        """Corrupted CRC32 footer → FAIL_GZIP."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_crc_error_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP",
                         f"CRC-error gz must yield FAIL_GZIP, got {r['status']}; "
                         f"errors={r['errors']}")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIsNotNone(r["compressed_gz_sha256"])
        self.assertTrue(len(r["errors"]) > 0)

    def test_malformed_deflate_returns_fail_gzip(self):
        """
        A file with a syntactically valid gzip header but an invalid DEFLATE
        payload raises zlib.error.  The module must classify this as FAIL_GZIP,
        not FAIL_EXCEPTION.  compressed_gz_sha256 must still be populated
        because the file was readable before decompression was attempted.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_malformed_deflate_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(
            r["status"], "FAIL_GZIP",
            f"Malformed-DEFLATE gz must yield FAIL_GZIP, got {r['status']}; "
            f"errors={r['errors']}"
        )
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertNotEqual(r["status"], "FAIL_EXCEPTION",
                            "zlib.error must be classified as FAIL_GZIP, not FAIL_EXCEPTION")
        self.assertIsNotNone(
            r["compressed_gz_sha256"],
            "compressed_gz_sha256 must be set even when DEFLATE payload is corrupt"
        )
        self.assertTrue(len(r["errors"]) > 0)


# ── F. Standard positive cases ─────────────────────────────────────────────

class TestStandardPositiveCases(unittest.TestCase):
    """F. Normal inputs that must PASS_PARSE."""

    def test_single_contig_acgt(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">chr1\nACGTACGT\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["contig_count"], 1)
        self.assertEqual(r["total_bases"],  8)
        self.assertEqual(r["n50"],          8)

    def test_multi_contig_n50(self):
        with tempfile.TemporaryDirectory() as td:
            seqs = ">a\n" + "A"*10 + "\n>b\n" + "C"*5 + "\n>c\n" + "G"*3 + "\n>d\n" + "T"*2 + "\n"
            p = _write_fna_gz(Path(td), seqs)
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["n50"], 10)
        self.assertEqual(r["total_bases"], 20)
        self.assertEqual(r["contig_count"], 4)

    def test_lowercase_converted(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nacgtnn\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["strict_acgt_count"], 4)
        self.assertEqual(r["n_count"],           2)

    def test_all_iupac_ambiguity(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nRYSWKMBDHVN\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["invalid_count"], 0)
        self.assertEqual(r["iupac_nonN_count"], 10)
        self.assertEqual(r["n_count"],           1)

    def test_gc_hand_calculation(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCTT\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_acgt_denom"], 0.5, places=6)
        self.assertAlmostEqual(r["gc_fraction_all_denom"],  0.5, places=6)


# ── G. Version field ───────────────────────────────────────────────────────

class TestVersionField(unittest.TestCase):
    def test_version_present_and_correct_generation(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(r["version"], VERSION)
        # Must identify as the v2 generation (p3 patch)
        self.assertIn("v2", r["version"])
        self.assertIn("p3", r["version"],
                      "version string must include 'p3' to identify the Phase 3C.2 edge-case patch")


if __name__ == "__main__":
    unittest.main(verbosity=2)

