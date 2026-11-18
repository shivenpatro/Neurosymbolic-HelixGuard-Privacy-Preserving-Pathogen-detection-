"""Strict v2 analysis report contract (additive; the v1 contracts are untouched).

``validate_analysis_report_v2`` mirrors ``docs/schemas/analysis_report_v2.schema.json``: every object is closed,
unknown or missing fields are rejected, and the cross-field rules (a score never accompanies an unsupported
input, the confidence tier is always flagged exploratory, the CKKS server never holds a secret key) are enforced.
"""

from __future__ import annotations

import math
from typing import Any

from .contracts import (
    DISPOSITIONS, EVENT_TYPES, EVIDENCE_STATUSES, PDA_STATUSES, ROUTE_STATUSES, SHA256,
    AnalysisContractError, _closed, _require, _text,
)

ANALYSIS_REPORT_V2_SCHEMA_VERSION = "helixguard-analysis-report-v2"
RELEASE_ID = "helixguard-v2-release-v1"
BUNDLE_VERSION = "helixguard-v2-head-bundle-1"
UNCERTAINTY_SEMANTICS = "HEAD_BOOTSTRAP_DISAGREEMENT"
BENCHMARK_LABEL = "BENCHMARK_ONLY_PLAINTEXT_COMPARISON"
VERDICTS = {"PATHOGEN_CAPACITY_LIKELY", "PATHOGEN_CAPACITY_UNLIKELY", "PATHOGEN_CAPACITY_UNCERTAIN"}
NO_RESULT_VERDICT = "NO_RESULT_INPUT_NOT_SUPPORTED"
V2_DISPOSITIONS = DISPOSITIONS | {"INPUT_NOT_SUPPORTED_NO_RESULT", "NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW"}
GUARD_STATUSES = {"OK", "INPUT_TOO_SMALL", "INPUT_TOO_LARGE", "INSUFFICIENT_CLEAN_SEQUENCE", "NOT_EVALUATED"}
BANDS = {"VERY_FAMILIAR", "FAMILIAR", "DISTANT", "UNFAMILIAR"}
TIERS = {"HIGH", "MEDIUM", "LOW"}
CKKS_TOLERANCE = 1e-3

# New reports emit the current wording; the validator also accepts the historical
# generalisation sentence so existing frozen reports remain verifiable.
LEGACY_GENERALISATION_LIMITATION = "Accuracy for genera absent from the training genomes is near chance"
REQUIRED_LIMITATIONS = (
    "Research screening prototype; not a diagnosis",
    "Generalisation to genera absent from training is limited and has not been independently validated",
    "Genus strongly predicts the label in the source data, so part of the signal is taxonomic",
    "Head-bootstrap uncertainty is not total uncertainty",
    "The confidence tier uses an exploratory selective policy chosen on development data",
)


def _finite(value: Any, label: str, low: float | None = None, high: float | None = None) -> float:
    _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)),
             f"{label} must be a finite number")
    number = float(value)
    if low is not None:
        _require(number >= low, f"{label} is below {low}")
    if high is not None:
        _require(number <= high, f"{label} is above {high}")
    return number


def _sha(value: Any, label: str) -> None:
    _require(isinstance(value, str) and SHA256.fullmatch(value) is not None, f"{label} is not a SHA-256 digest")


def _all_none(section: dict[str, Any], exclude: set[str], label: str) -> None:
    _require(all(value is None for key, value in section.items() if key not in exclude),
             f"{label} must not carry values when not run")


def _validate_evidence_and_pda(report: dict[str, Any]) -> None:
    evidence = _closed(report["evidence"], {"status", "events", "source_manifest_id"}, set(), "evidence")
    _require(evidence["status"] in EVIDENCE_STATUSES, "evidence status is invalid")
    _require(isinstance(evidence["events"], list), "evidence events must be an array")
    for index, raw_event in enumerate(evidence["events"]):
        event = _closed(raw_event, {"schema_version", "event_id", "record_id", "event_type", "payload", "source"},
                        set(), f"evidence.events[{index}]")
        _require(event["schema_version"] == "helixguard-biological-event-v1", "evidence event schema is invalid")
        _require(event["event_type"] in EVENT_TYPES, "evidence event type is invalid")
        _require(isinstance(event["payload"], dict) and isinstance(event["source"], dict),
                 "evidence payload and source must be objects")
    pda = _closed(report["pda"], {"status", "rule_id", "rule_pack_version", "trace", "comparators"}, set(), "pda")
    _require(pda["status"] in PDA_STATUSES, "PDA status is invalid")
    _require(isinstance(pda["trace"], list), "PDA trace must be an array")
    for index, raw_step in enumerate(pda["trace"]):
        step = _closed(raw_step, {"event_id", "event_index", "event_type", "operation", "outcome",
                                  "stack_before", "stack_after"}, set(), f"pda.trace[{index}]")
        _require(step["event_type"] in EVENT_TYPES, "PDA trace event type is invalid")
        _require(step["outcome"] in {"PASS", "FAIL"}, "PDA trace outcome is invalid")
        _require(isinstance(step["stack_before"], list) and isinstance(step["stack_after"], list),
                 "PDA trace stacks must be arrays")
    _require(isinstance(pda["comparators"], dict) and not (set(pda["comparators"]) - {
        "FULL_PDA", "FSM", "FLAT_RULES", "STACK_DISABLED"}), "PDA comparator names are invalid")


def validate_analysis_report_v2(value: Any) -> dict[str, Any]:
    report = _closed(value, {
        "schema_version", "analysis_id", "created_at_utc", "record", "route", "input_guard", "features", "model",
        "uncertainty", "familiarity", "verdict", "confidence", "ckks", "evidence", "pda", "disposition",
        "requires_review", "limitations", "artifact_hashes",
    }, set(), "analysis report v2")
    _require(report["schema_version"] == ANALYSIS_REPORT_V2_SCHEMA_VERSION, "unsupported analysis report schema")
    _text(report["analysis_id"], "analysis_id")
    _text(report["created_at_utc"], "created_at_utc")

    record = _closed(report["record"], {"record_id", "sha256", "total_bases", "contigs", "host_context"},
                     {"accession", "taxon_id", "taxon_name", "isolate_or_strain"}, "record")
    _text(record["record_id"], "record.record_id")
    _sha(record["sha256"], "record.sha256")
    _require(isinstance(record["total_bases"], int) and record["total_bases"] > 0, "record base count is invalid")
    _require(isinstance(record["contigs"], int) and record["contigs"] > 0, "record contig count is invalid")
    _text(record["host_context"], "record.host_context")

    route = _closed(report["route"], {"route", "status", "reason", "preprocessing_contract"}, set(), "route")
    _require(route["status"] in ROUTE_STATUSES, "route status is invalid")

    guard = _closed(report["input_guard"], {"status", "reason", "usable", "total_bases", "clean_bases",
                                            "windows_available"}, set(), "input_guard")
    _require(guard["status"] in GUARD_STATUSES, "input guard status is invalid")
    _require(isinstance(guard["usable"], bool), "input_guard.usable must be boolean")
    _text(guard["reason"], "input_guard.reason")
    if guard["status"] != "NOT_EVALUATED":
        for field in ("total_bases", "clean_bases", "windows_available"):
            _require(isinstance(guard[field], int) and guard[field] >= 0, f"input_guard.{field} is invalid")
    _require(guard["usable"] == (guard["status"] == "OK"), "input_guard.usable disagrees with its status")

    features = _closed(report["features"], {
        "status", "encoder_revision", "adapter_sha256", "windows_used", "embedding_dimension", "pooling",
        "precision", "device", "vector_sha256",
    }, set(), "features")
    model = _closed(report["model"], {
        "status", "release_id", "bundle_version", "bundle_sha256", "head_count", "raw_logit", "raw_probability",
        "calibrated_probability", "calibrator_method", "operating_threshold", "operating_decision",
    }, set(), "model")
    uncertainty = _closed(report["uncertainty"], {
        "status", "semantics", "std", "interval_5_95", "vote_agreement", "heads_used",
    }, set(), "uncertainty")
    ckks = _closed(report["ckks"], {
        "status", "parameter_id", "bundle_version", "bundle_sha256", "head_count", "max_abs_logit_error",
        "mean_abs_logit_error", "decision_agreement", "fidelity_receipt_label", "within_tolerance", "timings_ms",
        "server_secret_key_present", "server_decryption_attempt", "plaintext_score_used_for_result",
    }, set(), "ckks")
    _require(features["status"] in {"AVAILABLE", "NOT_RUN"}, "feature status is invalid")
    _require(model["status"] in {"AVAILABLE", "NOT_RUN"}, "model status is invalid")
    _require(uncertainty["status"] in {"AVAILABLE", "NOT_AVAILABLE"}, "uncertainty status is invalid")
    _require(uncertainty["semantics"] == UNCERTAINTY_SEMANTICS, "uncertainty semantics are invalid")
    _require(ckks["status"] in {"SUCCESS", "NOT_RUN"}, "CKKS status is invalid")

    verdict = report["verdict"]
    _require(verdict in VERDICTS | {NO_RESULT_VERDICT}, "verdict is invalid")
    if verdict == NO_RESULT_VERDICT:
        _require(features["status"] == "NOT_RUN" and model["status"] == "NOT_RUN"
                 and uncertainty["status"] == "NOT_AVAILABLE" and ckks["status"] == "NOT_RUN",
                 "a no-result report must not contain a model result")
        _all_none(features, {"status"}, "features")
        _all_none(model, {"status"}, "model")
        _all_none(uncertainty, {"status", "semantics"}, "uncertainty")
        _all_none(ckks, {"status"}, "ckks")
        _require(report["familiarity"] is None and report["confidence"] is None,
                 "a no-result report must not carry familiarity or confidence")
        _require(report["disposition"] in {"INPUT_NOT_SUPPORTED_NO_RESULT", "DISABLED_ROUTE_NO_RESULT",
                                           "UNSUPPORTED_ROUTE_NO_RESULT", "PRIVACY_FAILURE_NO_RESULT"},
                 "a no-result report needs a no-result disposition")
    else:
        _require(route["status"] == "VALIDATED_BACTERIAL_ROUTE", "a scored report requires the bacterial route")
        _require(guard["status"] == "OK", "a scored report requires the input guard to pass")
        _require(features["status"] == "AVAILABLE" and model["status"] == "AVAILABLE"
                 and uncertainty["status"] == "AVAILABLE" and ckks["status"] == "SUCCESS",
                 "a scored report requires features, model, uncertainty and CKKS")
        _require(features["embedding_dimension"] == 768 and features["pooling"] == "mean",
                 "feature dimension or pooling is invalid")
        _text(features["encoder_revision"], "features.encoder_revision")
        _sha(features["adapter_sha256"], "features.adapter_sha256")
        _sha(features["vector_sha256"], "features.vector_sha256")
        _require(isinstance(features["windows_used"], int) and 0 < features["windows_used"] <= 64,
                 "features.windows_used is invalid")
        _text(features["precision"], "features.precision")
        _text(features["device"], "features.device")
        _text(model["release_id"], "model.release_id")
        _require(model["head_count"] == 21, "model head count must be 21")
        _sha(model["bundle_sha256"], "model.bundle_sha256")
        _finite(model["raw_logit"], "model.raw_logit")
        _finite(model["raw_probability"], "model.raw_probability", 0.0, 1.0)
        probability = _finite(model["calibrated_probability"], "model.calibrated_probability", 0.0, 1.0)
        _text(model["calibrator_method"], "model.calibrator_method")
        threshold = _finite(model["operating_threshold"], "model.operating_threshold", 0.0, 1.0)
        _require(model["operating_decision"] in {"ABOVE_OPERATING_THRESHOLD", "BELOW_OPERATING_THRESHOLD"},
                 "model.operating_decision is invalid")
        _require((probability >= threshold) == (model["operating_decision"] == "ABOVE_OPERATING_THRESHOLD"),
                 "operating decision disagrees with the probability")
        _finite(uncertainty["std"], "uncertainty.std", 0.0)
        interval = uncertainty["interval_5_95"]
        _require(isinstance(interval, list) and len(interval) == 2, "uncertainty interval must have two values")
        low, high = _finite(interval[0], "uncertainty interval low", 0.0, 1.0), _finite(interval[1], "uncertainty interval high", 0.0, 1.0)
        _require(low <= high, "uncertainty interval is inverted")
        _finite(uncertainty["vote_agreement"], "uncertainty.vote_agreement", 0.0, 1.0)
        _require(uncertainty["heads_used"] == 20, "uncertainty must use the 20 bootstrap heads")
        familiarity = _closed(report["familiarity"], {"band", "nearest_training_containment",
                                                      "nearest_training_genus", "nearest_training_accession"},
                              set(), "familiarity")
        _require(familiarity["band"] in BANDS, "familiarity band is invalid")
        _finite(familiarity["nearest_training_containment"], "familiarity containment", 0.0, 1.0)
        for field in ("nearest_training_genus", "nearest_training_accession"):
            _require(familiarity[field] is None or isinstance(familiarity[field], str), f"familiarity.{field} is invalid")
        confidence = _closed(report["confidence"], {"tier", "reason", "policy_status", "policy_is_exploratory",
                                                    "policy_note", "familiarity_band"}, set(), "confidence")
        _require(confidence["tier"] in TIERS, "confidence tier is invalid")
        _text(confidence["reason"], "confidence.reason")
        _require(confidence["policy_is_exploratory"] is True, "the confidence tier must be flagged exploratory")
        _require(confidence["familiarity_band"] == familiarity["band"], "confidence and familiarity bands differ")
        _require(report["disposition"] in V2_DISPOSITIONS - {"INPUT_NOT_SUPPORTED_NO_RESULT", "DISABLED_ROUTE_NO_RESULT",
                                                             "UNSUPPORTED_ROUTE_NO_RESULT", "PRIVACY_FAILURE_NO_RESULT"},
                 "a scored report needs a scored disposition")
        _text(ckks["parameter_id"], "ckks.parameter_id")
        _require(ckks["bundle_version"] == BUNDLE_VERSION, "CKKS bundle version is invalid")
        _require(ckks["bundle_sha256"] == model["bundle_sha256"], "CKKS and model bundle hashes differ")
        _require(ckks["head_count"] == 21, "CKKS head count must be 21")
        error = _finite(ckks["max_abs_logit_error"], "ckks.max_abs_logit_error", 0.0)
        _require(error < CKKS_TOLERANCE, "CKKS error exceeds the tolerance")
        _finite(ckks["mean_abs_logit_error"], "ckks.mean_abs_logit_error", 0.0)
        _require(isinstance(ckks["decision_agreement"], bool), "ckks.decision_agreement must be boolean")
        _require(ckks["within_tolerance"] is True, "CKKS result must be within tolerance")
        _require(ckks["fidelity_receipt_label"] == BENCHMARK_LABEL, "CKKS fidelity receipt must be labelled benchmark-only")
        _require(ckks["server_secret_key_present"] is False, "the CKKS server must not hold a secret key")
        _require(ckks["server_decryption_attempt"] == "REJECTED_NO_SECRET_KEY", "server key boundary was not verified")
        _require(ckks["plaintext_score_used_for_result"] is False, "the result must come from decrypted CKKS logits")
        timings = ckks["timings_ms"]
        _require(isinstance(timings, dict) and timings, "ckks.timings_ms must be a non-empty object")
        for key, number in timings.items():
            _finite(number, f"ckks.timings_ms.{key}", 0.0)
    _validate_evidence_and_pda(report)
    _require(report["disposition"] in V2_DISPOSITIONS, "disposition is invalid")
    _require(report["requires_review"] is True, "all v2 reports must keep requires_review true")
    limitations = report["limitations"]
    _require(isinstance(limitations, list) and all(isinstance(item, str) for item in limitations),
             "limitations must be an array of strings")
    missing = [item for item in REQUIRED_LIMITATIONS if item not in limitations
               and not (item == REQUIRED_LIMITATIONS[1] and LEGACY_GENERALISATION_LIMITATION in limitations)]
    _require(not missing, f"required limitations are missing: {missing}")
    hashes = report["artifact_hashes"]
    _require(isinstance(hashes, dict) and hashes, "artifact_hashes must be a non-empty object")
    for key, digest in hashes.items():
        _sha(digest, f"artifact_hashes.{key}")
    return report


__all__ = [
    "ANALYSIS_REPORT_V2_SCHEMA_VERSION", "AnalysisContractError", "BENCHMARK_LABEL", "BUNDLE_VERSION",
    "NO_RESULT_VERDICT", "RELEASE_ID", "REQUIRED_LIMITATIONS", "UNCERTAINTY_SEMANTICS", "V2_DISPOSITIONS",
    "VERDICTS", "validate_analysis_report_v2",
]
