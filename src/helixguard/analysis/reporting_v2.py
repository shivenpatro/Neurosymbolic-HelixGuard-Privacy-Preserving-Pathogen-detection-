"""Atomic persistence and Markdown rendering for v2 reports (v1 reporting is untouched)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .contracts_v2 import NO_RESULT_VERDICT, validate_analysis_report_v2

VERDICT_TEXT = {
    "PATHOGEN_CAPACITY_LIKELY": "LIKELY",
    "PATHOGEN_CAPACITY_UNLIKELY": "UNLIKELY",
    "PATHOGEN_CAPACITY_UNCERTAIN": "UNCERTAIN",
}
RIBBON = "Research screening, not a diagnosis; expert review advised."


def familiarity_warning(band: str) -> str | None:
    if band == "UNFAMILIAR":
        return ("Warning: this genome has almost no close relative among the training genomes. "
                "Generalisation is limited and has not been independently validated; expert review is required.")
    if band == "DISTANT":
        return ("Warning: this genome is only distantly related to the training genomes. "
                "Development discrimination was lower in this band; individual accuracy is not guaranteed.")
    return None


def render_markdown_v2(report: dict[str, Any]) -> str:
    validate_analysis_report_v2(report)
    verdict = report["verdict"]
    lines = [f"> {RIBBON}", ""]
    if verdict == NO_RESULT_VERDICT:
        guard = report["input_guard"]
        lines += ["# Pathogen capacity: NO RESULT", "",
                  f"**Input not supported:** {guard['reason']}.",
                  "No model was run and no score exists. This is never a negative result.", ""]
    else:
        model, confidence, familiarity = report["model"], report["confidence"], report["familiarity"]
        lines += [f"# Pathogen capacity: {VERDICT_TEXT[verdict]}", "",
                  f"Calibrated probability: **{model['calibrated_probability']:.3f}** "
                  f"(operating threshold {model['operating_threshold']:.2f})", "",
                  f"- Confidence tier: **{confidence['tier']}** (exploratory policy): {confidence['reason']}",
                  f"- Familiarity: **{familiarity['band']}**, nearest training genome containment "
                  f"{familiarity['nearest_training_containment']:.4f}"
                  + (f", genus {familiarity['nearest_training_genus']}" if familiarity["nearest_training_genus"] else ""), ""]
        warning = familiarity_warning(familiarity["band"])
        if warning:
            lines += [f"**{warning}**", ""]
    lines += [
        "## Record", "",
        f"- Analysis ID: `{report['analysis_id']}`",
        f"- Record: `{report['record']['record_id']}` ({report['record']['total_bases']:,} bases, "
        f"{report['record']['contigs']} contigs, host context: {report['record']['host_context']})",
        f"- Route: `{report['route']['status']}`",
        f"- Input guard: `{report['input_guard']['status']}`", "",
        "## Model", "",
    ]
    if verdict == NO_RESULT_VERDICT:
        lines.append("- Model channel: `NO_RESULT` (not run)")
    else:
        model, unc, feat = report["model"], report["uncertainty"], report["features"]
        lines += [
            f"- Raw logit / probability: `{model['raw_logit']:.4f}` / `{model['raw_probability']:.4f}`",
            f"- Calibrated probability ({model['calibrator_method']}): `{model['calibrated_probability']:.4f}`",
            f"- Head-bootstrap disagreement ({unc['heads_used']} heads): std `{unc['std']:.4f}`, "
            f"5-95% interval `[{unc['interval_5_95'][0]:.3f}, {unc['interval_5_95'][1]:.3f}]`, "
            f"vote agreement `{unc['vote_agreement']:.2f}`",
            f"- Encoder `{feat['encoder_revision']}` with adapter `{feat['adapter_sha256'][:12]}`, "
            f"{feat['windows_used']} windows, mean pooling, {feat['precision']} on {feat['device']}",
        ]
    lines += ["", "## Privacy (CKKS)", ""]
    if verdict == NO_RESULT_VERDICT:
        lines.append("- Not run")
    else:
        ckks = report["ckks"]
        timings = ", ".join(f"{key} {value:.0f} ms" for key, value in ckks["timings_ms"].items())
        lines += [
            f"- {ckks['head_count']}-head bundle `{ckks['bundle_version']}`, parameters `{ckks['parameter_id']}`",
            f"- Max absolute logit error vs benchmark plaintext (`{ckks['fidelity_receipt_label']}`): "
            f"`{ckks['max_abs_logit_error']:.2e}`; raw-logit sign agreement at zero: `{ckks['decision_agreement']}`",
            f"- Server secret key present: `{ckks['server_secret_key_present']}`; server decryption attempt: "
            f"`{ckks['server_decryption_attempt']}`",
            f"- Timings: {timings}",
            "- The reported result comes from the decrypted logits, not from a plaintext score.",
        ]
    pda = report["pda"]
    lines += ["", "## Biological evidence and formal verification", "",
              f"- Evidence status: `{report['evidence']['status']}` ({len(report['evidence']['events'])} events)",
              f"- PDA status: `{pda['status']}` (rule `{pda['rule_id']}`, {len(pda['trace'])} trace steps)",
              f"- Disposition: `{report['disposition']}`",
              f"- Human review required: **{str(report['requires_review']).lower()}**",
              "", "## Limitations", ""]
    lines += [f"- {item}" for item in report["limitations"]]
    lines += ["", f"_{RIBBON}_", ""]
    return "\n".join(lines)


def persist_report_v2(report: dict[str, Any], output: Path) -> dict[str, str]:
    """Persist only the report formats; raw FASTA is never written here."""
    validate_analysis_report_v2(report)
    output.mkdir(parents=True, exist_ok=True)
    payloads = (("report.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")),
                ("report.md", render_markdown_v2(report).encode("utf-8")))
    hashes: dict[str, str] = {}
    for name, payload in payloads:
        target = output / name
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(payload)
        os.replace(temporary, target)
        hashes[name] = hashlib.sha256(payload).hexdigest()
    return hashes
