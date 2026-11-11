"""Atomic report persistence and human-readable rendering."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .contracts import validate_analysis_report


def render_markdown(report: dict[str, Any]) -> str:
    validate_analysis_report(report)
    model = report["model"]
    ckks = report["ckks"]
    pda = report["pda"]
    if model["status"] == "NOT_RUN":
        scoring_lines = [
            "- Model channel: `NO_RESULT` (not run; this is never a negative result)",
            f"- Calibration: `{model['calibration_status']}`",
            f"- Uncertainty: `{model['uncertainty_status']}`",
            f"- CKKS status: `{ckks['status']}`",
        ]
    else:
        scoring_lines = [
            f"- Model release: `{model['release_id']}`",
            f"- Raw probability: `{model['raw_probability']}`",
            f"- Threshold decision: `{model['threshold_decision']}`",
            f"- Calibration: `{model['calibration_status']}`",
            f"- Uncertainty: `{model['uncertainty_status']}`",
            f"- CKKS status: `{ckks['status']}`",
            f"- CKKS prediction agreement: `{ckks['prediction_agreement']}`",
        ]
    lines = [
        "# HelixGuard bacterial research analysis",
        "",
        f"- Analysis ID: `{report['analysis_id']}`",
        f"- Record: `{report['record']['record_id']}`",
        f"- Route: `{report['route']['status']}`",
        f"- Disposition: `{report['disposition']}`",
        f"- Human review required: **{str(report['requires_review']).lower()}**",
        "",
        "## Neural and encrypted scoring",
        "",
        *scoring_lines,
        "",
        "## Biological evidence and formal verification",
        "",
        f"- Evidence status: `{report['evidence']['status']}`",
        f"- Evidence events: `{len(report['evidence']['events'])}`",
        f"- PDA status: `{pda['status']}`",
        f"- PDA rule: `{pda['rule_id']}`",
        f"- Trace steps: `{len(pda['trace'])}`",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {item}" for item in report["limitations"])
    lines.extend(["", "This output is a research screening artifact, not a clinical diagnosis.", ""])
    return "\n".join(lines)


def persist_report(report: dict[str, Any], output: Path) -> dict[str, str]:
    """Persist only the report formats; raw FASTA is never written here."""
    validate_analysis_report(report)
    output.mkdir(parents=True, exist_ok=True)
    json_bytes = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    markdown_bytes = render_markdown(report).encode("utf-8")
    hashes: dict[str, str] = {}
    for name, payload in (("report.json", json_bytes), ("report.md", markdown_bytes)):
        target = output / name
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(payload)
        os.replace(temporary, target)
        hashes[name] = hashlib.sha256(payload).hexdigest()
    return hashes
