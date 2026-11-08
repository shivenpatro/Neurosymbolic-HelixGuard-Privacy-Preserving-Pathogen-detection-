"""
Unit tests for phase3c_fasta_qc_v2.py  — Phase 3C.2 revision (v2p2)

Changes over the v2 test suite:
  - test_empty_gzip_no_records: now asserts the EXACT expected status (FAIL_STRUCTURAL),
    not a loose membership check.
  - Added TestEmptyHeaderAndId: tests for empty FASTA headers (">>...") and
    empty primary identifiers (header = ">" with trailing whitespace or nothing).
  - Added TestGzipIntegrityErrors: explicit truncated-gzip and CRC-error tests,
    each asserting FAIL_GZIP and no PASS_PARSE.
  - Existing malformed-record tests now explicitly assert that status !=
    PASS_PARSE (belt-and-suspenders in addition to positive status checks).

Run:
    cd docs/data
    python -B -m unittest test_phase3c_fasta_qc_v2p2 -v
  or
    python -B test_phase3c_fasta_qc_v2p2.py
"""

import gzip
import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

# allow import from the same directory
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
    Truncated gzip: take a valid compressed stream and chop off the last 8
    bytes (which removes the GZIP footer — CRC32 + ISIZE).  Any conforming
    decompressor must raise an error when it cannot read the footer.
    """
    valid = gzip.compress(b">a\nACGTACGT\n")
    truncated = valid[:-8]          # remove CRC32 + ISIZE footer
    p = tmpdir / "truncated.fna.gz"
    p.write_bytes(truncated)
    return p

def _write_crc_error_gz(tmpdir: Path) -> Path:
    """
    Valid gzip with a flipped CRC32 in the footer.
    gzip.open() reads the full member and then verifies the CRC; a mismatch
    raises gzip.BadGzipFile or OSError depending on Python version.
    """
    valid = gzip.compress(b">b\nACGTACGT\n")
    # Footer layout (last 8 bytes): CRC32 (4 LE bytes) + ISIZE (4 LE bytes)
    # Flip the first CRC byte to guarantee a mismatch.
    corrupted = bytearray(valid)
    corrupted[-8] ^= 0xFF           # flip LSB of CRC32
    p = tmpdir / "crc_error.fna.gz"
    p.write_bytes(bytes(corrupted))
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
        # total_bases includes everything
        self.assertEqual(r["total_bases"], 9)
        self.assertEqual(r["invalid_count"], 6)   # 3 X + 3 -
        self.assertNotEqual(r["status"], "PASS_PARSE")


# ── B. Duplicate detection ─────────────────────────────────────────────────

class TestDuplicateDetection(unittest.TestCase):
    """B. Duplicate headers, primary IDs, and sequences must be reported separately."""

    def test_duplicate_full_headers(self):
        """Two identical full header lines -> duplicate_headers flagged."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">dup description\nACGT\n>dup description\nGGCC\n")
            r = analyze_gz(p)
        self.assertIn("dup description", r["duplicate_headers"])
        self.assertEqual(r["duplicate_sequences"], {})   # sequences differ

    def test_duplicate_primary_id_different_descriptions(self):
        """Same first word, different description -> duplicate_primary_ids."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">seq1 desc_a\nACGT\n>seq1 desc_b\nGGCC\n")
            r = analyze_gz(p)
        self.assertIn("seq1", r["duplicate_primary_ids"])
        self.assertEqual(r["duplicate_headers"], [])     # full headers differ

    def test_duplicate_sequences_distinct_ids(self):
        """Same sequence content, different IDs -> duplicate_sequences flagged."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">alpha\nACGT\n>beta\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(len(r["duplicate_sequences"]), 1)
        self.assertEqual(r["duplicate_headers"], [])
        self.assertEqual(r["duplicate_primary_ids"], [])

    def test_no_duplicates(self):
        """Clean file: no duplicate of any kind."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">alpha\nACGT\n>beta\nGGCC\n")
            r = analyze_gz(p)
        self.assertEqual(r["duplicate_headers"], [])
        self.assertEqual(r["duplicate_primary_ids"], [])
        self.assertEqual(r["duplicate_sequences"], {})


# ── B2. Empty headers and primary IDs ─────────────────────────────────────

class TestEmptyHeaderAndId(unittest.TestCase):
    """
    Empty FASTA headers and empty primary identifiers must not receive PASS_PARSE.

    FASTA conventions:
      - A line ">" (greater-than only) has an empty header string after stripping ">".
      - A line "> " or ">\t" produces a header string of " " or "\t"; the primary
        ID (first whitespace-delimited token) is the empty string "".
      - Neither case is a structurally valid contig identifier for downstream use.

    The v2 parser records per-contig primary_id = header.split()[0] when
    header.split() is non-empty, else "".  An empty string primary_id on
    any contig is a reportable structural anomaly.  The file must NOT receive
    a clean PASS_PARSE; it must receive PASS_PARSE_WITH_FLAGS or a FAIL_*.
    """

    def test_empty_header_line(self):
        """
        A header of ">" with nothing after yields header="" and primary_id="".
        The file must not be PASS_PARSE.
        """
        with tempfile.TemporaryDirectory() as td:
            # ">" produces header string "" after stripping ">"; primary_id = ""
            p = _write_fna_gz(Path(td), ">\nACGT\n")
            r = analyze_gz(p)
        # Must not be a clean pass
        self.assertNotEqual(r["status"], "PASS_PARSE",
                            f"Empty header should not yield PASS_PARSE; got status={r['status']}, "
                            f"errors={r['errors']}")
        # At least one record must have an empty primary_id
        empty_id_records = [rec for rec in r["records"] if rec["primary_id"] == ""]
        self.assertGreater(len(empty_id_records), 0,
                           "Expected at least one record with primary_id=='' for empty header")

    def test_whitespace_only_header_gives_empty_primary_id(self):
        """
        A header "> " (space after '>') yields header=" " and primary_id="" 
        because header.split() is empty.  Must not be PASS_PARSE.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">  \nACGT\n")
            r = analyze_gz(p)
        self.assertNotEqual(r["status"], "PASS_PARSE",
                            f"Whitespace-only header should not yield PASS_PARSE; "
                            f"status={r['status']}, errors={r['errors']}")
        empty_id_records = [rec for rec in r["records"] if rec["primary_id"] == ""]
        self.assertGreater(len(empty_id_records), 0)

    def test_normal_header_has_nonempty_primary_id(self):
        """Sanity: a normal header must yield a non-empty primary_id."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">contig1 some description\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE", r["errors"])
        self.assertEqual(r["records"][0]["primary_id"], "contig1")


# ── C. Hashes ──────────────────────────────────────────────────────────────

class TestHashes(unittest.TestCase):
    """C. Compressed and decompressed hashes must be distinct and correctly named."""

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
        self.assertNotEqual(
            r["compressed_gz_sha256"],
            r["decompressed_fasta_sha256"],
            "compressed and decompressed hashes must differ",
        )

    def test_compressed_sha256_matches_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            expected = hashlib.sha256(p.read_bytes()).hexdigest()
            r = analyze_gz(p)
        self.assertEqual(r["compressed_gz_sha256"], expected)

    def test_uncompressed_fasta_has_no_gz_hash(self):
        """analyze_fasta sets compressed_gz_sha256 to None."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna(Path(td), ">a\nACGT\n")
            r = analyze_fasta(p)
        self.assertIsNone(r["compressed_gz_sha256"])
        self.assertIsNotNone(r["decompressed_fasta_sha256"])

    def test_order_independent_hash_matches_reordered(self):
        """Reordering contigs preserves unordered hash but changes ordered hash."""
        fasta_a = ">x\nACGT\n>y\nGGCC\n"
        fasta_b = ">p\nGGCC\n>q\nACGT\n"
        with tempfile.TemporaryDirectory() as td:
            ra = analyze_gz(_write_fna_gz(Path(td), fasta_a, "a.fna.gz"))
            rb = analyze_gz(_write_fna_gz(Path(td), fasta_b, "b.fna.gz"))
        self.assertEqual(
            ra["unordered_sequence_multiset_sha256"],
            rb["unordered_sequence_multiset_sha256"],
        )
        self.assertNotEqual(
            ra["ordered_sequence_sha256"],
            rb["ordered_sequence_sha256"],
        )


# ── D. GC calculation ─────────────────────────────────────────────────────

class TestGCCalculation(unittest.TestCase):
    """D. GC fractions with explicit denominators."""

    def test_gc_acgt_denom(self):
        # sequence: AAGGCCNN -> A=2, G=2, C=2, N=2
        # strict ACGT=6; GC=4; gc_fraction_acgt_denom = 4/6
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCNN\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_acgt_denom"], 4 / 6, places=6)

    def test_gc_all_denom(self):
        # same sequence: total=8, GC=4 -> 4/8 = 0.5
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCNN\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_all_denom"], 4 / 8, places=6)

    def test_denominators_differ_when_n_present(self):
        """When N > 0, the two GC fractions must be different."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nGCNN\n")
            r = analyze_gz(p)
        self.assertNotAlmostEqual(
            r["gc_fraction_acgt_denom"],
            r["gc_fraction_all_denom"],
            places=6,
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
        """All-N contig: gc_fraction_acgt_denom is None (zero denominator)."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nNNNN\n")
            r = analyze_gz(p)
        self.assertIsNone(r["gc_fraction_acgt_denom"])
        self.assertIsNotNone(r["gc_fraction_all_denom"])  # 0/4 = 0.0


# ── E. Exception → structured error ───────────────────────────────────────

class TestErrorHandling(unittest.TestCase):
    """E. Exceptions become structured errors; failed records are never PASS."""

    def test_bad_gzip_returns_fail_gzip(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_bad_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertTrue(len(r["errors"]) > 0)
        self.assertIsNotNone(r["compressed_gz_sha256"])   # still computed

    def test_non_ascii_decompressed_returns_fail_encoding(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_non_ascii_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_ENCODING")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertTrue(any("UnicodeDecodeError" in e for e in r["errors"]))

    def test_empty_gzip_no_records_exact_status(self):
        """
        Empty decompressed content has no FASTA records.
        The expected (and ONLY acceptable) status is FAIL_STRUCTURAL.
        A loose 'not PASS_PARSE' assertion is insufficient; we require the
        exact structural-failure sentinel so that future refactors cannot
        silently change the behaviour to PASS_PARSE_WITH_FLAGS.
        """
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


# ── E2. Gzip integrity: truncated and CRC-error streams ───────────────────

class TestGzipIntegrityErrors(unittest.TestCase):
    """
    Truncated and CRC-corrupted gzip streams must both yield FAIL_GZIP.

    gzip.open() reads the compressed stream in full and then validates the
    gzip footer (CRC32 + original size).  Truncation prevents reading the
    footer; CRC corruption makes the footer check fail.  Either way the
    decompressor raises an exception that the v2 module must convert to
    FAIL_GZIP — never PASS_PARSE.
    """

    def test_truncated_gz_returns_fail_gzip(self):
        """
        A gzip stream missing its footer (last 8 bytes) must yield FAIL_GZIP.
        The compressed_gz_sha256 must still be populated because the file was
        readable even though the stream was malformed.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_truncated_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP",
                         f"Truncated gz must yield FAIL_GZIP, got {r['status']}; "
                         f"errors={r['errors']}")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIsNotNone(r["compressed_gz_sha256"],
                             "compressed_gz_sha256 must be set even for truncated input")
        self.assertTrue(len(r["errors"]) > 0)

    def test_crc_error_gz_returns_fail_gzip(self):
        """
        A gzip stream with a corrupted CRC32 footer must yield FAIL_GZIP.
        Note: Python's gzip.open() raises OSError (not gzip.BadGzipFile) on
        a CRC mismatch; both are caught by the v2 module's FAIL_GZIP branch.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_crc_error_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP",
                         f"CRC-error gz must yield FAIL_GZIP, got {r['status']}; "
                         f"errors={r['errors']}")
        self.assertNotEqual(r["status"], "PASS_PARSE")
        self.assertIsNotNone(r["compressed_gz_sha256"])
        self.assertTrue(len(r["errors"]) > 0)

    def test_bad_gzip_magic_returns_fail_gzip(self):
        """
        A file with a totally wrong magic (not even a gzip header) must yield
        FAIL_GZIP.  This duplicates the existing test_bad_gzip_returns_fail_gzip
        but is included here for completeness in the gzip-integrity class.
        """
        with tempfile.TemporaryDirectory() as td:
            p = _write_bad_gz(Path(td))
            r = analyze_gz(p)
        self.assertEqual(r["status"], "FAIL_GZIP")
        self.assertNotEqual(r["status"], "PASS_PARSE")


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
        # lengths 10, 5, 3, 2 -> total 20, N50 = 10
        with tempfile.TemporaryDirectory() as td:
            seqs = ">a\n" + "A"*10 + "\n>b\n" + "C"*5 + "\n>c\n" + "G"*3 + "\n>d\n" + "T"*2 + "\n"
            p = _write_fna_gz(Path(td), seqs)
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["n50"], 10)
        self.assertEqual(r["total_bases"], 20)
        self.assertEqual(r["contig_count"], 4)

    def test_lowercase_converted(self):
        """Lowercase input is uppercased before analysis; still PASS_PARSE."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nacgtnn\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["strict_acgt_count"], 4)
        self.assertEqual(r["n_count"],           2)

    def test_all_iupac_ambiguity(self):
        """Full IUPAC set must pass."""
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nRYSWKMBDHVN\n")
            r = analyze_gz(p)
        self.assertEqual(r["status"], "PASS_PARSE")
        self.assertEqual(r["invalid_count"], 0)
        self.assertEqual(r["iupac_nonN_count"], 10)
        self.assertEqual(r["n_count"],           1)

    def test_gc_hand_calculation(self):
        # AAGGCCTT -> A=2, G=2, C=2, T=2  strict=8  GC=4
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nAAGGCCTT\n")
            r = analyze_gz(p)
        self.assertAlmostEqual(r["gc_fraction_acgt_denom"], 0.5, places=6)
        self.assertAlmostEqual(r["gc_fraction_all_denom"],  0.5, places=6)


# ── G. Version field ───────────────────────────────────────────────────────

class TestVersionField(unittest.TestCase):
    def test_version_present(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_fna_gz(Path(td), ">a\nACGT\n")
            r = analyze_gz(p)
        self.assertEqual(r["version"], VERSION)
        # Explicitly assert the Phase 3C.2 patch version string
        self.assertIn("v2", r["version"],
                      "version string must include 'v2' to identify the corrected module")


if __name__ == "__main__":
    unittest.main(verbosity=2)

