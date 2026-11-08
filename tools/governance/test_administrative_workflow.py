"""Focused synthetic tests for the offline administrative workbench."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import administrative_workflow as workflow  # noqa: E402
import pretraining_closure as closure  # noqa: E402


def write_csv(path: Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class AdministrativeWorkflowTests(unittest.TestCase):
    def test_real_generate_is_fail_closed_and_preserves_cohort(self) -> None:
        result = workflow.generate()
        self.assertEqual(result["outstanding_development_acquisitions"], 780)
        self.assertEqual(result["feature_contracts"], 6)
        self.assertEqual(result["protocol_requirements"], 7)
        self.assertEqual(result["eligibility_ready_cases"], 0)
        self.assertEqual(workflow.sha256(workflow.MANIFEST), workflow.MANIFEST_SHA256)

    def test_acquisition_validator_rejects_incomplete_receipt(self) -> None:
        row = workflow.outstanding_development()[0]
        row = dict(row, receipt_event_id="SYNTHETIC-ACQ-001")
        with self.assertRaisesRegex(workflow.WorkflowError, "missing acquisition_operator"):
            workflow.validate_acquisition_rows([row], require_complete=False)

    def test_acquisition_validator_rejects_duplicate_accessions(self) -> None:
        row = dict(workflow.outstanding_development()[0])
        for field in workflow.ACQUISITION_FIELDS:
            row[field] = row[field] or f"SYNTHETIC-{field}"
        with self.assertRaisesRegex(workflow.WorkflowError, "duplicate accession"):
            workflow.validate_acquisition_rows([row, dict(row, receipt_event_id="SYNTHETIC-OTHER")], require_complete=False)

    def test_protocol_requires_one_version_and_valid_approvals(self) -> None:
        rows = []
        for requirement in workflow.PROTOCOL_IDS:
            row = {field: "" for field in workflow.PROTOCOL_FIELDS}
            row.update({
                "requirement_id": requirement, "protocol_version": "SYNTHETIC-v1",
                "approval_status": "APPROVED", "proposed_protocol_reference": "SYNTHETIC-PROTOCOL",
                "responsible_owner": "SYNTHETIC-OWNER", "qualified_reviewer": "SYNTHETIC-REVIEWER",
                "approval_rationale": "Synthetic administrative fixture.",
                "supporting_evidence": "SYNTHETIC-EVIDENCE", "approval_timestamp": "2026-11-08T00:00:00Z",
                "decision_event_id": f"SYNTHETIC-{requirement}", "reassessment_required": "FALSE",
                "training_configuration_sha256": "a" * 64,
            })
            rows.append(row)
        workflow.validate_protocol_rows(rows)
        rows[-1]["protocol_version"] = "SYNTHETIC-v2"
        with self.assertRaisesRegex(workflow.WorkflowError, "one nonblank protocol version"):
            workflow.validate_protocol_rows(rows)

    def test_specialist_recommendation_is_not_owner_approval(self) -> None:
        decision = closure.empty_decision("FEATURE_CONTRACT", "FC-01")
        decision.update({
            "decision_id": "SYNTHETIC-FC-001", "specialist_recommendation_status": "RECOMMENDED",
            "specialist_reviewer": "SYNTHETIC-SPECIALIST", "specialist_role": "SYNTHETIC-ROLE",
            "specialist_rationale": "Synthetic fixture.", "specialist_evidence_reference": "SYNTHETIC-EVIDENCE",
            "specialist_decision_reference": "SYNTHETIC-DECISION",
            "specialist_decision_timestamp": "2026-11-08T00:00:00Z", "evidence_fingerprint": "a" * 64,
        })
        closure.validate_decision(decision, {("FEATURE_CONTRACT", "FC-01"): "a" * 64})
        self.assertEqual(decision["owner_approval_status"], "NOT_RECORDED")

    def test_review_decision_history_survives_regeneration(self) -> None:
        evidence = {("PROVENANCE_ACCESSION", "SYNTHETIC.1"): "a" * 64}
        decision = closure.empty_decision("PROVENANCE_ACCESSION", "SYNTHETIC.1")
        decision.update({
            "decision_id": "SYNTHETIC-DECISION-001", "decision_status": "VERIFIED",
            "reviewer": "SYNTHETIC-REVIEWER", "reviewer_role": "SYNTHETIC-ROLE",
            "rationale": "Synthetic fixture.", "evidence_reference": "SYNTHETIC-EVIDENCE",
            "decision_reference": "SYNTHETIC-REFERENCE", "decision_timestamp": "2026-11-08T00:00:00Z",
            "evidence_fingerprint": "a" * 64,
        })
        first, history = closure.reconcile_decisions([decision], [], evidence)
        second, history2 = closure.reconcile_decisions(first, history, evidence)
        self.assertEqual(first, second)
        self.assertEqual(history, history2)
        self.assertEqual(len(history2), 1)

    def test_changed_evidence_requires_reassessment(self) -> None:
        decision = closure.empty_decision("PROVENANCE_ACCESSION", "SYNTHETIC.1")
        decision.update({
            "decision_id": "SYNTHETIC-DECISION-001", "decision_status": "NEEDS_ADDITIONAL_EVIDENCE",
            "reviewer": "SYNTHETIC-REVIEWER", "reviewer_role": "SYNTHETIC-ROLE",
            "rationale": "Synthetic fixture.", "evidence_reference": "SYNTHETIC-EVIDENCE",
            "decision_reference": "SYNTHETIC-REFERENCE", "decision_timestamp": "2026-11-08T00:00:00Z",
            "evidence_fingerprint": "a" * 64,
        })
        rows, _ = closure.reconcile_decisions(
            [decision], [], {("PROVENANCE_ACCESSION", "SYNTHETIC.1"): "b" * 64}
        )
        self.assertEqual(rows[0]["reassessment_required"], "TRUE")

    def test_authorization_hash_binding_fails_closed(self) -> None:
        row = {field: "SYNTHETIC" for field in workflow.AUTH_FIELDS}
        row.update({
            "authorization_status": "AUTHORIZED", "manifest_sha256": workflow.MANIFEST_SHA256,
            "eligibility_ledger_sha256": "stale", "feature_contract_register_sha256": "stale",
            "approved_protocol_sha256": "stale",
        })
        self.assertFalse(workflow._authorization_current(row))

    def test_custody_is_not_verified_from_appointment_alone(self) -> None:
        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_CUSTODY_") as directory:
            root = Path(directory)
            decisions = root / "custody.csv"
            status = root / "status.json"
            access = root / "access.csv"
            incidents = root / "incidents.csv"
            write_csv(decisions, [{
                **{field: "" for field in workflow.CUSTODY_FIELDS},
                "decision_event_id": "SYNTHETIC-APPOINTMENT", "action": "APPOINTMENT",
                "custodian": "SYNTHETIC-CUSTODIAN", "custodian_role": "SYNTHETIC-ROLE",
                "appointment_accepted": "TRUE", "outcomes_accessed": "FALSE",
            }], workflow.CUSTODY_FIELDS)
            status.write_text(json.dumps({
                "sealed_test_manifest_sha256": "synthetic", "test_outcomes_accessed": False
            }), encoding="utf-8")
            with (
                patch.object(workflow, "CUSTODY_DECISIONS", decisions),
                patch.object(workflow, "CUSTODY_STATUS", status),
                patch.object(workflow, "ACCESS_EVENTS", access),
                patch.object(workflow, "INCIDENTS", incidents),
            ):
                workflow.materialize_custody()
            value = json.loads(status.read_text(encoding="utf-8"))
            self.assertEqual(value["custody_status"], "PROPOSED_NOT_CUSTODY_VERIFIED")
            self.assertEqual(value["owner_authorization"], "NOT_AVAILABLE")

    def test_eligibility_import_does_not_manufacture_specialist_review_completion(self) -> None:
        original_rows = workflow.read_csv(workflow.LEDGER)
        target = original_rows[0]
        accession = target["accession"]
        review_fields = ("taxonomy_review_status", "biosample_review_status", "homology_review_status")
        before = {field: target[field] for field in review_fields}

        eligibility_row = {field: "SYNTHETIC-FIXTURE" for field in workflow.ELIGIBILITY_FIELDS}
        eligibility_row.update({
            "decision_event_id": "SYNTHETIC-ELIGIBILITY-001",
            "previous_decision_event_id": "",
            "accession": accession,
            "final_disposition": "PENDING_REVIEW",
            "reviewer": "SYNTHETIC-REVIEWER",
            "reviewer_role": "SYNTHETIC-ROLE",
            "reviewer_rationale": "Test that eligibility does not complete unrelated reviews.",
            "owner_decision_reference": "SYNTHETIC-OWNER-REFERENCE",
            "decision_timestamp": "2026-11-08T00:00:00Z",
        })

        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_ELIGIBILITY_") as directory:
            root = Path(directory)
            ledger_path = root / "ledger.csv"
            decisions_path = root / "decisions.csv"
            packet_path = root / "eligibility.csv"
            write_csv(ledger_path, original_rows, list(original_rows[0]))
            write_csv(decisions_path, [], closure.DECISION_FIELDS)
            write_csv(packet_path, [eligibility_row], workflow.ELIGIBILITY_FIELDS)

            with (
                patch.object(workflow, "LEDGER", ledger_path),
                patch.object(workflow, "DECISIONS", decisions_path),
                patch.object(workflow, "eligibility_packet", return_value=[{"accession": accession}]),
                patch.object(workflow, "append_import_event"),
            ):
                self.assertEqual(workflow.import_eligibility(packet_path), 1)

            updated = {
                row["accession"]: row
                for row in workflow.read_csv(ledger_path)
            }[accession]
            self.assertEqual({field: updated[field] for field in review_fields}, before)
            self.assertEqual(updated["eligibility_status"], "PENDING")

    def test_no_real_approvals_were_invented(self) -> None:
        self.assertEqual(workflow.read_csv(workflow.DECISIONS, closure.DECISION_FIELDS), [])
        self.assertEqual(workflow.read_csv(workflow.PROTOCOL, workflow.PROTOCOL_FIELDS), [])
        self.assertEqual(workflow.read_csv(workflow.AUTH_DECISIONS, workflow.AUTH_FIELDS), [])
        self.assertEqual(workflow.read_csv(workflow.CUSTODY_DECISIONS, workflow.CUSTODY_FIELDS), [])

    def test_stale_or_rejected_feature_never_closes(self) -> None:
        decision = closure.empty_decision("FEATURE_CONTRACT", "FC-01")
        decision.update({"specialist_recommendation_status": "RECOMMENDED", "owner_approval_status": "APPROVED"})
        self.assertEqual(closure.feature_final_status(decision), "CLOSED_APPROVED")
        decision["reassessment_required"] = "TRUE"
        self.assertEqual(closure.feature_final_status(decision), "REASSESSMENT_REQUIRED")
        decision["reassessment_required"] = "FALSE"
        decision["specialist_recommendation_status"] = "REJECTED"
        self.assertEqual(closure.feature_final_status(decision), "SPECIALIST_REJECTED")

    def test_additional_evidence_request_is_not_completed_metadata(self) -> None:
        import dataset_finalization as finalization
        subject = workflow.read_csv(finalization.METADATA_QUEUE)[0]["requested_accession_version"]
        decision = closure.empty_decision("METADATA_ACCESSION", subject)
        decision.update({"decision_status": "NEEDS_ADDITIONAL_EVIDENCE", "decision_id": "SYNTHETIC-PENDING-EVIDENCE"})
        original_read = finalization.read_csv
        with patch.object(finalization, "read_csv", side_effect=lambda path, *args, **kwargs: [decision] if path == finalization.DECISIONS else original_read(path, *args, **kwargs)):
            summary, _, _ = finalization.build_summary()
        self.assertEqual(summary["metadata_review_workflow"]["completed"], 0)
        self.assertEqual(summary["metadata_review_workflow"]["pending"], 148)

    def test_duplicate_protocol_requirement_is_rejected(self) -> None:
        rows = workflow.protocol_packet()
        with self.assertRaisesRegex(workflow.WorkflowError, "duplicate requirement_id"):
            workflow.validate_protocol_rows(rows + [dict(rows[0])])

    def test_protocol_changes_invalidate_frozen_approval(self) -> None:
        with tempfile.TemporaryDirectory(prefix="SYNTHETIC_PROTOCOL_") as directory:
            root = Path(directory)
            approvals = root / "approvals.csv"
            frozen = root / "frozen.json"
            rows = []
            for requirement in workflow.PROTOCOL_IDS:
                row = {field: "SYNTHETIC" for field in workflow.PROTOCOL_FIELDS}
                row.update({"requirement_id": requirement, "approval_status": "APPROVED", "reassessment_required": "FALSE"})
                rows.append(row)
            write_csv(approvals, rows, workflow.PROTOCOL_FIELDS)
            package = {"status": "FROZEN_APPROVED", "manifest_sha256": workflow.MANIFEST_SHA256, "requirements": rows}
            package["package_sha256"] = workflow.row_hash(package)
            workflow.write_json(frozen, package)
            with patch.object(workflow, "PROTOCOL", approvals), patch.object(workflow, "FROZEN_PROTOCOL", frozen):
                self.assertTrue(workflow.protocol_package_current())
                rows[0]["supporting_evidence"] = "SYNTHETIC-CHANGED"
                write_csv(approvals, rows, workflow.PROTOCOL_FIELDS)
                self.assertFalse(workflow.protocol_package_current())



if __name__ == "__main__":
    unittest.main(verbosity=2)
