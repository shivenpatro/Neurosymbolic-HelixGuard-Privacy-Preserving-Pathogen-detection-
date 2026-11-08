#!/usr/bin/env python3
"""Resumably acquire and validate the frozen temporal candidate assemblies."""

from __future__ import annotations

import csv
import gzip
import hashlib
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/bacterial_temporal_candidate_v1.csv"
DESTINATION = ROOT / "data/genomes/temporal_candidate_v1"
RECEIPT = ROOT / "data/manifests/bacterial_temporal_acquisition_receipt_v1.csv"
FIELDS = ["accession", "source_label", "source_url", "local_path", "status", "retrieved_at_utc",
          "bytes", "archive_sha256", "sequence_sha256", "contigs", "bases", "ambiguous_bases", "error"]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def validate(path: Path) -> dict[str, object]:
    sequence = hashlib.sha256(); contigs = bases = ambiguous = 0; active = False
    with gzip.open(path, "rt", encoding="ascii") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                contigs += 1; active = True; sequence.update(b">"); sequence.update(line[1:].split()[0].encode()); sequence.update(b"\0")
                continue
            if not active:
                raise ValueError("sequence before FASTA header")
            upper = line.upper()
            invalid = set(upper) - set("ACGTRYSWKMBDHVN")
            if invalid:
                raise ValueError(f"invalid FASTA symbols: {''.join(sorted(invalid))}")
            bases += len(upper); ambiguous += sum(base not in "ACGT" for base in upper)
            sequence.update(upper.encode())
    if not contigs or not bases:
        raise ValueError("empty FASTA")
    return {"sequence_sha256": sequence.hexdigest(), "contigs": contigs, "bases": bases,
            "ambiguous_bases": ambiguous}


def acquire(row: dict[str, str]) -> dict[str, object]:
    accession = row["accession"]
    name = row["ftp_path"].rstrip("/").split("/")[-1] + "_genomic.fna.gz"
    url = row["ftp_path"].rstrip("/") + "/" + name
    directory = DESTINATION / accession
    target = directory / name
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if not target.is_file():
            temporary = target.with_suffix(target.suffix + ".part")
            request = urllib.request.Request(url, headers={"User-Agent": "HelixGuard-capstone/1.1"})
            last_error = None
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
                        while chunk := response.read(1024 * 1024):
                            output.write(chunk)
                    os.replace(temporary, target); last_error = None; break
                except Exception as exc:
                    last_error = exc
                    if temporary.exists(): temporary.unlink()
                    time.sleep(1 + attempt)
            if last_error is not None:
                raise last_error
        quality = validate(target)
        return {"accession": accession, "source_label": row["source_label"], "source_url": url,
                "local_path": target.relative_to(ROOT).as_posix(), "status": "ACQUIRED_VALIDATED",
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "bytes": target.stat().st_size,
                "archive_sha256": digest(target), **quality, "error": ""}
    except Exception as exc:
        return {"accession": accession, "source_label": row["source_label"], "source_url": url,
                "local_path": target.relative_to(ROOT).as_posix(), "status": "FAILED",
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "bytes": "",
                "archive_sha256": "", "sequence_sha256": "", "contigs": "", "bases": "",
                "ambiguous_bases": "", "error": str(exc)[:500]}


def main() -> int:
    with MANIFEST.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    existing = {}
    if RECEIPT.is_file():
        with RECEIPT.open("r", encoding="utf-8", newline="") as handle:
            existing = {row["accession"]: row for row in csv.DictReader(handle)
                        if row["status"] == "ACQUIRED_VALIDATED" and (ROOT / row["local_path"]).is_file()}
    results = dict(existing)
    pending = [row for row in rows if row["accession"] not in existing]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(acquire, row): row["accession"] for row in pending}
        for index, future in enumerate(as_completed(futures), start=1):
            result = future.result(); results[str(result["accession"])] = result
            print(f"[{index}/{len(pending)}] {result['accession']} {result['status']}", flush=True)
    ordered = [results[row["accession"]] for row in rows]
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS); writer.writeheader(); writer.writerows(ordered)
    passed = sum(row["status"] == "ACQUIRED_VALIDATED" for row in ordered)
    print(f"temporal acquisition complete: {passed}/{len(ordered)} validated")
    return 0 if passed >= 200 else 2


if __name__ == "__main__":
    raise SystemExit(main())
