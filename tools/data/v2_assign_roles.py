#!/usr/bin/env python3
"""Deterministic role assignment for the HelixGuard v2 development cohort.

Roles: train / selection / calibration_unseen / calibration_seen / unused.
Groups never cross roles.  Selection and calibration_unseen come from taxon clusters that contain
no training record (genus-disjoint).  calibration_seen comes from whole groups of training-side
clusters (group-disjoint, genus-seen).  Uses no model scores.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
BANK = ROOT / "data/features/v2/bank"
CONFIG = ROOT / "configs/capstone_training_v2.json"
SEED = "20261109"
MAX_AMBIGUITY_FRACTION = 0.02
MIN_BANK_WINDOWS = 32


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def rd(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))["cohort"]
    n_train, n_sel, n_cal = cfg["target_training"], cfg["target_selection"], cfg["target_calibration"]
    neg_frac = cfg["target_negative_fraction"]
    out_path = V2 / "bacterial_v2_roles.csv"
    receipt_path = V2 / "bacterial_v2_roles_receipt.json"
    if out_path.exists() or receipt_path.exists():
        print("STOP: roles already frozen (overwrite-protected)", file=sys.stderr)
        return 2

    rows = [r for r in rd(V2 / "bacterial_v2_groups.csv") if r["set"] == "dev"]
    stats = Counter()
    eligible = []
    for r in rows:
        if r["exclusion"]:
            stats["excluded_" + r["exclusion"]] += 1
            continue
        if int(r["total_bases"]) and int(r["ambiguity_bases"]) / int(r["total_bases"]) > MAX_AMBIGUITY_FRACTION:
            stats["excluded_ambiguity_fraction"] += 1
            continue
        bank = BANK / f"{r['accession']}.npz"
        if not bank.is_file():
            stats["excluded_no_bank"] += 1
            continue
        with np.load(bank) as data:
            if len(data["lengths"]) < MIN_BANK_WINDOWS:
                stats["excluded_too_few_windows"] += 1
                continue
        eligible.append(r)
    print(f"eligible after QC/exclusions: {len(eligible)} of {len(rows)}", flush=True)

    cluster_records = defaultdict(list)
    for r in eligible:
        cluster_records[r["taxon_cluster"]].append(r)
    large = {c for c, m in cluster_records.items() if len(m) >= cfg["genus_large_threshold_records"]}
    candidates_novel = sorted((c for c in cluster_records if c not in large), key=lambda c: sha(f"{SEED}|cluster|{c}"))

    def fill(target: int, clusters: list[str], taken: set[str], fraction: float) -> list[str]:
        neg_cap = int(round(target * fraction * 1.08))
        pos_cap = int(round(target * (1 - fraction) * 1.08))
        pos = neg = 0
        chosen = []
        for c in clusters:
            if c in taken:
                continue
            members = cluster_records[c]
            p = sum(m["label"] == "Pathogenic" for m in members)
            q = len(members) - p
            if pos + p > pos_cap or neg + q > neg_cap:
                continue
            chosen.append(c)
            pos += p
            neg += q
            if pos + neg >= target:
                break
        return chosen

    # Genus-disjoint evaluation sets cannot reach 30% negatives: 72% of pathogenic genomes sit in the 20 largest
    # (training-only) clusters, so the remaining small/medium genera are negative-heavy.  Training keeps 30%.
    novel_neg = cfg.get("novel_set_negative_fraction", {"selection": 0.42, "calibration_unseen": 0.45})
    selection_clusters = fill(n_sel, candidates_novel, set(), novel_neg["selection"])
    cal_unseen_clusters = fill(cfg["calibration_roles"]["unseen_genus_records"], candidates_novel,
                               set(selection_clusters), novel_neg["calibration_unseen"])
    novel = set(selection_clusters) | set(cal_unseen_clusters)

    role: dict[str, str] = {}
    for c in selection_clusters:
        for m in cluster_records[c]:
            role[m["accession"]] = "selection"
    for c in cal_unseen_clusters:
        for m in cluster_records[c]:
            role[m["accession"]] = "calibration_unseen"

    # calibration_seen: whole groups from training-side clusters
    seen_target = cfg["calibration_roles"]["seen_genus_group_disjoint_records"]
    groups = defaultdict(list)
    seen_cluster_size = Counter(r["taxon_cluster"] for r in eligible if r["taxon_cluster"] not in novel)
    for r in eligible:
        # only clusters large enough that they keep training members after whole groups are removed
        if r["taxon_cluster"] not in novel and seen_cluster_size[r["taxon_cluster"]] >= 40:
            groups[r["group_id"]].append(r)
    seen_neg_cap = int(round(seen_target * neg_frac * 1.08))
    seen_pos_cap = int(round(seen_target * (1 - neg_frac) * 1.08))
    pos = neg = 0
    for gid in sorted(groups, key=lambda g: sha(f"{SEED}|seen|{g}")):
        members = groups[gid]
        p = sum(m["label"] == "Pathogenic" for m in members)
        q = len(members) - p
        if pos + p > seen_pos_cap or neg + q > seen_neg_cap:
            continue
        for m in members:
            role[m["accession"]] = "calibration_seen"
        pos += p
        neg += q
        if pos + neg >= seen_target:
            break

    # training: remaining, trimmed by diversity rank to the target label mix
    remaining = [r for r in eligible if r["accession"] not in role]
    train_neg_target = int(round(n_train * neg_frac))
    train_pos_target = n_train - train_neg_target
    for label, target in (("Pathogenic", train_pos_target), ("No Pathogenic", train_neg_target)):
        pool = sorted((r for r in remaining if r["label"] == label), key=lambda r: (int(r["rank_in_label"]), r["accession"]))
        for r in pool[:target]:
            role[r["accession"]] = "train"
    for r in eligible:
        role.setdefault(r["accession"], "unused")

    # safety: any calibration_seen genome whose cluster ended with no training member is moved to unused
    train_cluster_set = {r["taxon_cluster"] for r in eligible if role[r["accession"]] == "train"}
    moved = 0
    for r in eligible:
        if role[r["accession"]] == "calibration_seen" and r["taxon_cluster"] not in train_cluster_set:
            role[r["accession"]] = "unused"
            moved += 1
    stats["calibration_seen_moved_to_unused_no_training_cluster"] = moved

    out_rows = []
    for r in eligible:
        out_rows.append({"accession": r["accession"], "role": role[r["accession"]], "label": r["label"],
                         "genus": r["genus"], "taxon_cluster": r["taxon_cluster"], "group_id": r["group_id"],
                         "local_path": r["local_path"], "rank_in_label": r["rank_in_label"],
                         "original_partition": r["original_partition"]})
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(out_rows, key=lambda x: (x["role"], x["accession"])))

    # ---- integrity checks -------------------------------------------------------
    by_role = defaultdict(list)
    for r in out_rows:
        by_role[r["role"]].append(r)
    group_roles = defaultdict(set)
    for r in out_rows:
        if r["role"] != "unused":
            group_roles[r["group_id"]].add(r["role"])
    train_clusters = {r["taxon_cluster"] for r in by_role["train"]}
    checks = {
        "no_group_crosses_roles": all(len(v) == 1 for v in group_roles.values()),
        "selection_genus_disjoint_from_train": not ({r["taxon_cluster"] for r in by_role["selection"]} & train_clusters),
        "calibration_unseen_genus_disjoint_from_train": not ({r["taxon_cluster"] for r in by_role["calibration_unseen"]} & train_clusters),
        "selection_and_cal_unseen_disjoint": not ({r["taxon_cluster"] for r in by_role["selection"]} &
                                                  {r["taxon_cluster"] for r in by_role["calibration_unseen"]}),
        "calibration_seen_has_training_genera": all(r["taxon_cluster"] in train_clusters for r in by_role["calibration_seen"]),
    }
    summary = {role_name: {"records": len(members), "labels": dict(Counter(m["label"] for m in members)),
                           "neg_fraction": round(sum(m["label"] != "Pathogenic" for m in members) / max(len(members), 1), 3),
                           "genera": len({m["genus"] for m in members}),
                           "taxon_clusters": len({m["taxon_cluster"] for m in members})}
               for role_name, members in by_role.items()}
    receipt = {
        "schema_version": "helixguard-v2-roles-v1", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED, "config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        "groups_sha256": hashlib.sha256((V2 / "bacterial_v2_groups.csv").read_bytes()).hexdigest(),
        "roles_sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "eligible_records": len(eligible), "stats": dict(stats), "roles": summary, "integrity_checks": checks,
        "large_training_only_clusters": len(large), "model_scores_consulted": False,
        "meets_minimum_total": summary.get("train", {}).get("records", 0) + summary.get("selection", {}).get("records", 0)
                               + summary.get("calibration_unseen", {}).get("records", 0)
                               + summary.get("calibration_seen", {}).get("records", 0) >= 6000,
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if all(checks.values()) else 3


if __name__ == "__main__":
    sys.exit(main())
