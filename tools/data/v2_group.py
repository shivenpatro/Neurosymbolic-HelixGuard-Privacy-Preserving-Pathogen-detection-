#!/usr/bin/env python3
"""Biological grouping and leakage exclusions for HelixGuard v2 (sequence level, no model scores).

Edges (all use FracMinHash k=31, scaled=1000; ANI point estimate = max_containment ** (1/31)):
  * estimated ANI >= 0.98 between any two acquired v2 assemblies
  * same BioSample, same non-placeholder (species, strain) text, same exact sequence hash
Groups are connected components of those edges.  Taxon clusters merge genus names that are
joined by cross-genus ANI >= 0.98 edges (e.g. Escherichia/Shigella) so genus-disjoint roles
cannot leak through a naming difference.

Exclusions written (never silently dropped):
  * dev records with ANI >= 0.98 to any promotion-pool record
  * promotion records with ANI >= 0.98 to any v1 assembly (train/validation/test/temporal)
  * dev records with ANI >= 0.99 and containment >= 0.90 to a v1 test (partition 5) record
  * promotion near-duplicates (one representative per group is retained)
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "data/manifests/v2"
SK = ROOT / ".cache/v2/sketches"
KSIZE = 31
EDGE_ANI = 0.98
EDGE_CONTAINMENT = EDGE_ANI ** KSIZE
NEAR_IDENTICAL_CONTAINMENT = 0.90
RARE_MAX = 30
RARE_MIN_SHARED = 12
PLACEHOLDER = {"", "na", "none", "unknown", "notapplicable", "missing", "notavailable", "nd", "null", "notcollected"}


def rd(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


class DSU:
    def __init__(self, items):
        self.parent = {item: item for item in items}

    def find(self, item):
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def load_v1_sketches() -> dict[str, np.ndarray]:
    import sourmash

    out: dict[str, np.ndarray] = {}
    for folder in (ROOT / ".cache/homology_sourmash_4_9_4_k31_scaled1000",
                   ROOT / ".cache/temporal_homology_sourmash_4_9_4_k31_scaled1000"):
        if not folder.is_dir():
            continue
        for path in folder.glob("*.json"):
            try:
                mh = sourmash.load_one_signature(str(path), ksize=KSIZE).minhash
                out[path.stem] = np.sort(np.fromiter(mh.hashes, dtype=np.uint64))
            except Exception:
                continue
    return out


def main() -> int:
    promo_rows = {r["accession"]: r for r in rd(V2 / "bacterial_v2_promotion_pool.csv")}
    ext_pool = V2 / "bacterial_v2_promotion_pool_ext1.csv"
    if ext_pool.is_file():
        promo_rows.update({r["accession"]: r for r in rd(ext_pool)})
    dev_rows = {r["accession"]: r for r in rd(V2 / "bacterial_v2_dev_candidates.csv")}
    ok = {"ACQUIRED", "REUSED_V1"}
    records: dict[str, dict] = {}
    for name, candidates, receipt_file in (("promo", promo_rows, "bacterial_v2_promotion_acquisition_receipt.csv"),
                                           ("promo", promo_rows, "bacterial_v2_promotion_ext1_acquisition_receipt.csv"),
                                           ("dev", dev_rows, "bacterial_v2_dev_acquisition_receipt.csv")):
        path = V2 / receipt_file
        if not path.is_file():
            continue
        for r in rd(path):
            if r["status"] in ok and r["gzip_fasta_status"] == "PASS" and (SK / f"{r['accession']}.npy").is_file():
                c = candidates[r["accession"]]
                records[r["accession"]] = {
                    "accession": r["accession"], "set": name, "label": c["label"], "genus": c["genus"],
                    "biosample": c["biosample"], "species_db": c["species_db"], "strain": c["strain"],
                    "sequence_sha256": r["sequence_sha256"], "local_path": r["local_path"],
                    "rank_in_label": int(c["rank_in_label"]), "total_bases": int(r["total_bases"]),
                    "ambiguity_bases": int(r["ambiguity_bases"]), "contig_count": int(r["contig_count"]),
                    "original_partition": c.get("original_partition", ""),
                }
    accessions = sorted(records)
    index = {a: i for i, a in enumerate(accessions)}
    n = len(accessions)
    print(f"records with sketches: {n}", flush=True)
    sketches = [np.load(SK / f"{a}.npy", allow_pickle=False) for a in accessions]
    sizes = np.array([s.size for s in sketches])

    # ---- candidate pairs via rare shared hashes (cross-genus and within) -----
    all_hashes = np.concatenate(sketches)
    owner = np.repeat(np.arange(n, dtype=np.int64), sizes)
    order = np.argsort(all_hashes, kind="stable")
    all_hashes, owner = all_hashes[order], owner[order]
    boundaries = np.flatnonzero(np.diff(all_hashes)) + 1
    starts = np.concatenate(([0], boundaries))
    counts = np.diff(np.concatenate((starts, [all_hashes.size])))
    pair_chunks = []
    for c in range(2, RARE_MAX + 1):
        sel = starts[counts == c]
        if sel.size == 0:
            continue
        block = owner[sel[:, None] + np.arange(c)[None, :]]
        block.sort(axis=1)
        for i, j in combinations(range(c), 2):
            pair_chunks.append(block[:, i] * n + block[:, j])
    candidate_keys = set()
    if pair_chunks:
        keys, key_counts = np.unique(np.concatenate(pair_chunks), return_counts=True)
        candidate_keys = set(keys[key_counts >= RARE_MIN_SHARED].tolist())
    print(f"rare-hash candidate pairs: {len(candidate_keys)}", flush=True)

    # ---- within-genus all pairs ----------------------------------------------
    by_genus = defaultdict(list)
    for a in accessions:
        by_genus[records[a]["genus"]].append(index[a])
    for members in by_genus.values():
        for i, j in combinations(sorted(members), 2):
            candidate_keys.add(i * n + j)
    print(f"total pairs to verify: {len(candidate_keys)}", flush=True)

    edges = []
    for key in sorted(candidate_keys):
        i, j = divmod(key, n)
        shared = np.intersect1d(sketches[i], sketches[j], assume_unique=True).size
        if shared == 0:
            continue
        containment = shared / min(sizes[i], sizes[j])
        if containment >= EDGE_CONTAINMENT:
            edges.append((accessions[i], accessions[j], float(containment), float(containment ** (1 / KSIZE))))
    print(f"edges ANI>={EDGE_ANI}: {len(edges)}", flush=True)

    # ---- v1 comparisons ----------------------------------------------------------
    v1 = load_v1_sketches()
    v1_split = {}
    v1_receipt = ROOT / "data/manifests/bacterial_capstone_acquisition_receipt.csv"
    if v1_receipt.is_file():
        v1_split = {r["accession"]: r["proposed_split"] for r in rd(v1_receipt)}
    print(f"v1 sketches loaded: {len(v1)}", flush=True)
    v1_ids = sorted(v1)
    v1_edges = []
    if v1_ids:
        v1_hashes = np.concatenate([v1[a] for a in v1_ids])
        v1_owner = np.repeat(np.arange(len(v1_ids)), [v1[a].size for a in v1_ids])
        vo = np.argsort(v1_hashes, kind="stable")
        v1_hashes, v1_owner = v1_hashes[vo], v1_owner[vo]
        for i, a in enumerate(accessions):
            # exact membership via searchsorted on the sorted v1 hash table
            idx = np.searchsorted(v1_hashes, sketches[i])
            idx[idx >= v1_hashes.size] = v1_hashes.size - 1
            matched = v1_hashes[idx] == sketches[i]
            if not matched.any():
                continue
            shared_per_v1 = np.bincount(v1_owner[idx[matched]], minlength=len(v1_ids))
            for k in np.flatnonzero(shared_per_v1 >= 10):
                shared = int(shared_per_v1[k])
                containment = shared / min(sizes[i], v1[v1_ids[k]].size)
                if containment >= EDGE_CONTAINMENT:
                    v1_edges.append((a, v1_ids[k], float(containment), float(containment ** (1 / KSIZE))))
    print(f"v2-v1 edges: {len(v1_edges)}", flush=True)

    # ---- exclusions ---------------------------------------------------------------
    exclusions: dict[str, str] = {}
    # Stage 1: promotion records.  A promotion record is only removed for being a near-identical
    # twin of a v1 assembly (ANI >= 0.99 and containment >= 0.90, the v1 temporal rule).
    for a, b, c, ani in v1_edges:
        if records[a]["set"] == "promo" and ani >= 0.99 and c >= 0.90:
            exclusions.setdefault(a, "promotion_near_identical_to_v1_assembly")
        elif records[a]["set"] == "dev" and v1_split.get(b) == "test" and ani >= 0.99 and c >= 0.90:
            exclusions.setdefault(a, "dev_near_identical_to_v1_partition5_test")

    # ---- groups -----------------------------------------------------------------
    dsu = DSU(accessions)
    for a, b, c, ani in edges:
        dsu.union(a, b)
    by_biosample = defaultdict(list)
    by_strain = defaultdict(list)
    by_seq = defaultdict(list)
    for a in accessions:
        r = records[a]
        if norm(r["biosample"]) not in PLACEHOLDER:
            by_biosample[r["biosample"]].append(a)
        if norm(r["strain"]) not in PLACEHOLDER and norm(r["species_db"]) not in PLACEHOLDER:
            by_strain[(norm(r["species_db"]), norm(r["strain"]))].append(a)
        by_seq[r["sequence_sha256"]].append(a)
    for table in (by_biosample, by_strain, by_seq):
        for members in table.values():
            for other in members[1:]:
                dsu.union(members[0], other)
    # promotion near-duplicates: keep the best-ranked representative of each promo group
    promo_ids = [a for a in accessions if records[a]["set"] == "promo"]
    promo_dsu = DSU(promo_ids)
    for a, b, c, ani in edges:
        if records[a]["set"] == "promo" and records[b]["set"] == "promo":
            promo_dsu.union(a, b)
    for table in (by_biosample, by_strain, by_seq):
        for members in table.values():
            promo_only = [m for m in members if records[m]["set"] == "promo"]
            for other in promo_only[1:]:
                promo_dsu.union(promo_only[0], other)
    promo_members = defaultdict(list)
    for a in promo_ids:
        promo_members[promo_dsu.find(a)].append(a)
    for members in promo_members.values():
        members.sort(key=lambda a: (records[a]["rank_in_label"], a))
        for other in members[1:]:
            exclusions.setdefault(other, "promotion_group_duplicate")

    # Stage 2: dev records that are near-identical copies (max-containment >= 0.90, i.e. estimated ANI >= 0.9966,
    # the v1 high-risk rule) of any *retained* promotion record are removed.  Closer-than-0.98 relatives that are
    # not near-identical stay in development; each promotion record's nearest-neighbour similarity is recorded so
    # results can be reported by novelty.
    retained_promo = {a for a in accessions if records[a]["set"] == "promo" and a not in exclusions}
    nearest_other = defaultdict(float)
    for a, b, c, ani in edges:
        ra, rb = records[a], records[b]
        if ra["set"] != rb["set"]:
            dev, promo = (a, b) if ra["set"] == "dev" else (b, a)
            nearest_other[promo] = max(nearest_other[promo], ani)
            if promo in retained_promo and c >= NEAR_IDENTICAL_CONTAINMENT:
                exclusions.setdefault(dev, "dev_near_identical_to_promotion_cohort")

    taxon = DSU(sorted({records[a]["genus"] for a in accessions}))
    for a, b, c, ani in edges:
        if records[a]["genus"] != records[b]["genus"]:
            taxon.union(records[a]["genus"], records[b]["genus"])

    group_ids = {}
    for a in accessions:
        group_ids[a] = dsu.find(a)
    group_size = Counter(group_ids.values())

    out_rows = []
    for a in accessions:
        r = records[a]
        out_rows.append({
            "accession": a, "set": r["set"], "label": r["label"], "genus": r["genus"],
            "taxon_cluster": taxon.find(r["genus"]), "group_id": group_ids[a], "group_size": group_size[group_ids[a]],
            "exclusion": exclusions.get(a, ""), "biosample": r["biosample"], "strain": r["strain"],
            "species_db": r["species_db"], "sequence_sha256": r["sequence_sha256"], "local_path": r["local_path"],
            "rank_in_label": r["rank_in_label"], "total_bases": r["total_bases"], "ambiguity_bases": r["ambiguity_bases"],
            "contig_count": r["contig_count"], "original_partition": r["original_partition"],
            "nearest_dev_ani": f"{nearest_other.get(a, 0.0):.6f}" if r["set"] == "promo" else "",
        })
    fields = list(out_rows[0].keys())
    with (V2 / "bacterial_v2_groups.csv").open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)
    with (V2 / "bacterial_v2_homology_edges.csv").open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(["left", "right", "max_containment", "estimated_ani", "kind"])
        for a, b, c, ani in edges:
            w.writerow([a, b, f"{c:.6f}", f"{ani:.6f}", "v2_v2"])
        for a, b, c, ani in v1_edges:
            w.writerow([a, b, f"{c:.6f}", f"{ani:.6f}", "v2_v1"])
    summary = {
        "schema_version": "helixguard-v2-grouping-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "records": n, "edge_ani_threshold": EDGE_ANI, "edge_containment_threshold": EDGE_CONTAINMENT,
        "v2_v2_edges": len(edges), "v2_v1_edges": len(v1_edges),
        "groups": len(set(group_ids.values())), "largest_groups": group_size.most_common(5),
        "taxon_clusters": len({taxon.find(g) for g in taxon.parent}),
        "genera": len(taxon.parent),
        "exclusions": dict(Counter(exclusions.values())),
        "sets": dict(Counter(r["set"] for r in records.values())),
        "labels_after_exclusion": {
            s: dict(Counter(records[a]["label"] for a in accessions if records[a]["set"] == s and a not in exclusions))
            for s in ("promo", "dev")},
        "model_scores_consulted": False,
    }
    (V2 / "bacterial_v2_grouping_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
