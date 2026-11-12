"""Exploratory pilot: build a human-infecting versus non-human virus table from Virus-Host DB, then fetch genomes.

Label source: Virus-Host DB (Mihara et al., 2016), https://www.genome.jp/virushostdb/ .
  positive  = the database records Homo sapiens (taxon 9606) as a host of the virus
  negative  = the database records hosts and none of them is Homo sapiens
Negatives are split into HARD (non-human vertebrate hosts, the realistic comparison) and EASY (plants, fungi,
invertebrates). Bacteriophages and unclassified families are excluded entirely, because the database also lists
phages and gut-metagenome entries with a human "host" (the sample source). A missing human record is not proof a
virus cannot infect humans: labels are weak and partly noisy.

Run:  python tools/pilot/prepare_virus.py            (table only)
      python tools/pilot/prepare_virus.py --fetch    (also download genomes with NCBI E-utilities)
"""
from __future__ import annotations

import argparse
import csv
import random
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / ".cache/pilot/virushostdb.tsv"
OUT_CSV = ROOT / "data/manifests/pilot/virus_pilot_manifest.csv"
FASTA_DIR = ROOT / ".cache/pilot/virus_fasta"
SEED = 20261112
FAMILY_CAP = 8      # at most this many viruses per family and label, to stop large families dominating
POS_MAX, HARD_MAX, EASY_MAX = 160, 160, 80
MAX_SEGMENTS = 12


def family_of(lineage: str) -> str:
    for token in (t.strip() for t in lineage.split(";")):
        if token.endswith("viridae"):
            return token
    return "unclassified"


def host_class(host_lineage: str) -> str:
    if "Bacteria" in host_lineage or "Archaea" in host_lineage:
        return "prokaryote"
    if "Viridiplantae" in host_lineage:
        return "plant"
    if "Fungi" in host_lineage:
        return "fungus"
    if "Vertebrata" in host_lineage:
        return "vertebrate"
    if "Metazoa" in host_lineage:
        return "invertebrate"
    return "other"


def build_table():
    viruses = {}
    with SRC.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            taxid = row["virus tax id"].strip()
            ids = [i.strip() for i in row["refseq id"].split(",") if i.strip()]
            if not taxid or not ids:
                continue
            entry = viruses.setdefault(taxid, {"name": row["virus name"], "family": family_of(row["virus lineage"]),
                                               "ids": ids[:MAX_SEGMENTS], "hosts": set(), "classes": set()})
            entry["hosts"].add(row["host tax id"].strip())
            entry["classes"].add(host_class(row["host lineage"]))
    rows = []
    # Label-noise filter: Virus-Host DB also lists bacteriophages and gut-metagenome entries with a human "host"
    # (the sample source). They are not human-infecting viruses, so phages and unclassified families are excluded.
    phage_pattern = re.compile(r"phage|microvir|caudovir|podovir|siphovir|myovir|inovir|leviviridae", re.I)
    for taxid, v in viruses.items():
        if phage_pattern.search(v["name"]) or v["family"].startswith("unclassified") or "prokaryote" in v["classes"]:
            continue
        human = "9606" in v["hosts"]
        if human:
            label, kind = 1, "human"
        elif "vertebrate" in v["classes"]:
            label, kind = 0, "hard_negative"
        else:
            label, kind = 0, "easy_negative"
        rows.append({"virus_tax_id": taxid, "name": v["name"], "family": v["family"], "label": label, "kind": kind,
                     "accessions": ";".join(v["ids"]), "host_classes": ";".join(sorted(v["classes"]))})
    rng = random.Random(SEED)
    chosen = []
    for kind, limit in (("human", POS_MAX), ("hard_negative", HARD_MAX), ("easy_negative", EASY_MAX)):
        pool = [r for r in rows if r["kind"] == kind]
        rng.shuffle(pool)
        per_family = defaultdict(int)
        picked = []
        for r in pool:
            if per_family[r["family"]] >= FAMILY_CAP:
                continue
            per_family[r["family"]] += 1
            picked.append(r)
            if len(picked) >= limit:
                break
        chosen += picked
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(chosen[0]))
        writer.writeheader()
        writer.writerows(chosen)
    counts = defaultdict(int)
    for r in chosen:
        counts[r["kind"]] += 1
    print("candidates in database:", len(rows), "| selected:", dict(counts), "| families:", len({r["family"] for r in chosen}))
    return chosen


def efetch(accessions):
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    body = urllib.parse.urlencode({"db": "nuccore", "id": ",".join(accessions), "rettype": "fasta", "retmode": "text"}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=120) as response:
                return response.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(2 + 3 * attempt)
    return ""


def fetch(chosen):
    FASTA_DIR.mkdir(parents=True, exist_ok=True)
    by_acc = {}
    for r in chosen:
        for acc in r["accessions"].split(";"):
            by_acc.setdefault(acc.split(".")[0], r["virus_tax_id"])
    wanted = [a for a, t in by_acc.items() if not (FASTA_DIR / f"{t}.fna").exists()]
    print("accessions to fetch:", len(wanted))
    records = defaultdict(list)
    for start in range(0, len(wanted), 40):
        text = efetch(wanted[start:start + 40])
        for block in re.split(r"(?m)^>", text):
            if not block.strip():
                continue
            header, _, sequence = block.partition("\n")
            acc = header.split()[0].split(".")[0]
            if acc in by_acc:
                records[by_acc[acc]].append(">" + header.split()[0] + "\n" + sequence.strip())
        time.sleep(0.5)
    for taxid, parts in records.items():
        (FASTA_DIR / f"{taxid}.fna").write_text("\n".join(parts) + "\n", encoding="ascii", errors="ignore")
    print("virus FASTA files:", len(list(FASTA_DIR.glob("*.fna"))))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()
    table = build_table()
    if args.fetch:
        fetch(table)
