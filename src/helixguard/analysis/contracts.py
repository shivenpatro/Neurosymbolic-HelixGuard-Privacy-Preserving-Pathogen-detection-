"""Strict v1 contracts for local bacterial analysis requests and reports.

The JSON files under ``docs/schemas`` are the portable Draft 2020-12
contracts.  These validators intentionally mirror their closed-object rules so
the core remains fail-closed even when the optional ``jsonschema`` package is
not installed.
"""

from __future__ import annotations

import math
import re
from typing import Any


ANALYSIS_REQUEST_SCHEMA_VERSION = "helixguard-analysis-request-v1"
ANALYSIS_REPORT_SCHEMA_VERSION = "helixguard-analysis-report-v1"
MAX_REQUEST_BYTES = 64 * 1024 * 1024
ACCESSION = re.compile(r"^(?:GCF|GCA)_\d+\.\d+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ROUTE_STATUSES = {
    "VALIDATED_BACTERIAL_ROUTE", "DISABLED_BY_SCOPE", "UNSUPPORTED_ROUTE",
}
PDA_STATUSES = {"FORMALLY_COMPLETE", "VIOLATION", "INCOMPLETE", "CONFLICT", "UNSUPPORTED"}
EVIDENCE_STATUSES = {
    "SOURCE_BOUND_COMPLETE", "SOURCE_BOUND_ACCESSION_MISMATCH", "NOT_COMPLETE",
    "INCOMPLETE", "NOT_RUN",
}
EVENT_TYPES = {
    "RECORD_BEGIN", "REGION_BEGIN", "REGION_END", "GENE_ANNOTATION",
    "CLUSTER_BEGIN", "CLUSTER_END", "MECHANISM_BEGIN", "MECHANISM_END",
    "SOURCE_ASSERTION", "CONTEXT_ASSERTION", "CONTRADICTION",
    "EVIDENCE_UNKNOWN", "RECORD_END",
}
DISPOSITIONS = {
    "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW", "CONFLICT_REVIEW",
    "INCOMPLETE_EVIDENCE_REVIEW", "PRIVACY_FAILURE_NO_RESULT",
    "DISABLED_ROUTE_NO_RESULT", "UNSUPPORTED_ROUTE_NO_RESULT",
}


class AnalysisContractError(ValueError):
    """Raised when a v1 request or report violates a closed contract."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise AnalysisContractError(message)


def _closed(value: Any, required: set[str], optional: set[str], label: str) -> dict[str, Any]:
    _require(isinstance(value, dict), f"{label} must be an object")
    missing = sorted(required - set(value))
    unknown = sorted(set(value) - required - optional)
    _require(not missing, f"{label} missing fields: {', '.join(missing)}")
    _require(not unknown, f"{label} contains unsupported fields: {', '.join(unknown)}")
    return value


def _text(value: Any, label: str) -> str:
    _require(isinstance(value, str) and bool(value.strip()), f"{label} must be a non-empty string")
    return value.strip()


def validate_analysis_request(value: Any, *, serialized_bytes: int | None = None) -> dict[str, Any]:
    request = _closed(value, {
        "schema_version", "record_id", "domain", "molecule_type", "host_context", "fasta_text",
    }, {
        "accession", "taxon_id", "taxon_name", "isolate_or_strain", "pgap_gff3",
        "annotation_metadata", "amrfinder_tsv", "evidence_role_mapping",
    }, "analysis request")
    _require(request["schema_version"] == ANALYSIS_REQUEST_SCHEMA_VERSION, "unsupported analysis request schema")
    _text(request["record_id"], "record_id")
    _require(request["domain"] in {"bacteria", "virus", "fungi"}, "domain must be bacteria, virus or fungi")
    _require(request["molecule_type"] in {"DNA", "RNA"}, "molecule_type must be DNA or RNA")
    _text(request["host_context"], "host_context")
    _text(request["fasta_text"], "fasta_text")
    if serialized_bytes is not None:
        _require(0 < serialized_bytes <= MAX_REQUEST_BYTES, "request exceeds the 64 MiB limit")
    accession = request.get("accession")
    if accession is not None:
        _require(isinstance(accession, str) and ACCESSION.fullmatch(accession) is not None,
                 "accession must be a versioned GCF/GCA assembly accession")
    for field in ("taxon_id", "taxon_name", "isolate_or_strain", "pgap_gff3", "amrfinder_tsv"):
        if field in request and request[field] is not None:
            _text(request[field], field)
    for field in ("annotation_metadata", "evidence_role_mapping"):
        if field in request and request[field] is not None:
            _require(isinstance(request[field], dict), f"{field} must be an object")
    return request


def validate_analysis_report(value: Any) -> dict[str, Any]:
    report = _closed(value, {
        "schema_version", "analysis_id", "created_at_utc", "record", "route", "features",
        "model", "ckks", "evidence", "pda", "disposition", "requires_review",
        "limitations", "artifact_hashes",
    }, set(), "analysis report")
    _require(report["schema_version"] == ANALYSIS_REPORT_SCHEMA_VERSION, "unsupported analysis report schema")
    _text(report["analysis_id"], "analysis_id")
    _text(report["created_at_utc"], "created_at_utc")
    record = _closed(report["record"], {"record_id", "input_sha256", "contigs", "bases"},
                     {"accession", "taxon_id", "taxon_name", "isolate_or_strain", "host_context"}, "record")
    _text(record["record_id"], "record.record_id")
    _require(isinstance(record["input_sha256"], str) and SHA256.fullmatch(record["input_sha256"]) is not None,
             "record input hash is invalid")
    _require(isinstance(record["contigs"], int) and record["contigs"] > 0, "record contig count is invalid")
    _require(isinstance(record["bases"], int) and record["bases"] > 0, "record base count is invalid")
    route = _closed(report["route"], {"route", "status", "reason", "preprocessing_contract"}, set(), "route")
    _require(route["status"] in ROUTE_STATUSES, "route status is invalid")
    features = _closed(report["features"], {
        "status", "dimension", "windows", "manifest_sha256", "encoder_release_id",
        "tokenizer_release_id", "pooling", "vector_sha256",
    }, set(), "features")
    _require(features["status"] in {"AVAILABLE", "NOT_RUN"}, "feature status is invalid")
    _require(isinstance(features["windows"], list), "feature windows must be an array")
    if features["status"] == "AVAILABLE":
        _require(features["dimension"] == 768, "available feature vector must have dimension 768")
        for field in ("manifest_sha256", "vector_sha256"):
            _require(isinstance(features[field], str) and SHA256.fullmatch(features[field]) is not None,
                     f"features.{field} is invalid")
        for index, raw_window in enumerate(features["windows"]):
            window = _closed(raw_window, {
                "contig_id", "coordinate_system", "embedding_sha256", "end", "length",
                "selected_bases", "sha256", "start", "status", "token_count", "window_index",
            }, {"reason"}, f"features.windows[{index}]")
            _require(window["coordinate_system"] == "0-based-half-open", "window coordinate system is invalid")
            _require(window["status"] in {"INCLUDED", "EXCLUDED"}, "window status is invalid")
            _require(all(isinstance(window[field], int) and window[field] >= 0
                         for field in ("start", "end", "length", "selected_bases", "token_count", "window_index")),
                     "window numeric fields are invalid")
            _require(window["end"] >= window["start"] and window["length"] == window["end"] - window["start"],
                     "window coordinates are inconsistent")
            for field in ("sha256", "embedding_sha256"):
                _require(isinstance(window[field], str) and SHA256.fullmatch(window[field]) is not None,
                         f"window {field} is invalid")
    else:
        _require(not features["windows"] and all(features[field] is None for field in (
            "dimension", "manifest_sha256", "encoder_release_id", "tokenizer_release_id", "pooling", "vector_sha256"
        )), "NOT_RUN features must not contain feature artifacts")
    model = _closed(report["model"], {
        "status", "release_id", "head_sha256", "threshold", "raw_probability",
        "threshold_decision", "calibration_status", "uncertainty_status",
    }, set(), "model")
    _require(model["calibration_status"] == "NOT_CALIBRATED", "reports must remain explicitly uncalibrated")
    _require(model["uncertainty_status"] == "NOT_AVAILABLE", "uncertainty must be NOT_AVAILABLE")
    _require(model["status"] in {"AVAILABLE", "NOT_RUN"}, "model status is invalid")
    if model["status"] == "AVAILABLE":
        _require(isinstance(model["raw_probability"], (int, float)) and
                 math.isfinite(float(model["raw_probability"])) and 0 <= float(model["raw_probability"]) <= 1,
                 "raw_probability is invalid")
        _require(isinstance(model["threshold"], (int, float)) and 0 <= float(model["threshold"]) <= 1,
                 "model threshold is invalid")
        _require(model["threshold_decision"] in {"PATHOGEN_CAPACITY_HUMAN_CONTEXT", "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"},
                 "threshold decision is invalid")
        _require(isinstance(model["head_sha256"], str) and SHA256.fullmatch(model["head_sha256"]) is not None,
                 "model head hash is invalid")
    ckks = _closed(report["ckks"], {
        "status", "parameter_id", "head_version", "prediction_agreement", "receipt",
    }, set(), "ckks")
    _require(ckks["status"] in {"SUCCESS", "NOT_RUN", "FAILED"}, "CKKS status is invalid")
    if ckks["status"] == "SUCCESS":
        _require(ckks["prediction_agreement"] is True, "successful CKKS result must agree with plaintext benchmark")
        receipt = _closed(ckks["receipt"], {
            "absolute_error", "ckks_decrypted_logit", "ckks_probability", "client_process_id",
            "created_at_utc", "dimension", "head_sha256", "head_version", "normalization_sha256",
            "parameter_id", "plaintext_embedding_sent_to_server", "plaintext_logit", "plaintext_probability",
            "plaintext_sequence_sent_to_server", "prediction_agreement", "process_boundary", "protocol_version",
            "raw_vector_sha256", "record", "schema_version", "secret_key_sent_to_server",
            "secret_or_raw_vector_persisted", "serialized_sizes_bytes", "server_decryption_attempt",
            "server_process_id", "server_secret_key_present", "standardized_vector_sha256", "status",
            "threshold", "timing_ms",
        }, set(), "ckks.receipt")
        _require(receipt["dimension"] == 768, "CKKS receipt dimension is invalid")
        _require(receipt["head_sha256"] == model["head_sha256"], "CKKS and model head hashes differ")
        _require(receipt["parameter_id"] == ckks["parameter_id"], "CKKS parameter identities differ")
        for flag in ("plaintext_embedding_sent_to_server", "plaintext_sequence_sent_to_server",
                     "secret_key_sent_to_server", "secret_or_raw_vector_persisted", "server_secret_key_present"):
            _require(receipt[flag] is False, f"CKKS privacy flag {flag} must be false")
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
        "FULL_PDA", "FSM", "FLAT_RULES", "STACK_DISABLED"
    }), "PDA comparator names are invalid")
    _require(report["disposition"] in DISPOSITIONS, "disposition is invalid")
    _require(report["requires_review"] is True, "all uncalibrated reports must require review")
    _require(isinstance(report["limitations"], list) and report["limitations"], "limitations must be non-empty")
    _require(isinstance(report["artifact_hashes"], dict) and report["artifact_hashes"],
             "artifact_hashes must be a non-empty object")
    _require(all(isinstance(value, str) and SHA256.fullmatch(value) is not None
                 for value in report["artifact_hashes"].values()), "artifact hash is invalid")
    return report
