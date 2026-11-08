"""Read-only integration with Phase 3E metadata governance registers."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path


class GovernanceIntegrationError(ValueError):
    """Raised when Phase 3E evidence differs from its recorded invariants."""


EXPECTED = {
    "proposed": 1000,
    "acquired": 20,
    "outstanding": 980,
    "provenance_not_verified": 999,
    "provenance_review_required": 1,
    "eligible": 0,
    "not_assessed": 980,
    "pending": 19,
    "quarantined": 1,
}
QUARANTINED_ACCESSION = "GCF_000176475.1"


def _rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise GovernanceIntegrationError(f"missing governance register: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if any(None in row for row in rows):
        raise GovernanceIntegrationError(f"malformed governance register: {path}")
    return rows


def governance_summary(root: Path) -> dict:
    ledger = _rows(root / "data/governance/eligibility_ledger.csv")
    acquisition = _rows(root / "data/governance/acquisition_register.csv")
    readiness_path = root / "data/reports/pretraining_readiness_closure.json"
    if not readiness_path.is_file():
        raise GovernanceIntegrationError(f"missing readiness summary: {readiness_path}")
    readiness = json.loads(readiness_path.read_text(encoding="utf-8"))

    acquisition_counts = Counter(row["acquisition_status"] for row in acquisition)
    provenance_counts = Counter(row["provenance_status"] for row in ledger)
    eligibility_counts = Counter(row["eligibility_status"] for row in ledger)
    counts = {
        "proposed": len(ledger),
        "acquired": acquisition_counts["ACQUIRED"],
        "outstanding": acquisition_counts["NOT_ACQUIRED"],
        "provenance_not_verified": provenance_counts["NOT_VERIFIED"],
        "provenance_review_required": provenance_counts["REVIEW_REQUIRED"],
        "eligible": eligibility_counts["ELIGIBLE"],
        "not_assessed": eligibility_counts["NOT_ASSESSED"],
        "pending": eligibility_counts["PENDING"],
        "quarantined": eligibility_counts["QUARANTINED"],
    }
    if counts != EXPECTED:
        raise GovernanceIntegrationError(f"Phase 3E status counts changed: {counts}")
    quarantined = [row for row in ledger if row["eligibility_status"] == "QUARANTINED"]
    if len(quarantined) != 1 or quarantined[0]["accession"] != QUARANTINED_ACCESSION:
        raise GovernanceIntegrationError("the recorded quarantined accession changed")
    if readiness.get("classifier_status") != "CLASSIFIER_NOT_TRAINED":
        raise GovernanceIntegrationError("classifier status is not CLASSIFIER_NOT_TRAINED")
    if readiness.get("pretraining_outcome") != "PRETRAINING_READINESS_BLOCKED":
        raise GovernanceIntegrationError("pre-training readiness outcome changed unexpectedly")
    return {
        "schema_version": "helixguard-evidence-governance-summary-v1",
        "source": "PRETRAINING_METADATA_CLOSURE",
        "overall_readiness": readiness.get("overall_readiness"),
        "classifier_status": readiness.get("classifier_status"),
        "counts": counts,
        "quarantined_accession": QUARANTINED_ACCESSION,
        "quarantine_preserved": True,
        "biological_validation_claimed": False,
        "model_output_status": "NOT_RUN",
        "result": "BIOLOGICAL_RESULT_NO_RESULT",
    }

