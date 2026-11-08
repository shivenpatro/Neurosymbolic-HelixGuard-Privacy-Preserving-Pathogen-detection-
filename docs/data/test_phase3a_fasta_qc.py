"""Hand-computed parser invariants, malformed inputs and ambiguity preservation."""
from pathlib import Path
import tempfile
import unittest
from phase3a_fasta_qc import analyze


class FastaQA(unittest.TestCase):
    def check_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"test.fna"; p.write_bytes(text.encode("ascii")); return analyze(p)

    def test_metrics_and_case_preservation(self):
        r=self.check_text(">a\nacgtNN\n>b description\nGGCC\n")
        self.assertEqual(r["status"],"PASS_PARSE")
        self.assertEqual((r["total_bases"],r["contig_count"],r["N50"],r["median_contig_length"]),(10,2,6,5))
        self.assertEqual(r["strict_acgt_bases"],8)
        self.assertEqual(r["GC_percent_ACGT_denominator"],75)
        self.assertEqual(r["non_acgt_percent"],20)

    def test_iupac_and_long_runs_across_lines(self):
        r=self.check_text(">a\nACGTNNNNN\nNNNNNNRYSWKMBDHV\n")
        self.assertEqual(r["status"],"PASS_PARSE")
        self.assertEqual(r["base_counts"]["N"],11)
        self.assertEqual(r["iupac_nonN_ambiguity_bases"],10)
        self.assertEqual(r["longest_non_acgt_run"],21)
        self.assertEqual(r["long_non_acgt_run_count"],1)

    def test_duplicate_id_and_repeated_sequences(self):
        r=self.check_text(">same description1\nACGT\n>same description2\nACGT\n")
        self.assertEqual(r["status"],"FAIL_PARSE_OR_ALPHABET")
        self.assertEqual(len(r["repeated_contig_sequence_groups"]),1)

    def test_invalid_not_silently_deleted(self):
        r=self.check_text(">a\nAC GX-\n")
        self.assertEqual(r["total_bases"],6)
        self.assertEqual(r["invalid_character_counts"],{" ":1,"X":1,"-":1})
        self.assertEqual(r["status"],"FAIL_PARSE_OR_ALPHABET")

    def test_bad_structure(self):
        for text in ["", "ACGT\n", ">\nACGT\n", ">a\n"]:
            with self.subTest(text=text):
                self.assertEqual(self.check_text(text)["status"],"FAIL_PARSE_OR_ALPHABET")

    def test_order_and_header_independent_hash(self):
        a=self.check_text(">a\nacgt\n>b\nGG\n")
        b=self.check_text(">different\nGG\n>other\nACGT\n")
        self.assertNotEqual(a["raw_fasta_sha256"],b["raw_fasta_sha256"])
        self.assertEqual(a["unordered_contig_sha256_multiset_sha256"],b["unordered_contig_sha256_multiset_sha256"])
        self.assertNotEqual(a["ordered_length_framed_uppercase_sequences_sha256"],b["ordered_length_framed_uppercase_sequences_sha256"])


if __name__=="__main__":
    unittest.main()
