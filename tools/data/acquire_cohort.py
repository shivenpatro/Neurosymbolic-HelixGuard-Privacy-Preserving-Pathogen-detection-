#!/usr/bin/env python3
"""Resumably acquire the exact HelixGuard cohort assemblies from NCBI.

This utility preserves the original 1,000-row manifest and its split/label
assignments.  It downloads only the exact RefSeq or paired GenBank assembly
paths recorded in the pinned PathogenFinder2 metadata.  Suppressed assemblies
are excluded explicitly; the utility never substitutes a newer accession.

Downloaded FASTA archives remain under the gitignored ``data/genomes`` tree.
The receipt is safe to regenerate and is written atomically after every
completed record, so an interrupted acquisition can be resumed.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import os
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_cohort_proposed.csv"
SOURCE_METADATA = ROOT / "data/source_metadata/METADATA_PF2DB.tsv"
NCBI_METADATA = ROOT / "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_by_accession.csv"
PILOT_RECEIPT = ROOT / "data/manifests/bacterial_pilot20_retrieval_receipt.csv"
OUTPUT_ROOT = ROOT / "data/genomes/capstone_cohort_v1"
RECEIPT = ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv"

MANIFEST_SHA256 = "192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a"
SOURCE_SHA256 = "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645"
VERSION = "helixguard-capstone-acquisition-v1"
ACCESSION = re.compile(r"^GC[AF]_\d+\.\d+$")
CHUNK_BYTES = 1024 * 1024
ALLOWED_BASES = frozenset(b"ACGTNRYSWKMBDHV")

HEADERS = {
    "User-Agent": "HelixGuard-CapstoneResearch/2.0 (university research prototype)",
    "Accept-Encoding": "identity",
}

RECEIPT_FIELDS = [
    "accession", "genbank_accession", "record_id", "proposed_split",
    "source_label", "mapped_label", "original_partition", "organism",
    "strain", "taxonomy_id", "ncbi_assembly_status", "source_selected",
    "source_url", "local_path", "acquisition_status", "attempts",
    "retrieved_at_utc", "size_bytes", "archive_sha256", "sequence_sha256",
    "contig_count", "total_bases", "ambiguity_bases", "invalid_bases",
    "gzip_fasta_status", "error", "manifest_sha256", "source_sha256",
    "receipt_version",
]


class AcquisitionError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AcquisitionError(message)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_BYTES), b""):
            value.update(chunk)
    return value.hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_csv(path: Path, *, delimiter: str = ",") -> list[dict[str, str]]:
    require(path.is_file(), f"missing input: {path.relative_to(ROOT)}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        rows = list(reader)
    require(reader.fieldnames is not None and all(None not in row for row in rows),
            f"malformed CSV: {path.relative_to(ROOT)}")
    return rows


def atomic_write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RECEIPT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def build_download_url(base: str) -> str:
    value = base.strip().rstrip("/")
    require(value.startswith("https://ftp.ncbi.nlm.nih.gov/genomes/all/"),
            "source URL is outside the pinned NCBI genome path")
    leaf = value.rsplit("/", 1)[-1]
    require(leaf.startswith(("GCF_", "GCA_")), "unexpected NCBI assembly directory")
    return f"{value}/{leaf}_genomic.fna.gz"


def load_inputs(scope: str) -> tuple[list[dict[str, str]], dict[str, dict[str, str]], dict[str, str]]:
    require(digest(MANIFEST) == MANIFEST_SHA256, "cohort manifest identity mismatch")
    require(digest(SOURCE_METADATA) == SOURCE_SHA256, "source metadata identity mismatch")
    manifest = read_csv(MANIFEST)
    source = read_csv(SOURCE_METADATA, delimiter="\t")
    ncbi = read_csv(NCBI_METADATA)
    require(len(manifest) == 1000, "cohort manifest must contain 1,000 rows")
    source_by_refseq = {row["Assembly Accession RefSeq"]: row for row in source}
    require(len(source_by_refseq) == len(source), "source metadata RefSeq identity is not unique")
    status_by_refseq = {row["accession"]: row["assembly_status"].lower() for row in ncbi}
    require(len(status_by_refseq) == 1000, "NCBI reconciliation must contain 1,000 unique rows")
    splits = {"development": {"train", "validation"}, "test": {"test"}, "all": {"train", "validation", "test"}}[scope]
    selected = [row for row in manifest if row["proposed_split"] in splits]
    for row in selected:
        accession = row["refseq_accession_version"]
        require(ACCESSION.fullmatch(accession) is not None, f"invalid RefSeq accession: {accession}")
        require(accession in source_by_refseq, f"manifest accession absent from source metadata: {accession}")
        require(accession in status_by_refseq, f"manifest accession absent from NCBI reconciliation: {accession}")
    return selected, source_by_refseq, status_by_refseq


def validate_gzip_fasta(path: Path) -> dict[str, Any]:
    archive_hash = digest(path)
    sequence_hash = hashlib.sha256()
    contigs = total = ambiguous = invalid = 0
    seen_sequence = False
    try:
        with gzip.open(path, "rb") as handle:
            for raw in handle:
                line = raw.strip()
                if not line:
                    continue
                if line.startswith(b">"):
                    require(len(line) > 1, "FASTA contains an empty header")
                    if contigs:
                        sequence_hash.update(b"\x00")
                    contigs += 1
                    seen_sequence = False
                    continue
                require(contigs > 0, "FASTA sequence appears before the first header")
                sequence = line.upper()
                total += len(sequence)
                ambiguous += sum(base not in b"ACGT" and base in ALLOWED_BASES for base in sequence)
                invalid += sum(base not in ALLOWED_BASES for base in sequence)
                sequence_hash.update(sequence)
                seen_sequence = seen_sequence or bool(sequence)
    except (OSError, EOFError) as exc:
        raise AcquisitionError(f"gzip/FASTA validation failed: {exc}") from exc
    require(contigs > 0 and total > 0 and seen_sequence, "FASTA contains no usable sequence")
    require(invalid == 0, f"FASTA contains {invalid} invalid bases")
    return {
        "archive_sha256": archive_hash,
        "sequence_sha256": sequence_hash.hexdigest(),
        "contig_count": contigs,
        "total_bases": total,
        "ambiguity_bases": ambiguous,
        "invalid_bases": invalid,
        "gzip_fasta_status": "PASS",
        "size_bytes": path.stat().st_size,
    }


def _download(url: str, destination: Path, *, retries: int) -> tuple[int, int]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = dict(HEADERS)
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            request = Request(url, headers=headers)
            with urlopen(request, timeout=120) as response:
                status = int(getattr(response, "status", response.getcode()))
                if offset and status != 206:
                    partial.unlink(missing_ok=True)
                    offset = 0
                mode = "ab" if offset and status == 206 else "wb"
                with partial.open(mode) as handle:
                    shutil.copyfileobj(response, handle, length=CHUNK_BYTES)
                    handle.flush()
                    os.fsync(handle.fileno())
            require(partial.stat().st_size > 0, "download returned an empty file")
            os.replace(partial, destination)
            return attempt, destination.stat().st_size
        except (HTTPError, URLError, OSError, AcquisitionError) as exc:
            last_error = exc
            if isinstance(exc, HTTPError) and exc.code in {404, 410}:
                raise
            if attempt < retries:
                time.sleep(min(2 ** attempt, 8))
    raise AcquisitionError(f"download failed after {retries} attempts: {last_error}")


def _base_receipt(row: dict[str, str], status: str) -> dict[str, Any]:
    return {
        "accession": row["refseq_accession_version"],
        "genbank_accession": row["genbank_accession_version"],
        "record_id": row["record_id"],
        "proposed_split": row["proposed_split"],
        "source_label": row["source_phenotype"],
        "mapped_label": row["mapped_project_label"],
        "original_partition": row["original_partition"],
        "organism": row["organism"],
        "strain": row["strain"],
        "taxonomy_id": row["taxonomy_id"],
        "ncbi_assembly_status": status,
        "source_selected": "",
        "source_url": "",
        "local_path": "",
        "acquisition_status": "PENDING",
        "attempts": 0,
        "retrieved_at_utc": "",
        "size_bytes": 0,
        "archive_sha256": "",
        "sequence_sha256": "",
        "contig_count": 0,
        "total_bases": 0,
        "ambiguity_bases": 0,
        "invalid_bases": 0,
        "gzip_fasta_status": "NOT_RUN",
        "error": "",
        "manifest_sha256": MANIFEST_SHA256,
        "source_sha256": SOURCE_SHA256,
        "receipt_version": VERSION,
    }


def load_pilot() -> dict[str, dict[str, str]]:
    if not PILOT_RECEIPT.is_file():
        return {}
    return {row["accession"]: row for row in read_csv(PILOT_RECEIPT) if row.get("retrieval_status") == "SUCCESS"}


def acquire_one(row: dict[str, str], source: dict[str, str], assembly_status: str,
                pilot: dict[str, dict[str, str]], retries: int) -> dict[str, Any]:
    receipt = _base_receipt(row, assembly_status)
    accession = row["refseq_accession_version"]
    if assembly_status == "suppressed":
        receipt.update(acquisition_status="EXCLUDED_SUPPRESSED", error="NCBI reconciliation marks the exact assembly suppressed")
        return receipt

    pilot_row = pilot.get(accession)
    if pilot_row:
        pilot_path = Path(pilot_row["fna_path"])
        if pilot_path.is_file() and digest(pilot_path) == pilot_row["fna_gz_sha256"]:
            qc = validate_gzip_fasta(pilot_path)
            receipt.update(qc, source_selected="existing_pilot", source_url=pilot_row["fna_gz_url"],
                           local_path=str(pilot_path.relative_to(ROOT)).replace("\\", "/"),
                           acquisition_status="REUSED_VERIFIED_PILOT", retrieved_at_utc=pilot_row["retrieval_timestamp_utc"])
            return receipt

    candidates = (
        ("refseq", source["FTP path refseq"]),
        ("genbank", source["FTP path genbank"]),
    )
    errors: list[str] = []
    attempts = 0
    for source_name, base in candidates:
        if not base.strip():
            continue
        try:
            url = build_download_url(base)
            filename = url.rsplit("/", 1)[-1]
            destination = OUTPUT_ROOT / accession / filename
            if destination.is_file():
                qc = validate_gzip_fasta(destination)
                receipt.update(qc, source_selected=source_name, source_url=url,
                               local_path=str(destination.relative_to(ROOT)).replace("\\", "/"),
                               acquisition_status="REUSED_VERIFIED_DOWNLOAD", retrieved_at_utc=now())
                return receipt
            used_attempts, _ = _download(url, destination, retries=retries)
            attempts += used_attempts
            qc = validate_gzip_fasta(destination)
            receipt.update(qc, source_selected=source_name, source_url=url,
                           local_path=str(destination.relative_to(ROOT)).replace("\\", "/"),
                           acquisition_status="ACQUIRED", attempts=attempts, retrieved_at_utc=now())
            return receipt
        except HTTPError as exc:
            attempts += 1
            errors.append(f"{source_name}: HTTP {exc.code}")
        except (URLError, OSError, AcquisitionError) as exc:
            attempts += retries
            errors.append(f"{source_name}: {exc}")
    receipt.update(acquisition_status="UNAVAILABLE_EXACT_ASSEMBLY", attempts=attempts,
                   retrieved_at_utc=now(), error=" | ".join(errors))
    return receipt


def current_receipts() -> dict[str, dict[str, str]]:
    if not RECEIPT.is_file():
        return {}
    rows = read_csv(RECEIPT)
    require(set(rows[0]) == set(RECEIPT_FIELDS) if rows else True, "existing receipt schema mismatch")
    return {row["accession"]: row for row in rows}


def successful(row: dict[str, Any]) -> bool:
    return row.get("acquisition_status") in {
        "ACQUIRED", "REUSED_VERIFIED_DOWNLOAD", "REUSED_VERIFIED_PILOT"
    } and row.get("gzip_fasta_status") == "PASS"


def run(scope: str, workers: int, retries: int, limit: int | None) -> int:
    manifest, sources, statuses = load_inputs(scope)
    if limit is not None:
        require(limit > 0, "--limit must be positive")
        manifest = manifest[:limit]
    pilot = load_pilot()
    receipts = current_receipts()
    order = {row["refseq_accession_version"]: index for index, row in enumerate(read_csv(MANIFEST))}
    lock = threading.Lock()

    pending = []
    for row in manifest:
        accession = row["refseq_accession_version"]
        existing = receipts.get(accession)
        if existing and (successful(existing) or existing.get("acquisition_status") == "EXCLUDED_SUPPRESSED"):
            continue
        pending.append(row)
    print(f"scope={scope} selected={len(manifest)} resumable_complete={len(manifest)-len(pending)} pending={len(pending)}")

    def persist() -> None:
        ordered = sorted(receipts.values(), key=lambda item: order.get(item["accession"], 10_000))
        atomic_write_csv(RECEIPT, ordered)

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(acquire_one, row, sources[row["refseq_accession_version"]],
                            statuses[row["refseq_accession_version"]], pilot, retries): row
            for row in pending
        }
        for completed, future in enumerate(as_completed(futures), start=1):
            row = futures[future]
            accession = row["refseq_accession_version"]
            try:
                result = future.result()
            except Exception as exc:  # preserve a resumable failure receipt
                result = _base_receipt(row, statuses[accession])
                result.update(acquisition_status="ERROR", retrieved_at_utc=now(), error=f"{type(exc).__name__}: {exc}")
            with lock:
                receipts[accession] = result
                persist()
            print(f"[{completed}/{len(pending)}] {accession} {result['acquisition_status']} {result.get('size_bytes', 0)} bytes")

    selected_receipts = [receipts[row["refseq_accession_version"]] for row in manifest]
    counts: dict[str, int] = {}
    for row in selected_receipts:
        counts[row["acquisition_status"]] = counts.get(row["acquisition_status"], 0) + 1
    print("acquisition summary:", ", ".join(f"{key}={value}" for key, value in sorted(counts.items())))
    return 0 if all(successful(row) or row["acquisition_status"] in {"EXCLUDED_SUPPRESSED", "UNAVAILABLE_EXACT_ASSEMBLY"}
                    for row in selected_receipts) else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("development", "test", "all"), default="development")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--limit", type=int, help="smoke-test only: process the first N selected rows")
    args = parser.parse_args(argv)
    try:
        require(1 <= args.workers <= 12, "workers must be between 1 and 12")
        require(1 <= args.retries <= 5, "retries must be between 1 and 5")
        return run(args.scope, args.workers, args.retries, args.limit)
    except (AcquisitionError, OSError, ValueError) as exc:
        print(f"STOP: {exc}", file=os.sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
