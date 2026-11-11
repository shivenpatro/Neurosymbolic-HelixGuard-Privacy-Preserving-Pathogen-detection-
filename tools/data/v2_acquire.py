#!/usr/bin/env python3
"""Resumable acquisition of HelixGuard v2 candidate assemblies.

Reuses the verified v1 download/validation primitives.  Downloads the exact RefSeq
assembly (falling back to the paired GenBank path), validates gzip/FASTA, and
writes an atomic per-record receipt.  v1 files are reused when present and
re-validated.  Nothing is substituted: failures are recorded and the next ranked
candidate is simply used later.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acquire_cohort as v1  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
GENOMES = ROOT / "data/genomes/v2"
POOLS = {
    "promo": (V2 / "bacterial_v2_promotion_pool.csv", V2 / "bacterial_v2_promotion_acquisition_receipt.csv"),
    "dev": (V2 / "bacterial_v2_dev_candidates.csv", V2 / "bacterial_v2_dev_acquisition_receipt.csv"),
    "promo_ext": (V2 / "bacterial_v2_promotion_pool_ext1.csv", V2 / "bacterial_v2_promotion_ext1_acquisition_receipt.csv"),
}
FIELDS = ["accession", "label", "genus", "status", "source", "source_url", "local_path", "attempts",
          "retrieved_at_utc", "size_bytes", "archive_sha256", "sequence_sha256", "contig_count",
          "total_bases", "ambiguity_bases", "invalid_bases", "gzip_fasta_status", "error"]
OK = {"ACQUIRED", "REUSED_V1"}
RETRY_UNAVAILABLE = "--retry-unavailable" in sys.argv


def fetch(url: str, destination: Path, *, retries: int, socket_timeout: int = 30, deadline: int = 420) -> int:
    """Download with a short socket timeout and a hard per-attempt deadline; resumes partial files."""
    import shutil
    from urllib.request import Request, urlopen

    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = dict(v1.HEADERS)
        if offset:
            headers["Range"] = f"bytes={offset}-"
        started = time.time()
        try:
            with urlopen(Request(url, headers=headers), timeout=socket_timeout) as response:
                status = int(getattr(response, "status", response.getcode()))
                if time.time() - started > 20:
                    raise TimeoutError("slow response headers")
                if offset and status != 206:
                    partial.unlink(missing_ok=True)
                    offset = 0
                got = 0
                with partial.open("ab" if offset and status == 206 else "wb") as handle:
                    while True:
                        chunk = response.read1(64 * 1024)
                        if not chunk:
                            break
                        handle.write(chunk)
                        got += len(chunk)
                        elapsed = time.time() - started
                        if elapsed > deadline:
                            raise TimeoutError(f"attempt exceeded {deadline}s")
                        if elapsed > 30 and got / elapsed < 8 * 1024:
                            raise TimeoutError(f"too slow: {got / elapsed / 1024:.0f} KB/s")
                    handle.flush()
                    os.fsync(handle.fileno())
            if partial.stat().st_size == 0:
                raise OSError("empty download")
            os.replace(partial, destination)
            return attempt
        except HTTPError as exc:
            if exc.code in {404, 410}:
                raise
            last = exc
        except (URLError, OSError, TimeoutError) as exc:
            last = exc
        time.sleep(min(2 * attempt, 10))
    raise v1.AcquisitionError(f"download failed after {retries} attempts: {last}")


def read(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write(path: Path, rows: list[dict]) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def blank(row: dict[str, str], status: str, error: str = "") -> dict:
    return {"accession": row["accession"], "label": row["label"], "genus": row["genus"], "status": status,
            "source": "", "source_url": "", "local_path": "", "attempts": 0, "retrieved_at_utc": "",
            "size_bytes": 0, "archive_sha256": "", "sequence_sha256": "", "contig_count": 0, "total_bases": 0,
            "ambiguity_bases": 0, "invalid_bases": 0, "gzip_fasta_status": "NOT_RUN", "error": error}


def acquire(row: dict[str, str], retries: int) -> dict:
    out = blank(row, "PENDING")
    stamp = datetime.now(timezone.utc).isoformat()
    if row.get("v1_local_path"):
        path = ROOT / row["v1_local_path"]
        if path.is_file():
            try:
                qc = v1.validate_gzip_fasta(path)
                out.update(qc, status="REUSED_V1", source="v1_cache", local_path=row["v1_local_path"],
                           retrieved_at_utc=stamp)
                return out
            except Exception as exc:  # fall through to a fresh download
                out["error"] = f"v1 reuse failed: {exc}"
    errors, attempts = [], 0
    for source_name, base in (("refseq", row["ftp_path_refseq"]), ("genbank", row["ftp_path_genbank"])):
        if not base.strip():
            continue
        try:
            url = v1.build_download_url(base)
            destination = GENOMES / row["accession"] / url.rsplit("/", 1)[-1]
            if not destination.is_file():
                attempts += fetch(url, destination, retries=retries)
            qc = v1.validate_gzip_fasta(destination)
            out.update(qc, status="ACQUIRED", source=source_name, source_url=url,
                       local_path=str(destination.relative_to(ROOT)).replace("\\", "/"),
                       attempts=attempts, retrieved_at_utc=stamp, error="")
            return out
        except HTTPError as exc:
            attempts += 1
            errors.append(f"{source_name}: HTTP {exc.code}")
        except (URLError, OSError, v1.AcquisitionError) as exc:
            attempts += retries
            errors.append(f"{source_name}: {exc}")
    out.update(status="UNAVAILABLE", attempts=attempts, retrieved_at_utc=stamp, error=" | ".join(errors))
    return out


def run(pool: str, workers: int, retries: int, limit: int | None) -> int:
    candidates_path, receipt_path = POOLS[pool]
    rows = read(candidates_path)
    if limit:
        rows = rows[:limit]
    existing = {r["accession"]: r for r in read(receipt_path)} if receipt_path.is_file() else {}
    final_states = OK if RETRY_UNAVAILABLE else OK | {"UNAVAILABLE"}
    done = {a for a, r in existing.items() if r["status"] in final_states and r["gzip_fasta_status"] in {"PASS", "NOT_RUN"}}
    pending = [r for r in rows if r["accession"] not in done]
    print(f"pool={pool} candidates={len(rows)} complete={len(rows) - len(pending)} pending={len(pending)}", flush=True)
    lock = threading.Lock()
    results = dict(existing)
    started = time.time()
    counts = {"ok": 0, "bad": 0}

    def save() -> None:
        order = {r["accession"]: i for i, r in enumerate(read(candidates_path))}
        write(receipt_path, sorted(results.values(), key=lambda r: order.get(r["accession"], 10**9)))

    with ThreadPoolExecutor(max_workers=workers) as pool_exec:
        futures = {pool_exec.submit(acquire, r, retries): r for r in pending}
        for number, future in enumerate(as_completed(futures), start=1):
            row = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                result = blank(row, "ERROR", f"{type(exc).__name__}: {exc}")
            with lock:
                results[row["accession"]] = result
                counts["ok" if result["status"] in OK else "bad"] += 1
                if number % 25 == 0 or number == len(pending):
                    save()
                    rate = number / max(time.time() - started, 1)
                    print(f"[{number}/{len(pending)}] ok={counts['ok']} bad={counts['bad']} "
                          f"{rate:.2f} genomes/s eta={(len(pending) - number) / max(rate, 1e-9) / 60:.0f} min", flush=True)
    save()
    print("done", counts, flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool", choices=sorted(POOLS))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--retries", type=int, default=6)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--retry-unavailable", action="store_true")
    args = parser.parse_args()
    return run(args.pool, args.workers, args.retries, args.limit)


if __name__ == "__main__":
    raise SystemExit(main())
