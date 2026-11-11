"""Exploratory pilot: fungal genomes labelled human-pathogenic (1) or not an established human pathogen (0).

Label source (curated by the project team, one reference genome per species):
  positives  = species in the WHO Fungal Priority Pathogens List 2022 (https://www.who.int/publications/i/item/9789240060241)
               plus long-established human pathogens (dermatophytes, Blastomyces, Sporothrix, further Aspergillus and Candida)
  negatives  = well-studied model, industrial, saprotrophic, mycorrhizal and plant-pathogenic species with no
               established role as human pathogens
This is a weak, small, hand-built label set. Genus is the evaluation group because species within a genus share traits.

Run:  python tools/pilot/prepare_fungi.py          (writes the manifest)
      python tools/pilot/prepare_fungi.py --fetch  (downloads one genome per species with the NCBI Datasets CLI)
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / ".cache/tools/ncbi-datasets/datasets.exe"
OUT_CSV = ROOT / "data/manifests/pilot/fungi_pilot_manifest.csv"
FASTA_DIR = ROOT / ".cache/pilot/fungi_fasta"
ZIP_DIR = ROOT / ".cache/pilot/fungi_zip"

POSITIVE = [
    ("Cryptococcus neoformans", "WHO critical"), ("Candidozyma auris", "WHO critical"),
    ("Aspergillus fumigatus", "WHO critical"), ("Candida albicans", "WHO critical"),
    ("Nakaseomyces glabratus", "WHO high"), ("Histoplasma capsulatum", "WHO high"),
    ("Rhizopus delemar", "WHO high (Mucorales)"), ("Fusarium solani", "WHO high (Fusarium)"),
    ("Candida tropicalis", "WHO high"), ("Candida parapsilosis", "WHO high"),
    ("Cryptococcus gattii", "WHO medium"), ("Coccidioides immitis", "WHO medium"),
    ("Pichia kudriavzeveii", "WHO medium"), ("Talaromyces marneffei", "WHO medium"),
    ("Pneumocystis jirovecii", "WHO medium"), ("Paracoccidioides brasiliensis", "WHO medium"),
    ("Scedosporium apiospermum", "WHO medium"), ("Aspergillus flavus", "established"),
    ("Aspergillus terreus", "established"), ("Blastomyces dermatitidis", "established"),
    ("Trichophyton rubrum", "established dermatophyte"), ("Microsporum canis", "established dermatophyte"),
    ("Sporothrix schenckii", "established"), ("Candida dubliniensis", "established"),
    ("Candida orthopsilosis", "established"),
]
NEGATIVE = [
    "Saccharomyces cerevisiae", "Schizosaccharomyces pombe", "Neurospora crassa", "Kluyveromyces lactis",
    "Yarrowia lipolytica", "Komagataella phaffii", "Eremothecium gossypii", "Trichoderma reesei", "Aspergillus niger",
    "Aspergillus oryzae", "Penicillium chrysogenum", "Podospora anserina", "Chaetomium globosum",
    "Pyricularia oryzae", "Ustilago maydis", "Zymoseptoria tritici", "Botrytis cinerea", "Sclerotinia sclerotiorum",
    "Agaricus bisporus", "Coprinopsis cinerea", "Laccaria bicolor", "Phanerochaete chrysosporium",
    "Scheffersomyces stipitis", "Debaryomyces hansenii", "Rhizophagus irregularis", "Fusarium graminearum",
    "Verticillium dahliae", "Tuber melanosporum",
]


def table():
    rows = [{"species": s, "genus": s.split()[0], "label": 1, "label_basis": basis} for s, basis in POSITIVE]
    rows += [{"species": s, "genus": s.split()[0], "label": 0, "label_basis": "not an established human pathogen"} for s in NEGATIVE]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["species", "genus", "label", "label_basis", "accession"], restval="")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def run(*args, timeout=900):
    return subprocess.run([str(DATASETS), *args], capture_output=True, text=True, timeout=timeout)


def find_accession(species):
    for extra in (["--reference"], ["--assembly-source", "RefSeq"], []):
        result = run("summary", "genome", "taxon", species, *extra, "--limit", "1", "--as-json-lines")
        for line in result.stdout.splitlines():
            try:
                accession = json.loads(line).get("accession")
            except json.JSONDecodeError:
                continue
            if accession:
                return accession
    return None


def fetch(rows):
    FASTA_DIR.mkdir(parents=True, exist_ok=True)
    ZIP_DIR.mkdir(parents=True, exist_ok=True)
    log = []
    for row in rows:
        target = FASTA_DIR / (row["species"].replace(" ", "_") + ".fna")
        if target.exists():
            continue
        accession = find_accession(row["species"])
        if not accession:
            log.append((row["species"], "no assembly found"))
            continue
        archive = ZIP_DIR / f"{accession}.zip"
        result = run("download", "genome", "accession", accession, "--include", "genome", "--filename", str(archive), "--no-progressbar")
        if not archive.exists():
            log.append((row["species"], "download failed: " + result.stderr[-200:]))
            continue
        with zipfile.ZipFile(archive) as z:
            members = [n for n in z.namelist() if n.endswith(".fna")]
            if not members:
                log.append((row["species"], "no fna in archive"))
                continue
            with z.open(members[0]) as src, target.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
        row["accession"] = accession
        archive.unlink(missing_ok=True)
        print("fetched", row["species"], accession, flush=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["species", "genus", "label", "label_basis", "accession"], restval="")
        writer.writeheader()
        writer.writerows(rows)
    print("failures:", log)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()
    data = table()
    print("fungal species:", len(data), "positives", sum(r["label"] for r in data))
    if args.fetch:
        fetch(data)
