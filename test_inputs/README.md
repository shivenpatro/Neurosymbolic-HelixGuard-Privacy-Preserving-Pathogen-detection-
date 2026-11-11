# HelixGuard test inputs

Upload these on the Screen a genome page. Genomes are development data, never the sealed holdout.

## A. Real genomes (FASTA only)

| File | Size | What it is |
|---|---|---|
| `01_yersinia_pathogen_familiar.fna` | 4.7 MB | Yersinia, labelled pathogenic; observed LIKELY, band FAMILIAR |
| `02_eubacterium_labelled_pathogen.fna` | 2.9 MB | Eubacterium, labelled pathogenic; observed UNLIKELY, band DISTANT (a miss) |
| `03_collinsella_non_pathogen.fna` | 2.3 MB | Collinsella, labelled non-pathogenic; observed UNCERTAIN, band FAMILIAR |
| `04_staphylococcus_labelled_non_pathogen.fna` | 2.7 MB | Staphylococcus, labelled non-pathogenic; observed LIKELY, band FAMILIAR (a miss) |
| `05_stenotrophomonas_unseen_genus.fna` | 4.9 MB | Stenotrophomonas, genus not in training; observed LIKELY, band DISTANT |
| `06_oenococcus_unseen_genus.fna` | 1.9 MB | Oenococcus, genus not in training; observed UNLIKELY, band UNFAMILIAR |

## B. Inputs that must be refused

| File | Expected |
|---|---|
| `07_yersinia_first_300kb_too_small.fna` | NO RESULT: below 500,000 bases |
| `08_tiny_1kb.fasta` | NO RESULT: too small |
| `09_protein_not_dna.fasta` | NO RESULT or an error: not DNA |
| `10_not_a_fasta.txt` | error message, no result |

## C. Genome with AMR evidence (open 'Optional: add gene annotation evidence')

| Field | Upload |
|---|---|
| Bacterial genome FASTA | `11_enterococcus_amr_genome.fna` |
| Assembly accession | `GCF_000147475.1` |
| AMRFinderPlus TSV | `11_amr_table.tsv` |
| Evidence metadata JSON | `11_amr_metadata.json` |

Expected: the evidence panel shows a gene event for the resistance gene lsa(A) and a PDA status. The AMR rule pack is a pinned single-gene control for this one genome, and AMR evidence is not a pathogen label.

## Notes

- Verdict labels in section A are the dataset labels (PathogenFinder2). The model is expected to miss some of them.
- First analysis after starting the server takes about 35 s (model load); later ones about 5 s.
- The `.fna` and `.fasta` files are git-ignored; regenerate with `python tools/demo/make_test_inputs.py`.
