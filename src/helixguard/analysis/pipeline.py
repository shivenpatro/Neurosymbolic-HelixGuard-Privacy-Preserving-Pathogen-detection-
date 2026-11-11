"""Reusable frozen bacterial FASTA-to-report pipeline.

The encoder and encrypted scorer are injectable.  Production uses the pinned
DNABERT-S/TenSEAL implementations; tests can use deterministic stand-ins while
exercising the same validation, routing and reporting contracts.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, Sequence

import numpy as np

from helixguard.biological.fasta import FastaRecord, Window, parse_fasta
from helixguard.biological.router import route_domain
from helixguard.biological import (
    BiologicalEvent, BiologicalRulePack, build_amr_control_bundle,
    build_explicit_t3ss_bundle, compare_variants,
)

from .contracts import ANALYSIS_REPORT_SCHEMA_VERSION, validate_analysis_report, validate_analysis_request


ROOT = Path(__file__).resolve().parents[3]
ENCODER_REVISION = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
MODEL_DIR = ROOT / ".model_cache" / "DNABERT-S" / ENCODER_REVISION
FEATURE_SCHEMA = "helixguard-dnabert-s-frozen-w16-v1"
POOLING = "equal_mean_of_masked_token_mean_window_embeddings"


def reconcile_prevalidated_evidence(
    report: dict[str, Any],
    *,
    events: Sequence[dict[str, Any]],
    rule_pack: BiologicalRulePack,
    source_manifest_id: str,
    scenario_note: str,
) -> dict[str, Any]:
    """Attach a source-bound event stream through the same PDA/reconciliation contract.

    This is intentionally reusable outside the Review 3 generator.  It verifies
    every event, runs all four rule variants and derives the disposition from
    PDA completion plus accession compatibility.  It never changes the frozen
    neural or CKKS channels.
    """
    import copy

    value = copy.deepcopy(report)
    validated = [BiologicalEvent.from_dict(item) for item in events]
    results = compare_variants(validated, rule_pack)
    full = results["FULL_PDA"]
    evidence_accessions = {
        str(event.payload["genomic_location"]["accession"])
        for event in validated
        if isinstance(event.payload.get("genomic_location"), dict)
    }
    record_accession = value["record"].get("accession")
    accession_compatible = bool(record_accession) and evidence_accessions == {record_accession}
    if full.status == "FORMALLY_COMPLETE" and accession_compatible:
        disposition = (
            "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW"
            if value["model"]["threshold_decision"] == "PATHOGEN_CAPACITY_HUMAN_CONTEXT"
            else "CONFLICT_REVIEW"
        )
    elif full.status == "FORMALLY_COMPLETE":
        disposition = "CONFLICT_REVIEW"
    elif full.status in {"VIOLATION", "CONFLICT"}:
        disposition = "CONFLICT_REVIEW"
    else:
        disposition = "INCOMPLETE_EVIDENCE_REVIEW"
    serialized_events = [
        {
            "schema_version": event.schema_version,
            "event_id": event.event_id,
            "record_id": event.record_id,
            "event_type": event.event_type,
            "payload": event.payload,
            "source": event.source,
        }
        for event in validated
    ]
    value["evidence"] = {
        "status": (
            "SOURCE_BOUND_COMPLETE"
            if full.status == "FORMALLY_COMPLETE" and accession_compatible
            else "SOURCE_BOUND_ACCESSION_MISMATCH"
            if full.status == "FORMALLY_COMPLETE"
            else "NOT_COMPLETE"
        ),
        "events": serialized_events,
        "source_manifest_id": source_manifest_id,
    }
    value["pda"] = {
        "status": full.status,
        "rule_id": full.rule_id,
        "rule_pack_version": full.rule_version,
        "trace": list(full.trace),
        "comparators": {name: result.to_dict() for name, result in results.items()},
    }
    value["disposition"] = disposition
    value["limitations"] = [
        item for item in value["limitations"]
        if item != "No source-bound biological evidence package was supplied"
    ] + [
        scenario_note,
        "T3SS PDA completeness is evidence-structure validation, not a pathogen label",
    ]
    value["artifact_hashes"]["evidence_events"] = _json_hash(serialized_events)
    value["artifact_hashes"]["evidence_rule"] = _json_hash({
        "rule_id": rule_pack.rule_id,
        "rule_version": rule_pack.rule_version,
        "status": rule_pack.status,
    })
    validate_analysis_report(value)
    return value


EVIDENCE_ONLY_CLAIM = "source-supported cholera-toxin annotation evidence"


def build_evidence_only_report(
    *,
    record: dict[str, Any],
    events: Sequence[dict[str, Any]],
    rule_pack: BiologicalRulePack,
    source_manifest_id: str,
    scenario_note: str,
    analysis_id: str,
    claim_wording: str = EVIDENCE_ONLY_CLAIM,
) -> dict[str, Any]:
    """Strict v1 report for a source-bound evidence bundle with NO neural/CKKS channel.

    The feature, model and CKKS channels are ``NOT_RUN`` (the existing disabled-route
    pattern) so a missing score is reported as ``NO_RESULT`` and never as a negative.
    The evidence and PDA channels stay separate and no disposition can claim alignment
    with a model decision that does not exist.
    """
    validated = [BiologicalEvent.from_dict(item) for item in events]
    results = compare_variants(validated, rule_pack)
    full = results["FULL_PDA"]
    evidence_accessions = {
        str(event.payload["genomic_location"]["accession"])
        for event in validated if isinstance(event.payload.get("genomic_location"), dict)
    }
    accession_compatible = bool(record.get("accession")) and evidence_accessions == {record["accession"]}
    complete = full.status == "FORMALLY_COMPLETE" and accession_compatible
    serialized = [
        {"schema_version": e.schema_version, "event_id": e.event_id, "record_id": e.record_id,
         "event_type": e.event_type, "payload": e.payload, "source": e.source}
        for e in validated
    ]
    route = route_domain(domain="bacteria", molecule_type="DNA")
    report = {
        "schema_version": ANALYSIS_REPORT_SCHEMA_VERSION,
        "analysis_id": analysis_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "record": record,
        "route": {**route.to_dict(), "status": "VALIDATED_BACTERIAL_ROUTE"},
        "features": {"status": "NOT_RUN", "dimension": None, "windows": [], "manifest_sha256": None,
                     "encoder_release_id": None, "tokenizer_release_id": None, "pooling": None,
                     "vector_sha256": None},
        "model": {"status": "NOT_RUN", "release_id": None, "head_sha256": None, "threshold": None,
                  "raw_probability": None, "threshold_decision": None,
                  "calibration_status": "NOT_CALIBRATED", "uncertainty_status": "NOT_AVAILABLE"},
        "ckks": {"status": "NOT_RUN", "parameter_id": None, "head_version": None,
                 "prediction_agreement": None, "receipt": None},
        "evidence": {
            "status": ("SOURCE_BOUND_COMPLETE" if complete else
                       "SOURCE_BOUND_ACCESSION_MISMATCH" if full.status == "FORMALLY_COMPLETE" else "NOT_COMPLETE"),
            "events": serialized, "source_manifest_id": source_manifest_id,
        },
        "pda": {"status": full.status, "rule_id": full.rule_id, "rule_pack_version": full.rule_version,
                "trace": list(full.trace),
                "comparators": {name: result.to_dict() for name, result in results.items()}},
        # The model channel is absent, so even a complete hierarchy can only be an incomplete overall result.
        "disposition": "INCOMPLETE_EVIDENCE_REVIEW" if (complete or full.status == "INCOMPLETE") else "CONFLICT_REVIEW",
        "requires_review": True,
        "limitations": [
            "Research screening prototype; not a clinical diagnosis",
            f"Evidence channel: {claim_wording} for the pinned assembly; it is not a pathogen label",
            "Model channel: NO_RESULT. No neural score exists for this assembly in this demonstration; "
            "NO_RESULT is never a negative result and the evidence channel does not substitute for it",
            "The CKKS channel was not run because there is no model score to encrypt",
            "Cholera toxin is one toxin mechanism; presence or absence says nothing about organism "
            "pathogenicity in general",
            scenario_note,
            "PDA completeness is not a pathogen label",
        ],
        "artifact_hashes": {
            "input": record["input_sha256"],
            "evidence_events": _json_hash(serialized),
            "evidence_rule": _json_hash({"rule_id": rule_pack.rule_id, "rule_version": rule_pack.rule_version,
                                         "status": rule_pack.status}),
            "evidence_source_manifest": source_manifest_id,
        },
    }
    validate_analysis_report(report)
    return report


def _json_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _array_hash(value: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(value, dtype="<f4").tobytes()).hexdigest()


def _input_hash(records: Sequence[FastaRecord]) -> str:
    digest = hashlib.sha256()
    for record in records:
        digest.update(record.record_id.encode())
        digest.update(b"\0")
        digest.update(record.sequence.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def frozen_windows(records: Sequence[FastaRecord], *, count: int = 16,
                   target_bases: int = 2000, minimum_bases: int = 256) -> tuple[Window, ...]:
    """Coordinate-preserving equivalent of the frozen cohort window selector."""
    import re
    candidates: list[Window] = []
    for record in records:
        for match in re.finditer(r"[ACGT]+", record.sequence):
            run_start, run_end = match.span()
            run_length = run_end - run_start
            if run_length < minimum_bases:
                continue
            starts = [run_start]
            if run_length > target_bases:
                starts = list(range(run_start, run_end - target_bases + 1, target_bases))
                final_start = run_end - target_bases
                if starts[-1] != final_start:
                    starts.append(final_start)
            for start in starts:
                end = min(start + target_bases, run_end)
                sequence = record.sequence[start:end]
                candidates.append(Window(record.record_id, "0-based-half-open", start, end, sequence,
                                         hashlib.sha256(sequence.encode("ascii")).hexdigest()))
    if not candidates:
        raise ValueError("FASTA contains no sufficiently long unambiguous DNA run")
    if len(candidates) <= count:
        return tuple(candidates)
    # numpy.linspace(..., dtype=int64) used by the frozen cohort code truncates.
    indices = [int(index * (len(candidates) - 1) / (count - 1)) for index in range(count)]
    return tuple(candidates[index] for index in indices)


class Encoder(Protocol):
    release_id: str
    tokenizer_release_id: str

    def encode(self, windows: Sequence[Window]) -> tuple[np.ndarray, list[dict[str, Any]]]: ...


class Scorer(Protocol):
    def score(self, vector: np.ndarray, *, record_id: str, accession: str | None) -> dict[str, Any]: ...


class FrozenDNABERTEncoder:
    """Lazy, integrity-checked implementation of the frozen v1 encoder."""

    release_id = f"zhihan1996/DNABERT-S@{ENCODER_REVISION}"
    tokenizer_release_id = release_id

    def __init__(self, *, batch_size: int = 8) -> None:
        self.batch_size = batch_size
        self._loaded: tuple[Any, Any, Any] | None = None

    def _load(self) -> tuple[Any, Any, Any]:
        if self._loaded is not None:
            return self._loaded
        receipt_path = ROOT / "environment" / "model_revision.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt.get("revision") != ENCODER_REVISION or receipt.get("all_upstream_hashes_verified") is not True:
            raise ValueError("pinned DNABERT-S revision receipt is invalid")
        for item in receipt["files"]:
            path = MODEL_DIR / item["name"]
            if not path.is_file() or path.stat().st_size != item["bytes"]:
                raise ValueError(f"model artifact is missing or changed: {item['name']}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != item["sha256"]:
                raise ValueError(f"model artifact hash mismatch: {item['name']}")
        os.environ.update({
            "HF_HOME": str(ROOT / ".hf_cache"), "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_OFFLINE": "1", "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        })
        import torch
        from transformers import AutoModel, AutoTokenizer
        if not torch.cuda.is_available():
            raise RuntimeError("frozen DNABERT-S feature extraction requires CUDA")
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), trust_remote_code=True, local_files_only=True)
        model, loading = AutoModel.from_pretrained(str(MODEL_DIR), trust_remote_code=True,
                                                   local_files_only=True, output_loading_info=True)
        if loading.get("error_msgs") or loading.get("mismatched_keys"):
            raise RuntimeError("DNABERT-S model loading reported mismatched parameters")
        model.requires_grad_(False).eval().to("cuda")
        self._loaded = torch, tokenizer, model
        return self._loaded

    @staticmethod
    def _fit_token_budget(sequence: str, tokenizer: Any, maximum_tokens: int = 512) -> str:
        if len(tokenizer.encode(sequence, add_special_tokens=True, truncation=False)) <= maximum_tokens:
            return sequence
        low, high = 1, len(sequence)
        while low < high:
            middle = (low + high + 1) // 2
            if len(tokenizer.encode(sequence[:middle], add_special_tokens=True, truncation=False)) <= maximum_tokens:
                low = middle
            else:
                high = middle - 1
        if low < 256:
            raise ValueError("window cannot fit the frozen 512-token budget")
        return sequence[:low]

    def encode(self, windows: Sequence[Window]) -> tuple[np.ndarray, list[dict[str, Any]]]:
        torch, tokenizer, model = self._load()
        fitted = [self._fit_token_budget(window.sequence, tokenizer) for window in windows]
        embeddings: list[np.ndarray] = []
        token_counts: list[int] = []
        for offset in range(0, len(fitted), self.batch_size):
            batch = fitted[offset:offset + self.batch_size]
            encoded = tokenizer(batch, padding=True, truncation=False,
                                return_special_tokens_mask=True, return_tensors="pt")
            if encoded["input_ids"].shape[1] > 512 or (encoded["input_ids"] == tokenizer.unk_token_id).any():
                raise ValueError("window violates the frozen tokenizer contract")
            token_counts.extend(int(value) for value in encoded["attention_mask"].sum(dim=1).tolist())
            encoded = {key: value.to("cuda") for key, value in encoded.items()}
            with torch.inference_mode():
                hidden = model(**{key: value for key, value in encoded.items() if key != "special_tokens_mask"})[0]
                keep = encoded["attention_mask"].bool() & ~encoded["special_tokens_mask"].bool()
                pooled = (hidden * keep.unsqueeze(-1)).sum(dim=1) / keep.sum(dim=1, keepdim=True)
            embeddings.append(pooled.cpu().numpy().astype(np.float32))
        window_vectors = np.concatenate(embeddings)
        if window_vectors.shape != (len(windows), 768) or not np.isfinite(window_vectors).all():
            raise ValueError("encoder returned invalid window embeddings")
        vector = window_vectors.mean(axis=0, dtype=np.float64).astype(np.float32)
        manifests = []
        for index, (window, fitted_sequence, embedding, token_count) in enumerate(
            zip(windows, fitted, window_vectors, token_counts, strict=True)
        ):
            item = window.to_dict()
            item.update({
                "window_index": index, "selected_bases": len(fitted_sequence), "token_count": token_count,
                "embedding_sha256": _array_hash(embedding), "status": "INCLUDED",
            })
            if len(fitted_sequence) != len(window.sequence):
                item["end"] = window.start + len(fitted_sequence)
                item["length"] = len(fitted_sequence)
                item["sha256"] = hashlib.sha256(fitted_sequence.encode("ascii")).hexdigest()
            manifests.append(item)
        return vector, manifests


@dataclass
class BacterialAnalysisPipeline:
    encoder: Encoder
    scorer: Scorer

    def analyze(self, request: dict[str, Any]) -> dict[str, Any]:
        request = validate_analysis_request(request)
        route = route_domain(domain=request["domain"], molecule_type=request["molecule_type"])
        analysis_id = str(uuid.uuid4())
        created = datetime.now(timezone.utc).isoformat()
        records = parse_fasta(request["fasta_text"])
        record_base = {
            "record_id": request["record_id"], "input_sha256": _input_hash(records),
            "contigs": len(records), "bases": sum(len(record.sequence) for record in records),
            "host_context": request["host_context"],
        }
        for field in ("accession", "taxon_id", "taxon_name", "isolate_or_strain"):
            if request.get(field) is not None:
                record_base[field] = request[field]
        if route.status != "ACTIVE_RESEARCH_ROUTE":
            report = self._disabled_report(analysis_id, created, record_base, route.to_dict())
            validate_analysis_report(report)
            return report
        windows = frozen_windows(records)
        vector, window_manifest = self.encoder.encode(windows)
        if vector.shape != (768,) or vector.dtype != np.float32 or not np.isfinite(vector).all():
            raise ValueError("encoder must return one finite float32 vector of dimension 768")
        scoring = self.scorer.score(vector, record_id=request["record_id"], accession=request.get("accession"))
        probability = float(scoring["raw_probability"])
        threshold = float(scoring["threshold"])
        if not math.isfinite(probability) or not 0 <= probability <= 1 or not 0 < threshold < 1:
            raise ValueError("scorer returned invalid probability or threshold")
        model_decision = (
            "PATHOGEN_CAPACITY_HUMAN_CONTEXT" if probability >= threshold
            else "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT"
        )
        evidence = self._evidence(request)
        evidence_status = evidence["status"]
        pda_status = evidence["pda_status"]
        if pda_status == "FORMALLY_COMPLETE":
            disposition = (
                "EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW"
                if model_decision == "PATHOGEN_CAPACITY_HUMAN_CONTEXT" else "CONFLICT_REVIEW"
            )
        elif pda_status in {"VIOLATION", "CONFLICT"}:
            disposition = "CONFLICT_REVIEW"
        else:
            disposition = "INCOMPLETE_EVIDENCE_REVIEW"
        report = {
            "schema_version": ANALYSIS_REPORT_SCHEMA_VERSION,
            "analysis_id": analysis_id, "created_at_utc": created, "record": record_base,
            "route": {**route.to_dict(), "status": "VALIDATED_BACTERIAL_ROUTE"},
            "features": {
                "status": "AVAILABLE", "dimension": 768, "windows": window_manifest,
                "manifest_sha256": _json_hash(window_manifest), "encoder_release_id": self.encoder.release_id,
                "tokenizer_release_id": self.encoder.tokenizer_release_id, "pooling": POOLING,
                "vector_sha256": _array_hash(vector),
            },
            "model": {
                "status": "AVAILABLE", "release_id": scoring["head_version"],
                "head_sha256": scoring["head_sha256"], "threshold": threshold,
                "raw_probability": probability, "threshold_decision": model_decision,
                "calibration_status": "NOT_CALIBRATED", "uncertainty_status": "NOT_AVAILABLE",
            },
            "ckks": {
                "status": "SUCCESS", "parameter_id": scoring["parameter_id"],
                "head_version": scoring["head_version"],
                "prediction_agreement": scoring["prediction_agreement"], "receipt": scoring["receipt"],
            },
            "evidence": {"status": evidence_status, "events": evidence["events"],
                         "source_manifest_id": evidence["source_manifest_id"]},
            "pda": {"status": pda_status, "rule_id": evidence["rule_id"],
                    "rule_pack_version": evidence["rule_pack_version"],
                    "trace": evidence["trace"], "comparators": evidence["comparators"]},
            "disposition": disposition,
            "requires_review": True,
            "limitations": [
                "Research screening prototype; not a clinical diagnosis",
                "The frozen logistic probability is not calibrated",
                evidence["limitation"],
                "PDA completeness is not a pathogen label",
            ],
            "artifact_hashes": {
                "input": record_base["input_sha256"], "feature_vector": _array_hash(vector),
                "feature_manifest": _json_hash(window_manifest), "head": scoring["head_sha256"],
            },
        }
        validate_analysis_report(report)
        return report

    @staticmethod
    def _load_rule(name: str) -> BiologicalRulePack:
        path = ROOT / "configs" / "evidence" / name
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"rule pack is not an object: {name}")
        return BiologicalRulePack.from_dict(raw)

    def _evidence(self, request: dict[str, Any]) -> dict[str, Any]:
        has_gff = bool(request.get("pgap_gff3"))
        has_amr = bool(request.get("amrfinder_tsv"))
        if has_gff and has_amr:
            raise ValueError("one analysis may supply either a T3SS GFF3 package or an AMR control, not both")
        if not has_gff and not has_amr:
            return {"status": "INCOMPLETE", "events": [], "source_manifest_id": None,
                    "pda_status": "INCOMPLETE", "rule_id": None, "rule_pack_version": None,
                    "trace": [], "comparators": {},
                    "limitation": "No source-bound biological evidence package was supplied"}
        accession = request.get("accession")
        metadata = request.get("annotation_metadata")
        if not accession or not isinstance(metadata, dict):
            raise ValueError("biological evidence requires accession and annotation_metadata")
        if has_gff:
            mapping = request.get("evidence_role_mapping")
            if not isinstance(mapping, dict):
                raise ValueError("T3SS GFF3 evidence requires an explicit role mapping")
            rule = self._load_rule("t3ss_hierarchical_research_v1.json")
            bundle = build_explicit_t3ss_bundle(
                gff_text=request["pgap_gff3"], accession=accession,
                annotation_metadata=metadata, role_mapping=mapping, rule_pack=rule,
            )
            limitation = "Uploaded T3SS evidence uses a draft generic rule; only the pinned Salmonella package is research-supported"
        else:
            required = {"software_version", "database_version", "exported_at", "source_query"}
            missing = sorted(required - set(metadata))
            if missing:
                raise ValueError(f"AMRFinderPlus metadata missing fields: {', '.join(missing)}")
            rule = self._load_rule("amr_single_gene_control_v1.json")
            bundle = build_amr_control_bundle(
                tsv_text=request["amrfinder_tsv"], accession=accession,
                software_version=str(metadata["software_version"]),
                database_version=str(metadata["database_version"]),
                exported_at=str(metadata["exported_at"]), source_query=str(metadata["source_query"]),
                rule_pack=rule,
            )
            limitation = "AMR annotation evidence is not a pathogen label, virulence verdict or clinical resistance result"
        results = compare_variants(bundle.validated_events(), rule, allow_draft=True)
        full = results["FULL_PDA"]
        receipt_hash = _json_hash(bundle.receipt)
        return {
            "status": "SOURCE_BOUND_COMPLETE" if full.status == "FORMALLY_COMPLETE" else "NOT_COMPLETE",
            "events": list(bundle.events), "source_manifest_id": receipt_hash,
            "pda_status": full.status, "rule_id": full.rule_id, "rule_pack_version": full.rule_version,
            "trace": list(full.trace),
            "comparators": {key: value.to_dict() for key, value in results.items()},
            "limitation": limitation,
        }

    @staticmethod
    def _disabled_report(analysis_id: str, created: str, record: dict[str, Any], route: dict[str, Any]) -> dict[str, Any]:
        disabled = route["status"] == "DISABLED_BY_SCOPE"
        return {
            "schema_version": ANALYSIS_REPORT_SCHEMA_VERSION, "analysis_id": analysis_id,
            "created_at_utc": created, "record": record,
            "route": {**route, "status": "DISABLED_BY_SCOPE" if disabled else "UNSUPPORTED_ROUTE"},
            "features": {"status": "NOT_RUN", "dimension": None, "windows": [],
                         "manifest_sha256": None, "encoder_release_id": None,
                         "tokenizer_release_id": None, "pooling": None, "vector_sha256": None},
            "model": {"status": "NOT_RUN", "release_id": None, "head_sha256": None,
                      "threshold": None, "raw_probability": None, "threshold_decision": None,
                      "calibration_status": "NOT_CALIBRATED", "uncertainty_status": "NOT_AVAILABLE"},
            "ckks": {"status": "NOT_RUN", "parameter_id": None, "head_version": None,
                     "prediction_agreement": None, "receipt": None},
            "evidence": {"status": "NOT_RUN", "events": [], "source_manifest_id": None},
            "pda": {"status": "UNSUPPORTED", "rule_id": None, "rule_pack_version": None,
                    "trace": [], "comparators": {}},
            "disposition": "DISABLED_ROUTE_NO_RESULT" if disabled else "UNSUPPORTED_ROUTE_NO_RESULT",
            "requires_review": True,
            "limitations": ["Route is not implemented in the bacteria-only capstone scope"],
            "artifact_hashes": {"input": record["input_sha256"]},
        }
