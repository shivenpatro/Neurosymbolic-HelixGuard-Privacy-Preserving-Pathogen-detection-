"""Build a ready-to-upload test folder (test_inputs/) for the HelixGuard screening page.

Decompresses a handful of development genomes (never the sealed holdout), writes edge-case files, and writes the
AMR evidence upload set. With --verify it also posts the AMR set to the running local service and records the outcome.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "test_inputs"

GENOMES = [
    # accession, file name, what to expect (observed in the 11 Nov 2026 service run, verdict and band only)
    ("GCF_001319605.1", "01_yersinia_pathogen_familiar.fna", "Yersinia, labelled pathogenic; observed LIKELY, band FAMILIAR"),
    ("GCF_018784695.1", "02_eubacterium_labelled_pathogen.fna", "Eubacterium, labelled pathogenic; observed UNLIKELY, band DISTANT (a miss)"),
    ("GCF_003475605.1", "03_collinsella_non_pathogen.fna", "Collinsella, labelled non-pathogenic; observed UNCERTAIN, band FAMILIAR"),
    ("GCF_024172365.1", "04_staphylococcus_labelled_non_pathogen.fna", "Staphylococcus, labelled non-pathogenic; observed LIKELY, band FAMILIAR (a miss)"),
    ("GCF_001073355.1", "05_stenotrophomonas_unseen_genus.fna", "Stenotrophomonas, genus not in training; observed LIKELY, band DISTANT"),
    ("GCF_000761925.1", "06_oenococcus_unseen_genus.fna", "Oenococcus, genus not in training; observed UNLIKELY, band UNFAMILIAR"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--base", default="http://127.0.0.1:4173")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    rows = {r["accession"]: r for r in csv.DictReader(
        (ROOT / "data/manifests/v2/bacterial_v2_roles.csv").open(encoding="utf-8"))}
    lines = ["# HelixGuard test inputs", "", "Upload these on the Screen a genome page. Genomes are development data, never the sealed holdout.", ""]

    lines += ["## A. Real genomes (FASTA only)", "", "| File | Size | What it is |", "|---|---|---|"]
    for accession, name, note in GENOMES:
        src = ROOT / rows[accession]["local_path"]
        data = gzip.open(src, "rt", encoding="utf-8").read()
        (OUT / name).write_text(data, encoding="utf-8")
        lines.append(f"| `{name}` | {len(data) / 1e6:.1f} MB | {note} |")
        if accession == GENOMES[0][0]:
            (OUT / "07_yersinia_first_300kb_too_small.fna").write_text(data[:300_000] + "\n", encoding="utf-8")

    (OUT / "08_tiny_1kb.fasta").write_text(">tiny\n" + "ACGT" * 250 + "\n", encoding="utf-8")
    (OUT / "09_protein_not_dna.fasta").write_text(">protein\n" + "MKTAYIAKQRQISFVKSHFSRQ" * 40_000 + "\n", encoding="utf-8")
    (OUT / "10_not_a_fasta.txt").write_text("this is not a FASTA file\n", encoding="utf-8")
    lines += ["", "## B. Inputs that must be refused", "", "| File | Expected |", "|---|---|",
              "| `07_yersinia_first_300kb_too_small.fna` | NO RESULT: below 500,000 bases |",
              "| `08_tiny_1kb.fasta` | NO RESULT: too small |",
              "| `09_protein_not_dna.fasta` | NO RESULT or an error: not DNA |",
              "| `10_not_a_fasta.txt` | error message, no result |"]

    amr_src = ROOT / rows.get("GCF_000147475.1", {}).get("local_path", "") if "GCF_000147475.1" in rows else None
    amr_fna = ROOT / "data/genomes/capstone_cohort_v1/GCF_000147475.1/GCF_000147475.1_ASM14747v1_genomic.fna.gz"
    amr_tsv = ROOT / "data/evidence/source_packages/GCF_000147475.1_microbigge_amr_v1.tsv"
    metadata = {"software_version": "4.2.7", "database_version": "2026-05-15.1",
                "exported_at": "2026-11-08T18:19:05Z", "source_query": "GCA_000147475.1 AND type:AMR"}
    if amr_fna.exists() and amr_tsv.exists():
        fasta_text = gzip.open(amr_fna, "rt", encoding="utf-8").read()
        (OUT / "11_enterococcus_amr_genome.fna").write_text(fasta_text, encoding="utf-8")
        (OUT / "11_amr_table.tsv").write_text(amr_tsv.read_text(encoding="utf-8"), encoding="utf-8")
        (OUT / "11_amr_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        lines += ["", "## C. Genome with AMR evidence (open 'Optional: add gene annotation evidence')", "",
                  "| Field | Upload |", "|---|---|",
                  "| Bacterial genome FASTA | `11_enterococcus_amr_genome.fna` |",
                  "| Assembly accession | `GCF_000147475.1` |",
                  "| AMRFinderPlus TSV | `11_amr_table.tsv` |",
                  "| Evidence metadata JSON | `11_amr_metadata.json` |",
                  "", "Expected: the evidence panel shows a gene event for the resistance gene lsa(A) and a PDA status. "
                  "The AMR rule pack is a pinned single-gene control for this one genome, and AMR evidence is not a pathogen label."]
        if args.verify:
            body = {"schema_version": "helixguard-analysis-request-v1", "record_id": "amr-check", "domain": "bacteria",
                    "molecule_type": "DNA", "host_context": "human", "fasta_text": fasta_text,
                    "accession": "GCF_000147475.1", "amrfinder_tsv": amr_tsv.read_text(encoding="utf-8"),
                    "annotation_metadata": metadata}
            req = urllib.request.Request(args.base + "/api/v2/analyses", data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=900) as resp:
                    rep = json.loads(resp.read())
                result = {"status": 200, "verdict": rep.get("verdict"), "disposition": rep.get("disposition"),
                          "evidence_status": rep["evidence"]["status"], "events": len(rep["evidence"]["events"]),
                          "pda_status": rep["pda"]["status"]}
            except Exception as exc:  # report, do not hide
                detail = exc.read().decode()[:400] if hasattr(exc, "read") else str(exc)
                result = {"error": str(exc), "detail": detail}
            (OUT / "_amr_verify.txt").write_text(json.dumps(result, indent=2), encoding="utf-8")
    else:
        lines += ["", "## C. AMR evidence set not available on this machine"]

    lines += ["", "## Notes", "", "- Verdict labels in section A are the dataset labels (PathogenFinder2). The model is expected to miss some of them.",
              "- First analysis after starting the server takes about 35 s (model load); later ones about 5 s.",
              "- The `.fna` and `.fasta` files are git-ignored; regenerate with `python tools/demo/make_test_inputs.py`."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("done", OUT)


if __name__ == "__main__":
    main()
