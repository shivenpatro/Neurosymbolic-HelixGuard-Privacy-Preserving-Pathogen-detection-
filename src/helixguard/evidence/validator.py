"""Fail-closed orchestration for evidence record and rule validation."""

from __future__ import annotations

from dataclasses import dataclass

from .models import ReviewContext, RuleFinding
from .rules import evaluate_rules, finding
from .schema import FindingCategory, RULE_CATALOGUE_VERSION


@dataclass(frozen=True)
class ValidationResult:
    subject_reference: str
    rule_version: str
    categories: tuple[str, ...]
    findings: tuple[RuleFinding, ...]
    consistent: bool

    def to_dict(self) -> dict:
        return {
            "subject_reference": self.subject_reference,
            "rule_version": self.rule_version,
            "categories": list(self.categories),
            "consistent": self.consistent,
            "findings": [item.to_dict() for item in self.findings],
        }


class EvidenceValidator:
    """Validate typed evidence and administrative consistency without inference."""

    def validate(self, context: ReviewContext) -> ValidationResult:
        findings: list[RuleFinding] = []
        for record in context.evidence_records:
            try:
                record.validate()
            except ValueError as exc:
                findings.append(finding(
                    "ADM-000",
                    FindingCategory.INCOMPLETE,
                    str(exc),
                    record.evidence_id or "MISSING:evidence_id",
                    "Correct the typed evidence record before administrative review.",
                ))
        findings.extend(evaluate_rules(context))
        if not findings:
            findings.append(finding(
                "ADM-011",
                FindingCategory.CONSISTENT,
                "The supplied administrative evidence is internally consistent for its stated scope.",
                context.approval_reference or context.subject_reference,
                "No administrative consistency action is outstanding.",
            ))
        categories = tuple(sorted({item.category.value for item in findings}))
        consistent = categories == (FindingCategory.CONSISTENT.value,)
        return ValidationResult(
            subject_reference=context.subject_reference,
            rule_version=RULE_CATALOGUE_VERSION,
            categories=categories,
            findings=tuple(findings),
            consistent=consistent,
        )

