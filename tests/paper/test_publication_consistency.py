"""Guard against hand-edited numeric tables and omitted dataset roles."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('finalize_paper', ROOT / 'tools/paper/finalize_paper.py')
paper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paper)


class PublicationTests(unittest.TestCase):
    def test_checked_in_tables_match_saved_evidence(self):
        paper.check_tables()

    def test_numeric_table_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name, text in paper.artifacts().items():
                (directory / name).write_text(text, encoding='utf-8')
            target = directory / 'holdout.tex'
            target.write_text(target.read_text().replace('0.814', '0.999'), encoding='utf-8')
            with patch.object(paper, 'GEN', directory):
                with self.assertRaisesRegex(AssertionError, 'table changed: holdout.tex'):
                    paper.check_tables()

    def test_all_roles_and_permutation_counts_are_visible(self):
        tables = paper.artifacts()
        self.assertIn('Unused & 1,115 & 1,035 & 80', tables['roles.tex'])
        self.assertIn('including unused records', tables['holdout.tex'])
        self.assertNotIn('Null 95th', tables['pilots.tex'])
        self.assertIn('& 100 &', tables['supp_permutations.tex'])
        self.assertIn('& 200 &', tables['supp_permutations.tex'])


if __name__ == '__main__':
    unittest.main()
