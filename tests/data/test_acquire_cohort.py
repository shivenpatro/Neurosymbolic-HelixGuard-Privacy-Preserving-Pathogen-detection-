from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "tools/data/acquire_cohort.py"
SPEC = importlib.util.spec_from_file_location("acquire_cohort", MODULE_PATH)
assert SPEC and SPEC.loader
acquire = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(acquire)


class AcquisitionTests(unittest.TestCase):
    def test_download_url_is_exact_and_allowlisted(self) -> None:
        base = "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/008/505/GCF_000008505.1_ASM850v1"
        self.assertEqual(
            acquire.build_download_url(base),
            base + "/GCF_000008505.1_ASM850v1_genomic.fna.gz",
        )
        with self.assertRaises(acquire.AcquisitionError):
            acquire.build_download_url("https://example.test/GCF_000008505.1_ASM850v1")

    def test_gzip_fasta_validation_and_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.fna.gz"
            with gzip.open(path, "wb") as handle:
                handle.write(b">one\nACGTNN\n>two\nGGCC\n")
            result = acquire.validate_gzip_fasta(path)
            expected = hashlib.sha256(b"ACGTNN\x00GGCC").hexdigest()
            self.assertEqual(result["gzip_fasta_status"], "PASS")
            self.assertEqual(result["contig_count"], 2)
            self.assertEqual(result["total_bases"], 10)
            self.assertEqual(result["ambiguity_bases"], 2)
            self.assertEqual(result["sequence_sha256"], expected)

    def test_invalid_fasta_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.fna.gz"
            with gzip.open(path, "wb") as handle:
                handle.write(b">one\nACGT-X\n")
            with self.assertRaises(acquire.AcquisitionError):
                acquire.validate_gzip_fasta(path)

    def test_manifest_and_source_join_for_all_records(self) -> None:
        rows, source, statuses = acquire.load_inputs("all")
        self.assertEqual(len(rows), 1000)
        self.assertEqual(len({row["refseq_accession_version"] for row in rows}), 1000)
        self.assertTrue(all(row["refseq_accession_version"] in source for row in rows))
        self.assertTrue(all(row["refseq_accession_version"] in statuses for row in rows))


if __name__ == "__main__":
    unittest.main()
