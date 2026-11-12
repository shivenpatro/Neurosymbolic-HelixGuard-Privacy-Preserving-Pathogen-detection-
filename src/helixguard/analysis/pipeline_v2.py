"""HelixGuard v2 FASTA-to-report pipeline (additive; the v1 pipeline is untouched).

Flow: strict FASTA parse -> domain route -> input size guard -> 64-window bank -> DNABERT-S with the merged LoRA
adapter -> record vector (mean of window embeddings) -> CKKS scoring of 21 heads (the decrypted logits are the
result) -> release calibrator -> head-bootstrap uncertainty -> familiarity (FracMinHash) -> assessment.

Heavy parts (encoder, CKKS scorer, familiarity index) are injectable so the validation, routing, assessment and
reporting logic can be tested without a GPU.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from helixguard.biological.fasta import parse_fasta
from helixguard.biological.router import route_domain

from . import assessment_v2
from .contracts import validate_analysis_request
from .contracts_v2 import (
    ANALYSIS_REPORT_V2_SCHEMA_VERSION, BENCHMARK_LABEL, BUNDLE_VERSION, NO_RESULT_VERDICT, RELEASE_ID,
    REQUIRED_LIMITATIONS, UNCERTAINTY_SEMANTICS, validate_analysis_report_v2,
)
from .pipeline import BacterialAnalysisPipeline, _array_hash, _input_hash, _json_hash

ROOT = Path(__file__).resolve().parents[3]
RELEASE_DIR = ROOT / "outputs" / "v2_release"
POLICY_FILE = "selective_policy_exploratory15.json"
CKKS_PARAMETER_ID = "ckks-p8192-b60-40-40-60-scale2p40-v1"
KSIZE, SCALED = 31, 1000
BATCH_SIZE = 32
HEAD_COUNT = 21
ADAPTER_PARAMETERS = 1_327_104


class V2ReleaseError(RuntimeError):
    """The frozen v2 release is incomplete or fails its integrity check (fail closed)."""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class V2Release:
    directory: Path
    manifest: dict[str, Any]
    calibrator: dict[str, Any]
    policy: dict[str, Any]
    hashes: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, directory: Path = RELEASE_DIR) -> "V2Release":
        directory = Path(directory)
        required = ("release_manifest.json", "calibrator.json", POLICY_FILE, "primary_head.npz", "bootstrap_heads.npz")
        missing = [name for name in required if not (directory / name).is_file()]
        if missing:
            raise V2ReleaseError(f"v2 release is incomplete; missing: {', '.join(missing)}")
        manifest = json.loads((directory / "release_manifest.json").read_text(encoding="utf-8"))
        if manifest.get("schema_version") != RELEASE_ID or manifest.get("bundle_version") != BUNDLE_VERSION:
            raise V2ReleaseError("v2 release manifest has an unexpected schema or bundle version")
        if manifest.get("head_count") != HEAD_COUNT or manifest.get("embedding_dimension") != 768:
            raise V2ReleaseError("v2 release manifest head count or dimension is invalid")
        expected = manifest.get("artifact_sha256", {})
        hashes: dict[str, str] = {}
        for name in ("adapter.pt", "primary_head.npz", "bootstrap_heads.npz", "calibrator.json", POLICY_FILE):
            path = directory / name
            if not path.is_file():
                continue
            hashes[name] = _sha256_file(path)
            if name in expected and expected[name] != hashes[name]:
                raise V2ReleaseError(f"v2 release artifact changed since it was frozen: {name}")
        if "adapter.pt" not in hashes and "adapter.pt" in expected:
            hashes["adapter.pt"] = expected["adapter.pt"]
        if "adapter.pt" not in hashes:
            raise V2ReleaseError("v2 release has no adapter hash")
        calibrator = json.loads((directory / "calibrator.json").read_text(encoding="utf-8"))
        policy = json.loads((directory / POLICY_FILE).read_text(encoding="utf-8"))
        if calibrator.get("method") != manifest.get("calibrator"):
            raise V2ReleaseError("calibrator does not match the release manifest")
        hashes["release_manifest.json"] = _sha256_file(directory / "release_manifest.json")
        return cls(directory, manifest, calibrator, policy, hashes)


class Embedder(Protocol):
    device: str
    precision: str

    def embed(self, windows: list[str]) -> np.ndarray: ...


class Scorer(Protocol):
    def score(self, vector: np.ndarray) -> dict[str, Any]: ...


class Familiarity(Protocol):
    def nearest(self, contigs: list[str]) -> dict[str, Any]: ...


class V2Embedder:
    """DNABERT-S (pinned revision, fp32) with the v2 LoRA adapter merged; loaded once and cached."""

    precision = "fp32_no_tf32"

    def __init__(self, release_dir: Path = RELEASE_DIR, *, device: str | None = None, batch_size: int = BATCH_SIZE) -> None:
        self.release_dir = Path(release_dir)
        self.batch_size = batch_size
        self.device = device or ""
        self._loaded: tuple[Any, Any, Any] | None = None
        self._lock = threading.Lock()

    def _load(self) -> tuple[Any, Any, Any]:
        with self._lock:
            if self._loaded is not None:
                return self._loaded
            import torch
            from helixguard.training import dnabert_v2 as d
            from helixguard.training.lora import inject_lora, load_lora_state, merge_lora

            if not self.device:
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
            if self.device != "cuda":
                warnings.warn("CUDA is unavailable: DNABERT-S runs on CPU for v2; one genome can take many minutes", RuntimeWarning)
            torch.use_deterministic_algorithms(True)
            torch.backends.cuda.matmul.allow_tf32 = False
            torch.backends.cudnn.allow_tf32 = False
            tokenizer, model = d.load_encoder(self.device)
            count = inject_lora(model, targets=("Wqkv", "wo"), rank=16, alpha=32.0, dropout=0.0, layers=12)
            if count != ADAPTER_PARAMETERS:
                raise V2ReleaseError("adapter parameter count mismatch")
            state = torch.load(self.release_dir / "adapter.pt", map_location="cpu")
            load_lora_state(model, state)
            merge_lora(model)
            model.eval()
            self._loaded = (torch, tokenizer, model)
            return self._loaded

    def embed(self, windows: list[str]) -> np.ndarray:
        torch, tokenizer, model = self._load()
        from helixguard.training import dnabert_v2 as d

        chunks = []
        with torch.inference_mode():
            for offset in range(0, len(windows), self.batch_size):
                encoded = d.tokenize(tokenizer, windows[offset:offset + self.batch_size], self.device)
                chunks.append(d.pooled_embeddings(model, encoded).float().cpu().numpy())
        matrix = np.concatenate(chunks).astype(np.float32)
        if matrix.shape != (len(windows), 768) or not np.isfinite(matrix).all():
            raise ValueError("encoder returned invalid window embeddings")
        return matrix


class V2CKKSScorer:
    """Encrypts in this process; a separate loopback server evaluates all 21 heads; this process decrypts."""

    def __init__(self, release_dir: Path = RELEASE_DIR) -> None:
        self.release_dir = Path(release_dir)

    def score(self, vector: np.ndarray) -> dict[str, Any]:
        from helixguard.privacy.ckks_bundle_v2 import score_through_server

        return score_through_server(vector, self.release_dir, bundle_version=BUNDLE_VERSION)


def sketch_hashes(contigs: list[str]) -> np.ndarray:
    """FracMinHash (sourmash k=31 scaled=1000), identical to tools/data/v2_sketch.py."""
    import sourmash

    minhash = sourmash.MinHash(n=0, ksize=KSIZE, scaled=SCALED)
    for contig in contigs:
        minhash.add_sequence(contig.upper(), force=True)
    return np.sort(np.fromiter(minhash.hashes, dtype=np.uint64))


def nearest(index: dict[str, Any], query: np.ndarray) -> tuple[float, int]:
    """Max containment of the query sketch in any training genome (tools/training/v2_familiarity.py::nearest)."""
    if query.size == 0:
        return 0.0, -1
    # Post-hoc correction (2026-11-12): credit EVERY genome that holds a shared hash,
    # not only the first occurrence in the sorted table.
    hashes = index["hashes"]
    left = np.searchsorted(hashes, query, side="left")
    right = np.searchsorted(hashes, query, side="right")
    counts = right - left
    if int(counts.sum()) == 0:
        return 0.0, -1
    positions = np.concatenate([np.arange(a, b) for a, b in zip(left[counts > 0], right[counts > 0])])
    shared = np.bincount(index["owner"][positions], minlength=index["sizes"].size)
    containment = shared / np.minimum(index["sizes"], query.size)
    best = int(containment.argmax())
    return float(containment[best]), best


class V2Familiarity:
    """Sketch the upload and find the nearest of the 5,600 training genomes (index loaded once, lazily)."""

    def __init__(self, release_dir: Path = RELEASE_DIR) -> None:
        self.path = Path(release_dir) / "familiarity_index.npz"
        self._index: dict[str, Any] | None = None
        self._lock = threading.Lock()

    def _load(self) -> dict[str, Any]:
        with self._lock:
            if self._index is None:
                if not self.path.is_file():
                    raise V2ReleaseError("familiarity_index.npz is missing from the v2 release")
                with np.load(self.path, allow_pickle=False) as data:
                    self._index = {key: data[key] for key in ("hashes", "owner", "sizes", "accessions", "genera")}
            return self._index

    def nearest(self, contigs: list[str]) -> dict[str, Any]:
        index = self._load()
        containment, best = nearest(index, sketch_hashes(contigs))
        return {
            "containment": min(max(containment, 0.0), 1.0),
            "genus": str(index["genera"][best]) if best >= 0 else None,
            "accession": str(index["accessions"][best]) if best >= 0 else None,
        }


_CACHE: dict[str, tuple[V2Embedder, V2Familiarity]] = {}
_CACHE_LOCK = threading.Lock()


def _cached_components(release_dir: Path) -> tuple[V2Embedder, V2Familiarity]:
    key = str(Path(release_dir).resolve())
    with _CACHE_LOCK:
        if key not in _CACHE:
            _CACHE[key] = (V2Embedder(release_dir), V2Familiarity(release_dir))
        return _CACHE[key]


def window_statistics(contigs: list[str]) -> tuple[int, int]:
    """(clean A/C/G/T bases in runs long enough to window, candidate windows)."""
    from helixguard.training import dnabert_v2 as d

    clean = sum(len(m.group(0)) for contig in contigs for m in d.DNA_RUN.finditer(contig)
                if len(m.group(0)) >= d.MINIMUM_BASES)
    try:
        windows = len(d.candidate_windows(contigs))
    except d.V2Error:
        windows = 0
    return clean, windows


class V2AnalysisPipeline:
    def __init__(self, release_dir: Path = RELEASE_DIR, *, embedder: Embedder | None = None,
                 scorer: Scorer | None = None, familiarity: Familiarity | None = None,
                 release: V2Release | None = None) -> None:
        self.release_dir = Path(release_dir)
        self._release = release
        default_embedder, default_familiarity = (None, None)
        if embedder is None or familiarity is None:
            default_embedder, default_familiarity = _cached_components(self.release_dir)
        self.embedder = embedder or default_embedder
        self.familiarity = familiarity or default_familiarity
        self.scorer = scorer or V2CKKSScorer(self.release_dir)

    @property
    def release(self) -> V2Release:
        if self._release is None:
            self._release = V2Release.load(self.release_dir)
        return self._release

    def analyze(self, request: dict[str, Any]) -> dict[str, Any]:
        request = validate_analysis_request(request)
        route = route_domain(domain=request["domain"], molecule_type=request["molecule_type"])
        analysis_id = str(uuid.uuid4())
        created = datetime.now(timezone.utc).isoformat()
        records = parse_fasta(request["fasta_text"])
        contigs = [record.sequence for record in records]
        record = {
            "record_id": request["record_id"], "sha256": _input_hash(records),
            "total_bases": sum(len(contig) for contig in contigs), "contigs": len(records),
            "host_context": request["host_context"],
        }
        for name in ("accession", "taxon_id", "taxon_name", "isolate_or_strain"):
            if request.get(name) is not None:
                record[name] = request[name]
        release = self.release
        if route.status != "ACTIVE_RESEARCH_ROUTE":
            disabled = route.status == "DISABLED_BY_SCOPE"
            guard = {"status": "NOT_EVALUATED", "reason": "the declared route is not enabled for analysis",
                     "usable": False, "total_bases": None, "clean_bases": None, "windows_available": None}
            return self._no_result(
                analysis_id, created, record, {**route.to_dict(), "status": "DISABLED_BY_SCOPE" if disabled else "UNSUPPORTED_ROUTE"},
                guard, "DISABLED_ROUTE_NO_RESULT" if disabled else "UNSUPPORTED_ROUTE_NO_RESULT", release)
        clean_bases, windows_available = window_statistics(contigs)
        size = assessment_v2.size_guard(record["total_bases"], clean_bases, windows_available)
        guard = {**size, "total_bases": record["total_bases"], "clean_bases": clean_bases,
                 "windows_available": windows_available}
        route_value = {**route.to_dict(), "status": "VALIDATED_BACTERIAL_ROUTE"}
        if not size["usable"]:
            return self._no_result(analysis_id, created, record, route_value, guard,
                                   "INPUT_NOT_SUPPORTED_NO_RESULT", release)
        evidence = BacterialAnalysisPipeline(None, None)._evidence(request)  # type: ignore[arg-type]

        from helixguard.training import dnabert_v2 as d
        bank = d.select_bank(contigs)
        window_matrix = np.asarray(self.embedder.embed(bank), dtype=np.float32)
        if window_matrix.shape != (len(bank), 768) or not np.isfinite(window_matrix).all():
            raise ValueError("encoder returned invalid window embeddings")
        vector = window_matrix.mean(axis=0).astype(np.float32)

        started = time.perf_counter()
        scored = self.scorer.score(vector)
        ckks_total_ms = (time.perf_counter() - started) * 1000
        logits = np.asarray(scored["decrypted_logits"], dtype=np.float64)
        if logits.shape != (HEAD_COUNT,) or not np.isfinite(logits).all():
            raise ValueError("CKKS scorer must return 21 finite decrypted logits")
        if scored.get("server_secret_key_present") is not False or scored.get("within_tolerance") is not True:
            raise RuntimeError("CKKS key boundary or numerical-fidelity check failed; no result is released")
        if scored.get("bundle_version") != BUNDLE_VERSION or int(scored.get("head_count", 0)) != HEAD_COUNT:
            raise RuntimeError("CKKS bundle identity mismatch; no result is released")

        from helixguard.training.calibration import Calibrator
        cal = release.calibrator
        calibrator = Calibrator(cal["method"], cal["slope"], cal["intercept"], cal.get("temperature"))
        probabilities = calibrator.apply_logits(logits)
        primary, boot = float(probabilities[0]), probabilities[1:]
        threshold = float(cal["operating_threshold"])
        std = float(np.std(boot, ddof=1))
        low, high = (float(value) for value in np.percentile(boot, [5, 95]))
        agreement = float(np.mean((boot >= threshold) == (primary >= threshold)))
        similarity = self.familiarity.nearest(contigs)
        containment = float(similarity["containment"])
        assessed = assessment_v2.assess(primary, std, containment, release.policy, size)
        verdict = assessed["verdict"]

        pda_status = evidence["pda_status"]
        # Non-overriding reconciliation: only the review disposition depends on the evidence; verdict is untouched.
        disposition = assessment_v2.reconcile_disposition(verdict, pda_status)

        limitations = list(REQUIRED_LIMITATIONS) + [evidence["limitation"], "PDA completeness is not a pathogen label",
            "The CKKS fidelity numbers compare the decrypted logits with a plaintext reference computed only for benchmarking; "
            "the reported result uses the decrypted logits"]
        if self.embedder.device != "cuda":
            limitations.append("The encoder ran on CPU; results may differ from the GPU reference in the last float digits")
        adapter_sha = release.hashes["adapter.pt"]
        report = {
            "schema_version": ANALYSIS_REPORT_V2_SCHEMA_VERSION, "analysis_id": analysis_id, "created_at_utc": created,
            "record": record, "route": route_value, "input_guard": guard,
            "features": {
                "status": "AVAILABLE", "encoder_revision": release.manifest["encoder_revision"],
                "adapter_sha256": adapter_sha, "windows_used": len(bank), "embedding_dimension": 768,
                "pooling": "mean", "precision": self.embedder.precision, "device": self.embedder.device,
                "vector_sha256": _array_hash(vector),
            },
            "model": {
                "status": "AVAILABLE", "release_id": RELEASE_ID, "bundle_version": BUNDLE_VERSION,
                "bundle_sha256": scored["bundle_sha256"], "head_count": HEAD_COUNT,
                "raw_logit": float(logits[0]), "raw_probability": float(1.0 / (1.0 + np.exp(-logits[0]))),
                "calibrated_probability": primary, "calibrator_method": cal["method"],
                "operating_threshold": threshold,
                "operating_decision": "ABOVE_OPERATING_THRESHOLD" if primary >= threshold else "BELOW_OPERATING_THRESHOLD",
            },
            "uncertainty": {"status": "AVAILABLE", "semantics": UNCERTAINTY_SEMANTICS, "std": std,
                            "interval_5_95": [low, high], "vote_agreement": agreement, "heads_used": len(boot)},
            "familiarity": {
                "band": assessed["familiarity"]["band"], "nearest_training_containment": containment,
                "nearest_training_genus": similarity.get("genus"), "nearest_training_accession": similarity.get("accession"),
            },
            "verdict": verdict,
            "confidence": {key: assessed["confidence"][key] for key in (
                "tier", "reason", "policy_status", "policy_is_exploratory", "policy_note", "familiarity_band")},
            "ckks": {
                "status": "SUCCESS", "parameter_id": CKKS_PARAMETER_ID, "bundle_version": BUNDLE_VERSION,
                "bundle_sha256": scored["bundle_sha256"], "head_count": HEAD_COUNT,
                "max_abs_logit_error": float(scored["max_abs_logit_error"]),
                "mean_abs_logit_error": float(scored["mean_abs_logit_error"]),
                "decision_agreement": bool(scored["decision_agreement_all_heads"]),
                "fidelity_receipt_label": BENCHMARK_LABEL, "within_tolerance": True,
                "timings_ms": {"scoring_total": ckks_total_ms,
                               "server_encrypted_evaluation": float(scored["server_encrypted_evaluation_ms"]),
                               "loopback_round_trip": float(scored["loopback_ms"])},
                "server_secret_key_present": False,
                "server_decryption_attempt": scored["server_decryption_attempt"],
                "plaintext_score_used_for_result": False,
            },
            "evidence": {"status": evidence["status"], "events": evidence["events"],
                         "source_manifest_id": evidence["source_manifest_id"]},
            "pda": {"status": pda_status, "rule_id": evidence["rule_id"],
                    "rule_pack_version": evidence["rule_pack_version"], "trace": evidence["trace"],
                    "comparators": evidence["comparators"]},
            "disposition": disposition, "requires_review": True, "limitations": limitations,
            "artifact_hashes": self._hashes(record, release, vector, evidence),
        }
        validate_analysis_report_v2(report)
        return report

    @staticmethod
    def _hashes(record: dict[str, Any], release: V2Release, vector: np.ndarray | None,
                evidence: dict[str, Any] | None) -> dict[str, str]:
        hashes = {"input": record["sha256"], "adapter": release.hashes["adapter.pt"],
                  "calibrator": release.hashes["calibrator.json"], "release_manifest": release.hashes["release_manifest.json"],
                  "selective_policy_exploratory15": release.hashes[POLICY_FILE],
                  "primary_head": release.hashes["primary_head.npz"], "bootstrap_heads": release.hashes["bootstrap_heads.npz"]}
        if vector is not None:
            hashes["feature_vector"] = _array_hash(vector)
        if evidence and evidence["events"]:
            hashes["evidence_events"] = _json_hash(evidence["events"])
        return hashes

    def _no_result(self, analysis_id: str, created: str, record: dict[str, Any], route: dict[str, Any],
                   guard: dict[str, Any], disposition: str, release: V2Release) -> dict[str, Any]:
        report = {
            "schema_version": ANALYSIS_REPORT_V2_SCHEMA_VERSION, "analysis_id": analysis_id, "created_at_utc": created,
            "record": record, "route": route, "input_guard": guard,
            "features": {"status": "NOT_RUN", "encoder_revision": None, "adapter_sha256": None, "windows_used": None,
                         "embedding_dimension": None, "pooling": None, "precision": None, "device": None,
                         "vector_sha256": None},
            "model": {"status": "NOT_RUN", "release_id": None, "bundle_version": None, "bundle_sha256": None,
                      "head_count": None, "raw_logit": None, "raw_probability": None, "calibrated_probability": None,
                      "calibrator_method": None, "operating_threshold": None, "operating_decision": None},
            "uncertainty": {"status": "NOT_AVAILABLE", "semantics": UNCERTAINTY_SEMANTICS, "std": None,
                            "interval_5_95": None, "vote_agreement": None, "heads_used": None},
            "familiarity": None, "verdict": NO_RESULT_VERDICT, "confidence": None,
            "ckks": {"status": "NOT_RUN", "parameter_id": None, "bundle_version": None, "bundle_sha256": None,
                     "head_count": None, "max_abs_logit_error": None, "mean_abs_logit_error": None,
                     "decision_agreement": None, "fidelity_receipt_label": None, "within_tolerance": None,
                     "timings_ms": None, "server_secret_key_present": None, "server_decryption_attempt": None,
                     "plaintext_score_used_for_result": None},
            "evidence": {"status": "NOT_RUN", "events": [], "source_manifest_id": None},
            "pda": {"status": "UNSUPPORTED", "rule_id": None, "rule_pack_version": None, "trace": [], "comparators": {}},
            "disposition": disposition, "requires_review": True,
            "limitations": list(REQUIRED_LIMITATIONS) + [
                f"No result: {guard['reason']}. NO_RESULT is never a negative result"],
            "artifact_hashes": self._hashes(record, release, None, None),
        }
        validate_analysis_report_v2(report)
        return report
