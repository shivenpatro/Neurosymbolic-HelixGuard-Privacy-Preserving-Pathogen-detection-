"""Opt-in real end-to-end smoke (GPU/CPU encoder + real CKKS server + familiarity index) on ONE development genome.

Run with HELIXGUARD_V2_E2E=1.  HELIXGUARD_V2_RELEASE_DIR may point at a scratch copy of the release.
The accession must be a development-role genome and is checked against the sealed promotion cohort.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

ACCESSION = "GCF_000018285.1"  # calibration_seen role, Shewanella (development set)
DEV_ROLES = {"train", "selection", "calibration_unseen", "calibration_seen"}


@unittest.skipUnless(os.environ.get("HELIXGUARD_V2_E2E") == "1", "set HELIXGUARD_V2_E2E=1 to run the real v2 smoke")
class RealV2SmokeTest(unittest.TestCase):
    def test_one_development_genome(self):
        manifests = ROOT / "data" / "manifests" / "v2"
        with (manifests / "bacterial_v2_roles.csv").open(encoding="utf-8") as handle:
            row = next(r for r in csv.DictReader(handle) if r["accession"] == ACCESSION)
        self.assertIn(row["role"], DEV_ROLES)
        sealed = next(manifests.glob("*promotion_cohort_SEALED*.csv"))
        self.assertNotIn(ACCESSION, sealed.read_text(encoding="utf-8"))

        from helixguard.analysis.contracts_v2 import validate_analysis_report_v2
        from helixguard.analysis.pipeline_v2 import RELEASE_DIR, V2AnalysisPipeline
        from helixguard.analysis.reporting_v2 import render_markdown_v2

        release_dir = Path(os.environ.get("HELIXGUARD_V2_RELEASE_DIR", str(RELEASE_DIR)))
        with gzip.open(ROOT / row["local_path"], "rt", encoding="ascii") as handle:
            fasta = handle.read()
        started = time.perf_counter()
        report = V2AnalysisPipeline(release_dir).analyze({
            "schema_version": "helixguard-analysis-request-v1", "record_id": ACCESSION, "domain": "bacteria",
            "molecule_type": "DNA", "host_context": "human", "fasta_text": fasta, "accession": ACCESSION})
        seconds = time.perf_counter() - started
        validate_analysis_report_v2(report)
        self.assertNotEqual(report["verdict"], "NO_RESULT_INPUT_NOT_SUPPORTED")
        self.assertFalse(report["ckks"]["server_secret_key_present"])
        self.assertLess(report["ckks"]["max_abs_logit_error"], 1e-3)
        self.assertEqual(report["features"]["windows_used"], 64)
        out = os.environ.get("HELIXGUARD_V2_E2E_OUT")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
            (Path(out) / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
            (Path(out) / "report.md").write_text(render_markdown_v2(report), encoding="utf-8")
        print(json.dumps({"accession": ACCESSION, "verdict": report["verdict"], "tier": report["confidence"]["tier"],
                          "familiarity": report["familiarity"], "calibrated_probability": report["model"]["calibrated_probability"],
                          "seconds": round(seconds, 1), "device": report["features"]["device"]}))


if __name__ == "__main__":
    unittest.main()
