import unittest

import numpy as np

from helixguard.analysis.pipeline_v2 import nearest


class FamiliarityLookupTest(unittest.TestCase):
    def test_shared_hash_credits_every_owner(self):
        # Owner 1 is the unique full match. The old first-owner lookup instead
        # returned (0.5, 0); an equal-sketch tie would not detect that regression.
        index = {
            "hashes": np.array([1, 1, 2, 9], dtype=np.uint64),
            "owner": np.array([0, 1, 1, 0], dtype=np.int64),
            "sizes": np.array([2, 2], dtype=np.int64),
        }
        containment, best = nearest(index, np.array([1, 2], dtype=np.uint64))
        self.assertEqual(containment, 1.0)
        self.assertEqual(best, 1)

    def test_no_overlap(self):
        index = {
            "hashes": np.array([1, 2], dtype=np.uint64),
            "owner": np.array([0, 0], dtype=np.int64),
            "sizes": np.array([2], dtype=np.int64),
        }
        self.assertEqual(nearest(index, np.array([9], dtype=np.uint64)), (0.0, -1))


if __name__ == "__main__":
    unittest.main()
