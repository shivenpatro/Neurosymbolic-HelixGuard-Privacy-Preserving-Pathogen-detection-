from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import BacterialAnalysisPipeline  # noqa: E402
from helixguard.application.adapters import ProjectDataService  # noqa: E402
from test_read_only_application import RunningServer  # noqa: E402


class Encoder:
    release_id = tokenizer_release_id = "test"
    def encode(self, windows):
        rows = []
        for index, window in enumerate(windows):
            row = window.to_dict()
            row.update({"window_index": index, "selected_bases": len(window.sequence), "token_count": 10,
                        "embedding_sha256": "a" * 64, "status": "INCLUDED"})
            rows.append(row)
        return np.zeros(768, dtype=np.float32), rows


class Scorer:
    def score(self, vector, *, record_id, accession):
        head_sha256 = hashlib.sha256(b"test").hexdigest()
        return {"raw_probability": 0.7, "threshold": 0.5, "head_version": "test-head",
                "head_sha256": head_sha256, "parameter_id": "test-ckks", "prediction_agreement": True,
                "receipt": {
                    "schema_version": "helixguard-capstone-ckks-vector-score-v1", "protocol_version": "test-v1",
                    "status": "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED",
                    "created_at_utc": "2026-11-09T00:00:00+00:00", "client_process_id": 1,
                    "server_process_id": 2, "dimension": 768, "head_sha256": head_sha256,
                    "head_version": "test-head", "normalization_sha256": "b" * 64,
                    "parameter_id": "test-ckks", "raw_vector_sha256": "c" * 64,
                    "standardized_vector_sha256": "d" * 64, "record": {"record_id": record_id, "accession": accession},
                    "plaintext_logit": 1.0, "ckks_decrypted_logit": 1.0, "absolute_error": 0.0,
                    "plaintext_probability": 0.7, "ckks_probability": 0.7, "threshold": 0.5,
                    "prediction_agreement": True, "process_boundary": "SEPARATE_LOCAL_LOOPBACK_PROCESSES",
                    "plaintext_embedding_sent_to_server": False, "plaintext_sequence_sent_to_server": False,
                    "secret_key_sent_to_server": False, "secret_or_raw_vector_persisted": False,
                    "server_secret_key_present": False, "server_decryption_attempt": "REJECTED_NO_SECRET_KEY",
                    "serialized_sizes_bytes": {}, "timing_ms": {},
                }}


class AnalysisAPITests(unittest.TestCase):
    def setUp(self):
        self.service = ProjectDataService(ROOT)
        self.pipeline = BacterialAnalysisPipeline(Encoder(), Scorer())

    def test_bounded_post_and_allowlisted_downloads(self):
        value = {"schema_version": "helixguard-analysis-request-v1", "record_id": "api-test",
                 "domain": "bacteria", "molecule_type": "DNA", "host_context": "human",
                 "fasta_text": ">x\n" + "ACGT" * 300}
        body = json.dumps(value).encode()
        with RunningServer(self.service, self.pipeline) as running:
            status, _, result = running.request(
                "POST", "/api/v1/analyses", body, {"Content-Type": "application/json"})
            self.assertEqual(status, 200)
            report = json.loads(result)
            analysis_id = report["analysis_id"]
            self.assertEqual(running.request("GET", f"/api/v1/analyses/{analysis_id}/report.json")[0], 200)
            self.assertEqual(running.request("GET", f"/api/v1/analyses/{analysis_id}/report.md")[0], 200)
            self.assertEqual(running.request("GET", f"/api/v1/analyses/{analysis_id}/../../README.md")[0], 400)

    def test_invalid_content_type_and_oversized_length_fail_before_read(self):
        with RunningServer(self.service, self.pipeline) as running:
            self.assertEqual(running.request("POST", "/api/v1/analyses", b"{}", {"Content-Type": "text/plain"})[0], 415)
            self.assertEqual(running.request("POST", "/api/v1/analyses", b"", {
                "Content-Type": "application/json", "Content-Length": str(65 * 1024 * 1024)})[0], 413)

    def test_review3_demo_reports_are_allowlisted(self):
        with RunningServer(self.service, self.pipeline) as running:
            for case in ("supported", "conflict", "incomplete", "ckks"):
                status, _, payload = running.request("GET", f"/api/v1/demos/{case}/report.json")
                self.assertEqual(status, 200)
                report = json.loads(payload)
                self.assertTrue(report["requires_review"])
                self.assertEqual(report["model"]["calibration_status"], "NOT_CALIBRATED")
                self.assertEqual(running.request("GET", f"/api/v1/demos/{case}/report.md")[0], 200)
            self.assertEqual(running.request("GET", "/api/v1/demos/other/report.json")[0], 404)
            self.assertEqual(running.request("GET", "/api/v1/demos/supported/../../README.md")[0], 400)


if __name__ == "__main__":
    unittest.main()
