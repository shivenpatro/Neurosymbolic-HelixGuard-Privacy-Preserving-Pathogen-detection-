# Data source provenance — Phase 1

VERIFIED — Retrieval date: 6 November 2026, Asia/Calcutta (receipt timestamps are 5 November 2026 at 21:27 UTC, the same local calendar date). Only two TSV metadata files, one data-documentation file and the repository license were acquired. No sequence collections, model weights, BacSPaD or secondary-domain data were downloaded.

VERIFIED — Upstream: [genomicepidemiology/PathogenFinder2](https://github.com/genomicepidemiology/PathogenFinder2), pinned commit `3837caf6710da5da3038f5d1246dd82ab26e003a`. These are public third-party data/documents, not reused old HelixGuard implementation artifacts. The local private HelixGuard origin is a different repository ending in a trailing hyphen.

| Local path under `data/source_metadata/` | Exact pinned source URL | Bytes | SHA-256 |
|---|---|---:|---|
| METADATA_PF2DB.tsv | [Main TSV](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_PF2DB.tsv) | 7,940,211 | `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645` |
| METADATA_2024strain.tsv | [Later TSV](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_2024strain.tsv) | 1,334,964 | `7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc` |
| DataPF2.md | [Data documentation](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/docs/DataPF2.md) | 2,851 | `638919f49b0cb237e21c3e9898beae8e315e2a779a5c7893913c944b8ab15f7e` |
| LICENSE.PathogenFinder2.txt | [Upstream LICENSE](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/LICENSE) | 11,357 | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |

VERIFIED — Both TSV expected hashes were supplied in the Phase 1 request and matched before **any** fetched payload was saved. Documentation/license hashes are newly measured, not preexisting owner-supplied expectations. All four payloads were UTF-8 checked, saved byte-for-byte via exclusive creation and marked read-only. No source file is rewritten by the offline selection utility. Read-only attributes discourage accidental edits but are not a tamper-proof storage system; hashes are the identity check.

VERIFIED — `docs/data/phase1_source_receipt.json` records URLs/final response URLs, commit, byte sizes, expected/actual hashes and individual UTC retrieval timestamps. The original baseline reports retain their original historical incorrect URL without a trailing hyphen; their text was deliberately not edited. The corrected project identity is recorded in the Phase 1 report/state.

## Source schema

VERIFIED — Main TSV exact headers:

`Species_DBs`, `Strain_DBs`, `Origin DB`, `Taxonomy ID`, `Species abb.`, `Assembly Accession Genbank`, `FTP path genbank`, `Assembly Accession RefSeq`, `FTP path refseq`, `TaxID refseq`, `Organism Name Refseq`, `Infraspecific Name Refseq`, `version_status_refseq`, `assembly_level_refseq`, `seq_rel_date_refseq`, `Partition`, `Protein Count`, `PathoPhenotype`.

VERIFIED — Later TSV removes `Partition` and `Protein Count`; its accession columns are lowercase/underscored `assembly_accession_genbank` and `assembly_accession_refseq`. Other names remain the same. The documentation's “same format” is therefore not sufficient to hard-code the main headers for both files. Raw schemas are retained and asserted before derivation.

## Citation, rights and limits

VERIFIED — Data citation: Alfred Ferrer Florensa et al., *Whole-genome prediction of bacterial pathogenic capacity on novel bacteria using protein language models with PathogenFinder2*, Bioinformatics 42(5), btag129 (2026), [DOI 10.1093/bioinformatics/btag129](https://doi.org/10.1093/bioinformatics/btag129). Source/data roles and citation were checked in Phase 0; this phase does not reuse the authors' protein encoder, classifier, code or model weights as HelixGuard implementation.

VERIFIED — The retrieved upstream repository license text is Apache License 2.0. UNRESOLVED — This is not a blanket clearance of all underlying genome or phenotypic annotation redistribution terms, nor an independent check of every source assertion. Preserve attribution and raw origin fields; review downstream redistribution/source-specific terms before acquisition/publication. No standalone HelixGuard project license was selected in this phase.

VERIFIED — Metadata-level accessions and historical `latest` status do not establish that a genome is currently downloadable, unchanged, high quality or annotated. No assembly resolver, FTP FASTA endpoint, genome sequence hash, BioSample join, length/GC/N-content distribution or near-identity analysis was executed in Phase 1. Explicit manifest status fields say `NOT_CHECKED` and `NOT_CHECKED_NO_SEQUENCE`.

RECOMMENDATION — Retain these raw bytes permanently; place future resolutions, exclusions and replacements in versioned derived manifests. Any future input checksum change is a stop/investigation event, never permission to overwrite the expected hash or silently switch revisions.
