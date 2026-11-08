from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import BiologicalRulePack, build_amr_control_bundle, compare_variants  # noqa: E402


TSV = (
    "Gene symbol\tSequence name\tStart\tStop\tStrand\tElement subtype\tMethod\t% Identity\t% Coverage of reference sequence\n"
    "blaTEST\tcontig-1\t100\t900\t+\tAMR\tALLELE\t99.5\t100\n"
)


class AMRControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = json.loads((ROOT / "configs/evidence/amr_single_gene_control_v1.json").read_text(encoding="utf-8"))
        cls.rule = BiologicalRulePack.from_dict(raw)

    def test_real_shape_amr_tsv_becomes_non_pathogen_control(self):
        bundle = build_amr_control_bundle(
            tsv_text=TSV, accession="GCF_000000001.1", software_version="4.2.5",
            database_version="2026-08-07.1", exported_at="2026-11-08T00:00:00Z",
            source_query="asm_acc:GCF_000000001.1", rule_pack=self.rule,
        )
        results = compare_variants(bundle.validated_events(), self.rule, allow_draft=True)
        self.assertEqual(results["FULL_PDA"].status, "FORMALLY_COMPLETE")
        self.assertEqual(bundle.receipt["claim"], "AMR annotation evidence")
        self.assertTrue(bundle.receipt["not_a_pathogen_label"])
        self.assertTrue(bundle.receipt["not_a_clinical_resistance_verdict"])

    def test_missing_coordinates_and_non_amr_rows_fail_closed(self):
        bad = "Gene symbol\tSequence name\tStart\tStop\tElement subtype\nfoo\tcontig-1\t\t\tVIRULENCE\n"
        with self.assertRaisesRegex(ValueError, "no coordinate-bound core AMR"):
            build_amr_control_bundle(
                tsv_text=bad, accession="GCF_000000001.1", software_version="4.2.5",
                database_version="2026-08-07.1", exported_at="2026-11-08T00:00:00Z",
                source_query="test", rule_pack=self.rule,
            )

    def test_pinned_microbigge_export_preserves_versions_and_coordinates(self):
        rule = BiologicalRulePack.from_dict(json.loads(
            (ROOT / "configs/evidence/amr_GCF_000147475.1_microbigge_research_v1.json").read_text()
        ))
        export = (ROOT / "data/evidence/source_packages/GCF_000147475.1_microbigge_amr_v1.tsv").read_text()
        bundle = build_amr_control_bundle(
            tsv_text=export, accession="GCF_000147475.1", software_version="4.2.7",
            database_version="2026-05-15.1", exported_at="2026-11-08T18:19:05Z",
            source_query="GCA_000147475.1 AND type:AMR", rule_pack=rule,
        )
        result = compare_variants(bundle.validated_events(), rule)
        self.assertEqual(result["FULL_PDA"].status, "FORMALLY_COMPLETE")
        self.assertEqual(bundle.receipt["selected_gene"], "lsa(A)")
        self.assertEqual(bundle.receipt["evidence_assembly_accession"], "GCA_000147475.1")
        self.assertAlmostEqual(bundle.receipt["identity"], 0.994)
        self.assertAlmostEqual(bundle.receipt["coverage"], 1.0)


if __name__ == "__main__":
    unittest.main()
