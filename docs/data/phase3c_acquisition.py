"""
HelixGuard Phase 3C — Bacterial reference genome acquisition pilot.

Scope: exactly the 20 records in bacterial_pilot20_manifest.csv.
Access: NCBI FTP via HTTPS, using FTP paths already stored in the manifest.
        Primary: RefSeq (GCF) path; fallback: GenBank (GCA) path.
        File target: *_genomic.fna.gz  (genomic FASTA, gzip compressed)

Outputs (all under data/):
  data/genomes/pilot20_v1/<accession>/   — raw downloaded files (gitignored)
  data/manifests/bacterial_pilot20_retrieval_receipt.csv
  data/manifests/bacterial_pilot20_sequence_qc.csv
  data/manifests/bacterial_pilot20_sequence_hashes.csv
  data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md

Does NOT:
  - modify any manifest or label
  - substitute suppressed records
  - expand beyond 20 records
  - generate embeddings, train a classifier, create CKKS keys
  - commit or push
"""

import csv
import gzip
import hashlib
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from html.parser import HTMLParser

# ── paths ──────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]
MANIFEST_IN  = ROOT / "data" / "manifests" / "bacterial_pilot20_manifest.csv"
GENOME_DIR   = ROOT / "data" / "genomes" / "pilot20_v1"
RECEIPT_CSV  = ROOT / "data" / "manifests" / "bacterial_pilot20_retrieval_receipt.csv"
QC_CSV       = ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_qc.csv"
HASH_CSV     = ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_hashes.csv"
REPORT_MD    = ROOT / "data" / "reports"   / "PHASE3C_BACTERIAL_ACQUISITION_REPORT.md"

PILOT_MANIFEST_SHA256 = "83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f"
GENOME_DIR.mkdir(parents=True, exist_ok=True)

# ── helpers ────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": (
        "HelixGuard-CapstoneResearch/1.0 "
        "(university capstone; bacterial genome research; "
        "contact: student researcher) "
        "Python-urllib/3.11"
    )
}

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def sha256_manifest(path: Path) -> str:
    return sha256_file(path)

def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()

class DirListParser(HTMLParser):
    """Parse NCBI FTP HTTPS directory listing for file hrefs."""
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v and not v.startswith("/") and not v.startswith("?"):
                    self.links.append(v)

def list_ftp_dir(url: str) -> list[str]:
    """Return hrefs from an NCBI HTTPS FTP index page."""
    url = url.rstrip("/") + "/"
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", errors="replace")
    parser = DirListParser()
    parser.feed(html)
    return parser.links

def download_file(url: str, dest: Path, retries: int = 3) -> dict:
    """Download url to dest, return dict with size/sha256/status."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, retries + 1):
        try:
            req = Request(url, headers=HEADERS)
            t0 = time.time()
            with urlopen(req, timeout=120) as resp:
                data = resp.read()
            elapsed = time.time() - t0
            dest.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            return {
                "status": "SUCCESS",
                "url": url,
                "dest": str(dest),
                "size_bytes": len(data),
                "sha256": digest,
                "elapsed_s": round(elapsed, 2),
                "attempt": attempt,
                "error": "",
            }
        except (HTTPError, URLError, OSError) as e:
            if attempt < retries:
                time.sleep(2 * attempt)
            else:
                return {
                    "status": "FAILED",
                    "url": url,
                    "dest": str(dest),
                    "size_bytes": 0,
                    "sha256": "",
                    "elapsed_s": 0,
                    "attempt": attempt,
                    "error": str(e),
                }

def pick_genomic_fna(links: list[str]) -> str | None:
    """Find the *_genomic.fna.gz file among directory links."""
    for lnk in links:
        if lnk.endswith("_genomic.fna.gz") and "from_" not in lnk:
            return lnk
    return None

# ── FASTA QC (uses existing tested parser inline) ─────────────────────────

def analyze_fasta_gz(path: Path) -> dict:
    """
    Parse a gzip-compressed FASTA and return QC statistics.
    Mirrors the logic from docs/data/phase3a_fasta_qc.py but runs inline
    so we do not need to modify the original tested source.
    """
    result = {
        "status": "UNKNOWN",
        "errors": [],
        "contig_count": 0,
        "total_length_bp": 0,
        "gc_count": 0,
        "gc_fraction": None,
        "n_count": 0,
        "ambiguity_count": 0,  # non-ACGTN IUPAC
        "invalid_count": 0,
        "n50_bp": None,
        "longest_contig_bp": 0,
        "shortest_contig_bp": None,
        "has_duplicates": False,
    }
    ACGT = set("ACGT")
    IUPAC_AMBIG = set("RYSWKMBDHVN")
    contig_lengths = []
    headers_seen = set()
    try:
        with gzip.open(path, "rt", encoding="ascii", errors="strict") as fh:
            current_header = None
            current_seq_chars = []
            for raw_line in fh:
                line = raw_line.rstrip("\r\n")
                if line.startswith(">"):
                    if current_header is not None:
                        seq = "".join(current_seq_chars).upper()
                        _accumulate(seq, result, contig_lengths, ACGT, IUPAC_AMBIG)
                    current_header = line[1:].split()[0] if len(line) > 1 else ""
                    if current_header in headers_seen:
                        result["has_duplicates"] = True
                        result["errors"].append(f"Duplicate header: {current_header}")
                    headers_seen.add(current_header)
                    result["contig_count"] += 1
                    current_seq_chars = []
                else:
                    current_seq_chars.append(line)
            # last contig
            if current_header is not None and current_seq_chars:
                seq = "".join(current_seq_chars).upper()
                _accumulate(seq, result, contig_lengths, ACGT, IUPAC_AMBIG)
        # compute gc
        total = result["total_length_bp"]
        if total > 0:
            result["gc_fraction"] = round(result["gc_count"] / total, 6)
        # compute n50
        if contig_lengths:
            contig_lengths.sort(reverse=True)
            result["longest_contig_bp"] = contig_lengths[0]
            result["shortest_contig_bp"] = contig_lengths[-1]
            half = total / 2
            running = 0
            for cl in contig_lengths:
                running += cl
                if running >= half:
                    result["n50_bp"] = cl
                    break
        result["status"] = "PASS_PARSE" if not result["errors"] else "PASS_PARSE_WITH_FLAGS"
    except UnicodeDecodeError as e:
        result["status"] = "FAIL_ENCODING"
        result["errors"].append(f"UnicodeDecodeError: {e}")
    except Exception as e:
        result["status"] = "FAIL_EXCEPTION"
        result["errors"].append(f"{type(e).__name__}: {e}")
    return result

def _accumulate(seq, result, contig_lengths, ACGT, IUPAC_AMBIG):
    ln = len(seq)
    result["total_length_bp"] += ln
    contig_lengths.append(ln)
    for ch in seq:
        if ch in ACGT:
            if ch in ("G", "C"):
                result["gc_count"] += 1
        elif ch == "N":
            result["n_count"] += 1
        elif ch in IUPAC_AMBIG:
            result["ambiguity_count"] += 1
        else:
            result["invalid_count"] += 1

# ── verify manifest integrity ──────────────────────────────────────────────

def verify_pilot_manifest() -> list[dict]:
    actual = sha256_manifest(MANIFEST_IN)
    if actual != PILOT_MANIFEST_SHA256:
        raise RuntimeError(
            f"Pilot manifest SHA-256 mismatch!\n"
            f"  expected: {PILOT_MANIFEST_SHA256}\n"
            f"  actual:   {actual}"
        )
    print(f"[OK] Pilot manifest SHA-256 verified: {actual}")
    rows = []
    with open(MANIFEST_IN, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    assert len(rows) == 20, f"Expected 20 pilot rows, got {len(rows)}"
    print(f"[OK] 20 pilot records loaded.")
    return rows

# ── per-record acquisition ─────────────────────────────────────────────────

def acquire_one(row: dict) -> dict:
    acc = row["pilot_requested_accession"]
    record_id = row["record_id"]
    label = row["mapped_project_label"]
    organism = row["organism"]
    strain = row["strain"]
    partition = row["original_partition"]
    ftp_refseq = row["pilot_original_ftp_refseq"].rstrip("/")
    ftp_genbank = row["pilot_original_ftp_genbank"].rstrip("/")

    result = {
        "record_id": record_id,
        "pilot_index": row["pilot_index"],
        "accession": acc,
        "genbank_accession": row["genbank_accession_version"],
        "organism": organism,
        "strain": strain,
        "taxonomy_id": row["taxonomy_id"],
        "source_phenotype": row["source_phenotype"],
        "mapped_label": label,
        "original_partition": partition,
        "assembly_level": row["assembly_level_refseq"],
        "retrieval_timestamp_utc": now_utc(),
        "ftp_refseq": ftp_refseq,
        "ftp_genbank": ftp_genbank,
        "source_tried": "",
        "dir_listing_status": "",
        "fna_gz_filename": "",
        "fna_gz_url": "",
        "fna_gz_size_bytes": 0,
        "fna_gz_sha256": "",
        "fna_path": "",
        "retrieval_status": "NOT_ATTEMPTED",
        "retrieval_error": "",
        # QC
        "qc_status": "NOT_RUN",
        "contig_count": "",
        "total_length_bp": "",
        "gc_fraction": "",
        "n_count": "",
        "ambiguity_count": "",
        "invalid_count": "",
        "n50_bp": "",
        "longest_contig_bp": "",
        "shortest_contig_bp": "",
        "has_duplicates": "",
        "qc_errors": "",
    }

    # output dir for this assembly
    asm_dir = GENOME_DIR / acc
    asm_dir.mkdir(parents=True, exist_ok=True)

    # Try RefSeq first, then GenBank fallback
    for source_name, ftp_base in [("refseq", ftp_refseq), ("genbank", ftp_genbank)]:
        result["source_tried"] = source_name
        dir_url = ftp_base.rstrip("/") + "/"
        print(f"  [{acc}] Listing {source_name} dir: {dir_url}")
        try:
            links = list_ftp_dir(dir_url)
            result["dir_listing_status"] = f"OK ({len(links)} links)"
        except HTTPError as e:
            status_code = e.code
            result["dir_listing_status"] = f"HTTP_{status_code}"
            if status_code in (404, 410):
                result["retrieval_status"] = "SUPPRESSED_OR_NOT_FOUND"
                result["retrieval_error"] = f"{source_name} HTTP {status_code}: {e.reason}"
                # Try fallback
                if source_name == "refseq":
                    continue
                break
            else:
                result["retrieval_status"] = "ACCESS_ERROR"
                result["retrieval_error"] = f"{source_name} HTTP {status_code}: {e.reason}"
                if source_name == "refseq":
                    continue
                break
        except URLError as e:
            result["dir_listing_status"] = f"URLError"
            result["retrieval_status"] = "NETWORK_ERROR"
            result["retrieval_error"] = str(e)
            if source_name == "refseq":
                continue
            break
        except Exception as e:
            result["dir_listing_status"] = f"ERROR"
            result["retrieval_status"] = "EXCEPTION"
            result["retrieval_error"] = str(e)
            if source_name == "refseq":
                continue
            break

        fna_link = pick_genomic_fna(links)
        if fna_link is None:
            result["retrieval_status"] = "NO_FNA_GZ_IN_DIR"
            result["retrieval_error"] = f"No *_genomic.fna.gz found in {source_name} dir listing"
            if source_name == "refseq":
                continue
            break

        fna_url = dir_url + fna_link
        fna_dest = asm_dir / fna_link
        result["fna_gz_filename"] = fna_link
        result["fna_gz_url"] = fna_url
        result["ftp_path_used"] = dir_url

        print(f"  [{acc}] Downloading {fna_link} ...")
        dl = download_file(fna_url, fna_dest)
        result["fna_gz_size_bytes"] = dl["size_bytes"]
        result["fna_gz_sha256"] = dl["sha256"]
        result["fna_path"] = dl["dest"]

        if dl["status"] == "SUCCESS":
            result["retrieval_status"] = "SUCCESS"
            result["retrieval_error"] = ""
            print(f"  [{acc}] Download OK: {dl['size_bytes']:,} bytes, sha256={dl['sha256'][:16]}...")
            # run QC
            print(f"  [{acc}] Running FASTA QC ...")
            qc = analyze_fasta_gz(fna_dest)
            result["qc_status"] = qc["status"]
            result["contig_count"] = qc["contig_count"]
            result["total_length_bp"] = qc["total_length_bp"]
            result["gc_fraction"] = qc.get("gc_fraction", "")
            result["n_count"] = qc["n_count"]
            result["ambiguity_count"] = qc["ambiguity_count"]
            result["invalid_count"] = qc["invalid_count"]
            result["n50_bp"] = qc.get("n50_bp", "")
            result["longest_contig_bp"] = qc.get("longest_contig_bp", "")
            result["shortest_contig_bp"] = qc.get("shortest_contig_bp", "")
            result["has_duplicates"] = qc["has_duplicates"]
            result["qc_errors"] = "; ".join(qc["errors"])
            print(f"  [{acc}] QC: {qc['status']}, {qc['contig_count']} contigs, "
                  f"{qc['total_length_bp']:,} bp, GC={qc.get('gc_fraction','?')}, "
                  f"N50={qc.get('n50_bp','?')}")
            break  # success — don't try genbank fallback
        else:
            result["retrieval_status"] = "DOWNLOAD_FAILED"
            result["retrieval_error"] = dl["error"]
            print(f"  [{acc}] Download FAILED on {source_name}: {dl['error']}")
            if source_name == "refseq":
                continue
            break

    return result

# ── write outputs ──────────────────────────────────────────────────────────

RECEIPT_FIELDS = [
    "record_id", "pilot_index", "accession", "genbank_accession",
    "organism", "strain", "taxonomy_id", "source_phenotype", "mapped_label",
    "original_partition", "assembly_level",
    "retrieval_timestamp_utc", "source_tried",
    "ftp_refseq", "ftp_genbank",
    "dir_listing_status", "fna_gz_filename", "fna_gz_url",
    "fna_gz_size_bytes", "fna_gz_sha256", "fna_path",
    "retrieval_status", "retrieval_error",
]

QC_FIELDS = [
    "record_id", "pilot_index", "accession",
    "source_phenotype", "mapped_label", "original_partition",
    "assembly_level",
    "retrieval_status", "qc_status",
    "contig_count", "total_length_bp", "gc_fraction",
    "n_count", "ambiguity_count", "invalid_count",
    "n50_bp", "longest_contig_bp", "shortest_contig_bp",
    "has_duplicates", "qc_errors",
]

HASH_FIELDS = [
    "record_id", "pilot_index", "accession",
    "fna_gz_filename", "fna_gz_size_bytes", "fna_gz_sha256",
    "retrieval_status",
]

def write_csvs(records: list[dict]):
    with open(RECEIPT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RECEIPT_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)
    print(f"[OK] Written: {RECEIPT_CSV}")

    with open(QC_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=QC_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)
    print(f"[OK] Written: {QC_CSV}")

    with open(HASH_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HASH_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)
    print(f"[OK] Written: {HASH_CSV}")

def write_report(records: list[dict], run_ts: str):
    success   = [r for r in records if r["retrieval_status"] == "SUCCESS"]
    suppressed = [r for r in records if "SUPPRESSED" in r["retrieval_status"] or "NOT_FOUND" in r["retrieval_status"]]
    failed    = [r for r in records if r["retrieval_status"] not in ("SUCCESS",) and r not in suppressed]
    not_att   = [r for r in records if r["retrieval_status"] == "NOT_ATTEMPTED"]

    lines = []
    lines.append(f"# HelixGuard Phase 3C — Bacterial Genome Acquisition Pilot Report")
    lines.append(f"")
    lines.append(f"**Run timestamp (UTC):** {run_ts}  ")
    lines.append(f"**Pilot manifest SHA-256:** {PILOT_MANIFEST_SHA256}  ")
    lines.append(f"**Pilot size:** 20 records (15 Pathogenic / 5 No Pathogenic)  ")
    lines.append(f"**Source:** NCBI FTP via HTTPS  ")
    lines.append(f"**File type:** *_genomic.fna.gz  ")
    lines.append(f"")
    lines.append(f"## Summary")
    lines.append(f"")
    lines.append(f"| Outcome | Count |")
    lines.append(f"|---|---:|")
    lines.append(f"| SUCCESS (downloaded + QC run) | {len(success)} |")
    lines.append(f"| SUPPRESSED / NOT FOUND | {len(suppressed)} |")
    lines.append(f"| FAILED (network/download) | {len([r for r in failed if r not in not_att])} |")
    lines.append(f"| NOT ATTEMPTED | {len(not_att)} |")
    lines.append(f"| **Total** | **{len(records)}** |")
    lines.append(f"")
    lines.append(f"Phase 3C passes only for records with verified sequence files. "
                 f"The count of verified retrievals is **{len(success)}** of 20.")
    lines.append(f"")

    lines.append(f"## Per-record retrieval status")
    lines.append(f"")
    lines.append(f"| # | Accession | Organism | Label | Partition | Status | Size (bytes) | SHA-256 (first 16) | QC |")
    lines.append(f"|---|---|---|---|---|---|---|---|---|")
    for r in records:
        sha_short = r["fna_gz_sha256"][:16] + "..." if r["fna_gz_sha256"] else "—"
        size_str = f"{int(r['fna_gz_size_bytes']):,}" if r["fna_gz_size_bytes"] else "—"
        lines.append(
            f"| {r['pilot_index']} | `{r['accession']}` | {r['organism']} | "
            f"{r['mapped_label'].split('_')[0]} | {r['original_partition']} | "
            f"{r['retrieval_status']} | {size_str} | {sha_short} | {r['qc_status']} |"
        )
    lines.append(f"")

    if success:
        lines.append(f"## QC summary — successfully retrieved records")
        lines.append(f"")
        lines.append(f"| Accession | Contigs | Total bp | GC | N50 | N count | Ambiguity | QC status |")
        lines.append(f"|---|---:|---:|---:|---:|---:|---:|---|")
        for r in success:
            gc = f"{float(r['gc_fraction']):.4f}" if r["gc_fraction"] != "" else "—"
            lines.append(
                f"| `{r['accession']}` | {r['contig_count']} | {int(r['total_length_bp']):,} | "
                f"{gc} | {r['n50_bp'] or '—'} | {r['n_count']} | {r['ambiguity_count']} | {r['qc_status']} |"
            )
        lines.append(f"")

    if suppressed or failed:
        lines.append(f"## Failed / unavailable records")
        lines.append(f"")
        for r in suppressed + [x for x in failed if x not in not_att]:
            lines.append(f"- `{r['accession']}` ({r['organism']}): **{r['retrieval_status']}** — {r['retrieval_error']}")
        lines.append(f"")

    lines.append(f"## Boundaries and limitations")
    lines.append(f"")
    lines.append(f"- No accession was substituted for any unavailable or suppressed record.")
    lines.append(f"- Source labels, partition assignments, and pilot manifest remain unchanged.")
    lines.append(f"- Raw genome files are stored under `data/genomes/pilot20_v1/` (gitignored).")
    lines.append(f"- No model embeddings, classifier training, CKKS keys, commits or pushes occurred.")
    lines.append(f"- Retrieval used NCBI public FTP via HTTPS. No mirror, alternate account or workaround was used.")
    lines.append(f"- Two taxonomy IDs appear across train/test in the full 1,000-record cohort (pre-existing limitation).")
    lines.append(f"- Species-disjointness and sequence homology have not been verified.")
    lines.append(f"- University synopsis has not been verified in project records.")
    lines.append(f"")
    lines.append(f"## Outputs")
    lines.append(f"")
    lines.append(f"- `data/manifests/bacterial_pilot20_retrieval_receipt.csv`")
    lines.append(f"- `data/manifests/bacterial_pilot20_sequence_qc.csv`")
    lines.append(f"- `data/manifests/bacterial_pilot20_sequence_hashes.csv`")
    lines.append(f"- `data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md` (this file)")
    lines.append(f"")
    lines.append(f"STOP after pilot acquisition. Next authorized action requires owner review and explicit approval.")

    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] Written: {REPORT_MD}")

# ── main ───────────────────────────────────────────────────────────────────

def main():
    run_ts = now_utc()
    print(f"=== HelixGuard Phase 3C Acquisition — {run_ts} ===")
    print(f"Root: {ROOT}")
    print()

    # 1. verify manifest
    print("Step 1: Verify pilot manifest integrity ...")
    rows = verify_pilot_manifest()
    print()

    # 2. acquire each record
    print("Step 2: Acquire 20 pilot genomes from NCBI FTP ...")
    records = []
    for i, row in enumerate(rows, 1):
        acc = row["pilot_requested_accession"]
        print(f"\n[{i}/20] {acc} — {row['organism']} ({row['source_phenotype']}) P{row['original_partition']}")
        rec = acquire_one(row)
        records.append(rec)
        # small courtesy delay between requests
        if i < len(rows):
            time.sleep(0.5)

    print()

    # 3. write outputs
    print("Step 3: Writing output files ...")
    write_csvs(records)
    write_report(records, run_ts)
    print()

    # 4. summary
    success = [r for r in records if r["retrieval_status"] == "SUCCESS"]
    print(f"=== DONE ===")
    print(f"Successful retrievals: {len(success)} / 20")
    total_bytes = sum(int(r["fna_gz_size_bytes"]) for r in success)
    print(f"Total downloaded: {total_bytes:,} bytes ({total_bytes / 1e6:.1f} MB)")
    for r in records:
        status = r["retrieval_status"]
        flag = "✓" if status == "SUCCESS" else "✗"
        print(f"  {flag} {r['accession']:25s}  {status:30s}  {r['organism']}")

    return 0 if len(success) == 20 else 1

if __name__ == "__main__":
    sys.exit(main())

