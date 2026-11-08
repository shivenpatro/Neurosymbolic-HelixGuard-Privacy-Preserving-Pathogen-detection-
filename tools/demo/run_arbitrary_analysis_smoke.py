#!/usr/bin/env python3
"""Regression-check the reusable FASTA path against a frozen cached record."""

from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import BacterialAnalysisPipeline  # noqa: E402
from helixguard.analysis.pipeline import FrozenDNABERTEncoder  # noqa: E402
from helixguard.analysis.reporting import persist_report  # noqa: E402
from helixguard.analysis.scoring import FittedCKKSScorer  # noqa: E402


ACCESSION = "GCF_002242285.1"
ARCHIVE = ROOT / "data/genomes/capstone_cohort_v1/GCF_002242285.1/GCF_002242285.1_ASM224228v1_genomic.fna.gz"
FEATURE_DIR = ROOT / "data/features/capstone_v1/development_dnabert_s_w16"
OUTPUT = ROOT / "data/reports/arbitrary_bacterial_analysis_smoke_v1"


class CapturingEncoder:
    def __init__(self) -> None:
        self.delegate = FrozenDNABERTEncoder()
        self.release_id = self.delegate.release_id
        self.tokenizer_release_id = self.delegate.tokenizer_release_id
        self.vector: np.ndarray | None = None

    def encode(self, windows):
        vector, manifest = self.delegate.encode(windows)
        self.vector = vector
        return vector, manifest


def main() -> int:
    with gzip.open(ARCHIVE, "rt", encoding="ascii") as handle:
        fasta = handle.read()
    encoder = CapturingEncoder()
    report = BacterialAnalysisPipeline(encoder, FittedCKKSScorer()).analyze({
        "schema_version": "helixguard-analysis-request-v1", "record_id": f"smoke-{ACCESSION}",
        "domain": "bacteria", "molecule_type": "DNA", "host_context": "human",
        "fasta_text": fasta, "accession": ACCESSION,
        "taxon_id": "1399776",
        "taxon_name": "Salmonella enterica subsp. enterica serovar Newport str. CVM75_1280",
        "isolate_or_strain": "CVM75_1280",
    })
    if encoder.vector is None:
        raise RuntimeError("encoder did not expose a regression vector")
    with (FEATURE_DIR / "records.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    index = next(i for i, row in enumerate(rows) if row["accession"] == ACCESSION)
    cached = np.load(FEATURE_DIR / "features.npy", allow_pickle=False)[index]
    maximum_error = float(np.max(np.abs(encoder.vector.astype(np.float64) - cached.astype(np.float64))))
    if maximum_error > 1e-6:
        raise RuntimeError(f"frozen feature regression exceeded tolerance: {maximum_error}")
    hashes = persist_report(report, OUTPUT)
    receipt = {"status": "PASS", "accession": ACCESSION, "feature_maximum_absolute_error": maximum_error,
               "raw_probability": report["model"]["raw_probability"],
               "ckks_prediction_agreement": report["ckks"]["prediction_agreement"],
               "report_hashes": hashes}
    (OUTPUT / "regression_receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
