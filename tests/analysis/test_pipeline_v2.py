from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from v2_fixtures import (  # noqa: E402
    ROOT, StubEmbedder, StubFamiliarity, StubScorer, make_pipeline, make_release, random_fasta, request,
)

from helixguard.analysis.contracts_v2 import (  # noqa: E402
    AnalysisContractError, LEGACY_GENERALISATION_LIMITATION, REQUIRED_LIMITATIONS, validate_analysis_report_v2,
)
from helixguard.analysis.pipeline_v2 import V2Release, V2ReleaseError, nearest, window_statistics  # noqa: E402
from helixguard.analysis.reporting_v2 import persist_report_v2, render_markdown_v2  # noqa: E402


class ContractV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.report = make_pipeline(Path(cls.tmp.name) / "rel").analyze(request(random_fasta()))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_valid_scored_report(self):
        validate_analysis_report_v2(copy.deepcopy(self.report))

    def test_new_reports_emit_corrected_generalisation_wording(self):
        self.assertIn(REQUIRED_LIMITATIONS[1], self.report["limitations"])
        self.assertNotIn(LEGACY_GENERALISATION_LIMITATION, self.report["limitations"])

    def test_frozen_report_with_legacy_wording_remains_valid(self):
        value = copy.deepcopy(self.report)
        value["limitations"][value["limitations"].index(REQUIRED_LIMITATIONS[1])] = LEGACY_GENERALISATION_LIMITATION
        validate_analysis_report_v2(value)

    def test_unknown_field_rejected_at_every_level(self):
        for path in ((), ("record",), ("model",), ("ckks",), ("confidence",), ("familiarity",), ("uncertainty",)):
            value = copy.deepcopy(self.report)
            target = value
            for key in path:
                target = target[key]
            target["surprise"] = 1
            with self.assertRaises(AnalysisContractError, msg=str(path)):
                validate_analysis_report_v2(value)

    def test_missing_field_rejected(self):
        for path, key in (((), "verdict"), (("model",), "raw_logit"), (("ckks",), "timings_ms"), (("record",), "sha256")):
            value = copy.deepcopy(self.report)
            target = value
            for part in path:
                target = target[part]
            del target[key]
            with self.assertRaises(AnalysisContractError, msg=key):
                validate_analysis_report_v2(value)

    def test_semantic_rules(self):
        def mutate(function):
            value = copy.deepcopy(self.report)
            function(value)
            with self.assertRaises(AnalysisContractError):
                validate_analysis_report_v2(value)
        mutate(lambda r: r.update(requires_review=False))
        mutate(lambda r: r.update(schema_version="helixguard-analysis-report-v1"))
        mutate(lambda r: r.update(verdict="DIAGNOSIS_POSITIVE"))
        mutate(lambda r: r["confidence"].update(policy_is_exploratory=False))
        mutate(lambda r: r["ckks"].update(server_secret_key_present=True))
        mutate(lambda r: r["ckks"].update(plaintext_score_used_for_result=True))
        mutate(lambda r: r["ckks"].update(fidelity_receipt_label="PRODUCTION"))
        mutate(lambda r: r["ckks"].update(max_abs_logit_error=0.5))
        mutate(lambda r: r["model"].update(calibrated_probability=1.5))
        mutate(lambda r: r["model"].update(head_count=20))
        mutate(lambda r: r["features"].update(embedding_dimension=512))
        mutate(lambda r: r["uncertainty"].update(semantics="TOTAL_UNCERTAINTY"))
        mutate(lambda r: r["limitations"].remove(REQUIRED_LIMITATIONS[1]))
        mutate(lambda r: r["artifact_hashes"].update(input="nothex"))

    def test_no_result_report_may_not_carry_a_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = make_pipeline(Path(tmp) / "rel").analyze(request(">a\n" + "ACGT" * 1000 + "\n"))
        validate_analysis_report_v2(copy.deepcopy(report))
        value = copy.deepcopy(report)
        value["model"]["calibrated_probability"] = 0.9
        with self.assertRaises(AnalysisContractError):
            validate_analysis_report_v2(value)
        value = copy.deepcopy(report)
        value["verdict"] = "PATHOGEN_CAPACITY_LIKELY"
        with self.assertRaises(AnalysisContractError):
            validate_analysis_report_v2(value)


class PipelineV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name) / "rel"

    def test_scored_report_wiring(self):
        embedder, scorer = StubEmbedder(), StubScorer(primary=2.0)
        pipeline = make_pipeline(self.directory, embedder=embedder, scorer=scorer)
        report = pipeline.analyze(request(random_fasta(contigs=3)))
        validate_analysis_report_v2(report)
        self.assertEqual((embedder.calls, scorer.calls), (1, 1))
        self.assertEqual(report["verdict"], "PATHOGEN_CAPACITY_LIKELY")
        self.assertEqual(report["confidence"]["tier"], "HIGH")
        self.assertTrue(report["confidence"]["policy_is_exploratory"])
        self.assertEqual(report["familiarity"]["band"], "VERY_FAMILIAR")
        self.assertEqual(report["features"]["windows_used"], 64)
        self.assertEqual(report["model"]["head_count"], 21)
        self.assertAlmostEqual(report["model"]["calibrated_probability"], 1 / (1 + 2.718281828 ** -1.0), places=5)
        self.assertEqual(report["uncertainty"]["heads_used"], 20)
        self.assertEqual(report["uncertainty"]["vote_agreement"], 1.0)
        self.assertEqual(report["ckks"]["fidelity_receipt_label"], "BENCHMARK_ONLY_PLAINTEXT_COMPARISON")
        self.assertFalse(report["ckks"]["server_secret_key_present"])
        self.assertTrue(report["requires_review"])
        self.assertNotIn(">contig", json.dumps(report))  # raw FASTA is never embedded in the report

    def test_unlikely_uncertain_and_unfamiliar_tiers(self):
        low = make_pipeline(self.directory, scorer=StubScorer(primary=-4.0)).analyze(request(random_fasta()))
        self.assertEqual(low["verdict"], "PATHOGEN_CAPACITY_UNLIKELY")
        mid = make_pipeline(self.directory, scorer=StubScorer(primary=-0.2)).analyze(request(random_fasta()))
        self.assertEqual(mid["verdict"], "PATHOGEN_CAPACITY_UNCERTAIN")
        self.assertEqual(mid["confidence"]["tier"], "LOW")
        far = make_pipeline(self.directory, familiarity=StubFamiliarity(0.001)).analyze(request(random_fasta()))
        self.assertEqual(far["familiarity"]["band"], "UNFAMILIAR")
        self.assertEqual(far["confidence"]["tier"], "LOW")
        noisy = make_pipeline(self.directory, scorer=StubScorer(primary=2.0, spread=4.0)).analyze(request(random_fasta()))
        self.assertEqual(noisy["confidence"]["tier"], "LOW")

    def test_size_guard_returns_no_result_without_model_call(self):
        embedder, scorer = StubEmbedder(), StubScorer()
        pipeline = make_pipeline(self.directory, embedder=embedder, scorer=scorer)
        small = pipeline.analyze(request(">a\n" + "ACGT" * 1000 + "\n"))
        self.assertEqual(small["verdict"], "NO_RESULT_INPUT_NOT_SUPPORTED")
        self.assertEqual(small["input_guard"]["status"], "INPUT_TOO_SMALL")
        self.assertEqual(small["disposition"], "INPUT_NOT_SUPPORTED_NO_RESULT")
        self.assertIsNone(small["model"]["calibrated_probability"])
        self.assertIsNone(small["confidence"])
        mostly_n = pipeline.analyze(request(">a\n" + "N" * 600_000 + "\n"))
        self.assertEqual(mostly_n["input_guard"]["status"], "INSUFFICIENT_CLEAN_SEQUENCE")
        self.assertEqual((embedder.calls, scorer.calls), (0, 0))

    def test_virus_and_fungi_routes_are_disabled(self):
        embedder, scorer = StubEmbedder(), StubScorer()
        pipeline = make_pipeline(self.directory, embedder=embedder, scorer=scorer)
        for domain in ("virus", "fungi"):
            report = pipeline.analyze(request(random_fasta(), domain))
            self.assertEqual(report["route"]["status"], "DISABLED_BY_SCOPE")
            self.assertEqual(report["disposition"], "DISABLED_ROUTE_NO_RESULT")
            self.assertEqual(report["verdict"], "NO_RESULT_INPUT_NOT_SUPPORTED")
        self.assertEqual((embedder.calls, scorer.calls), (0, 0))

    def test_ckks_key_or_fidelity_failure_releases_no_result(self):
        with self.assertRaises(RuntimeError):
            make_pipeline(self.directory, scorer=StubScorer(secret_key_present=True)).analyze(request(random_fasta()))
        with self.assertRaises(RuntimeError):
            make_pipeline(self.directory, scorer=StubScorer(within_tolerance=False)).analyze(request(random_fasta()))

    def test_amr_evidence_path_is_reused_from_v1(self):
        value = request(random_fasta())
        value["accession"] = "GCF_000000001.1"
        value["amrfinder_tsv"] = (
            "Gene symbol\tSequence name\tStart\tStop\tStrand\tElement subtype\tMethod\n"
            "blaTEST\tcontig1\t10\t100\t+\tAMR\tALLELE\n")
        value["annotation_metadata"] = {"software_version": "4.2.5", "database_version": "2026-08-07.1",
                                        "exported_at": "2026-11-08T00:00:00Z", "source_query": "test"}
        report = make_pipeline(self.directory).analyze(value)
        validate_analysis_report_v2(report)
        self.assertEqual(report["pda"]["status"], "FORMALLY_COMPLETE")
        self.assertEqual(report["disposition"], "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW")
        self.assertTrue(report["evidence"]["events"])

    def test_release_integrity_is_fail_closed(self):
        release = make_release(self.directory)
        V2Release.load(release)
        (release / "calibrator.json").write_text((release / "calibrator.json").read_text() + " ", encoding="utf-8")
        with self.assertRaises(V2ReleaseError):
            V2Release.load(release)
        (release / "selective_policy_exploratory15.json").unlink()
        with self.assertRaises(V2ReleaseError):
            V2Release.load(release)

    def test_markdown_leads_with_verdict_and_ends_with_ribbon(self):
        report = make_pipeline(self.directory, familiarity=StubFamiliarity(0.01)).analyze(request(random_fasta()))
        text = render_markdown_v2(report)
        lines = [line for line in text.splitlines() if line.strip()]
        self.assertTrue(lines[0].startswith("> Research screening"))
        self.assertTrue(lines[1].startswith("# Pathogen capacity: LIKELY"))
        self.assertIn("Confidence tier: **", text)
        self.assertIn("distantly related", text)
        self.assertLess(text.index("Confidence tier"), text.index("## Model"))
        self.assertLess(text.index("## Model"), text.index("## Privacy"))
        self.assertLess(text.index("## Privacy"), text.index("## Limitations"))
        self.assertNotIn("diagnosis positive", text.lower())
        with tempfile.TemporaryDirectory() as out:
            hashes = persist_report_v2(report, Path(out))
            self.assertEqual(set(hashes), {"report.json", "report.md"})
            self.assertEqual([p.name for p in Path(out).iterdir() if p.suffix == ".fna"], [])

    def test_no_result_markdown_shows_guard_message_and_no_score(self):
        report = make_pipeline(self.directory).analyze(request(">a\n" + "ACGT" * 1000 + "\n"))
        text = render_markdown_v2(report)
        self.assertIn("NO RESULT", text)
        self.assertIn("below the", text)
        self.assertNotIn("Calibrated probability", text)


class HelperTests(unittest.TestCase):
    def test_window_statistics(self):
        clean, windows = window_statistics(["ACGT" * 1000, "N" * 5000])
        self.assertEqual(clean, 4000)
        self.assertEqual(windows, 2)
        self.assertEqual(window_statistics(["N" * 3000]), (0, 0))

    def test_nearest_matches_reference_logic(self):
        import numpy as np
        index = {"hashes": np.array([1, 2, 3, 10, 11], dtype=np.uint64), "owner": np.array([0, 0, 0, 1, 1], dtype=np.int32),
                 "sizes": np.array([3, 2], dtype=np.int64)}
        self.assertEqual(nearest(index, np.array([10, 11], dtype=np.uint64)), (1.0, 1))
        self.assertEqual(nearest(index, np.array([5, 6], dtype=np.uint64)), (0.0, -1))
        containment, best = nearest(index, np.array([1, 2, 99, 100], dtype=np.uint64))
        self.assertEqual(best, 0)
        self.assertAlmostEqual(containment, 2 / 3)
        self.assertEqual(nearest(index, np.array([], dtype=np.uint64)), (0.0, -1))


if __name__ == "__main__":
    unittest.main()
