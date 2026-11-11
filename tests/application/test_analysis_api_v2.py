from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests" / "analysis"))

from helixguard.analysis.contracts_v2 import validate_analysis_report_v2  # noqa: E402
from helixguard.application import server as server_module  # noqa: E402
from helixguard.application.adapters import ProjectDataService  # noqa: E402
from test_read_only_application import RunningServer  # noqa: E402
from v2_fixtures import make_pipeline, random_fasta, request  # noqa: E402


class V2APITests(unittest.TestCase):
    def setUp(self):
        self.service = ProjectDataService(ROOT)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pipeline = make_pipeline(Path(self.tmp.name) / "rel")

    def running(self, pipeline=None):
        running = RunningServer(self.service, None)
        running.server.analysis_pipeline_v2 = pipeline or self.pipeline
        running.server.analysis_root_v2 = Path(self.tmp.name) / "stored"
        return running

    def post(self, running, body: bytes, headers=None, path="/api/v2/analyses"):
        return running.request("POST", path, body, headers or {"Content-Type": "application/json"})

    def test_post_get_roundtrip_and_no_fasta_persisted(self):
        body = json.dumps(request(random_fasta())).encode()
        with self.running() as running:
            self.assertEqual(running.server.server_address[0], "127.0.0.1")
            status, _, result = self.post(running, body)
            self.assertEqual(status, 200, result)
            report = json.loads(result)
            validate_analysis_report_v2(report)
            analysis_id = report["analysis_id"]
            status, _, stored = running.request("GET", f"/api/v2/analyses/{analysis_id}")
            self.assertEqual((status, json.loads(stored)["analysis_id"]), (200, analysis_id))
            self.assertEqual(running.request("GET", f"/api/v2/analyses/{analysis_id}/report.json")[0], 200)
            self.assertEqual(running.request("GET", f"/api/v2/analyses/{analysis_id}/report.md")[0], 200)
            self.assertEqual(running.request("GET", f"/api/v2/analyses/{analysis_id}/other.txt")[0], 404)
            self.assertEqual(running.request("GET", f"/api/v2/analyses/{analysis_id}/../../README.md")[0], 400)
            self.assertEqual(running.request("GET", "/api/v2/analyses/not-an-id/report.json")[0], 404)
        stored_files = {p.name for p in (Path(self.tmp.name) / "stored").rglob("*") if p.is_file()}
        self.assertEqual(stored_files, {"report.json", "report.md"})
        for path in (Path(self.tmp.name) / "stored").rglob("*"):
            if path.is_file():
                self.assertNotIn(">contig", path.read_text(encoding="utf-8"))

    def test_size_and_content_type_limits(self):
        with self.running() as running:
            self.assertEqual(self.post(running, b"{}", {"Content-Type": "text/plain"})[0], 415)
            self.assertEqual(self.post(running, b"", {"Content-Type": "application/json",
                                                      "Content-Length": str(65 * 1024 * 1024)})[0], 413)
            self.assertEqual(self.post(running, b"{}", {"Content-Type": "application/json"})[0], 422)
            unknown = dict(request(random_fasta()), path="secret.fna")
            self.assertEqual(self.post(running, json.dumps(unknown).encode())[0], 422)
            self.assertEqual(self.post(running, b"{}", path="/api/v3/analyses")[0], 405)

    def test_unsupported_input_returns_guard_not_score(self):
        body = json.dumps(request(">a\n" + "ACGT" * 500 + "\n")).encode()
        with self.running() as running:
            status, _, result = self.post(running, body)
        self.assertEqual(status, 200)
        report = json.loads(result)
        self.assertEqual(report["verdict"], "NO_RESULT_INPUT_NOT_SUPPORTED")
        self.assertIsNone(report["model"]["calibrated_probability"])

    def test_one_at_a_time(self):
        gate, entered = threading.Event(), threading.Event()
        inner = self.pipeline

        class Slow:
            def analyze(self, value):
                entered.set()
                gate.wait(5)
                return inner.analyze(value)

        body = json.dumps(request(random_fasta())).encode()
        with self.running(Slow()) as running:
            results = []
            worker = threading.Thread(target=lambda: results.append(self.post(running, body)[0]))
            worker.start()
            self.assertTrue(entered.wait(5))
            self.assertEqual(self.post(running, body)[0], 429)
            gate.set()
            worker.join(10)
        self.assertEqual(results, [200])

    def test_v2_unavailable_and_non_loopback_rejected(self):
        running = RunningServer(self.service, None)
        running.server.analysis_pipeline_v2 = None
        with running:
            self.assertEqual(self.post(running, b"{}")[0], 503)
        self.assertIn("127.0.0.1", server_module.LOOPBACK_ADDRESSES)
        self.assertNotIn("192.168.1.5", server_module.LOOPBACK_ADDRESSES)
        self.assertNotIn("0.0.0.0", server_module.LOOPBACK_ADDRESSES)

    def test_v1_post_still_routes_to_v1_pipeline(self):
        with RunningServer(self.service, None) as running:
            running.server.analysis_pipeline_v2 = self.pipeline
            self.assertEqual(running.request("POST", "/api/v1/analyses", b"{}", {"Content-Type": "application/json"})[0], 503)


if __name__ == "__main__":
    unittest.main()
