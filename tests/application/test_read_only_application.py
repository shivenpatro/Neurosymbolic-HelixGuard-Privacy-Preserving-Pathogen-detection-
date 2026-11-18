"""Focused tests for the Phase 3H localhost-only read integration."""

from __future__ import annotations

import hashlib
import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from helixguard.application.adapters import (  # noqa: E402
    ACTIVE_SOURCE_KEYS,
    SOURCE_PATHS,
    ProjectDataService,
    SourceDataError,
)
from helixguard.application.server import ReadOnlyServer  # noqa: E402
from helixguard.evidence.models import ReviewContext  # noqa: E402
from helixguard.evidence.validator import EvidenceValidator  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RunningServer:
    def __init__(self, service: ProjectDataService, pipeline=None):
        self.server = ReadOnlyServer(("127.0.0.1", 0), service, pipeline)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "RunningServer":
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    @property
    def port(self) -> int:
        return int(self.server.server_address[1])

    def request(self, method: str, path: str, body: bytes | None = None,
                headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        body = response.read()
        headers = {key.lower(): value for key, value in response.getheaders()}
        status = response.status
        connection.close()
        return status, headers, body


class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.service = ProjectDataService(ROOT)
        cls.service.validate_sources()

    def test_health_and_project_status_shapes(self) -> None:
        health = self.service.health()
        status = self.service.project_status()
        self.assertEqual(health["status"], "OK")
        self.assertTrue(health["read_only"])
        self.assertEqual(status["governance_readiness"], "CAPSTONE_EXPERIMENT_COMPLETE")
        self.assertEqual(status["classifier_status"], "TRAINED_AND_HELD_OUT_EVALUATED")
        self.assertEqual(status["model_interface_status"], "BIOLOGICAL_REPRESENTATION_AND_FITTED_HEAD_INTEGRATED")
        self.assertEqual(status["model_result"], "AGGREGATE_CAPSTONE_RESULTS_AVAILABLE")
        self.assertTrue(status["sealed_test_evaluated"])
        self.assertEqual(status["capstone_experiment_status"], "FINAL_TEST_EVALUATION_COMPLETE")

    def test_capstone_results_are_separate_and_frozen(self) -> None:
        data = self.service.capstone_results()
        self.assertEqual(data["status"], "FINAL_TEST_EVALUATION_COMPLETE")
        self.assertEqual(data["scope"], "ACADEMIC_CAPSTONE_RESEARCH")
        self.assertEqual(data["population"], {"included": 933, "train": 554, "validation": 191, "test": 188})
        self.assertAlmostEqual(data["test"]["dnabert"]["macro_f1"], 0.8247086247086248)
        self.assertAlmostEqual(data["validation"]["dnabert"]["macro_f1"], 0.5222450184087013)
        self.assertFalse(data["test"]["post_test_tuning_permitted"])
        self.assertEqual(data["fitted_head_ckks"]["status"], "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED")
        self.assertTrue(data["fitted_head_ckks"]["prediction_agreement"])

    def test_pilot_endpoint_projects_saved_aggregate_cohorts(self) -> None:
        receipt = json.loads((ROOT / SOURCE_PATHS["pilot_results"]).read_text(encoding="utf-8"))["runs"]
        primary = receipt["virus_ge2000_primary"]["all|dnabert_s"]
        with RunningServer(self.service) as running:
            status, _, body = running.request("GET", "/api/pilot-results")
            self.assertEqual(status, 200)
            self.assertEqual(running.request("POST", "/api/pilot-results")[0], 405)
            self.assertEqual(running.request("GET", "/documents/pilot-results")[0], 200)
        pilots = json.loads(body)
        self.assertEqual(pilots["schema_version"], "helixguard-pilot-results-api-v1")
        self.assertEqual([row["n"] for row in pilots["virus"]], [384, 307, 286, 239])
        self.assertEqual([row["n"] for row in pilots["fungi"]], [52])
        virus = pilots["virus"][0]
        self.assertEqual(set(virus), {"label", "n", "positives", "groups", "dnabert_s", "kmer4"})
        self.assertEqual(virus["dnabert_s"], {
            "auroc": primary["auroc_unseen_clade"],
            "interval95": primary["auroc_ci95_group_bootstrap"],
        })

    def test_real_bacterial_vertical_slice_preserves_all_channels(self) -> None:
        data = self.service.biological_vertical_slice()
        self.assertEqual(data["status"], "REAL_BACTERIAL_VERTICAL_SLICE_PASSED")
        self.assertEqual(data["record"]["accession"], "GCF_002242285.1")
        self.assertTrue(data["record"]["training_member"])
        self.assertEqual(data["formal_verifier_channel"]["status"], "FORMALLY_COMPLETE")
        self.assertEqual(data["privacy_channel"]["status"], "PASSED")
        self.assertFalse(data["privacy_channel"]["server_secret_key_present"])
        self.assertEqual(data["neural_channel"]["calibration_status"], "NOT_YET_CALIBRATED")
        self.assertTrue(data["biological_evidence_channel"]["not_a_label"])
        self.assertEqual(data["disposition"], "SUPPORTED_RESEARCH_SIGNAL_REVIEW_REQUIRED")

    def test_dataset_audit_matches_capstone_sources(self) -> None:
        data = self.service.governance()
        counts = data["summary"]["counts"]
        self.assertEqual((counts["proposed"], counts["acquired"], counts["outstanding"]), (1000, 933, 67))
        self.assertEqual(counts["provenance_not_verified"], 0)
        self.assertEqual(counts["provenance_review_required"], 0)
        self.assertEqual(counts["eligible"], 933)
        self.assertEqual(data["splits"]["train"]["proposed"], 600)
        self.assertEqual(data["splits"]["validation"]["proposed"], 200)
        self.assertEqual(data["splits"]["test"]["proposed"], 200)
        self.assertEqual(data["splits"]["train"]["acquired"], 554)
        self.assertEqual(data["splits"]["validation"]["acquired"], 191)
        self.assertEqual(data["splits"]["test"]["acquired"], 188)
        self.assertEqual(data["quarantine"]["accession"], "NONE")
        self.assertTrue(data["held_out_test"]["outcomes_exposed"])
        self.assertEqual(data["held_out_test"]["status"], "EVALUATED_ONCE_FROZEN")
        metadata = data["pretraining"]["metadata_reconciliation"]
        self.assertEqual(metadata["counts"]["review_queue"], 148)
        self.assertEqual(metadata["counts"]["cross_split_biosample_groups"], 0)
        self.assertEqual(metadata["counts"]["cross_split_bioproject_groups"], 32)
        self.assertEqual(metadata["counts"]["current_accession_version_differences"], 12)
        finalization = data["dataset_finalization"]
        self.assertEqual(finalization["included_records"], 933)
        self.assertEqual(finalization["exact_duplicate_group_count"], 0)
        self.assertEqual(data["training_readiness"]["outcome"], "CAPSTONE_EXPERIMENT_COMPLETE")
        self.assertEqual(data["training_readiness"]["blocking_failure_count"], 0)

    def test_evidence_findings_match_direct_validator(self) -> None:
        fixtures = json.loads(
            (ROOT / SOURCE_PATHS["evidence_fixtures"]).read_text(encoding="utf-8")
        )["fixtures"]
        direct = {
            raw["fixture_id"]: EvidenceValidator().validate(ReviewContext.from_dict(raw)).to_dict()
            for raw in fixtures
        }
        api = {item["fixture_id"]: item["validation"] for item in self.service.evidence_demo()["fixtures"]}
        self.assertEqual(api, direct)
        integrated = self.service.evidence_demo()["integrated_vertical_slice"]
        self.assertEqual(integrated["schema_version"], "helixguard-integrated-synthetic-demo-v1")
        self.assertEqual(integrated["ckks"]["status"], "PASSED_SYNTHETIC_ONLY")
        self.assertFalse(integrated["ckks"]["server_context_has_secret_key"])
        self.assertEqual(integrated["generic_provenance_pda"]["status"], "FORMALLY_COMPLETE")
        self.assertEqual(
            [item["disposition"] for item in integrated["reconciliation_cases"]],
            ["DEMO_SUPPORTED_SIGNAL", "CONFLICT_REVIEW", "REVIEW_REQUIRED", "ABSTAIN_REVIEW", "NO_RESULT"],
        )
        self.assertEqual(
            integrated["actual_biological_project_state"]["biological_result"],
            "BIOLOGICAL_RESULT_NO_RESULT",
        )

    def test_evidence_findings_match_phase3f_cli_output(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/evidence/evidence_cli.py"), "validate"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        cli = json.loads(completed.stdout)["results"]
        api = {item["fixture_id"]: item["validation"] for item in self.service.evidence_demo()["fixtures"]}
        self.assertEqual(api, cli)

    def test_privacy_and_no_result_statuses(self) -> None:
        privacy = self.service.privacy_status()
        self.assertEqual(privacy["ckks_dependency_status"], "AVAILABLE_ISOLATED_ENVIRONMENT")
        self.assertEqual(privacy["ckks_demo_status"], "SYNTHETIC_CKKS_DEMONSTRATION_PASSED")
        self.assertEqual(privacy["genuine_ckks_operation"], "PASSED_SYNTHETIC_AND_FITTED_HEAD_RESEARCH_INTEGRATION")
        self.assertEqual(privacy["synthetic_result_status"], "DECRYPTED_SYNTHETIC_RESULT_AVAILABLE")
        self.assertEqual(privacy["biological_model_integration_status"], "FITTED_HEAD_RESEARCH_INTEGRATION_PASSED")
        self.assertEqual(privacy["result_status"], "FITTED_HEAD_RESEARCH_RESULT_AVAILABLE")
        self.assertFalse(privacy["fitted_head_integration"]["sealed_test_accessed"])

    def test_missing_and_corrupt_sources_fail_explicitly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary_root = Path(directory)
            for relative in SOURCE_PATHS.values():
                source = ROOT / relative
                target = temporary_root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            service = ProjectDataService(temporary_root)
            (temporary_root / SOURCE_PATHS["pilot_results"]).write_text('{"status":"POST_HOC_CORRECTION"}', encoding="utf-8")
            with self.assertRaisesRegex(SourceDataError, "invalid pilot result"):
                service.pilot_results()
            (temporary_root / SOURCE_PATHS["capstone_evaluation"]).write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(SourceDataError, "invalid JSON source"):
                service.validate_sources()
            (temporary_root / SOURCE_PATHS["capstone_evaluation"]).unlink()
            with self.assertRaisesRegex(SourceDataError, "required source is missing"):
                service.capstone_results()

    def test_http_get_only_allowlist_and_security_headers(self) -> None:
        with RunningServer(self.service) as running:
            status, headers, body = running.request("GET", "/api/health")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["status"], "OK")
            self.assertIn("default-src 'none'", headers["content-security-policy"])
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            self.assertEqual(headers["x-frame-options"], "DENY")
            self.assertEqual(running.request("POST", "/api/health")[0], 405)
            self.assertEqual(running.request("PUT", "/api/health")[0], 405)
            self.assertEqual(running.request("DELETE", "/api/health")[0], 405)
            self.assertEqual(running.request("GET", "/api/not-allowlisted")[0], 404)

    def test_path_traversal_and_arbitrary_documents_are_rejected(self) -> None:
        with RunningServer(self.service) as running:
            self.assertEqual(running.request("GET", "/documents/%2e%2e/PROJECT_STATE.md")[0], 400)
            self.assertEqual(running.request("GET", "/documents/PROJECT_STATE.md")[0], 404)
            self.assertEqual(running.request("GET", "/..%2f.git%2fconfig")[0], 400)

    def test_requests_do_not_change_source_registers_or_history(self) -> None:
        protected = [ROOT / SOURCE_PATHS[key] for key in sorted(ACTIVE_SOURCE_KEYS)]
        before = {path: sha256(path) for path in protected}
        with RunningServer(self.service) as running:
            for route in (
                "/api/project-status", "/api/governance-summary", "/api/feature-contract",
                "/api/capstone-results",
                "/api/biological-vertical-slice",
                "/api/evidence-summary", "/api/evidence-demo", "/api/privacy-status",
                "/api/project-limitations", "/api/documents",
            ):
                self.assertEqual(running.request("GET", route)[0], 200, route)
        self.assertEqual(before, {path: sha256(path) for path in protected})

    def test_static_frontend_and_allowlisted_document(self) -> None:
        with RunningServer(self.service) as running:
            status, _, body = running.request("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn(b"HelixGuard", body)
            for name in ("dna", "viral", "fungal"):
                status, headers, image = running.request("GET", f"/art/{name}-cyanotype.webp")
                self.assertEqual(status, 200)
                self.assertEqual(headers["content-type"], "image/webp")
                self.assertEqual(image[8:12], b"WEBP")
            self.assertEqual(running.request("GET", "/art/unlisted.webp")[0], 404)
            status, headers, body = running.request("GET", "/documents/threat-model")
            self.assertEqual(status, 200)
            self.assertTrue(headers["content-type"].startswith("text/markdown"))
            self.assertIn(b"HelixGuard privacy threat model", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
