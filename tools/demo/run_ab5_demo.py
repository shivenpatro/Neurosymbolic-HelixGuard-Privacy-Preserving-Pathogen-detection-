#!/usr/bin/env python3
"""Generate the AB5 cholera-toxin evidence-only demonstration report (``helixguard demo --case ab5``).

No neural score exists for N16961 here, so the model/CKKS channels are ``NOT_RUN``
(reported as NO_RESULT).  The separate review-3 suite receipt is intentionally not
modified: this case is additive and writes only ``outputs/review3_demos/ab5``.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis.pipeline import (  # noqa: E402
    EVIDENCE_ONLY_CLAIM,
    _input_hash,
    build_evidence_only_report,
)
from helixguard.analysis.reporting import persist_report  # noqa: E402
from helixguard.biological import BiologicalRulePack, parse_fasta  # noqa: E402


ACCESSION = "GCF_000006745.1"
EVENTS = ROOT / f"data/evidence/bundles/{ACCESSION}_ab5_ctxab_events_v1.json"
RECEIPT = ROOT / f"data/evidence/bundles/{ACCESSION}_ab5_ctxab_receipt_v1.json"
RULE = ROOT / "configs/evidence/ab5_ctxab_vibrio_cholerae_N16961_research_v1.json"
FASTA_MEMBER = "ncbi_dataset/data/GCF_000006745.1/GCF_000006745.1_ASM674v1_genomic.fna"
FASTA = ROOT / f"data/evidence/source_packages/{ACCESSION}_annotation" / FASTA_MEMBER
OUTPUT = ROOT / "outputs/review3_demos/ab5"


def load_object(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    for path in (EVENTS, RECEIPT, RULE, FASTA):
        if not path.is_file():
            raise FileNotFoundError(path)
    receipt = load_object(RECEIPT)
    expected_fasta_sha = receipt["retrieval_provenance"]["pinned_zip_member_sha256"][FASTA_MEMBER]
    fasta_bytes = FASTA.read_bytes()
    if hashlib.sha256(fasta_bytes).hexdigest() != expected_fasta_sha:
        raise ValueError("genome FASTA does not match the pinned source package member hash")
    records = parse_fasta(fasta_bytes.decode("ascii"))
    record = {
        "record_id": f"ab5-{ACCESSION}-cholera-toxin-evidence-demo",
        "input_sha256": _input_hash(records),
        "contigs": len(records),
        "bases": sum(len(item.sequence) for item in records),
        "host_context": "reference-genome annotation research screen; no host or clinical context",
        "accession": ACCESSION,
        "taxon_id": str(receipt["tax_id"]),
        "taxon_name": receipt["organism"],
        "isolate_or_strain": "N16961",
    }
    events = load_object(EVENTS)
    rule = BiologicalRulePack.from_dict(load_object(RULE))
    manifest_id = hashlib.sha256(RECEIPT.read_bytes()).hexdigest()
    report = build_evidence_only_report(
        record=record, events=events, rule_pack=rule, source_manifest_id=manifest_id,
        scenario_note=(
            "Single pinned reference genome (Vibrio cholerae O1 biovar El Tor str. N16961, "
            "NCBI PGAP release GCF_000006745.1-RS_2024_08_23); integration demonstration only, "
            "not generalization evidence. N16961 is not a PathogenFinder2 database record "
            "(accession/name search, zero hits); no similarity audit was performed"
        ),
        analysis_id=f"review3-ab5-{ACCESSION}-v1",
    )
    hashes = persist_report(report, OUTPUT)
    pda = report["pda"]
    channels = {
        "schema_version": "helixguard-ab5-evidence-only-channels-v1",
        "record": {"accession": ACCESSION, "strain": "N16961"},
        "neural_channel": {"status": "NO_RESULT", "score": None,
                           "reason": "no neural score is available for this assembly in this demonstration; "
                                     "NO_RESULT is never a negative result"},
        "privacy_channel": {"status": "NOT_RUN", "reason": "there is no model score to encrypt"},
        "biological_evidence_channel": {
            "status": report["evidence"]["status"],
            "assembly_accession": ACCESSION,
            "annotation_release": receipt["annotation_release"],
            "source_package_sha256": receipt["source_package_sha256"],
            "selected_feature_count": len(receipt["selected_features"]),
            "claim": EVIDENCE_ONLY_CLAIM,
            "not_a_label": True,
        },
        "formal_verifier_channel": {
            "variant": "FULL_PDA", "status": pda["status"], "rule_id": pda["rule_id"],
            "rule_version": pda["rule_pack_version"],
            "comparator_statuses": {name: value["status"] for name, value in pda["comparators"].items()},
        },
        "disposition": report["disposition"],
        "automatic_clinical_decision": False,
        "claim_boundary": (
            "Research demonstration of source-supported cholera-toxin annotation evidence. It is not a "
            "clinical diagnosis, not automatic pathogen proof, and annotation presence is not a pathogen label."
        ),
        "report_hashes": hashes,
    }
    (OUTPUT / "channels.json").write_text(json.dumps(channels, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(channels, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
