from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis.pipeline import reconcile_prevalidated_evidence  # noqa: E402
from helixguard.biological import BiologicalRulePack  # noqa: E402


class PrevalidatedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT / "data/reports/arbitrary_bacterial_analysis_smoke_v1/report.json").read_text())
        cls.events = json.loads((ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json").read_text())
        cls.rule = BiologicalRulePack.from_dict(json.loads(
            (ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json").read_text()
        ))

    def test_matching_package_is_aligned(self):
        value = reconcile_prevalidated_evidence(
            self.report, events=self.events, rule_pack=self.rule,
            source_manifest_id="a" * 64, scenario_note="test matching package",
        )
        self.assertEqual(value["pda"]["status"], "FORMALLY_COMPLETE")
        self.assertEqual(value["disposition"], "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW")

    def test_mismatch_and_missing_role_are_not_aligned(self):
        mismatch = json.loads(json.dumps(self.report))
        mismatch["record"]["accession"] = "GCF_902386685.1"
        conflict = reconcile_prevalidated_evidence(
            mismatch, events=self.events, rule_pack=self.rule,
            source_manifest_id="a" * 64, scenario_note="test mismatch",
        )
        self.assertEqual(conflict["disposition"], "CONFLICT_REVIEW")
        derived = [item for item in self.events if not (
            item["event_type"] == "GENE_ANNOTATION"
            and item["payload"].get("mechanism_role") == "cytoplasmic_atpase"
        )]
        incomplete = reconcile_prevalidated_evidence(
            self.report, events=derived, rule_pack=self.rule,
            source_manifest_id="a" * 64, scenario_note="test perturbation",
        )
        self.assertEqual(incomplete["pda"]["status"], "INCOMPLETE")
        self.assertEqual(incomplete["disposition"], "INCOMPLETE_EVIDENCE_REVIEW")


if __name__ == "__main__":
    unittest.main()
