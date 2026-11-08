from __future__ import annotations

import copy
import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import BacterialAnalysisPipeline, validate_analysis_report  # noqa: E402
from helixguard.analysis.contracts import AnalysisContractError, validate_analysis_request  # noqa: E402


class FakeEncoder:
    release_id = "fake-frozen-encoder-v1"
    tokenizer_release_id = "fake-tokenizer-v1"

    def encode(self, windows):
        manifests = []
        for index, window in enumerate(windows):
            item = window.to_dict()
            item.update({"window_index": index, "selected_bases": len(window.sequence),
                         "token_count": 10, "embedding_sha256": "a" * 64, "status": "INCLUDED"})
            manifests.append(item)
        return np.linspace(-1, 1, 768, dtype=np.float32), manifests


class FakeScorer:
    def score(self, vector, *, record_id, accession):
        head_sha256 = hashlib.sha256(b"head").hexdigest()
        return {
            "raw_probability": 0.8, "threshold": 0.6, "head_version": "frozen-head-v1",
            "head_sha256": head_sha256, "parameter_id": "ckks-test-v1",
            "prediction_agreement": True,
            "receipt": {
                "schema_version": "helixguard-capstone-ckks-vector-score-v1",
                "protocol_version": "test-v1", "status": "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED",
                "created_at_utc": "2026-11-09T00:00:00+00:00", "client_process_id": 1,
                "server_process_id": 2, "dimension": 768, "head_sha256": head_sha256,
                "head_version": "frozen-head-v1", "normalization_sha256": "b" * 64,
                "parameter_id": "ckks-test-v1", "raw_vector_sha256": "c" * 64,
                "standardized_vector_sha256": "d" * 64, "record": {"record_id": record_id, "accession": accession},
                "plaintext_logit": 1.0, "ckks_decrypted_logit": 1.0, "absolute_error": 0.0,
                "plaintext_probability": 0.8, "ckks_probability": 0.8, "threshold": 0.6,
                "prediction_agreement": True, "process_boundary": "SEPARATE_LOCAL_LOOPBACK_PROCESSES",
                "plaintext_embedding_sent_to_server": False, "plaintext_sequence_sent_to_server": False,
                "secret_key_sent_to_server": False, "secret_or_raw_vector_persisted": False,
                "server_secret_key_present": False, "server_decryption_attempt": "REJECTED_NO_SECRET_KEY",
                "serialized_sizes_bytes": {}, "timing_ms": {},
            },
        }


def request(domain="bacteria"):
    return {
        "schema_version": "helixguard-analysis-request-v1", "record_id": "sample-1",
        "domain": domain, "molecule_type": "DNA", "host_context": "human",
        "fasta_text": ">contig-1\n" + "ACGT" * 600,
        "accession": "GCF_000000001.1",
    }


class ContractTests(unittest.TestCase):
    def test_closed_request_and_size_limit(self):
        validate_analysis_request(request(), serialized_bytes=1024)
        unknown = {**request(), "path": "secret.fna"}
        with self.assertRaises(AnalysisContractError):
            validate_analysis_request(unknown)
        with self.assertRaises(AnalysisContractError):
            validate_analysis_request(request(), serialized_bytes=65 * 1024 * 1024)

    def test_report_is_always_uncalibrated_and_reviewed(self):
        report = BacterialAnalysisPipeline(FakeEncoder(), FakeScorer()).analyze(request())
        validate_analysis_report(report)
        self.assertEqual(report["model"]["calibration_status"], "NOT_CALIBRATED")
        self.assertEqual(report["model"]["uncertainty_status"], "NOT_AVAILABLE")
        self.assertTrue(report["requires_review"])
        invalid = copy.deepcopy(report)
        invalid["requires_review"] = False
        with self.assertRaises(AnalysisContractError):
            validate_analysis_report(invalid)

    def test_bacterial_pipeline_preserves_coordinates_and_hashes(self):
        report = BacterialAnalysisPipeline(FakeEncoder(), FakeScorer()).analyze(request())
        self.assertEqual(report["features"]["dimension"], 768)
        self.assertEqual(report["features"]["pooling"],
                         "equal_mean_of_masked_token_mean_window_embeddings")
        self.assertTrue(report["features"]["windows"])
        self.assertEqual(report["features"]["windows"][0]["coordinate_system"], "0-based-half-open")
        self.assertEqual(report["disposition"], "INCOMPLETE_EVIDENCE_REVIEW")

    def test_virus_and_fungi_are_explicitly_disabled(self):
        pipeline = BacterialAnalysisPipeline(FakeEncoder(), FakeScorer())
        for domain in ("virus", "fungi"):
            report = pipeline.analyze(request(domain))
            self.assertEqual(report["route"]["status"], "DISABLED_BY_SCOPE")
            self.assertEqual(report["model"]["status"], "NOT_RUN")
            self.assertEqual(report["disposition"], "DISABLED_ROUTE_NO_RESULT")

    def test_amr_control_is_preserved_as_evidence_not_pathogen_label(self):
        value = request()
        value["amrfinder_tsv"] = (
            "Gene symbol\tSequence name\tStart\tStop\tStrand\tElement subtype\tMethod\n"
            "blaTEST\tcontig-1\t10\t100\t+\tAMR\tALLELE\n"
        )
        value["annotation_metadata"] = {
            "software_version": "4.2.5", "database_version": "2026-08-07.1",
            "exported_at": "2026-11-08T00:00:00Z", "source_query": "test",
        }
        report = BacterialAnalysisPipeline(FakeEncoder(), FakeScorer()).analyze(value)
        self.assertEqual(report["pda"]["status"], "FORMALLY_COMPLETE")
        self.assertEqual(report["disposition"], "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW")
        self.assertTrue(all(event["source"]["database"] == "NCBI_AMRFINDERPLUS"
                            for event in report["evidence"]["events"]))
        self.assertTrue(report["requires_review"])


if __name__ == "__main__":
    unittest.main()
