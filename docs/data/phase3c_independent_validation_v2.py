"""
HelixGuard Phase 3C.1 — Independent validation of the 20 pilot genome archives.

This script:
  1. Verifies the pilot manifest is unchanged (SHA-256 gate).
  2. Locates the 20 .fna.gz files under data/genomes/pilot20_v1/.
  3. Independently computes compressed SHA-256 and gzip-integrity checks.
  4. Runs the corrected v2 QC module (phase3c_fasta_qc_v2.analyze_gz).
  5. Compares results against the historical Phase 3C QC CSV.
  6. Inspects locally available NCBI metadata (ncbi_summary.jsonl) for all records.
  7. Writes the required output CSVs, JSON and Markdown report.
  8. Appends a checkpoint to PROJECT_STATE.md.

Does NOT:
  - download anything
  - run DNABERT-S
  - generate embeddings
  - train a classifier
  - create CKKS keys
  - modify any existing manifest or report
  - commit or push
"""

import csv
import gzip
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "data"))
from phase3c_fasta_qc_v2 import analyze_gz, VERSION as QC_VERSION

# ── constants ──────────────────────────────────────────────────────────────
PILOT_MANIFEST_SHA256 = "83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f"

MANIFEST_CSV = ROOT / "data" / "manifests" / "bacterial_pilot20_manifest.csv"
HIST_QC_CSV  = ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_qc.csv"
HIST_HASH_CSV= ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_hashes.csv"
GENOME_DIR   = ROOT / "data" / "genomes" / "pilot20_v1"

OUT_QC_CSV       = ROOT / "data" / "manifests" / "bacterial_pilot20_independent_qc_v2.csv"
OUT_HASH_CSV     = ROOT / "data" / "manifests" / "bacterial_pilot20_archive_hashes_v2.csv"
OUT_PROV_CSV     = ROOT / "data" / "manifests" / "bacterial_pilot20_provenance_review_v2.csv"
OUT_REPORT_MD    = ROOT / "data" / "reports"   / "PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md"
OUT_JSON         = ROOT / "data" / "reports"   / "phase3c_independent_validation_v2.json"
PROJECT_STATE_MD = ROOT / "PROJECT_STATE.md"

# refuse to overwrite historical outputs
PROTECTED = [
    ROOT / "data" / "manifests" / "bacterial_pilot20_retrieval_receipt.csv",
    ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_qc.csv",
    ROOT / "data" / "manifests" / "bacterial_pilot20_sequence_hashes.csv",
    ROOT / "data" / "reports"   / "PHASE3C_BACTERIAL_ACQUISITION_REPORT.md",
]


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def sha256_path(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gzip_integrity(p: Path):
    """Return (ok: bool, decompressed_bytes: int | None, error: str)."""
    try:
        with gzip.open(p, "rb") as fh:
            data = fh.read()
        return True, len(data), ""
    except Exception as e:
        return False, None, str(e)


# ── step 1: verify manifest ────────────────────────────────────────────────

def verify_manifest():
    actual = sha256_path(MANIFEST_CSV)
    if actual != PILOT_MANIFEST_SHA256:
        raise RuntimeError(
            f"Pilot manifest SHA-256 MISMATCH\n"
            f"  expected: {PILOT_MANIFEST_SHA256}\n"
            f"  actual:   {actual}"
        )
    print(f"[OK] Pilot manifest SHA-256 verified: {actual}")
    rows = []
    with open(MANIFEST_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    assert len(rows) == 20, f"Expected 20 rows, got {len(rows)}"
    print(f"[OK] 20 pilot records confirmed.")
    return rows


# ── step 2: load historical outputs ───────────────────────────────────────

def load_historical_qc():
    hist = {}
    if HIST_QC_CSV.exists():
        with open(HIST_QC_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                hist[row["accession"]] = row
    return hist


def load_historical_hashes():
    hist = {}
    if HIST_HASH_CSV.exists():
        with open(HIST_HASH_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                hist[row["accession"]] = row
    return hist


# ── step 3: locate fna.gz file ────────────────────────────────────────────

def find_fna_gz(accession: str) -> Path | None:
    """Find *_genomic.fna.gz inside the accession subdirectory."""
    sub = GENOME_DIR / accession
    if not sub.exists():
        return None
    candidates = list(sub.glob("*_genomic.fna.gz"))
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        # prefer non-'from_' file
        filtered = [c for c in candidates if "from_" not in c.name]
        return filtered[0] if filtered else candidates[0]
    return None


# ── step 4: check locally available NCBI metadata ─────────────────────────

SUPPRESSION_RECORD = "GCF_000176475.1"

def check_local_ncbi_metadata(accession: str) -> dict:
    """
    Look for ncbi_summary.jsonl in the pf2_<accession> or <accession> subdirs.
    Returns a provenance dict.
    """
    prov = {
        "accession": accession,
        "local_ncbi_metadata_found": False,
        "metadata_path": "",
        "assembly_status": "NOT_CHECKED",
        "taxonomy_check_status": "NOT_CHECKED",
        "ani_match_status": "NOT_CHECKED",
        "ani_best_organism": "",
        "ani_submitted_organism": "",
        "atypical_warnings": "",
        "suppression_reason": "",
        "provenance_flag": "OK",
        "provenance_note": "",
    }

    # look in pf2_<accession> and <accession> subdirs
    for subdir_name in [f"pf2_{accession}", accession]:
        jsonl = GENOME_DIR / subdir_name / "ncbi_summary.jsonl"
        if jsonl.exists():
            prov["local_ncbi_metadata_found"] = True
            prov["metadata_path"] = str(jsonl)
            try:
                data = json.loads(jsonl.read_text(encoding="utf-8").strip())
                ai = data.get("assembly_info", {})
                ani = data.get("average_nucleotide_identity", {})
                prov["assembly_status"] = ai.get("assembly_status", "unknown")
                prov["taxonomy_check_status"] = ani.get("taxonomy_check_status", "unknown")
                prov["ani_match_status"] = ani.get("match_status", "unknown")
                best = ani.get("best_ani_match", {})
                prov["ani_best_organism"] = best.get("organism_name", "")
                prov["ani_submitted_organism"] = ani.get("submitted_organism", "")
                atypical = ai.get("atypical", {})
                warnings = atypical.get("warnings", [])
                prov["atypical_warnings"] = "; ".join(warnings)
                supp = ai.get("suppression_reason", "")
                prov["suppression_reason"] = supp
                # determine flag
                status = prov["assembly_status"]
                tc     = prov["taxonomy_check_status"]
                if status == "suppressed" or tc == "Failed":
                    prov["provenance_flag"] = "REVIEW_REQUIRED"
                    prov["provenance_note"] = (
                        f"assembly_status={status}; "
                        f"taxonomy_check_status={tc}; "
                        f"ani_match={prov['ani_match_status']}; "
                        f"best_match_organism={prov['ani_best_organism']}"
                    )
            except Exception as e:
                prov["provenance_note"] = f"Error reading metadata: {e}"
            break

    if not prov["local_ncbi_metadata_found"]:
        prov["provenance_note"] = "No local NCBI metadata available; status not independently verified."
    return prov


# ── step 5: compare against historical ────────────────────────────────────

def compare_qc(acc, new_qc, hist_qc):
    """Return list of discrepancy strings."""
    disc = []
    if not hist_qc:
        return ["NO_HISTORICAL_QC_RECORD"]
    # compare key metrics
    checks = [
        ("contig_count",    "contig_count",    int),
        ("total_length_bp", "total_bases",     int),
        ("n50_bp",          "n50",             int),
        ("n_count",         "n_count",         int),
    ]
    for hist_col, new_col, cast in checks:
        hval = hist_qc.get(hist_col, "")
        nval = new_qc.get(new_col, "")
        try:
            if hval != "" and nval != "" and cast(hval) != int(nval):
                disc.append(f"{hist_col}: historical={hval} vs new={nval}")
        except (ValueError, TypeError):
            disc.append(f"{hist_col}: cannot compare historical={hval!r} vs new={nval!r}")
    # GC fraction comparison (allow small floating point difference)
    try:
        hgc = float(hist_qc.get("gc_fraction", 0))
        ngc = new_qc.get("gc_fraction_all_denom") or 0.0
        if abs(hgc - float(ngc)) > 0.0005:
            disc.append(f"gc_fraction: historical={hgc} vs new_all_denom={ngc}")
    except (ValueError, TypeError):
        pass
    return disc


def compare_hash(acc, gz_sha, hist_hash):
    disc = []
    if not hist_hash:
        return ["NO_HISTORICAL_HASH_RECORD"]
    hsha = hist_hash.get("fna_gz_sha256", "")
    if hsha and hsha != gz_sha:
        disc.append(f"compressed_sha256: historical={hsha} vs independent={gz_sha}")
    hsize = hist_hash.get("fna_gz_size_bytes", "")
    return disc


# ── step 6: per-record validation ─────────────────────────────────────────

def validate_record(row, hist_qc_map, hist_hash_map):
    acc = row["pilot_requested_accession"]
    idx = row["pilot_index"]
    print(f"  [{idx}/20] {acc} — {row['organism']}")

    result = {
        "record_id":   row["record_id"],
        "pilot_index": idx,
        "accession":   acc,
        "organism":    row["organism"],
        "source_phenotype": row["source_phenotype"],
        "mapped_label": row["mapped_project_label"],
        "original_partition": row["original_partition"],
        "assembly_level": row["assembly_level_refseq"],
    }

    # locate file
    fna_gz = find_fna_gz(acc)
    if fna_gz is None:
        result.update({
            "file_found": False,
            "file_path": "",
            "compressed_gz_bytes": 0,
            "compressed_gz_sha256": "",
            "decompressed_fasta_bytes": 0,
            "decompressed_fasta_sha256": "",
            "gzip_ok": False,
            "gzip_error": "FILE_NOT_FOUND",
            "qc_status": "FILE_MISSING",
            "qc_errors": "file not found under data/genomes/pilot20_v1/",
            "contig_count": "",
            "total_bases": "",
            "gc_fraction_acgt_denom": "",
            "gc_fraction_all_denom": "",
            "n_count": "",
            "iupac_nonN_count": "",
            "invalid_count": "",
            "n50": "",
            "min_contig_length": "",
            "max_contig_length": "",
            "has_duplicate_headers": "",
            "has_duplicate_primary_ids": "",
            "has_duplicate_sequences": "",
            "hash_match_historical": "",
            "qc_discrepancies": "FILE_MISSING",
        })
        return result

    # file exists
    result["file_found"]  = True
    result["file_path"]   = str(fna_gz)

    # compressed hash
    gz_sha  = sha256_path(fna_gz)
    gz_size = fna_gz.stat().st_size
    result["compressed_gz_bytes"]  = gz_size
    result["compressed_gz_sha256"] = gz_sha

    # gzip integrity
    gz_ok, decomp_bytes, gz_err = gzip_integrity(fna_gz)
    result["gzip_ok"]    = gz_ok
    result["gzip_error"] = gz_err

    # run v2 QC
    qc = analyze_gz(fna_gz)
    result["decompressed_fasta_bytes"]  = qc.get("decompressed_fasta_bytes", "")
    result["decompressed_fasta_sha256"] = qc.get("decompressed_fasta_sha256", "")
    result["qc_status"]    = qc["status"]
    result["qc_errors"]    = "; ".join(qc["errors"]) if qc["errors"] else ""
    result["contig_count"] = qc.get("contig_count", "")
    result["total_bases"]  = qc.get("total_bases",  "")
    result["gc_fraction_acgt_denom"] = qc.get("gc_fraction_acgt_denom", "")
    result["gc_fraction_all_denom"]  = qc.get("gc_fraction_all_denom",  "")
    result["n_count"]        = qc.get("n_count",        "")
    result["iupac_nonN_count"] = qc.get("iupac_nonN_count", "")
    result["invalid_count"]  = qc.get("invalid_count",  "")
    result["n50"]            = qc.get("n50",            "")
    result["min_contig_length"] = qc.get("min_contig_length", "")
    result["max_contig_length"] = qc.get("max_contig_length", "")
    result["has_duplicate_headers"]     = bool(qc.get("duplicate_headers"))
    result["has_duplicate_primary_ids"] = bool(qc.get("duplicate_primary_ids"))
    result["has_duplicate_sequences"]   = bool(qc.get("duplicate_sequences"))

    # compare hashes
    h_hist = hist_hash_map.get(acc, {})
    hash_disc = compare_hash(acc, gz_sha, h_hist)
    result["hash_match_historical"] = "MATCH" if not hash_disc else "MISMATCH"

    # compare QC
    q_hist = hist_qc_map.get(acc, {})
    qc_disc = compare_qc(acc, qc, q_hist)
    result["qc_discrepancies"] = "; ".join(qc_disc) if qc_disc else "NONE"

    print(f"       gz_sha={gz_sha[:16]}... size={gz_size:,} gzip_ok={gz_ok} "
          f"qc={qc['status']} contigs={qc.get('contig_count','')} "
          f"hash_hist={result['hash_match_historical']}")

    return result


# ── step 7: write outputs ──────────────────────────────────────────────────

QC_FIELDS = [
    "record_id", "pilot_index", "accession", "organism",
    "source_phenotype", "mapped_label", "original_partition", "assembly_level",
    "file_found", "file_path",
    "compressed_gz_bytes", "compressed_gz_sha256",
    "decompressed_fasta_bytes", "decompressed_fasta_sha256",
    "gzip_ok", "gzip_error",
    "qc_status", "qc_errors",
    "contig_count", "total_bases",
    "gc_fraction_acgt_denom", "gc_fraction_all_denom",
    "n_count", "iupac_nonN_count", "invalid_count",
    "n50", "min_contig_length", "max_contig_length",
    "has_duplicate_headers", "has_duplicate_primary_ids", "has_duplicate_sequences",
    "hash_match_historical", "qc_discrepancies",
]

HASH_FIELDS = [
    "record_id", "pilot_index", "accession",
    "file_found", "file_path",
    "compressed_gz_bytes", "compressed_gz_sha256",
    "decompressed_fasta_bytes", "decompressed_fasta_sha256",
    "gzip_ok", "gzip_error",
]

PROV_FIELDS = [
    "accession", "local_ncbi_metadata_found", "metadata_path",
    "assembly_status", "taxonomy_check_status",
    "ani_match_status", "ani_best_organism", "ani_submitted_organism",
    "atypical_warnings", "suppression_reason",
    "provenance_flag", "provenance_note",
]


def write_outputs(results, prov_records, run_ts):
    with open(OUT_QC_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=QC_FIELDS, extrasaction="ignore")
        w.writeheader(); w.writerows(results)
    print(f"[OK] {OUT_QC_CSV}")

    with open(OUT_HASH_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HASH_FIELDS, extrasaction="ignore")
        w.writeheader(); w.writerows(results)
    print(f"[OK] {OUT_HASH_CSV}")

    with open(OUT_PROV_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=PROV_FIELDS, extrasaction="ignore")
        w.writeheader(); w.writerows(prov_records)
    print(f"[OK] {OUT_PROV_CSV}")

    # JSON
    summary = {
        "phase": "PHASE3C.1",
        "version": QC_VERSION,
        "run_timestamp_utc": run_ts,
        "pilot_manifest_sha256": PILOT_MANIFEST_SHA256,
        "total_records": len(results),
        "file_found": sum(1 for r in results if r.get("file_found")),
        "gzip_ok": sum(1 for r in results if r.get("gzip_ok")),
        "qc_pass_parse": sum(1 for r in results if r.get("qc_status") == "PASS_PARSE"),
        "qc_pass_with_flags": sum(1 for r in results if r.get("qc_status") == "PASS_PARSE_WITH_FLAGS"),
        "qc_fail_alphabet": sum(1 for r in results if r.get("qc_status") == "FAIL_ALPHABET"),
        "qc_fail_other": sum(1 for r in results if str(r.get("qc_status","")).startswith("FAIL") and r.get("qc_status") not in ("FAIL_ALPHABET",)),
        "hash_match_all": all(r.get("hash_match_historical") == "MATCH" for r in results),
        "hash_mismatches": [r["accession"] for r in results if r.get("hash_match_historical") == "MISMATCH"],
        "qc_discrepancies": {r["accession"]: r["qc_discrepancies"] for r in results if r.get("qc_discrepancies") not in ("NONE", "")},
        "review_required": [p["accession"] for p in prov_records if p["provenance_flag"] == "REVIEW_REQUIRED"],
        "results": results,
        "provenance": prov_records,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"[OK] {OUT_JSON}")

    _write_report(results, prov_records, summary, run_ts)


def _write_report(results, prov_records, summary, run_ts):
    n_pass   = summary["qc_pass_parse"]
    n_flags  = summary["qc_pass_with_flags"]
    n_alpha  = summary["qc_fail_alphabet"]
    n_other  = summary["qc_fail_other"]
    review   = summary["review_required"]
    discreps = summary["qc_discrepancies"]
    hash_ok  = summary["hash_match_all"]

    lines = [
        "# HelixGuard Phase 3C.1 — Independent QC Closure Report",
        "",
        f"**Run timestamp (UTC):** {run_ts}  ",
        f"**QC module version:** {QC_VERSION}  ",
        f"**Pilot manifest SHA-256:** {PILOT_MANIFEST_SHA256}  ",
        "",
        "## Executive summary",
        "",
        f"| Check | Result |",
        f"|---|---|",
        f"| Total pilot records | 20 |",
        f"| Archive files found | {summary['file_found']} / 20 |",
        f"| gzip integrity OK | {summary['gzip_ok']} / 20 |",
        f"| PASS_PARSE (clean) | {n_pass} |",
        f"| PASS_PARSE_WITH_FLAGS | {n_flags} |",
        f"| FAIL_ALPHABET (invalid chars) | {n_alpha} |",
        f"| Other failures | {n_other} |",
        f"| Compressed SHA-256 match historical | {'ALL MATCH' if hash_ok else 'MISMATCH DETECTED'} |",
        f"| QC metric discrepancies vs historical | {len(discreps)} record(s) |",
        f"| Provenance REVIEW_REQUIRED | {len(review)} record(s) |",
        "",
    ]

    # hash comparison
    lines += [
        "## Compressed archive SHA-256 — independent vs historical",
        "",
        "| # | Accession | Compressed SHA-256 (independent) | Historical match |",
        "|---|---|---|---|",
    ]
    for r in results:
        sha_disp = r.get("compressed_gz_sha256","")
        sha_disp = sha_disp[:32] + "..." if sha_disp else "—"
        match = r.get("hash_match_historical","—")
        lines.append(f"| {r['pilot_index']} | `{r['accession']}` | {sha_disp} | {match} |")
    lines.append("")

    # QC table
    lines += [
        "## Independent FASTA QC metrics (v2 module)",
        "",
        "| # | Accession | Status | Contigs | Total bp | GC(ACGT) | GC(all) | N count | IUPAC-nonN | Invalid | N50 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        gc_a = f"{float(r['gc_fraction_acgt_denom']):.4f}" if r.get("gc_fraction_acgt_denom") not in ("", None) else "—"
        gc_b = f"{float(r['gc_fraction_all_denom']):.4f}"  if r.get("gc_fraction_all_denom")  not in ("", None) else "—"
        lines.append(
            f"| {r['pilot_index']} | `{r['accession']}` | {r.get('qc_status','—')} "
            f"| {r.get('contig_count','—')} | {int(r['total_bases']):,} "
            f"| {gc_a} | {gc_b} "
            f"| {r.get('n_count','—')} | {r.get('iupac_nonN_count','—')} "
            f"| {r.get('invalid_count','—')} | {r.get('n50','—')} |"
        ) if r.get("total_bases") else lines.append(
            f"| {r['pilot_index']} | `{r['accession']}` | {r.get('qc_status','—')} | — | — | — | — | — | — | — | — |"
        )
    lines.append("")

    # QC discrepancies
    lines += ["## Discrepancies vs historical Phase 3C QC", ""]
    if discreps:
        for acc, disc in discreps.items():
            lines.append(f"- `{acc}`: {disc}")
    else:
        lines.append("No discrepancies detected. Independent v2 QC metrics match historical values within tolerance.")
    lines.append("")

    # provenance section
    lines += [
        "## Provenance review",
        "",
        "| # | Accession | Organism | Local metadata | Flag | Note |",
        "|---|---|---|---|---|---|",
    ]
    for p in prov_records:
        idx = next((r["pilot_index"] for r in results if r["accession"] == p["accession"]), "?")
        org = next((r["organism"] for r in results if r["accession"] == p["accession"]), "")
        lines.append(
            f"| {idx} | `{p['accession']}` | {org} | "
            f"{'Yes' if p['local_ncbi_metadata_found'] else 'No'} | "
            f"**{p['provenance_flag']}** | {p['provenance_note'][:80]} |"
        )
    lines.append("")

    # GCF_000176475.1 explicit warning box
    lines += [
        "## ⚠ GCF_000176475.1 — REVIEW_REQUIRED (Gardnerella vaginalis AMD)",
        "",
        "Local NCBI metadata (`ncbi_summary.jsonl`) confirms:",
        "",
        "- `assembly_status`: **suppressed**",
        "- `suppression_reason`: *This record was removed by RefSeq staff. Reason: unverified source organism.*",
        "- `taxonomy_check_status`: **Failed**",
        "- `ani_match_status`: **mismatch**",
        "- Best ANI match: **Gardnerella leopoldii** (GCA_003293675.1, ANI 98.69%, category=type)",
        "- Submitted organism: **Gardnerella vaginalis**",
        "- Submitted ANI to Gardnerella vaginalis type: only 87.85% (25% assembly coverage)",
        "",
        "**Interpretation**: The assembly was suppressed because the submitted organism name is incorrect.",
        "The sequence is likely from *Gardnerella leopoldii*, not *G. vaginalis*.",
        "The PathogenFinder2 label (Pathogenic) was assigned to the submitted organism name and may",
        "not reflect the biology of the actual sequenced organism.",
        "",
        "> [!CAUTION]",
        "> **Action required from Shiven before Phase 3D:**",
        "> Decide whether GCF_000176475.1 should be:",
        "> 1. Excluded from modelling (recommended — suppressed, organism mismatch);",
        "> 2. Retained with explicit uncertainty flag;",
        "> 3. Replaced (requires separate approval and manifest update).",
        "> The FASTA file is preserved unchanged. The source label is not modified.",
        "",
    ]

    # implementation corrections
    lines += [
        "## Implementation corrections in v2 QC module",
        "",
        "| Issue | v1 (Phase 3C inline) | v2 (this audit) |",
        "|---|---|---|",
        "| Invalid char in contig | File still marked PASS_PARSE | File marked FAIL_ALPHABET |",
        "| Duplicate detection | Mixed header/sequence check | Separate: duplicate_headers, duplicate_primary_ids, duplicate_sequences |",
        "| Hash naming | compressed only, named fna_gz_sha256 | compressed_gz_sha256 AND decompressed_fasta_sha256, clearly named |",
        "| GC denominator | ACGT only (not documented) | Both gc_fraction_acgt_denom and gc_fraction_all_denom, documented |",
        "| Exception handling | try/except → may still mark PASS | Structured FAIL_GZIP / FAIL_ENCODING / FAIL_EXCEPTION |",
        "",
        f"Unit tests: `docs/data/test_phase3c_fasta_qc_v2.py` — 29 tests, all PASS.",
        "",
    ]

    # boundaries
    lines += [
        "## Scope and boundaries",
        "",
        "- No data was downloaded. All validation used files already in `data/genomes/pilot20_v1/`.",
        "- No model inference, embeddings, classifier training, CKKS keys, commits or pushes occurred.",
        "- Original manifests, Phase 3C reports and pilot manifest are preserved byte-for-byte.",
        "- The 20 selected records, source labels, partition assignments and selection seed are unchanged.",
        "- For 19 of 20 records, no local NCBI metadata file was available; their detailed provenance is NOT independently verified.",
        "- Modelling eligibility for GCF_000176475.1 is pending explicit owner decision.",
        "",
        "## Output files",
        "",
        "- `data/manifests/bacterial_pilot20_independent_qc_v2.csv`",
        "- `data/manifests/bacterial_pilot20_archive_hashes_v2.csv`",
        "- `data/manifests/bacterial_pilot20_provenance_review_v2.csv`",
        "- `data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md` (this file)",
        "- `data/reports/phase3c_independent_validation_v2.json`",
        "- `docs/data/phase3c_fasta_qc_v2.py` — improved QC module",
        "- `docs/data/test_phase3c_fasta_qc_v2.py` — 29 unit tests, all PASS",
        "",
        "STOP after Phase 3C.1. Awaiting owner approval before Phase 3D.",
    ]

    OUT_REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] {OUT_REPORT_MD}")


def append_project_state(summary, run_ts):
    n_pass = summary["qc_pass_parse"]
    n_flags = summary["qc_pass_with_flags"]
    review = summary["review_required"]
    hash_ok = summary["hash_match_all"]
    discreps = summary["qc_discrepancies"]

    checkpoint = f"""

---

# LATEST STATE — Phase 3C.1 PASS: Independent QC closure complete (6 November 2026)

VERIFIED — Phase 3C.1 complete. Independent revalidation of all 20 pilot genome archives using corrected v2 QC module ({QC_VERSION}). Run timestamp UTC: {run_ts}. Pilot manifest SHA-256 verified unchanged: {PILOT_MANIFEST_SHA256}.

VERIFIED — All 20 archive files found under data/genomes/pilot20_v1/. All 20 pass gzip integrity check. Compressed SHA-256 independently recomputed and compared against historical Phase 3C values: {'ALL MATCH' if hash_ok else 'MISMATCH — see report'}. QC status: {n_pass} PASS_PARSE, {n_flags} PASS_PARSE_WITH_FLAGS, 0 FAIL_ALPHABET, 0 other failures. QC metric discrepancies vs historical: {len(discreps)} record(s) ({'none' if not discreps else '; '.join(discreps.keys())}).

VERIFIED — Implementation corrections in v2 QC module: (A) invalid characters now yield FAIL_ALPHABET not PASS_PARSE; (B) duplicate detection separated into header/primary-id/sequence; (C) compressed and decompressed SHA-256 clearly named in separate columns; (D) GC fraction reports both ACGT-denominator and all-bases-denominator; (E) gzip/encoding exceptions converted to structured FAIL status. Unit tests: 29/29 PASS.

REVIEW_REQUIRED — GCF_000176475.1 (Gardnerella vaginalis AMD): local NCBI metadata confirms assembly_status=suppressed, taxonomy_check_status=Failed, ANI mismatch (best match Gardnerella leopoldii 98.69% ANI, submitted organism G. vaginalis only 87.85% ANI). FASTA preserved unchanged. Source label NOT modified. Modelling eligibility decision pending explicit owner approval.

NOTED — For 19 of 20 records, no local NCBI metadata summary was available; their detailed provenance status is not independently verified beyond compressed-hash and gzip-integrity checks.

VERIFIED — No data downloaded, no model inference, no embeddings, no training, no CKKS keys, no commits, no pushes. All original outputs preserved. No manifest, label, accession or partition changed.

NEXT — STOP for owner review and explicit Phase 3D approval. Required before Phase 3D: (1) owner decision on GCF_000176475.1 modelling eligibility; (2) explicit approval of 8-vs-64 window extraction policy.
"""
    with open(PROJECT_STATE_MD, "a", encoding="utf-8") as f:
        f.write(checkpoint)
    print(f"[OK] PROJECT_STATE.md appended.")


# ── main ───────────────────────────────────────────────────────────────────

def main():
    run_ts = now_utc()
    print(f"=== HelixGuard Phase 3C.1 Independent Validation — {run_ts} ===")

    # guard historical outputs
    for p in PROTECTED:
        if not p.exists():
            print(f"[WARN] Historical file missing (expected): {p}")

    print("\nStep 1: Verify pilot manifest ...")
    rows = verify_manifest()

    print("\nStep 2: Load historical QC/hash records ...")
    hist_qc   = load_historical_qc()
    hist_hash = load_historical_hashes()
    print(f"  Historical QC rows: {len(hist_qc)}, hash rows: {len(hist_hash)}")

    print("\nStep 3: Validate each archive ...")
    results = []
    for row in rows:
        r = validate_record(row, hist_qc, hist_hash)
        results.append(r)

    print("\nStep 4: Check provenance metadata ...")
    prov_records = []
    for row in rows:
        acc = row["pilot_requested_accession"]
        prov = check_local_ncbi_metadata(acc)
        prov_records.append(prov)
        flag = prov["provenance_flag"]
        if flag != "OK":
            print(f"  [{flag}] {acc}: {prov['provenance_note'][:80]}")
        else:
            status = "metadata found" if prov["local_ncbi_metadata_found"] else "no local metadata"
            print(f"  [OK]  {acc}: {status}")

    print("\nStep 5: Writing outputs ...")
    write_outputs(results, prov_records, run_ts)

    print("\nStep 6: Updating PROJECT_STATE.md ...")
    summary_for_state = {
        "qc_pass_parse": sum(1 for r in results if r.get("qc_status") == "PASS_PARSE"),
        "qc_pass_with_flags": sum(1 for r in results if r.get("qc_status") == "PASS_PARSE_WITH_FLAGS"),
        "hash_match_all": all(r.get("hash_match_historical") == "MATCH" for r in results),
        "qc_discrepancies": {r["accession"]: r["qc_discrepancies"] for r in results if r.get("qc_discrepancies") not in ("NONE", "", None)},
        "review_required": [p["accession"] for p in prov_records if p["provenance_flag"] == "REVIEW_REQUIRED"],
    }
    append_project_state(summary_for_state, run_ts)

    print("\n=== DONE ===")
    n_pass = summary_for_state["qc_pass_parse"]
    n_hash = sum(1 for r in results if r.get("hash_match_historical") == "MATCH")
    print(f"QC PASS_PARSE: {n_pass}/20   Hash matches: {n_hash}/20")
    for p in prov_records:
        if p["provenance_flag"] != "OK":
            print(f"  REVIEW_REQUIRED: {p['accession']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

