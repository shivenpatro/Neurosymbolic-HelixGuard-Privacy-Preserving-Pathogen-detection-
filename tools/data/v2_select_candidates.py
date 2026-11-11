#!/usr/bin/env python3
"""HelixGuard v2 cohort candidate selection (metadata only; no sequences, no model scores).

Step A freezes a promotion-cohort candidate pool from the unused PathogenFinder2
2024-strain file (seed 20261110).  Step B ranks development candidates from
PathogenFinder2 partitions 1-4 (seed 20261109) by label and genus round-robin.
Partition 5 and every v1 held-out record are never selected for development.

Outputs are overwrite-protected and hashed.  Run once; delete outputs deliberately
to re-run.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/v2"
OUT = ROOT / "data/manifests/v2"
MAIN = ROOT / "data/source_metadata/METADATA_PF2DB.tsv"
LATER = ROOT / "data/source_metadata/METADATA_2024strain.tsv"
NCBI_DEV = CACHE / "ncbi_dev.csv"
NCBI_LATER = CACHE / "ncbi_later.csv"
V1_RECEIPT = ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv"
V1_TEMPORAL_CAND = ROOT / "data/manifests/bacterial_temporal_candidate_v1.csv"
V1_NCBI = ROOT / "data/reports/phase3e/metadata_lookup_2026-11-07/ncbi_metadata_by_accession.csv"
V1_COHORT = ROOT / "data/manifests/bacterial_cohort_proposed.csv"

DEV_SEED = "20261109"
PROMO_SEED = "20261110"
LABELS = ("Pathogenic", "No Pathogenic")
# Candidate download targets (final training population is 5,600 pos / 2,400 neg;
# the surplus covers download failures and near-duplicate removal).
DEV_CANDIDATE_TARGET = {"Pathogenic": 6400, "No Pathogenic": 2800}
PROMO_POOL_TARGET = {"Pathogenic": 200, "No Pathogenic": 100}
PROMO_GENUS_CAP = 12
MIN_BASES, MAX_BASES, MAX_CONTIGS = 500_000, 13_000_000, 2000


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rd(path: Path, delim: str = ",") -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delim))


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def genus_of(name: str) -> str:
    cleaned = re.sub(r"[\[\]'\"()]", "", name or "").strip()
    tokens = cleaned.split()
    if tokens and tokens[0].lower() == "candidatus":
        tokens = tokens[1:]
    return tokens[0] if tokens else "UNKNOWN"


def quality_ok(meta: dict[str, str]) -> tuple[bool, str]:
    if meta.get("assembly_status") != "current":
        return False, "assembly_not_current"
    if meta.get("taxonomy_check_status") == "Failed":
        return False, "taxonomy_check_failed"
    try:
        length = int(meta.get("total_sequence_length") or 0)
        contigs = int(meta.get("contig_count") or 0)
    except ValueError:
        return False, "missing_assembly_stats"
    if not (MIN_BASES <= length <= MAX_BASES):
        return False, "genome_length_out_of_range"
    if contigs > MAX_CONTIGS:
        return False, "too_many_contigs"
    return True, ""


def round_robin(items: list[dict], seed: str, target: int, cap: int | None = None) -> tuple[list[dict], int]:
    """Deterministic label-stratum round-robin.  Returns (ranked list, rounds used)."""
    strata: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        strata[item["genus"]].append(item)
    for members in strata.values():
        members.sort(key=lambda r: sha(f"{seed}|{r['accession']}"))
    order = sorted(strata, key=lambda g: sha(f"{seed}|stratum|{g}"))
    ranked: list[dict] = []
    rounds = 0
    limit = cap if cap is not None else max(len(m) for m in strata.values())
    for rnd in range(limit):
        layer = [strata[g][rnd] for g in order if rnd < len(strata[g])]
        if not layer:
            break
        rounds = rnd + 1
        if len(ranked) + len(layer) >= target:
            layer.sort(key=lambda r: sha(f"{seed}|last|{r['accession']}"))
            ranked.extend(layer[: target - len(ranked)])
            break
        ranked.extend(layer)
    return ranked, rounds


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    promo_path = OUT / "bacterial_v2_promotion_pool.csv"
    dev_path = OUT / "bacterial_v2_dev_candidates.csv"
    receipt_path = OUT / "bacterial_v2_selection_receipt.json"
    extend_mode = "--extend-promo" in sys.argv
    if not extend_mode:
        for path in (promo_path, dev_path, receipt_path):
            if path.exists():
                print(f"STOP: {path.name} already exists; selection is overwrite-protected", file=sys.stderr)
                return 2

    main_rows = rd(MAIN, "\t")
    later_rows = rd(LATER, "\t")
    ncbi_dev = {r["accession"]: r for r in rd(NCBI_DEV)}
    ncbi_later = {r["accession"]: r for r in rd(NCBI_LATER)}

    # ---- v1 exclusion material -------------------------------------------------
    v1_receipts = {r["accession"]: r for r in rd(V1_RECEIPT)}
    v1_ok = {a: r for a, r in v1_receipts.items() if r["gzip_fasta_status"] == "PASS"
             and r["acquisition_status"] in {"ACQUIRED", "REUSED_VERIFIED_DOWNLOAD", "REUSED_VERIFIED_PILOT"}}
    v1_test = {a for a, r in v1_ok.items() if r["proposed_split"] == "test"}
    v1_all_accessions = set(v1_receipts)
    v1_temporal = {r["accession"] for r in rd(V1_TEMPORAL_CAND)}
    v1_biosamples = {r["biosample_accession"] for r in rd(V1_NCBI) if r.get("biosample_accession") not in (None, "", "NOT_REPORTED")}
    main_by_refseq = {r["Assembly Accession RefSeq"]: r for r in main_rows}
    v1_groups = set()
    for acc in v1_all_accessions:
        row = main_by_refseq.get(acc)
        if row:
            key = (norm(row["Species_DBs"]), norm(row["Strain_DBs"]))
            if key != ("", ""):
                v1_groups.add(key)
    v1_test_groups = {(norm(main_by_refseq[a]["Species_DBs"]), norm(main_by_refseq[a]["Strain_DBs"]))
                      for a in v1_test if a in main_by_refseq} - {("", "")}
    v1_test_biosamples = {ncbi_dev[a]["biosample"] for a in v1_test if a in ncbi_dev}
    main_accessions = set()
    for r in main_rows:
        main_accessions.update({r["Assembly Accession RefSeq"], r["Assembly Accession Genbank"]})
    main_accessions.discard("")

    # ---- Step A: promotion pool ------------------------------------------------
    exclusion = Counter()
    promo_eligible = {label: [] for label in LABELS}
    for row in later_rows:
        acc = row["assembly_accession_refseq"].strip()
        label = row["PathoPhenotype"].strip()
        if label not in LABELS or not acc:
            exclusion["unsupported_label_or_missing_accession"] += 1
            continue
        meta = ncbi_later.get(acc)
        if meta is None:
            exclusion["no_ncbi_metadata"] += 1
            continue
        ok, why = quality_ok(meta)
        if not ok:
            exclusion[why] += 1
            continue
        if not (row["FTP path refseq"].strip() or row["FTP path genbank"].strip()):
            exclusion["missing_ftp_path"] += 1
            continue
        if acc in main_accessions or row["assembly_accession_genbank"].strip() in main_accessions:
            exclusion["overlaps_pathogenfinder2_main_accession"] += 1
            continue
        if acc in v1_temporal or acc in v1_all_accessions:
            exclusion["used_in_v1"] += 1
            continue
        group = (norm(row["Species_DBs"]), norm(row["Strain_DBs"]))
        if group != ("", "") and group in v1_groups:
            exclusion["species_strain_overlaps_v1_cohort"] += 1
            continue
        if meta["biosample"] and meta["biosample"] in v1_biosamples:
            exclusion["biosample_overlaps_v1_cohort"] += 1
            continue
        promo_eligible[label].append({
            "accession": acc, "genbank_accession": row["assembly_accession_genbank"].strip(), "label": label,
            "genus": genus_of(meta["organism_name"]), "organism": meta["organism_name"],
            "strain": meta["infraspecific_strain"] or row["Strain_DBs"], "species_db": row["Species_DBs"],
            "biosample": meta["biosample"], "bioproject": meta["bioproject"],
            "ftp_path_refseq": row["FTP path refseq"].strip(), "ftp_path_genbank": row["FTP path genbank"].strip(),
            "assembly_level": meta["assembly_level"], "total_length": meta["total_sequence_length"],
            "contig_count": meta["contig_count"], "release_date": meta["release_date"],
            "taxonomy_check_status": meta["taxonomy_check_status"], "source_cohort": "pathogenfinder2_2024strain",
        })

    if extend_mode:
        # Append-only extension of the promotion pool (deterministic, same seed/ranking, no model scores).
        ext_path = OUT / "bacterial_v2_promotion_pool_ext1.csv"
        if ext_path.exists():
            print("STOP: extension already exists", file=sys.stderr)
            return 2
        existing = rd(promo_path)
        taken = {r["accession"] for r in existing}
        added: list[dict] = []
        for label, extra in (("Pathogenic", 220), ("No Pathogenic", 10_000)):
            remaining = [r for r in promo_eligible[label] if r["accession"] not in taken]
            ranked, _ = round_robin(remaining, PROMO_SEED + "-ext1", min(extra, len(remaining)), cap=PROMO_GENUS_CAP)
            base = sum(1 for r in existing if r["label"] == label)
            for index, item in enumerate(ranked):
                item["rank_in_label"] = base + index
            added.extend(ranked)
        ext_fields = list(existing[0].keys())
        with ext_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=ext_fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(added)
        info = {"extension_records": len(added), "labels": dict(Counter(r["label"] for r in added)),
                "sha256": file_sha(ext_path), "model_scores_consulted": False,
                "created_at_utc": datetime.now(timezone.utc).isoformat()}
        (OUT / "bacterial_v2_selection_receipt_ext1.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(info, indent=2))
        return 0

    promo_pool: list[dict] = []
    promo_rounds = {}
    for label in LABELS:
        ranked, rounds = round_robin(promo_eligible[label], PROMO_SEED, PROMO_POOL_TARGET[label], cap=PROMO_GENUS_CAP)
        promo_rounds[label] = rounds
        for index, item in enumerate(ranked):
            item["rank_in_label"] = index
        promo_pool.extend(ranked)

    promo_accessions = {r["accession"] for r in promo_pool}
    promo_biosamples = {r["biosample"] for r in promo_pool if r["biosample"]}
    promo_groups = {(norm(r["species_db"]), norm(r["strain"])) for r in promo_pool} - {("", "")}
    promo_groups |= {(norm(r["species_db"]), norm(r["strain"])) for r in promo_pool if False}

    # ---- Step B: development candidates ---------------------------------------
    dev_exclusion = Counter()
    dev_eligible = {label: [] for label in LABELS}
    for row in main_rows:
        if row["Partition"] not in {"1", "2", "3", "4"}:
            continue
        acc = row["Assembly Accession RefSeq"].strip()
        label = row["PathoPhenotype"].strip()
        if label not in LABELS or not acc:
            dev_exclusion["unsupported_label_or_missing_accession"] += 1
            continue
        meta = ncbi_dev.get(acc)
        if meta is None:
            dev_exclusion["no_ncbi_metadata"] += 1
            continue
        ok, why = quality_ok(meta)
        if not ok:
            dev_exclusion[why] += 1
            continue
        if not (row["FTP path refseq"].strip() or row["FTP path genbank"].strip()):
            dev_exclusion["missing_ftp_path"] += 1
            continue
        if acc in promo_accessions:
            dev_exclusion["in_promotion_pool"] += 1
            continue
        group = (norm(row["Species_DBs"]), norm(row["Strain_DBs"]))
        if meta["biosample"] and (meta["biosample"] in promo_biosamples or meta["biosample"] in v1_test_biosamples):
            dev_exclusion["biosample_overlap_with_holdout"] += 1
            continue
        if group != ("", "") and (group in promo_groups or group in v1_test_groups):
            dev_exclusion["species_strain_overlap_with_holdout"] += 1
            continue
        dev_eligible[label].append({
            "accession": acc, "genbank_accession": row["Assembly Accession Genbank"].strip(), "label": label,
            "genus": genus_of(meta["organism_name"]), "organism": meta["organism_name"],
            "strain": meta["infraspecific_strain"] or row["Strain_DBs"], "species_db": row["Species_DBs"],
            "biosample": meta["biosample"], "bioproject": meta["bioproject"],
            "ftp_path_refseq": row["FTP path refseq"].strip(), "ftp_path_genbank": row["FTP path genbank"].strip(),
            "assembly_level": meta["assembly_level"], "total_length": meta["total_sequence_length"],
            "contig_count": meta["contig_count"], "release_date": meta["release_date"],
            "taxonomy_check_status": meta["taxonomy_check_status"], "original_partition": row["Partition"],
            "source_cohort": "pathogenfinder2_main_p1_4",
            "v1_local_path": v1_ok[acc]["local_path"] if acc in v1_ok else "",
        })

    dev_ranked: list[dict] = []
    effective_cap = {}
    for label in LABELS:
        ranked, rounds = round_robin(dev_eligible[label], DEV_SEED, DEV_CANDIDATE_TARGET[label])
        effective_cap[label] = rounds
        for index, item in enumerate(ranked):
            item["rank_in_label"] = index
            item["download_order"] = f"{(index + 1) / DEV_CANDIDATE_TARGET[label]:.8f}"
        dev_ranked.extend(ranked)
    dev_ranked.sort(key=lambda r: (float(r["download_order"]), r["label"], r["accession"]))
    for position, item in enumerate(dev_ranked):
        item["download_position"] = position

    fields = ["accession", "genbank_accession", "label", "genus", "organism", "strain", "species_db", "biosample",
              "bioproject", "ftp_path_refseq", "ftp_path_genbank", "assembly_level", "total_length", "contig_count",
              "release_date", "taxonomy_check_status", "original_partition", "source_cohort", "rank_in_label",
              "download_order", "download_position", "v1_local_path"]
    for path, rows in ((promo_path, promo_pool), (dev_path, dev_ranked)):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    def summary(rows: list[dict]) -> dict:
        return {
            "records": len(rows),
            "labels": dict(Counter(r["label"] for r in rows)),
            "genera": len({r["genus"] for r in rows}),
            "top_genera": dict(Counter(r["genus"] for r in rows).most_common(10)),
            "genera_with_both_labels": len({g for g in {r["genus"] for r in rows}
                                            if {r["label"] for r in rows if r["genus"] == g} == set(LABELS)}),
            "v1_files_reusable": sum(1 for r in rows if r.get("v1_local_path")),
        }

    receipt = {
        "schema_version": "helixguard-v2-selection-receipt-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dev_seed": DEV_SEED, "promotion_seed": PROMO_SEED,
        "model_scores_consulted": False, "sequences_opened": False, "inference_started": False,
        "quality_filter": {"assembly_status": "current", "taxonomy_check_status_not": "Failed",
                           "min_bases": MIN_BASES, "max_bases": MAX_BASES, "max_contigs": MAX_CONTIGS},
        "promotion_pool": summary(promo_pool),
        "promotion_eligible_counts_before_ranking": {k: len(v) for k, v in promo_eligible.items()},
        "promotion_genus_cap_rounds_used": promo_rounds,
        "promotion_exclusions": dict(exclusion),
        "dev_candidates": summary(dev_ranked),
        "dev_eligible_counts_before_ranking": {k: len(v) for k, v in dev_eligible.items()},
        "dev_effective_per_genus_label_cap": effective_cap,
        "dev_exclusions": dict(dev_exclusion),
        "dev_candidate_targets": DEV_CANDIDATE_TARGET,
        "inputs_sha256": {p.name: file_sha(p) for p in (MAIN, LATER, NCBI_DEV, NCBI_LATER, V1_RECEIPT, V1_TEMPORAL_CAND)},
        "outputs_sha256": {promo_path.name: file_sha(promo_path), dev_path.name: file_sha(dev_path)},
        "v1_exclusions": {"v1_accessions": len(v1_all_accessions), "v1_test_records": len(v1_test),
                          "v1_temporal_candidates": len(v1_temporal)},
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
