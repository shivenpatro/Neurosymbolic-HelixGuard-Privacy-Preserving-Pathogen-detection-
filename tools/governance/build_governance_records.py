"""Build deterministic Phase 3E metadata-only governance registers.

This utility reads only CSV metadata and documented receipts. It never reads
genome directories, FASTA content, model artifacts, or sealed-test outcomes.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
PILOT = ROOT / "data/manifests/bacterial_pilot20_manifest.csv"
PROVENANCE = ROOT / "data/manifests/bacterial_pilot20_provenance_review_v3.csv"
RETRIEVAL = ROOT / "data/manifests/bacterial_pilot20_retrieval_receipt.csv"
OUTPUT_DIR = ROOT / "data/governance"

EXPECTED_HASHES = {
    MANIFEST: "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a",
    PILOT: "83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f",
    PROVENANCE: "51e5f5d81a92b4b757e0eb40b23412fcecad2c35003837ff48eb6879ff8056b3",
    RETRIEVAL: "cd94945d61788c4088c6071dccd7f214faf0f1e961b01c5dd3b4261efe872a39",
}

LEDGER_VERSION = "helixguard-eligibility-ledger-v1"
REGISTER_VERSION = "helixguard-governance-register-v1"
FEATURE_VERSION = "helixguard-feature-contract-closure-v1-open"
QUARANTINED_ACCESSION = "GCF_000176475.1"

LEDGER_FIELDS = [
    "accession", "source_label", "mapped_project_label", "original_partition",
    "proposed_split", "acquisition_status", "acquisition_receipt_id",
    "provenance_status", "provenance_evidence_reference",
    "source_terms_review_status", "taxonomy_review_status",
    "biosample_review_status", "homology_review_status",
    "feature_contract_version", "eligibility_status",
    "exclusion_or_quarantine_reason", "reviewer", "approval_reference",
    "decision_timestamp", "required_approval", "manifest_sha256", "ledger_version",
]

ACQUISITION_FIELDS = [
    "receipt_id", "accession", "proposed_split", "original_partition",
    "acquisition_status", "source_provider", "source_reference",
    "source_release_version", "retrieval_timestamp", "artifact_identifier",
    "evidence_reference", "source_terms_review_status", "reviewer",
    "verification_status", "notes", "register_version",
]

PROVENANCE_FIELDS = [
    "receipt_id", "accession", "source_provider", "source_reference",
    "source_release_version", "retrieval_timestamp",
    "source_terms_review_status", "assembly_metadata_reference",
    "original_artifact_identifier", "evidence_reference", "reviewer",
    "verification_status", "notes", "unresolved_issues", "receipt_version",
]

LEAKAGE_FIELDS = [
    "risk_id", "left_split", "right_split", "left_source_partitions",
    "right_source_partitions", "taxonomy_id", "taxonomy_overlap_status",
    "biosample_relationship_status", "assembly_group_relationship_status",
    "homology_assessment_status", "evidence_reference",
    "independence_claim_permitted", "reviewer_decision", "reviewer",
    "decision_reference", "register_version",
]

FEATURE_FIELDS = [
    "requirement_id", "topic", "closure_status", "owner_approved_principle",
    "specialist_review_status", "owner_approval_status",
    "blocks_biological_execution", "evidence_reference",
    "required_next_evidence", "register_version",
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames is not None, f"missing CSV header: {path}")
        rows = list(reader)
    for row in rows:
        extra_fields = row.pop(None, None)
        if extra_fields:
            require(
                path == PROVENANCE and row.get("provenance_note") is not None,
                f"malformed CSV row: {path}",
            )
            # Historical v3 rows 2-20 left two commas in provenance_note
            # unquoted. Rejoin every parsed fragment so no note text is lost;
            # preserve the source file unchanged.
            row["provenance_note"] = ",".join([row["provenance_note"], *extra_fields])
    return rows


def csv_bytes(rows: list[dict[str, str]], fields: list[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def evidence_anchor(path: str, accession: str) -> str:
    return f"{path}#accession={accession}"


def receipt_id(prefix: str, accession: str) -> str:
    return f"{prefix}-{accession.replace('.', '_')}"


def load_inputs() -> tuple[list[dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    for path, expected in EXPECTED_HASHES.items():
        require(path.is_file(), f"required metadata file missing: {path.relative_to(ROOT)}")
        require(sha256(path) == expected, f"metadata checksum mismatch: {path.relative_to(ROOT)}")

    manifest = read_csv(MANIFEST)
    pilot = read_csv(PILOT)
    provenance = read_csv(PROVENANCE)
    retrieval = read_csv(RETRIEVAL)

    require(len(manifest) == 1000, "proposed manifest must contain exactly 1,000 records")
    require(len(pilot) == 20, "pilot manifest must contain exactly 20 records")
    require(len(provenance) == 20, "provenance review must contain exactly 20 records")
    require(len(retrieval) == 20, "retrieval receipt must contain exactly 20 records")

    accessions = [row["refseq_accession_version"] for row in manifest]
    require(len(set(accessions)) == len(accessions), "duplicate accession in proposed manifest")
    pilot_accessions = {row["refseq_accession_version"] for row in pilot}
    require(pilot_accessions <= set(accessions), "pilot accession absent from proposed manifest")

    provenance_by_accession = {row["accession"]: row for row in provenance}
    retrieval_by_accession = {row["accession"]: row for row in retrieval}
    require(set(provenance_by_accession) == pilot_accessions, "provenance/pilot accession mismatch")
    require(set(retrieval_by_accession) == pilot_accessions, "retrieval/pilot accession mismatch")
    require(sum(row["provenance_flag"] == "NOT_VERIFIED" for row in provenance) == 19,
            "expected 19 NOT_VERIFIED pilot provenance rows")
    require(sum(row["provenance_flag"] == "REVIEW_REQUIRED" for row in provenance) == 1,
            "expected one REVIEW_REQUIRED pilot provenance row")
    require(provenance_by_accession[QUARANTINED_ACCESSION]["provenance_flag"] == "REVIEW_REQUIRED",
            "quarantined accession must remain REVIEW_REQUIRED")
    require(all(row["retrieval_status"] == "SUCCESS" for row in retrieval),
            "expected all pilot retrieval receipts to record SUCCESS")

    pilot_by_accession = {row["refseq_accession_version"]: row for row in pilot}
    return manifest, pilot_by_accession, provenance_by_accession, retrieval_by_accession


def build_acquisition_register(
    manifest: list[dict[str, str]],
    retrieval_by_accession: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for source in manifest:
        accession = source["refseq_accession_version"]
        retrieval = retrieval_by_accession.get(accession)
        if retrieval:
            row = {
                "receipt_id": receipt_id("ACQ-P3C", accession),
                "accession": accession,
                "proposed_split": source["proposed_split"],
                "original_partition": source["original_partition"],
                "acquisition_status": "ACQUIRED",
                "source_provider": "NCBI_REFSEQ",
                "source_reference": retrieval["fna_gz_url"],
                "source_release_version": accession,
                "retrieval_timestamp": retrieval["retrieval_timestamp_utc"],
                "artifact_identifier": retrieval["fna_gz_filename"],
                "evidence_reference": evidence_anchor(
                    "data/manifests/bacterial_pilot20_retrieval_receipt.csv", accession
                ),
                "source_terms_review_status": "NOT_REVIEWED",
                "reviewer": "",
                "verification_status": "EVIDENCE_RECORDED",
                "notes": "Existing Phase 3C metadata receipt; archive content was not accessed in Phase 3E.",
                "register_version": REGISTER_VERSION,
            }
        else:
            row = {
                "receipt_id": receipt_id("ACQ-STATUS", accession),
                "accession": accession,
                "proposed_split": source["proposed_split"],
                "original_partition": source["original_partition"],
                "acquisition_status": "NOT_ACQUIRED",
                "source_provider": "",
                "source_reference": accession,
                "source_release_version": "",
                "retrieval_timestamp": "",
                "artifact_identifier": "",
                "evidence_reference": evidence_anchor(
                    "data/manifests/bacterial_cohort_proposed.csv", accession
                ),
                "source_terms_review_status": "NOT_REVIEWED",
                "reviewer": "",
                "verification_status": "NOT_APPLICABLE",
                "notes": "Proposed metadata record only; no Phase 3E acquisition occurred.",
                "register_version": REGISTER_VERSION,
            }
        rows.append(row)
    return rows


def build_provenance_receipts(
    provenance_by_accession: dict[str, dict[str, str]],
    retrieval_by_accession: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for accession in sorted(provenance_by_accession):
        provenance = provenance_by_accession[accession]
        retrieval = retrieval_by_accession[accession]
        flag = provenance["provenance_flag"]
        unresolved = (
            "Authoritative provenance and taxonomy review required; provisional modelling quarantine is active."
            if accession == QUARANTINED_ACCESSION
            else "Independent provenance evidence is not available in the recorded local review."
        )
        rows.append({
            "receipt_id": receipt_id("PROV-P3C2", accession),
            "accession": accession,
            "source_provider": "NCBI_REFSEQ",
            "source_reference": retrieval["fna_gz_url"],
            "source_release_version": accession,
            "retrieval_timestamp": retrieval["retrieval_timestamp_utc"],
            "source_terms_review_status": "NOT_REVIEWED",
            "assembly_metadata_reference": evidence_anchor(
                "data/manifests/bacterial_pilot20_provenance_review_v3.csv", accession
            ),
            "original_artifact_identifier": retrieval["fna_gz_filename"],
            "evidence_reference": (
                evidence_anchor("data/manifests/bacterial_pilot20_provenance_review_v3.csv", accession)
                + "; data/reports/PHASE3C2_FINAL_CLOSURE_REPORT.md"
            ),
            "reviewer": "",
            "verification_status": flag,
            "notes": provenance["provenance_note"],
            "unresolved_issues": unresolved,
            "receipt_version": REGISTER_VERSION,
        })
    return rows


def build_eligibility_ledger(
    manifest: list[dict[str, str]],
    provenance_by_accession: dict[str, dict[str, str]],
    acquisition_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    acquisition_by_accession = {row["accession"]: row for row in acquisition_rows}
    rows: list[dict[str, str]] = []
    for source in manifest:
        accession = source["refseq_accession_version"]
        acquisition = acquisition_by_accession[accession]
        provenance = provenance_by_accession.get(accession)
        provenance_status = provenance["provenance_flag"] if provenance else "NOT_VERIFIED"
        provenance_reference = (
            evidence_anchor("data/manifests/bacterial_pilot20_provenance_review_v3.csv", accession)
            if provenance else ""
        )
        if accession == QUARANTINED_ACCESSION:
            eligibility_status = "QUARANTINED"
            reason = (
                "OWNER-APPROVED provisional modelling quarantine: recorded source metadata reports "
                "suppression, failed taxonomy check and ANI discrepancy; project identity is not independently established."
            )
            reviewer = "PROJECT_OWNER"
            approval_reference = "data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md#D1"
            decision_timestamp = "2026-11-07"
            required_approval = "NEW_OWNER_DECISION_WITH_STRONGER_AUTHORITATIVE_PROVENANCE_EVIDENCE"
            taxonomy_status = "REVIEW_REQUIRED"
        elif acquisition["acquisition_status"] == "ACQUIRED":
            eligibility_status = "PENDING"
            reason = ""
            reviewer = ""
            approval_reference = ""
            decision_timestamp = ""
            required_approval = (
                "PROVENANCE_VERIFICATION_GOVERNANCE_CHECKS_FEATURE_CONTRACT_AND_EXPLICIT_ELIGIBILITY_DECISION"
            )
            taxonomy_status = "NOT_ASSESSED"
        else:
            eligibility_status = "NOT_ASSESSED"
            reason = ""
            reviewer = ""
            approval_reference = ""
            decision_timestamp = ""
            required_approval = (
                "ACQUISITION_PROVENANCE_GOVERNANCE_CHECKS_FEATURE_CONTRACT_AND_EXPLICIT_ELIGIBILITY_DECISION"
            )
            taxonomy_status = "NOT_ASSESSED"

        rows.append({
            "accession": accession,
            "source_label": source["source_phenotype"],
            "mapped_project_label": source["mapped_project_label"],
            "original_partition": source["original_partition"],
            "proposed_split": source["proposed_split"],
            "acquisition_status": acquisition["acquisition_status"],
            "acquisition_receipt_id": acquisition["receipt_id"],
            "provenance_status": provenance_status,
            "provenance_evidence_reference": provenance_reference,
            "source_terms_review_status": "NOT_REVIEWED",
            "taxonomy_review_status": taxonomy_status,
            "biosample_review_status": "NOT_ASSESSED",
            "homology_review_status": "NOT_ASSESSED",
            "feature_contract_version": FEATURE_VERSION,
            "eligibility_status": eligibility_status,
            "exclusion_or_quarantine_reason": reason,
            "reviewer": reviewer,
            "approval_reference": approval_reference,
            "decision_timestamp": decision_timestamp,
            "required_approval": required_approval,
            "manifest_sha256": EXPECTED_HASHES[MANIFEST],
            "ledger_version": LEDGER_VERSION,
        })
    return rows


def build_leakage_register() -> list[dict[str, str]]:
    intersections = [
        ("LR-001", "train", "validation", "1;2;4", "3", "33038", "KNOWN_INTERSECTION"),
        ("LR-002", "train", "validation", "1;2;4", "3", "40324", "KNOWN_INTERSECTION"),
        ("LR-003", "train", "validation", "1;2;4", "3", "61645", "KNOWN_INTERSECTION"),
        ("LR-004", "train", "test", "1;2;4", "5", "195", "KNOWN_INTERSECTION"),
        ("LR-005", "train", "test", "1;2;4", "5", "550", "KNOWN_INTERSECTION"),
        ("LR-006", "validation", "test", "3", "5", "", "NO_TAXONOMY_ID_INTERSECTION_FOUND"),
    ]
    rows = []
    for risk_id, left, right, left_parts, right_parts, taxid, status in intersections:
        rows.append({
            "risk_id": risk_id,
            "left_split": left,
            "right_split": right,
            "left_source_partitions": left_parts,
            "right_source_partitions": right_parts,
            "taxonomy_id": taxid,
            "taxonomy_overlap_status": status,
            "biosample_relationship_status": "NOT_ASSESSED",
            "assembly_group_relationship_status": "NOT_ASSESSED",
            "homology_assessment_status": "NOT_ASSESSED",
            "evidence_reference": "docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md#Taxonomy-provenance-and-quality-limitations",
            "independence_claim_permitted": "FALSE",
            "reviewer_decision": "PENDING",
            "reviewer": "",
            "decision_reference": "",
            "register_version": REGISTER_VERSION,
        })
    return rows


def build_feature_closure_register() -> list[dict[str, str]]:
    data = [
        ("FC-01", "Ambiguous bases", "Preserve original bases; do not substitute or invent sequence.",
         "PRINCIPLE_APPROVED_DETAIL_OPEN", "Exact deterministic N-affected eligibility and coverage rule."),
        ("FC-04", "Contig distribution", "Selection must be deterministic and label-independent; do not concatenate unrelated contigs.",
         "PRINCIPLE_APPROVED_DETAIL_OPEN", "Exact allocation, ordering, tie-breaking and zero-capacity behavior."),
        ("FC-05", "Sampled coverage formula", "Report sampled coverage separately from whole-record coverage.",
         "PRINCIPLE_APPROVED_DETAIL_OPEN", "Exact denominator and overlapping-window treatment."),
        ("FC-06", "Short tails", "Do not invent biological content.",
         "PRINCIPLE_APPROVED_DETAIL_OPEN", "Exact non-fabricating short-tail disposition and receipt fields."),
        ("FC-07", "Fewer than 64 windows", "The 64-window value is a cap; do not fabricate missing observations.",
         "PRINCIPLE_APPROVED_DETAIL_OPEN", "Eligibility and aggregation behavior for variable window counts."),
        ("FC-09", "Record-level aggregation", "Aggregation must be deterministic and reproducible.",
         "DETAIL_OPEN", "One predeclared aggregation formula, weighting and invalid-window treatment."),
    ]
    return [{
        "requirement_id": requirement_id,
        "topic": topic,
        "closure_status": "OPEN",
        "owner_approved_principle": principle,
        "specialist_review_status": "NOT_RECORDED",
        "owner_approval_status": approval_status,
        "blocks_biological_execution": "TRUE",
        "evidence_reference": (
            "data/reports/phase3d_readiness/FEATURE_CONTRACT_REGISTER.csv#"
            + requirement_id
            + "; data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md"
        ),
        "required_next_evidence": next_evidence,
        "register_version": FEATURE_VERSION,
    } for requirement_id, topic, principle, approval_status, next_evidence in data]


def make_outputs() -> dict[Path, bytes]:
    manifest, _pilot, provenance, retrieval = load_inputs()
    acquisition = build_acquisition_register(manifest, retrieval)
    provenance_receipts = build_provenance_receipts(provenance, retrieval)
    ledger = build_eligibility_ledger(manifest, provenance, acquisition)
    leakage = build_leakage_register()
    feature = build_feature_closure_register()
    return {
        OUTPUT_DIR / "eligibility_ledger.csv": csv_bytes(ledger, LEDGER_FIELDS),
        OUTPUT_DIR / "acquisition_register.csv": csv_bytes(acquisition, ACQUISITION_FIELDS),
        OUTPUT_DIR / "provenance_receipts.csv": csv_bytes(provenance_receipts, PROVENANCE_FIELDS),
        OUTPUT_DIR / "partition_leakage_register.csv": csv_bytes(leakage, LEAKAGE_FIELDS),
        OUTPUT_DIR / "feature_contract_closure_register.csv": csv_bytes(feature, FEATURE_FIELDS),
    }


def build(outputs: dict[Path, bytes], replace: bool) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in outputs:
        require(replace or not path.exists(), f"refusing to overwrite existing governance file: {path.relative_to(ROOT)}")
    for path, payload in outputs.items():
        path.write_bytes(payload)


def check(outputs: dict[Path, bytes]) -> None:
    for path, expected in outputs.items():
        require(path.is_file(), f"governance file missing: {path.relative_to(ROOT)}")
        require(path.read_bytes() == expected, f"governance file differs from deterministic build: {path.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    parser.add_argument("--replace", action="store_true", help="replace derived governance outputs only")
    args = parser.parse_args()
    outputs = make_outputs()
    if args.command == "build":
        build(outputs, args.replace)
    else:
        require(not args.replace, "--replace is valid only with build")
        check(outputs)
    print(f"{args.command.upper()} PASS: {len(outputs)} metadata-only governance registers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
