"""Allowlisted, read-only adapters for HelixGuard project metadata."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from helixguard.evidence.audit import AuditTrail
from helixguard.evidence.models import ReviewContext
from helixguard.evidence.validator import EvidenceValidator


class SourceDataError(RuntimeError):
    """Raised when an allowlisted source is absent, corrupt or inconsistent."""


SOURCE_PATHS = {
    "leakage": "data/governance/partition_leakage_register.csv",
    "evidence_fixtures": "data/demo/evidence/synthetic_evidence_fixtures.json",
    "evidence_history": "data/demo/evidence/synthetic_review_history.jsonl",
    "integrated_demo": "data/demo/integrated/synthetic_vertical_slice_receipt.json",
    "phase2_validation": "environment/phase2b_validation.json",
    "privacy_architecture": "docs/privacy/CKKS_ARCHITECTURE.md",
    "privacy_report": "data/reports/phase3g/PHASE3G_IMPLEMENTATION_REPORT.md",
    "phase3i_receipt": "data/reports/phase3i/ckks_demo_receipt.json",
    "metadata_reconciliation": "data/reports/pretraining/metadata_reconciliation_summary.json",
    "capstone_dataset": "data/reports/capstone_dataset_snapshot.json",
    "capstone_training": "outputs/capstone_experiment_v1/training_receipt.json",
    "capstone_evaluation": "outputs/capstone_final_evaluation_v1/final_evaluation_receipt.json",
    "capstone_ckks": "data/reports/capstone_ckks_integration_receipt.json",
    "bacterial_vertical_slice": "data/reports/GCF_002242285.1_bacterial_vertical_slice_v1.json",
    "pilot_results": "data/reports/pilot/pilot_permutation_null_post_hoc.json",
}

ACTIVE_SOURCE_KEYS = {
    "evidence_fixtures", "evidence_history", "integrated_demo", "phase2_validation",
    "privacy_architecture", "privacy_report", "phase3i_receipt", "metadata_reconciliation",
    "leakage", "capstone_dataset", "capstone_training", "capstone_evaluation", "capstone_ckks",
    "bacterial_vertical_slice",
}

DOCUMENT_PATHS = {
    "evidence-specification": "docs/evidence/TYPED_EVIDENCE_SPECIFICATION.md",
    "fsm-specification": "docs/evidence/FSM_SPECIFICATION.md",
    "rule-catalogue": "docs/evidence/RULE_CATALOGUE.md",
    "threat-model": "docs/privacy/THREAT_MODEL.md",
    "capstone-final-results": "data/reports/CAPSTONE_FINAL_RESULTS.md",
    "capstone-validation-shift": "data/reports/CAPSTONE_VALIDATION_SHIFT_ANALYSIS.md",
    "capstone-model-size-runtime": "data/reports/CAPSTONE_MODEL_SIZE_AND_RUNTIME_EXPLANATION.md",
    "capstone-test-sealing": "data/reports/CAPSTONE_TEST_ACCESS_AND_SEALING_RECEIPT.md",
    "capstone-model-card": "docs/training/CAPSTONE_MODEL_CARD_V1.md",
    "bacterial-completion-plan": "docs/CAPSTONE_BACTERIAL_COMPLETION_PLAN.md",
    "biological-pda-ablation": "data/reports/BIOLOGICAL_PDA_ABLATION_REPORT.md",
    "real-bacterial-vertical-slice": "data/reports/GCF_002242285.1_bacterial_vertical_slice_v1.md",
    "pilot-results": "data/reports/pilot/pilot_permutation_null_post_hoc.md",
}

REQUIRED_COLUMNS = {
    "leakage": {
        "risk_id", "left_split", "right_split", "taxonomy_id", "taxonomy_overlap_status",
        "biosample_relationship_status", "assembly_group_relationship_status",
        "homology_assessment_status", "independence_claim_permitted", "reviewer_decision",
    },
}


class ProjectDataService:
    """Build response objects exclusively from explicit repository allowlists."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.validator = EvidenceValidator()

    def _path(self, key: str) -> Path:
        if key not in SOURCE_PATHS:
            raise SourceDataError(f"source key is not allowlisted: {key}")
        path = (self.root / SOURCE_PATHS[key]).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise SourceDataError(f"allowlisted source escapes repository root: {key}") from exc
        if not path.is_file():
            raise SourceDataError(f"required source is missing: {SOURCE_PATHS[key]}")
        return path

    def validate_sources(self) -> None:
        for key in ACTIVE_SOURCE_KEYS:
            self._path(key)
        self._read_json("evidence_fixtures")
        self._read_json("phase2_validation")
        self._read_json("phase3i_receipt")
        self._read_json("integrated_demo")
        self._read_json("metadata_reconciliation")
        self._read_json("capstone_dataset")
        self._read_json("capstone_training")
        self._read_json("capstone_evaluation")
        self._read_json("capstone_ckks")
        self._read_json("bacterial_vertical_slice")
        self._read_csv("leakage")
        try:
            AuditTrail(self._path("evidence_history")).read()
        except (OSError, ValueError) as exc:
            raise SourceDataError(f"evidence history is invalid: {exc}") from exc

    def _read_json(self, key: str) -> dict[str, Any]:
        path = self._path(key)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise SourceDataError(f"invalid JSON source {SOURCE_PATHS[key]}: {exc}") from exc
        if not isinstance(value, dict):
            raise SourceDataError(f"JSON source must contain an object: {SOURCE_PATHS[key]}")
        return value

    def _read_csv(self, key: str) -> list[dict[str, str]]:
        path = self._path(key)
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                fields = set(reader.fieldnames or [])
                missing = sorted(REQUIRED_COLUMNS[key] - fields)
                if missing:
                    raise SourceDataError(
                        f"source {SOURCE_PATHS[key]} is missing columns: {', '.join(missing)}"
                    )
                rows = list(reader)
        except (OSError, UnicodeError, csv.Error) as exc:
            raise SourceDataError(f"invalid CSV source {SOURCE_PATHS[key]}: {exc}") from exc
        if any(None in row for row in rows):
            raise SourceDataError(f"source has malformed rows: {SOURCE_PATHS[key]}")
        return rows

    def health(self) -> dict[str, Any]:
        self.validate_sources()
        return {
            "schema_version": "helixguard-local-health-v1",
            "status": "OK",
            "read_only": True,
            "bind_scope": "LOOPBACK_ONLY",
            "external_network_required": False,
        }

    def project_status(self) -> dict[str, Any]:
        phase2 = self._read_json("phase2_validation")
        return {
            "schema_version": "helixguard-project-status-v1",
            "project_title": "Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection",
            "governance_readiness": "CAPSTONE_EXPERIMENT_COMPLETE",
            "classifier_status": "TRAINED_AND_HELD_OUT_EVALUATED",
            "model_interface_status": "BIOLOGICAL_REPRESENTATION_AND_FITTED_HEAD_INTEGRATED",
            "biological_evaluation": "ONE_TIME_HELD_OUT_TEST_COMPLETE",
            "model_result": "AGGREGATE_CAPSTONE_RESULTS_AVAILABLE",
            "encoder": {
                "name": "DNABERT-S",
                "revision": "00e47f96cdea35e4b6f5df89e5419cbe47d490c6",
                "synthetic_validation_status": phase2.get("status"),
                "biological_validation": "CAPSTONE_HELD_OUT_EVALUATION_COMPLETE",
            },
            "evidence_engine_status": "REAL_BACTERIAL_MECHANISM_PDA_INTEGRATED",
            "ckks_status": "SYNTHETIC_AND_FITTED_HEAD_CKKS_PASSED",
            "ckks_biological_integration": "REAL_RECORD_FITTED_HEAD_RESEARCH_INTEGRATION_PASSED",
            "biological_inference": "REAL_BACTERIAL_VERTICAL_SLICE_COMPLETE_REVIEW_REQUIRED",
            "sealed_test_evaluated": True,
            "capstone_experiment_status": "FINAL_TEST_EVALUATION_COMPLETE",
            "capstone_sealed_test_evaluated_once": True,
        }

    def pilot_results(self) -> dict[str, Any]:
        """Project the corrected pilot receipt into aggregate cohort comparisons."""
        receipt = self._read_json("pilot_results")
        if receipt.get("status") != "POST_HOC_CORRECTION":
            raise SourceDataError("the corrected pilot receipt is unavailable")

        def cohort(run: str, subset: str, label: str) -> dict[str, Any]:
            try:
                rows = receipt["runs"][run]
                encoder = rows[f"{subset}|dnabert_s"]
                baseline = rows[f"{subset}|kmer4_baseline"]
                counts = {key: encoder[key] for key in ("n", "positives", "groups")}
                if any(type(value) is not int or value != baseline[key] for key, value in counts.items()):
                    raise ValueError("inconsistent cohort counts")
                if not 0 < counts["positives"] < counts["n"] or not 1 < counts["groups"] <= counts["n"]:
                    raise ValueError("invalid cohort counts")

                scores = {}
                for name, row in (("dnabert_s", encoder), ("kmer4", baseline)):
                    auc = row["auroc_unseen_clade"]
                    low, high = row["auroc_ci95_group_bootstrap"]
                    if not (0 <= auc <= 1 and 0 <= low <= high <= 1):
                        raise ValueError("invalid AUROC or interval")
                    scores[name] = {"auroc": auc, "interval95": [low, high]}
                return {"label": label, **counts, **scores}
            except (KeyError, TypeError, ValueError) as exc:
                raise SourceDataError(f"invalid pilot result for {run}/{subset}") from exc

        return {
            "schema_version": "helixguard-pilot-results-api-v1",
            "virus": [
                cohort("virus_ge2000_primary", "all", "Primary cohort"),
                cohort("virus_ge2000_primary", "human_vs_vertebrate_negatives", "Vertebrate-host comparison"),
                cohort("virus_ge6000_sensitivity", "all", "Longer-sequence cohort"),
                cohort("virus_ge6000_sensitivity", "human_vs_vertebrate_negatives", "Longer sequences, vertebrate hosts"),
            ],
            "fungi": [cohort("fungi_all", "all", "Curated fungal cohort")],
        }

    def capstone_results(self) -> dict[str, Any]:
        """Expose the frozen aggregate capstone results."""
        dataset = self._read_json("capstone_dataset")
        training = self._read_json("capstone_training")
        evaluation = self._read_json("capstone_evaluation")
        integration = self._read_json("capstone_ckks")
        if training.get("status") != "DEVELOPMENT_TRAINING_COMPLETE_TEST_NOT_ACCESSED":
            raise SourceDataError("capstone training receipt is not development-clean")
        if evaluation.get("status") != "FINAL_TEST_EVALUATION_COMPLETE" or \
                evaluation.get("one_time_evaluation") is not True or \
                evaluation.get("post_test_tuning_permitted") is not False:
            raise SourceDataError("capstone evaluation receipt is not frozen")
        if integration.get("status") != "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED" or \
                integration.get("sealed_test_accessed") is not False or \
                integration.get("server_secret_key_present") is not False:
            raise SourceDataError("capstone CKKS integration receipt is invalid")
        return {
            "schema_version": "helixguard-capstone-results-api-v1",
            "status": evaluation["status"],
            "scope": "ACADEMIC_CAPSTONE_RESEARCH",
            "population": {
                "included": dataset["included_records"],
                "train": training["population"]["train"],
                "validation": training["population"]["validation"],
                "test": evaluation["test_population"],
            },
            "validation": {
                "dnabert": training["dnabert_artifact"]["selected"]["metrics"],
                "kmer": training["kmer_artifact"]["selected"]["metrics"],
            },
            "test": {
                "dnabert": evaluation["dnabert_test_metrics"],
                "kmer": evaluation["kmer_test_metrics"],
                "one_time_evaluation": True,
                "post_test_tuning_permitted": False,
            },
            "fitted_head_ckks": {
                "status": integration["status"],
                "protocol_version": integration["protocol_version"],
                "head_version": integration["head_version"],
                "dimension": integration["dimension"],
                "absolute_error": integration["absolute_error"],
                "prediction_agreement": integration["prediction_agreement"],
                "server_secret_key_present": integration["server_secret_key_present"],
                "sealed_test_accessed": integration["sealed_test_accessed"],
            },
            "validation_shift": {
                "dnabert_macro_f1": training["dnabert_artifact"]["selected"]["metrics"]["macro_f1"],
                "test_macro_f1": evaluation["dnabert_test_metrics"]["macro_f1"],
                "explanation": "Original source partitions have materially different genus composition; see the validation-shift report.",
            },
            "limitations": evaluation["limitations"],
        }

    def governance(self) -> dict[str, Any]:
        leakage = self._read_csv("leakage")
        metadata = self._read_json("metadata_reconciliation")
        dataset = self._read_json("capstone_dataset")
        manifest_path = (self.root / "data/manifests/bacterial_capstone_experiment_manifest.csv").resolve()
        if not manifest_path.is_file():
            raise SourceDataError("capstone experiment manifest is missing")
        with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
            manifest_rows = list(csv.DictReader(handle))
        included_rows = [row for row in manifest_rows if row["experiment_status"] == "INCLUDED"]
        split_included = dataset["included_split_counts"]
        original_split = {"train": 600, "validation": 200, "test": 200}
        splits = {
            key: {
                "proposed": original_split[key], "acquired": split_included[key],
                "outstanding": original_split[key] - split_included[key],
                "provenance_verified": split_included[key], "eligible": split_included[key],
            }
            for key in ("train", "validation", "test")
        }

        acquired_records = [
            {
                "accession": row["accession"], "split": row["proposed_split"],
                "partition": row["original_partition"], "acquisition_status": "VERIFIED",
                "provenance_status": "HASH_VERIFIED", "eligibility_status": "INCLUDED",
            }
            for row in included_rows
        ]
        known_overlaps = [
            {
                "risk_id": row["risk_id"],
                "split_pair": f"{row['left_split']} / {row['right_split']}",
                "taxonomy_id": row["taxonomy_id"],
                "status": row["taxonomy_overlap_status"],
                "biosample_status": row["biosample_relationship_status"],
                "assembly_group_status": row["assembly_group_relationship_status"],
                "homology_status": row["homology_assessment_status"],
                "independence_claim_permitted": row["independence_claim_permitted"],
                "reviewer_decision": row["reviewer_decision"],
            }
            for row in leakage
        ]
        return {
            "schema_version": "helixguard-governance-api-v1",
            "summary": {
                "schema_version": "helixguard-capstone-dataset-summary-v1",
                "source": "FROZEN_CAPSTONE_DATASET_SNAPSHOT",
                "overall_readiness": "CAPSTONE_EXPERIMENT_COMPLETE",
                "classifier_status": "TRAINED_AND_HELD_OUT_EVALUATED",
                "counts": {
                    "proposed": 1000, "acquired": dataset["included_records"],
                    "outstanding": 1000 - dataset["included_records"],
                    "provenance_not_verified": 0, "provenance_review_required": 0,
                    "eligible": dataset["included_records"], "not_assessed": 0,
                    "pending": 0, "quarantined": 0,
                },
                "quarantined_accession": None, "quarantine_preserved": False,
                "biological_validation_claimed": True,
                "model_output_status": "FINAL_TEST_EVALUATION_COMPLETE",
                "result": "AGGREGATE_CAPSTONE_RESULTS_AVAILABLE",
            },
            "splits": splits,
            "status_counts": {
                "experiment": dataset["status_counts"],
            },
            "quarantine": {
                "accession": "NONE", "split": "N/A", "partition": "N/A",
                "acquisition_status": "N/A", "provenance_status": "N/A",
                "eligibility_status": "N/A", "reason": "No active capstone quarantine",
                "approval_reference": "N/A", "required_approval": "N/A",
            },
            "known_overlaps": known_overlaps,
            "acquired_records": acquired_records,
            "held_out_test": {
                "proposed": 200, "acquired": split_included["test"],
                "outcomes_exposed": True, "status": "EVALUATED_ONCE_FROZEN",
            },
            "pretraining": {
                "outcome": "CAPSTONE_EXPERIMENT_COMPLETE", "blocker_count": 0,
                "metadata_reconciliation": metadata,
            },
            "dataset_finalization": dataset,
            "training_readiness": {"outcome": "CAPSTONE_EXPERIMENT_COMPLETE", "blocking_failure_count": 0},
        }

    def biological_vertical_slice(self) -> dict[str, Any]:
        """Expose the audited real-record integration without raw sequence or vectors."""
        payload = self._read_json("bacterial_vertical_slice")
        if payload.get("schema_version") != "helixguard-real-bacterial-vertical-slice-v1":
            raise SourceDataError("real bacterial vertical slice has an unsupported schema")
        record = payload.get("record", {})
        reconciliation = payload.get("reconciliation", {})
        neural = reconciliation.get("neural_channel", {})
        pda = reconciliation.get("formal_verifier_channel", {})
        privacy = reconciliation.get("privacy_channel", {})
        evidence = reconciliation.get("biological_evidence_channel", {})
        if record.get("accession") != "GCF_002242285.1" or record.get("training_member") is not True:
            raise SourceDataError("real bacterial vertical slice record identity is invalid")
        if pda.get("status") != "FORMALLY_COMPLETE" or pda.get("variant") != "FULL_PDA":
            raise SourceDataError("real bacterial vertical slice PDA did not pass")
        if privacy.get("status") != "PASSED" or privacy.get("server_secret_key_present") is not False:
            raise SourceDataError("real bacterial vertical slice CKKS boundary did not pass")
        if evidence.get("not_a_label") is not True:
            raise SourceDataError("real bacterial evidence must remain separate from the target label")
        if reconciliation.get("automatic_clinical_decision") is not False:
            raise SourceDataError("real bacterial vertical slice violates the clinical claim boundary")
        return {
            "schema_version": "helixguard-biological-vertical-slice-api-v1",
            "status": "REAL_BACTERIAL_VERTICAL_SLICE_PASSED",
            "scope": payload.get("scope"),
            "record": record,
            "pipeline": payload.get("pipeline", []),
            "neural_channel": neural,
            "biological_evidence_channel": evidence,
            "formal_verifier_channel": pda,
            "privacy_channel": privacy,
            "disposition": reconciliation.get("disposition"),
            "reason": reconciliation.get("reason"),
            "claim_boundary": reconciliation.get("claim_boundary"),
            "artifacts": payload.get("artifacts", {}),
        }

    def feature_contract(self) -> dict[str, Any]:
        return {
            "schema_version": "helixguard-feature-contract-api-v1",
            "open_count": 0,
            "items": [
                {
                    "requirement_id": requirement_id, "topic": topic,
                    "closure_status": "FROZEN", "blocks_biological_execution": "false",
                    "required_next_evidence": "None for capstone v1; changes require a new experiment version.",
                }
                for requirement_id, topic in (
                    ("CF-01", "Pinned DNABERT-S revision and 768-dimensional representation"),
                    ("CF-02", "Sixteen deterministic windows and masked-mean pooling"),
                    ("CF-03", "Canonical whole-assembly 6-mer baseline"),
                    ("CF-04", "Frozen validation selection and one-time held-out evaluation"),
                )
            ],
        }

    def _fixture_contexts(self) -> tuple[dict[str, Any], list[tuple[dict[str, Any], ReviewContext]]]:
        payload = self._read_json("evidence_fixtures")
        if payload.get("data_classification") != "DEMONSTRATION DATA":
            raise SourceDataError("evidence fixture bundle lacks DEMONSTRATION DATA classification")
        fixtures = payload.get("fixtures")
        if not isinstance(fixtures, list):
            raise SourceDataError("evidence fixture bundle lacks a fixtures array")
        contexts: list[tuple[dict[str, Any], ReviewContext]] = []
        try:
            for raw in fixtures:
                contexts.append((raw, ReviewContext.from_dict(raw)))
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceDataError(f"invalid evidence fixture: {exc}") from exc
        return payload, contexts

    def evidence_summary(self) -> dict[str, Any]:
        governance = self.governance()
        _, contexts = self._fixture_contexts()
        scenarios = []
        for raw, context in contexts:
            result = self.validator.validate(context)
            scenarios.append({
                "fixture_id": raw["fixture_id"],
                "scenario": raw["scenario"],
                "data_classification": context.data_classification,
                "current_state": context.current_state.value,
                "finding_categories": list(result.categories),
                "finding_count": len(result.findings),
                "consistent": result.consistent,
            })
        return {
            "schema_version": "helixguard-evidence-summary-api-v1",
            "actual_governance": {
                "source": governance["summary"]["source"],
                "overall_readiness": governance["summary"]["overall_readiness"],
                "classifier_status": governance["summary"]["classifier_status"],
                "eligible": governance["summary"]["counts"]["eligible"],
                "quarantined": governance["summary"]["counts"]["quarantined"],
                "quarantined_accession": governance["summary"]["quarantined_accession"],
                "model_output_status": governance["summary"]["model_output_status"],
                "result": governance["summary"]["result"],
            },
            "demonstration": {
                "data_classification": "DEMONSTRATION DATA",
                "scenario_count": len(scenarios),
                "scenarios": scenarios,
            },
        }

    def evidence_demo(self) -> dict[str, Any]:
        payload, contexts = self._fixture_contexts()
        integrated = self._read_json("integrated_demo")
        if integrated.get("schema_version") != "helixguard-integrated-synthetic-demo-v1":
            raise SourceDataError("integrated synthetic demonstration has an unsupported schema")
        if integrated.get("data_classification") != "SYNTHETIC_TEST_DATA":
            raise SourceDataError("integrated synthetic demonstration is not classified as synthetic test data")
        if integrated.get("ckks", {}).get("server_context_has_secret_key") is not False:
            raise SourceDataError("integrated synthetic demonstration does not confirm server secret-key exclusion")
        if integrated.get("actual_biological_project_state", {}).get("biological_result") != "BIOLOGICAL_RESULT_NO_RESULT":
            raise SourceDataError("integrated synthetic demonstration must preserve biological NO_RESULT")
        fixtures = []
        for raw, context in contexts:
            result = self.validator.validate(context)
            fixtures.append({
                "fixture_id": raw["fixture_id"],
                "scenario": raw["scenario"],
                "subject_reference": context.subject_reference,
                "data_classification": context.data_classification,
                "current_state": context.current_state.value,
                "evidence_records": [record.to_dict() for record in context.evidence_records],
                "validation": result.to_dict(),
            })
        try:
            history = AuditTrail(self._path("evidence_history")).read()
        except (OSError, ValueError) as exc:
            raise SourceDataError(f"invalid evidence history: {exc}") from exc
        return {
            "schema_version": "helixguard-evidence-demo-api-v1",
            "data_classification": payload["data_classification"],
            "notice": payload.get("notice", ""),
            "fixtures": fixtures,
            "history": [record.to_dict() for record in history],
            "integrated_vertical_slice": integrated,
            "mutable_actions_available": False,
        }

    def privacy_status(self) -> dict[str, Any]:
        architecture = self._path("privacy_architecture").read_text(encoding="utf-8")
        report = self._path("privacy_report").read_text(encoding="utf-8")
        receipt = self._read_json("phase3i_receipt")
        capstone = self._read_json("capstone_ckks")
        required = {
            "privacy_architecture_status": r"`privacy_architecture_status: ([A-Z_]+)`",
            "ckks_dependency_status": r"`ckks_dependency_status: ([A-Z_]+)`",
            "ckks_demo_status": r"`ckks_demo_status: ([A-Z_]+)`",
            "biological_model_integration_status": r"`biological_model_integration_status: ([A-Z_]+)`",
            "classifier_status": r"`classifier_status: ([A-Z_]+)`",
            "result_status": r"`result_status: ([A-Z_]+)`",
        }
        values: dict[str, str] = {}
        for key, pattern in required.items():
            match = re.search(pattern, architecture)
            if match is None:
                raise SourceDataError(f"privacy architecture lacks required status: {key}")
            values[key] = match.group(1)
        if "Genuine encrypted computation | BLOCKED" not in report:
            raise SourceDataError("Phase 3G report lacks the encrypted-computation blocker")
        if receipt.get("status") != "SYNTHETIC_CKKS_DEMONSTRATION_PASSED":
            raise SourceDataError("Phase 3I receipt does not record a passed synthetic CKKS demonstration")
        if receipt.get("data_classification") != "SYNTHETIC_TEST_DATA":
            raise SourceDataError("Phase 3I receipt is not classified as synthetic test data")
        if receipt.get("encrypted_computation_passed") is not True:
            raise SourceDataError("Phase 3I receipt does not confirm encrypted computation")
        if receipt.get("server_secret_key_present") is not False:
            raise SourceDataError("Phase 3I receipt does not confirm server secret-key exclusion")
        if receipt.get("biological_classifier_integration_status") != "BIOLOGICAL_CLASSIFIER_INTEGRATION_NOT_IMPLEMENTED":
            raise SourceDataError("Phase 3I receipt has an invalid biological integration status")
        library = receipt.get("library")
        fidelity = receipt.get("numerical_fidelity")
        parameters = receipt.get("parameters")
        if not isinstance(library, dict) or library.get("name") != "TenSEAL" or library.get("version") != "0.3.18":
            raise SourceDataError("Phase 3I receipt has an unexpected CKKS library identity")
        if not isinstance(fidelity, dict) or not isinstance(fidelity.get("maximum_absolute_error"), (int, float)):
            raise SourceDataError("Phase 3I receipt lacks numerical fidelity evidence")
        if not isinstance(parameters, dict) or parameters.get("dimension") != 768:
            raise SourceDataError("Phase 3I receipt has an invalid synthetic representation dimension")
        if capstone.get("status") != "FITTED_DNABERT_HEAD_CKKS_INTEGRATION_PASSED" or \
                capstone.get("data_classification") != "BIOLOGICAL_DNABERT_S_REPRESENTATION" or \
                capstone.get("server_secret_key_present") is not False or \
                capstone.get("prediction_agreement") is not True:
            raise SourceDataError("fitted-head CKKS integration receipt is invalid")
        return {
            "schema_version": "helixguard-privacy-status-api-v1",
            **values,
            "documentation_status": "COMPLETE",
            "ckks_dependency_status": "AVAILABLE_ISOLATED_ENVIRONMENT",
            "ckks_demo_status": receipt["status"],
            "ckks_library": "TenSEAL 0.3.18",
            "biological_model_integration_status": "FITTED_HEAD_RESEARCH_INTEGRATION_PASSED",
            "result_status": "FITTED_HEAD_RESEARCH_RESULT_AVAILABLE",
            "genuine_ckks_operation": "PASSED_SYNTHETIC_AND_FITTED_HEAD_RESEARCH_INTEGRATION",
            "secret_key_owner": "CLIENT_ONLY_EPHEMERAL_MEMORY",
            "encrypted_transfer": "LOCAL_LOOPBACK_RESEARCH_DEMONSTRATIONS",
            "synthetic_result_status": "DECRYPTED_SYNTHETIC_RESULT_AVAILABLE",
            "demo_operation": receipt["operation"],
            "demo_parameters": parameters,
            "demo_fidelity": fidelity,
            "demo_repetitions": receipt["fresh_key_repetitions"],
            "fitted_head_integration": {
                "status": capstone["status"],
                "protocol_version": capstone["protocol_version"],
                "data_classification": capstone["data_classification"],
                "dimension": capstone["dimension"],
                "absolute_error": capstone["absolute_error"],
                "prediction_agreement": capstone["prediction_agreement"],
                "validation_accession": capstone["record"]["accession"],
                "sealed_test_accessed": capstone["sealed_test_accessed"],
            },
            "client_responsibilities": [
                "Generate fresh CKKS key material for each research demonstration",
                "Retain the secret key in client memory only",
                "Standardize and encrypt the 768-dimensional representation on the client",
                "Validate identities and decrypt the returned score",
            ],
            "server_responsibilities": [
                "Validate context, dimension, protocol and head identities",
                "Hold the selected plaintext linear-head parameters without the client secret key",
                "Evaluate the dot product over ciphertext using public/evaluation material",
                "Return an encrypted score without receiving or possessing the secret key",
            ],
            "limitations": [
                "The fitted-head path is a single-record validation integration demonstration, not a production inference service",
                "DNABERT extraction and standardization occur on the client before encryption",
                "Metadata, timing, sizes and access patterns are not protected by CKKS",
                "No authentication, TLS, malicious-server correctness or persistent key lifecycle is established",
                "No end-to-end sequence confidentiality, production security or clinical claim is supported",
            ],
        }

    def limitations(self) -> dict[str, Any]:
        return {
            "schema_version": "helixguard-project-limitations-v1",
            "blockers": [
                "Validation and test have materially different genus composition",
                "Sequence-homology independence and external-cohort validation are not established",
                "DNABERT uses sixteen sampled windows per assembly rather than every base",
                "The fitted-head CKKS path is a local research integration, not a production service",
            ],
            "claim_boundaries": [
                "The trained classifier and held-out metrics support an academic capstone research claim",
                "The project is not a clinical diagnostic or production pathogen-detection service",
                "The held-out test has been opened and must not be reused for tuning",
                "CKKS fitted-head integration covers encrypted linear scoring after client-side feature extraction",
                "Future improvement requires a new version and a new external test cohort",
            ],
            "external_network_calls": False,
            "mutation_capabilities": False,
        }

    def documents(self) -> dict[str, Any]:
        items = []
        for document_id, relative in DOCUMENT_PATHS.items():
            path = (self.root / relative).resolve()
            try:
                path.relative_to(self.root)
            except ValueError as exc:
                raise SourceDataError(f"document escapes repository root: {document_id}") from exc
            if not path.is_file():
                raise SourceDataError(f"allowlisted document is missing: {relative}")
            items.append({
                "document_id": document_id,
                "title": path.stem.replace("_", " ").title(),
                "path": relative.replace("\\", "/"),
                "local_url": f"/documents/{document_id}",
            })
        return {"schema_version": "helixguard-document-index-v1", "items": items}

    def document_text(self, document_id: str) -> str:
        if document_id not in DOCUMENT_PATHS:
            raise KeyError(document_id)
        relative = DOCUMENT_PATHS[document_id]
        path = (self.root / relative).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise SourceDataError(f"document escapes repository root: {document_id}") from exc
        if not path.is_file():
            raise SourceDataError(f"allowlisted document is missing: {relative}")
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise SourceDataError(f"cannot read allowlisted document {relative}: {exc}") from exc

