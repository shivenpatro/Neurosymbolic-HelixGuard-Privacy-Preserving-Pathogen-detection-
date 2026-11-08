"""Named, versioned administrative consistency rules."""

from __future__ import annotations

from collections import Counter

from .models import ReviewContext, RuleFinding
from .schema import FindingCategory, RULE_CATALOGUE_VERSION, ReviewState


def finding(
    rule_id: str,
    category: FindingCategory,
    condition: str,
    evidence_reference: str,
    outstanding_action: str,
) -> RuleFinding:
    return RuleFinding(
        rule_id=rule_id,
        rule_version=RULE_CATALOGUE_VERSION,
        category=category,
        condition=condition,
        evidence_reference=evidence_reference,
        outstanding_action=outstanding_action,
    )


def evaluate_rules(context: ReviewContext) -> list[RuleFinding]:
    findings: list[RuleFinding] = []

    if context.data_classification == "DEMONSTRATION DATA":
        if not context.subject_reference.startswith("DEMO-"):
            findings.append(finding(
                "ADM-001", FindingCategory.CONFLICTING_EVIDENCE,
                "A demonstration record does not use the required DEMO- subject prefix.",
                context.subject_reference,
                "Correct the synthetic fixture identity before use.",
            ))
    elif context.subject_reference.startswith("DEMO-"):
        findings.append(finding(
            "ADM-001", FindingCategory.CONFLICTING_EVIDENCE,
            "A DEMO- subject is not labelled DEMONSTRATION DATA.",
            context.subject_reference,
            "Apply the mandatory demonstration-data classification.",
        ))

    if context.eligibility_status == "QUARANTINED" or context.current_state == ReviewState.QUARANTINED:
        findings.append(finding(
            "ADM-002", FindingCategory.QUARANTINED,
            "The record is quarantined and cannot be represented as eligible or approved.",
            context.approval_reference or context.subject_reference,
            "Retain quarantine until a separately documented review decision exists.",
        ))
        if context.current_state == ReviewState.APPROVED_FOR_STATED_SCOPE:
            findings.append(finding(
                "ADM-002", FindingCategory.CONFLICTING_EVIDENCE,
                "Quarantine conflicts with the approved administrative state.",
                context.approval_reference or context.subject_reference,
                "Return the record to explicit review; do not infer eligibility.",
            ))

    if context.acquisition_status == "ACQUIRED" and not context.acquisition_receipt_reference:
        findings.append(finding(
            "ADM-003", FindingCategory.INCOMPLETE,
            "Acquisition is marked ACQUIRED but no acquisition receipt is referenced.",
            "MISSING:acquisition_receipt_reference",
            "Attach the documented acquisition receipt or correct the acquisition status.",
        ))

    if context.provenance_status == "VERIFIED" and not context.provenance_approval_reference:
        findings.append(finding(
            "ADM-004", FindingCategory.APPROVAL_MISSING,
            "Provenance is marked VERIFIED without a provenance approval reference.",
            "MISSING:provenance_approval_reference",
            "Record the explicit provenance decision evidence and reviewer.",
        ))

    if context.provenance_status == "NOT_VERIFIED":
        findings.append(finding(
            "ADM-004A", FindingCategory.INCOMPLETE,
            "Provenance has not been verified.",
            context.provenance_approval_reference or "MISSING:provenance_approval_reference",
            "Obtain and record the required provenance evidence and explicit review decision.",
        ))

    if context.provenance_status == "REVIEW_REQUIRED" and context.current_state not in {
        ReviewState.REVIEW_REQUIRED, ReviewState.QUARANTINED
    }:
        findings.append(finding(
            "ADM-005", FindingCategory.REVIEW_REQUIRED,
            "Provenance requires review but the current state does not expose that requirement.",
            context.provenance_approval_reference or context.subject_reference,
            "Move the administrative record to REVIEW_REQUIRED or QUARANTINED through an explicit transition.",
        ))

    if context.current_state == ReviewState.APPROVED_FOR_STATED_SCOPE:
        if not context.approval_reference or not context.reviewer_reference:
            findings.append(finding(
                "ADM-006", FindingCategory.APPROVAL_MISSING,
                "Approved state lacks an approval reference or reviewer identity.",
                context.approval_reference or "MISSING:approval_reference",
                "Record both explicit decision evidence and reviewer identity.",
            ))

    if context.current_state == ReviewState.APPROVAL_PENDING and not context.approval_reference:
        findings.append(finding(
            "ADM-006A", FindingCategory.APPROVAL_MISSING,
            "The review is awaiting an explicit approval decision.",
            "MISSING:approval_reference",
            "Record the authorized decision and reviewer; do not auto-approve.",
        ))

    unresolved = sorted(
        name for name, value in context.governance_fields.items()
        if value in {"NOT_ASSESSED", "PENDING", "REVIEW_REQUIRED", "OPEN", ""}
    )
    if unresolved and context.current_state == ReviewState.APPROVED_FOR_STATED_SCOPE:
        findings.append(finding(
            "ADM-007", FindingCategory.INCOMPLETE,
            f"Approved state has unresolved governance fields: {', '.join(unresolved)}.",
            "governance_fields",
            "Complete or explicitly disposition every required governance field.",
        ))

    statuses_by_type: dict[str, set[str]] = {}
    for record in context.evidence_records:
        statuses_by_type.setdefault(record.evidence_type.value, set()).add(record.evidence_status.value)
    conflicts = sorted(kind for kind, statuses in statuses_by_type.items() if "CONFLICTING" in statuses or (
        "APPROVED" in statuses and ({"REJECTED", "REVIEW_REQUIRED"} & statuses)
    ))
    if conflicts:
        findings.append(finding(
            "ADM-008", FindingCategory.CONFLICTING_EVIDENCE,
            f"Conflicting evidence statuses exist for: {', '.join(conflicts)}.",
            ",".join(conflicts),
            "Resolve the conflict through a traceable human review decision.",
        ))

    if context.model_output_status in {"MISSING", "UNAVAILABLE", "NOT_RUN"}:
        if context.interpreted_result != "NO_RESULT":
            findings.append(finding(
                "ADM-009", FindingCategory.CONFLICTING_EVIDENCE,
                "Unavailable model output was interpreted as a result.",
                f"model_output_status={context.model_output_status}",
                "Represent the outcome as NO_RESULT; never default to a negative prediction.",
            ))
        else:
            findings.append(finding(
                "ADM-009", FindingCategory.INCOMPLETE,
                "No model output exists; the only permitted interpretation is NO_RESULT.",
                f"model_output_status={context.model_output_status}",
                "Keep result unavailable until separately authorized inference evidence exists.",
            ))

    evidence_ids = [record.evidence_id for record in context.evidence_records]
    duplicates = sorted(key for key, count in Counter(evidence_ids).items() if count > 1)
    if duplicates:
        findings.append(finding(
            "ADM-010", FindingCategory.CONFLICTING_EVIDENCE,
            f"Duplicate evidence identifiers exist: {', '.join(duplicates)}.",
            ",".join(duplicates),
            "Assign unique evidence identifiers without overwriting history.",
        ))

    return findings

