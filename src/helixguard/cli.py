"""Reference command-line interface for the local HelixGuard prototype."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from helixguard.analysis import BacterialAnalysisPipeline, validate_analysis_report
from helixguard.analysis.pipeline import FrozenDNABERTEncoder
from helixguard.analysis.reporting import persist_report
from helixguard.analysis.scoring import FittedCKKSScorer


def _object(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _v2_pipeline():
    """Factory for the v2 pipeline (imported lazily so v1 never loads v2 dependencies)."""
    from helixguard.analysis.pipeline_v2 import V2AnalysisPipeline
    return V2AnalysisPipeline()


def _analyze(args: argparse.Namespace) -> int:
    metadata = _object(args.metadata)
    request = {
        "schema_version": "helixguard-analysis-request-v1",
        "record_id": metadata.pop("record_id"),
        "domain": metadata.pop("domain", "bacteria"),
        "molecule_type": metadata.pop("molecule_type", "DNA"),
        "host_context": metadata.pop("host_context"),
        "fasta_text": args.fasta.read_text(encoding="ascii"),
        **metadata,
    }
    if args.gff:
        request["pgap_gff3"] = args.gff.read_text(encoding="utf-8")
    if args.amrfinder:
        request["amrfinder_tsv"] = args.amrfinder.read_text(encoding="utf-8-sig")
    if args.release == "v2":
        from helixguard.analysis.reporting_v2 import persist_report_v2
        report = _v2_pipeline().analyze(request)
        hashes = persist_report_v2(report, args.out)
        print(json.dumps({"status": "PASS", "release": "v2", "analysis_id": report["analysis_id"],
                          "verdict": report["verdict"],
                          "confidence_tier": (report["confidence"] or {}).get("tier"),
                          "output": str(args.out), "report_hashes": hashes}, indent=2))
        return 0
    pipeline = BacterialAnalysisPipeline(FrozenDNABERTEncoder(), FittedCKKSScorer())
    report = pipeline.analyze(request)
    hashes = persist_report(report, args.out)
    print(json.dumps({"status": "PASS", "analysis_id": report["analysis_id"],
                      "output": str(args.out), "report_hashes": hashes}, indent=2))
    return 0


def _verify(args: argparse.Namespace) -> int:
    report = _object(args.report)
    if report.get("schema_version") == "helixguard-analysis-report-v2":
        from helixguard.analysis.contracts_v2 import validate_analysis_report_v2
        validate_analysis_report_v2(report)
    else:
        validate_analysis_report(report)
    print(json.dumps({"status": "PASS", "schema_version": report["schema_version"],
                      "analysis_id": report["analysis_id"]}, indent=2))
    return 0


def _demo(args: argparse.Namespace) -> int:
    if args.release == "v2":
        raise ValueError("no v2 demonstration artifacts are generated; use: helixguard analyze --release v2")
    report = Path("outputs/review3_demos") / args.case / "report.json"
    if not report.is_file():
        raise ValueError(f"demo artifact is not generated: {report}")
    validate_analysis_report(_object(report))
    print(json.dumps({"status": "PASS", "case": args.case, "report": str(report)}, indent=2))
    return 0


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="helixguard", description="HelixGuard bacterial research prototype")
    commands = result.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="Analyze a bacterial FASTA with frozen v1")
    analyze.add_argument("--fasta", type=Path, required=True)
    analyze.add_argument("--metadata", type=Path, required=True)
    analyze.add_argument("--gff", type=Path)
    analyze.add_argument("--amrfinder", type=Path)
    analyze.add_argument("--out", type=Path, required=True)
    analyze.add_argument("--release", choices=("v1", "v2"), default="v1", help="Model release (default: v1)")
    analyze.set_defaults(function=_analyze)
    verify = commands.add_parser("verify-report", help="Validate a strict v1 or v2 report")
    verify.add_argument("report", type=Path)
    verify.set_defaults(function=_verify)
    demo = commands.add_parser("demo", help="Validate a generated Review 3 demonstration")
    demo.add_argument("--case", choices=("supported", "conflict", "incomplete", "ckks", "ab5"), required=True)
    demo.add_argument("--release", choices=("v1", "v2"), default="v1", help="Model release (default: v1)")
    demo.set_defaults(function=_demo)
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "analyze" and args.gff and args.amrfinder:
            raise ValueError("--gff and --amrfinder are mutually exclusive")
        return int(args.function(args))
    except (OSError, UnicodeError, KeyError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
