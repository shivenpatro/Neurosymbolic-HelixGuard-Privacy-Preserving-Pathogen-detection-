"""Focused synthetic-metadata tests for the Phase 3E readiness calculator."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))
import readiness_report as rr


def write_csv(path: Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class ReadinessReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="SYNTHETIC_METADATA_PHASE3E_")
        self.root = Path(self.temp.name)
        self.paths = {
            "manifest": self.root / "manifest.csv",
            "ledger": self.root / "ledger.csv",
            "acquisition": self.root / "acquisition.csv",
            "provenance": self.root / "provenance.csv",
            "leakage": self.root / "leakage.csv",
            "feature": self.root / "feature.csv",
            "custody": self.root / "custody.md",
        }
        self._write_valid_fixture()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_valid_fixture(self) -> None:
        self.manifest = [
            {
                "refseq_accession_version": "DEMO_TRAIN.1", "source_phenotype": "Pathogenic",
                "mapped_project_label": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
                "original_partition": "1", "proposed_split": "train",
            },
            {
                "refseq_accession_version": "DEMO_VALIDATION.1", "source_phenotype": "No Pathogenic",
                "mapped_project_label": "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT",
                "original_partition": "3", "proposed_split": "validation",
            },
            {
                "refseq_accession_version": "DEMO_TEST.1", "source_phenotype": "Pathogenic",
                "mapped_project_label": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
                "original_partition": "5", "proposed_split": "test",
            },
        ]
        write_csv(self.paths["manifest"], self.manifest, list(self.manifest[0]))
        manifest_hash = hashlib.sha256(self.paths["manifest"].read_bytes()).hexdigest()

        self.acquisition = []
        self.ledger = []
        for source in self.manifest:
            accession = source["refseq_accession_version"]
            acquired = source["proposed_split"] == "train"
            acq_status = "ACQUIRED" if acquired else "NOT_ACQUIRED"
            receipt_id = "ACQ-" + accession
            self.acquisition.append({
                "receipt_id": receipt_id,
                "accession": accession,
                "proposed_split": source["proposed_split"],
                "original_partition": source["original_partition"],
                "acquisition_status": acq_status,
                "source_provider": "DEMONSTRATION_SOURCE" if acquired else "",
                "source_reference": "SYNTHETIC_METADATA_ONLY",
                "source_release_version": "",
                "retrieval_timestamp": "",
                "artifact_identifier": "",
                "evidence_reference": "SYNTHETIC_METADATA_ONLY",
                "source_terms_review_status": "NOT_REVIEWED",
                "reviewer": "",
                "verification_status": "EVIDENCE_RECORDED" if acquired else "NOT_APPLICABLE",
                "notes": "SYNTHETIC_METADATA_ONLY",
                "register_version": "test-v1",
            })
            self.ledger.append({
                "accession": accession,
                "source_label": source["source_phenotype"],
                "mapped_project_label": source["mapped_project_label"],
                "original_partition": source["original_partition"],
                "proposed_split": source["proposed_split"],
                "acquisition_status": acq_status,
                "acquisition_receipt_id": receipt_id,
                "provenance_status": "NOT_VERIFIED",
                "provenance_evidence_reference": "SYNTHETIC_METADATA_ONLY" if acquired else "",
                "source_terms_review_status": "NOT_REVIEWED",
                "taxonomy_review_status": "NOT_ASSESSED",
                "biosample_review_status": "NOT_ASSESSED",
                "homology_review_status": "NOT_ASSESSED",
                "feature_contract_version": "test-open-v1",
                "eligibility_status": "PENDING" if acquired else "NOT_ASSESSED",
                "exclusion_or_quarantine_reason": "",
                "reviewer": "",
                "approval_reference": "",
                "decision_timestamp": "",
                "required_approval": "SYNTHETIC_REVIEW_REQUIRED",
                "manifest_sha256": manifest_hash,
                "ledger_version": "test-ledger-v1",
            })

        self.provenance = [{
            "receipt_id": "PROV-DEMO_TRAIN.1",
            "accession": "DEMO_TRAIN.1",
            "source_provider": "DEMONSTRATION_SOURCE",
            "source_reference": "SYNTHETIC_METADATA_ONLY",
            "source_release_version": "",
            "retrieval_timestamp": "",
            "source_terms_review_status": "NOT_REVIEWED",
            "assembly_metadata_reference": "SYNTHETIC_METADATA_ONLY",
            "original_artifact_identifier": "",
            "evidence_reference": "SYNTHETIC_METADATA_ONLY",
            "reviewer": "",
            "verification_status": "NOT_VERIFIED",
            "notes": "SYNTHETIC_METADATA_ONLY",
            "unresolved_issues": "SYNTHETIC_REVIEW_REQUIRED",
            "receipt_version": "test-v1",
        }]

        taxids = ["33038", "40324", "61645", "195", "550"]
        self.leakage = []
        for index, taxid in enumerate(taxids, 1):
            pair = ("train", "validation", "1;2;4", "3") if index <= 3 else ("train", "test", "1;2;4", "5")
            self.leakage.append({
                "risk_id": f"LR-{index:03d}",
                "left_split": pair[0], "right_split": pair[1],
                "left_source_partitions": pair[2], "right_source_partitions": pair[3],
                "taxonomy_id": taxid, "taxonomy_overlap_status": "KNOWN_INTERSECTION",
                "biosample_relationship_status": "NOT_ASSESSED",
                "assembly_group_relationship_status": "NOT_ASSESSED",
                "homology_assessment_status": "NOT_ASSESSED",
                "evidence_reference": "SYNTHETIC_METADATA_ONLY",
                "independence_claim_permitted": "FALSE", "reviewer_decision": "PENDING",
                "reviewer": "", "decision_reference": "", "register_version": "test-v1",
            })

        self.feature = []
        for requirement in sorted(rr.REQUIRED_FC):
            self.feature.append({
                "requirement_id": requirement, "topic": "SYNTHETIC_METADATA_ONLY",
                "closure_status": "OPEN", "owner_approved_principle": "SYNTHETIC_METADATA_ONLY",
                "specialist_review_status": "NOT_RECORDED",
                "owner_approval_status": "DETAIL_OPEN",
                "blocks_biological_execution": "TRUE",
                "evidence_reference": "SYNTHETIC_METADATA_ONLY",
                "required_next_evidence": "SYNTHETIC_REVIEW_REQUIRED",
                "register_version": "test-open-v1",
            })

        write_csv(self.paths["ledger"], self.ledger, list(self.ledger[0]))
        write_csv(self.paths["acquisition"], self.acquisition, list(self.acquisition[0]))
        write_csv(self.paths["provenance"], self.provenance, list(self.provenance[0]))
        write_csv(self.paths["leakage"], self.leakage, list(self.leakage[0]))
        write_csv(self.paths["feature"], self.feature, list(self.feature[0]))
        self.paths["custody"].write_text(
            "# Synthetic custody\n\n**Current custody status:** PROPOSED / NOT YET CUSTODY-VERIFIED\n",
            encoding="utf-8",
        )

    def validate(self) -> dict:
        return rr.validate_governance(
            self.paths["manifest"], self.paths["ledger"], self.paths["acquisition"],
            self.paths["provenance"], self.paths["leakage"], self.paths["feature"],
            self.paths["custody"], expected_total=3,
            expected_splits={"train": 1, "validation": 1, "test": 1},
            expected_manifest_sha256=None,
        )

    def test_valid_synthetic_metadata_summary_and_renderers_agree(self) -> None:
        summary = self.validate()
        self.assertEqual(summary["overall_readiness"], "BLOCKED")
        self.assertEqual(summary["counts"]["proposed"], 3)
        self.assertEqual(summary["counts"]["acquired"], 1)
        self.assertEqual(summary["counts"]["eligible"], 0)
        payload = json.loads(rr.json_text(summary))
        markdown = rr.render_markdown(summary)
        self.assertEqual(payload["counts"]["outstanding"], 2)
        self.assertIn("| Proposed | 3 |", markdown)
        self.assertIn("| Acquired | 1 |", markdown)
        self.assertIn("**Overall readiness:** BLOCKED", markdown)

    def test_missing_required_column_stops(self) -> None:
        fields = [field for field in self.ledger[0] if field != "eligibility_status"]
        rows = [{field: row[field] for field in fields} for row in self.ledger]
        write_csv(self.paths["ledger"], rows, fields)
        with self.assertRaisesRegex(rr.GovernanceError, "missing columns: eligibility_status"):
            self.validate()

    def test_duplicate_accession_stops(self) -> None:
        write_csv(self.paths["ledger"], self.ledger + [self.ledger[0]], list(self.ledger[0]))
        with self.assertRaisesRegex(rr.GovernanceError, "duplicate accession"):
            self.validate()

    def test_invalid_status_stops(self) -> None:
        self.ledger[0]["eligibility_status"] = "AUTO_APPROVED"
        write_csv(self.paths["ledger"], self.ledger, list(self.ledger[0]))
        with self.assertRaisesRegex(rr.GovernanceError, "invalid eligibility_status"):
            self.validate()

    def test_manifest_mismatch_stops(self) -> None:
        write_csv(self.paths["ledger"], self.ledger[:-1], list(self.ledger[0]))
        with self.assertRaisesRegex(rr.GovernanceError, "ledger accession set does not match manifest"):
            self.validate()

    def test_eligible_without_prerequisites_stops(self) -> None:
        self.ledger[0]["eligibility_status"] = "ELIGIBLE"
        write_csv(self.paths["ledger"], self.ledger, list(self.ledger[0]))
        with self.assertRaisesRegex(rr.GovernanceError, "provenance not verified"):
            self.validate()

    def test_biological_path_is_rejected(self) -> None:
        forbidden = self.root / "data" / "genomes" / "manifest.csv"
        forbidden.parent.mkdir(parents=True)
        forbidden.write_text("x\n", encoding="utf-8")
        with self.assertRaisesRegex(rr.GovernanceError, "biological/model path is forbidden"):
            rr.metadata_path(forbidden)


if __name__ == "__main__":
    unittest.main(verbosity=2)
