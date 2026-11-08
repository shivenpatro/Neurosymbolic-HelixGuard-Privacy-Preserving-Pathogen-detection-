"""Focused standard-library tests for Phase 2 dataset finalization."""

from __future__ import annotations

import csv
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import dataset_finalization as finalization  # noqa: E402
import pretraining_closure as closure  # noqa: E402


class DatasetFinalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary, cls.pilot_rows, cls.administrative_rows = finalization.build_summary()

    @staticmethod
    def synthetic_csv(rows: list[dict[str, str]]) -> list[dict[str, str]]:
        fields = list(rows[0])
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_ADMIN_FIXTURE_") as directory:
            path = Path(directory) / "fixture.csv"
            path.write_text(stream.getvalue(), encoding="utf-8")
            return finalization.read_csv(path)

    def test_exact_accession_reconciliation(self) -> None:
        reference = self.synthetic_csv([{"accession": "DEMO.1"}, {"accession": "DEMO.2"}])
        observed = self.synthetic_csv([{"requested": "DEMO.2"}, {"requested": "DEMO.1"}])
        left, right = finalization.reconcile_accession_sets(
            reference, observed, "accession", "requested", "synthetic receipt"
        )
        self.assertEqual(set(left), {"DEMO.1", "DEMO.2"})
        self.assertEqual(set(left), set(right))

    def test_duplicate_and_missing_accessions_fail_closed(self) -> None:
        reference = [{"accession": "DEMO.1"}, {"accession": "DEMO.2"}]
        with self.assertRaisesRegex(finalization.DatasetFinalizationError, "duplicate"):
            finalization.reconcile_accession_sets(
                reference, [{"requested": "DEMO.1"}, {"requested": "DEMO.1"}],
                "accession", "requested", "synthetic receipt",
            )
        with self.assertRaisesRegex(finalization.DatasetFinalizationError, "missing accessions: DEMO.2"):
            finalization.reconcile_accession_sets(
                reference, [{"requested": "DEMO.1"}],
                "accession", "requested", "synthetic receipt",
            )

    def test_acquisition_receipt_consistency(self) -> None:
        accession = "DEMO.1"
        manifest = {
            "original_partition": "1", "source_phenotype": "Pathogenic",
            "mapped_project_label": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
        }
        receipt = {
            "accession": accession, "retrieval_status": "SUCCESS", "original_partition": "1",
            "source_phenotype": "Pathogenic", "mapped_label": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
            "fna_gz_sha256": "a" * 64,
        }
        archive = {"compressed_gz_sha256": "a" * 64, "file_found": "True", "gzip_ok": "True"}
        quality = {
            "compressed_gz_sha256": "a" * 64, "file_found": "True", "gzip_ok": "True",
            "qc_status": "PASS_PARSE", "hash_match_historical": "MATCH",
        }
        registered = {
            "accession": accession, "acquisition_status": "ACQUIRED",
            "verification_status": "EVIDENCE_RECORDED",
        }
        finalization.validate_pilot_evidence(accession, manifest, receipt, archive, quality, registered)
        altered = dict(quality, compressed_gz_sha256="b" * 64)
        with self.assertRaisesRegex(finalization.DatasetFinalizationError, "checksum mismatch"):
            finalization.validate_pilot_evidence(accession, manifest, receipt, archive, altered, registered)

    def test_source_label_provenance_mapping_validation(self) -> None:
        manifest = {
            "refseq_accession_version": "DEMO.1", "genbank_accession_version": "GCA_DEMO.1",
            "source_phenotype": "Pathogenic", "mapped_project_label": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
            "original_partition": "1",
        }
        source = {
            "Assembly Accession RefSeq": "DEMO.1", "Assembly Accession Genbank": "GCA_DEMO.1",
            "PathoPhenotype": "Pathogenic", "Partition": "1",
        }
        finalization.validate_source_mapping(manifest, source, "DEMO.1")
        with self.assertRaisesRegex(finalization.DatasetFinalizationError, "source-label mismatch"):
            finalization.validate_source_mapping(manifest, dict(source, PathoPhenotype="No Pathogenic"), "DEMO.1")

    def test_manifest_hash_splits_and_class_counts_are_preserved(self) -> None:
        self.assertEqual(finalization.sha256(finalization.MANIFEST), finalization.MANIFEST_SHA256)
        manifest = finalization.read_csv(finalization.MANIFEST)
        self.assertEqual(Counter(row["proposed_split"] for row in manifest), finalization.EXPECTED_SPLITS)
        self.assertEqual(
            self.summary["partitions"]["train"]["class_counts"]["Pathogenic"]["proposed"], 462
        )
        self.assertEqual(
            self.summary["partitions"]["validation"]["class_counts"]["No Pathogenic"]["proposed"], 46
        )
        self.assertEqual(
            self.summary["partitions"]["test"]["class_counts"]["Pathogenic"]["proposed"], 154
        )

    def test_pilot_reconciliation_preserves_quarantine_and_fails_closed(self) -> None:
        outcomes = Counter(row["evidence_outcome"] for row in self.pilot_rows)
        self.assertEqual(outcomes, {"PROVENANCE_INCOMPLETE": 19, "QUARANTINED": 1})
        quarantined = [row for row in self.pilot_rows if row["evidence_outcome"] == "QUARANTINED"]
        self.assertEqual([row["accession"] for row in quarantined], ["GCF_000176475.1"])
        self.assertEqual(self.summary["counts"]["eligible"], 0)
        self.assertEqual(self.summary["partitions"]["train"]["eligible"], 0)
        self.assertEqual(self.summary["partitions"]["validation"]["eligible"], 0)

    def test_actual_acquisition_partition_and_class_counts(self) -> None:
        self.assertEqual(self.summary["counts"]["acquired"], 20)
        self.assertEqual(self.summary["partitions"]["train"]["acquired"], 20)
        self.assertEqual(self.summary["partitions"]["validation"]["acquired"], 0)
        self.assertEqual(self.summary["partitions"]["test"]["acquired"], 0)
        train = self.summary["partitions"]["train"]["class_counts"]
        self.assertEqual((train["Pathogenic"]["acquired"], train["No Pathogenic"]["acquired"]), (15, 5))

    def test_readiness_and_decision_persistence_remain_dynamic(self) -> None:
        self.assertEqual(self.summary["outcome"], "PHASE2_DATASET_FINALIZATION_BLOCKED")
        self.assertEqual(self.summary["source_label_traceability"]["traceable_records"], 1000)
        self.assertEqual(self.summary["source_label_traceability"]["human_provenance_verified_records"], 0)
        evidence = {("PROVENANCE_ACCESSION", "DEMO.1"): "a" * 64}
        decision = closure.empty_decision("PROVENANCE_ACCESSION", "DEMO.1")
        decision.update({
            "decision_id": "SYNTHETIC-PROVENANCE-EVENT-001",
            "decision_status": "VERIFIED", "reviewer": "SYNTHETIC_REVIEWER",
            "reviewer_role": "SYNTHETIC_PROVENANCE_REVIEWER", "rationale": "Synthetic fixture.",
            "evidence_reference": "SYNTHETIC_EVIDENCE", "decision_reference": "SYNTHETIC-001",
            "decision_timestamp": "2026-11-07T00:00:00Z", "evidence_fingerprint": "a" * 64,
        })
        first, history = closure.reconcile_decisions([decision], [], evidence)
        second, history = closure.reconcile_decisions(first, history, evidence)
        self.assertEqual(first, second)
        self.assertEqual(len(history), 1)
        self.assertEqual(finalization.read_csv(finalization.DECISIONS), [])

    def test_machine_summary_matches_generated_file(self) -> None:
        written = json.loads(finalization.SUMMARY.read_text(encoding="utf-8"))
        expected = dict(self.summary)
        written.pop("generated_at_utc", None)
        expected.pop("generated_at_utc", None)
        self.assertEqual(written, expected)

    def test_administrative_register_is_complete_and_fail_closed(self) -> None:
        self.assertEqual(len(self.administrative_rows), 1000)
        by_accession = {row["accession"]: row for row in self.administrative_rows}
        self.assertEqual(
            by_accession["GCF_000176475.1"]["current_administrative_disposition"],
            "QUARANTINED",
        )
        self.assertEqual(sum(row["current_administrative_disposition"] == "ELIGIBLE"
                             for row in self.administrative_rows), 0)
        self.assertEqual(sum(row["acquisition_status"] == "ACQUIRED"
                             for row in self.administrative_rows), 20)
        self.assertTrue(all(row["source_label_reference"] for row in self.administrative_rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
