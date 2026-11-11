"""Shared stubs for the v2 tests: a tiny synthetic release directory and no-GPU embedder/scorer/familiarity."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis.pipeline_v2 import POLICY_FILE, V2AnalysisPipeline, V2Release  # noqa: E402

POLICY = {
    "schema_version": "helixguard-selective-policy-v2", "status": "POLICY_FROZEN", "exploratory": True,
    "positive_acceptance_threshold": 0.70, "negative_acceptance_threshold": 0.20,
    "maximum_disagreement_threshold": 0.10,
}


def make_release(directory: Path) -> Path:
    """Write a small synthetic release (hashes bound in the manifest). Real weights are never needed here."""
    directory.mkdir(parents=True, exist_ok=True)
    np.savez(directory / "primary_head.npz", weight=np.zeros(768), bias=np.zeros(1), mean=np.zeros(768), scale=np.ones(768))
    np.savez(directory / "bootstrap_heads.npz", weights=np.zeros((20, 768)), biases=np.zeros(20))
    (directory / "adapter.pt").write_bytes(b"synthetic-adapter")
    (directory / "calibrator.json").write_text(json.dumps({
        "method": "TEMPERATURE_SCALING", "slope": 0.5, "intercept": 0.0, "temperature": 2.0, "operating_threshold": 0.35,
    }), encoding="utf-8")
    (directory / POLICY_FILE).write_text(json.dumps(POLICY), encoding="utf-8")
    hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
              for name in ("adapter.pt", "primary_head.npz", "bootstrap_heads.npz", "calibrator.json", POLICY_FILE)}
    (directory / "release_manifest.json").write_text(json.dumps({
        "schema_version": "helixguard-v2-release-v1", "bundle_version": "helixguard-v2-head-bundle-1",
        "head_count": 21, "embedding_dimension": 768, "calibrator": "TEMPERATURE_SCALING",
        "encoder_revision": "00e47f96cdea35e4b6f5df89e5419cbe47d490c6", "artifact_sha256": hashes,
    }), encoding="utf-8")
    return directory


class StubEmbedder:
    device = "cuda"
    precision = "fp32_no_tf32"

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, windows):
        self.calls += 1
        return np.random.default_rng(1).normal(size=(len(windows), 768)).astype(np.float32)


class StubScorer:
    def __init__(self, primary: float = 2.0, spread: float = 0.05, secret_key_present: bool = False,
                 within_tolerance: bool = True) -> None:
        self.primary, self.spread = primary, spread
        self.secret_key_present, self.within_tolerance = secret_key_present, within_tolerance
        self.calls = 0

    def score(self, vector):
        self.calls += 1
        offsets = np.linspace(-self.spread, self.spread, 20)
        logits = np.concatenate([[self.primary], self.primary + offsets])
        return {
            "bundle_version": "helixguard-v2-head-bundle-1", "bundle_sha256": hashlib.sha256(b"bundle").hexdigest(),
            "head_count": 21, "max_abs_logit_error": 2.0e-6, "mean_abs_logit_error": 1.0e-6,
            "decision_agreement_all_heads": True, "within_tolerance": self.within_tolerance,
            "decrypted_logits": logits.tolist(), "server_secret_key_present": self.secret_key_present,
            "server_decryption_attempt": "REJECTED_NO_SECRET_KEY", "server_encrypted_evaluation_ms": 120.0,
            "loopback_ms": 900.0,
        }


class StubFamiliarity:
    def __init__(self, containment: float = 0.40) -> None:
        self.containment = containment

    def nearest(self, contigs):
        return {"containment": self.containment, "genus": "Escherichia", "accession": "GCF_000000001.1"}


def random_fasta(bases: int = 600_000, seed: int = 7, contigs: int = 1) -> str:
    rng = np.random.default_rng(seed)
    chunks = []
    for index in range(contigs):
        sequence = "".join(np.array(list("ACGT"))[rng.integers(0, 4, size=bases // contigs)])
        chunks.append(f">contig{index + 1}\n{sequence}")
    return "\n".join(chunks) + "\n"


def request(fasta: str, domain: str = "bacteria") -> dict:
    return {"schema_version": "helixguard-analysis-request-v1", "record_id": "v2-test", "domain": domain,
            "molecule_type": "DNA", "host_context": "human", "fasta_text": fasta}


def make_pipeline(directory: Path, **overrides) -> V2AnalysisPipeline:
    release_dir = make_release(directory)
    components = {"embedder": StubEmbedder(), "scorer": StubScorer(), "familiarity": StubFamiliarity()}
    components.update(overrides)
    return V2AnalysisPipeline(release_dir, release=V2Release.load(release_dir), **components)
