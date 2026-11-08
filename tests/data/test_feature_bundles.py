from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "tools/data/build_feature_bundles.py"
SPEC = importlib.util.spec_from_file_location("build_feature_bundles", MODULE_PATH)
assert SPEC and SPEC.loader
features = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(features)


class FeatureBundleTests(unittest.TestCase):
    def test_candidate_windows_are_deterministic_and_acgt_only(self) -> None:
        contigs = ["A" * 1000 + "NN" + "C" * 1000, "G" * 500]
        first = features.candidate_windows(contigs, count=3, target_bases=400)
        second = features.candidate_windows(list(contigs), count=3, target_bases=400)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 3)
        self.assertTrue(all(set(value) <= set("ACGT") for value in first))

    def test_kmer_features_are_reverse_complement_invariant(self) -> None:
        forward = features.kmer_features(["ACGTTGCAACGT"], k=4)
        reverse_complement = features.kmer_features(["ACGTTGCAACGT"[::-1].translate(str.maketrans("ACGT", "TGCA"))], k=4)
        np.testing.assert_allclose(forward, reverse_complement)
        self.assertAlmostEqual(float(forward.sum()), 1.0, places=6)

    def test_ambiguous_bases_break_kmers(self) -> None:
        combined = features.kmer_features(["AAAAAANCCCCCC"], k=6)
        separate = features.kmer_features(["AAAAAA", "CCCCCC"], k=6)
        np.testing.assert_array_equal(combined, separate)

    def test_canonical_dimension_for_six_mers(self) -> None:
        _, dense = features.canonical_kmer_index(6)
        self.assertEqual(len(dense), 2080)


if __name__ == "__main__":
    unittest.main()
