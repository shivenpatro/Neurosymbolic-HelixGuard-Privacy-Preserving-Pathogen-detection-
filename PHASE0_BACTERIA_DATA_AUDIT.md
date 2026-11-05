# HelixGuard Phase 0 — bacterial data feasibility

VERIFIED — Date: 6 November 2026, Asia/Calcutta. Only public documentation and small metadata text payloads were inspected in memory; no sequence collection or local dataset files were acquired. Counts below are metadata counts, **not successfully retrieved or quality-approved genomes**.

## Sources and immutable metadata identity

VERIFIED — PathogenFinder2 `main` resolved to commit `3837caf6710da5da3038f5d1246dd82ab26e003a` at [GitHub](https://api.github.com/repos/genomicepidemiology/PathogenFinder2/commits/main). The two TSVs were read from this pinned revision. [Data documentation](https://github.com/genomicepidemiology/PathogenFinder2/blob/3837caf6710da5da3038f5d1246dd82ab26e003a/docs/DataPF2.md) identifies the main cohort as November 2023 and later cohort as December 2024.

| Status | Metadata URL | Bytes; Git blob SHA-1; SHA-256 of bytes read |
|---|---|---|
| VERIFIED | [METADATA_PF2DB.tsv](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_PF2DB.tsv) | 7,940,211; `0a23cc64734bcc31f16eb7576c48f31edc962081`; `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645`. |
| VERIFIED | [METADATA_2024strain.tsv](https://raw.githubusercontent.com/genomicepidemiology/PathogenFinder2/3837caf6710da5da3038f5d1246dd82ab26e003a/data/PathogenFinder2_dataset/METADATA_2024strain.tsv) | 1,334,964; `cc8d8cc154353edec0f69e1b192ea7fe147abe37`; `7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc`. |

VERIFIED — Repository license is [Apache-2.0](https://github.com/genomicepidemiology/PathogenFinder2/blob/3837caf6710da5da3038f5d1246dd82ab26e003a/LICENSE). Citation: Ferrer Florensa et al., *Whole-genome prediction of bacterial pathogenic capacity on novel bacteria using protein language models with PathogenFinder2*, Bioinformatics 42(5), btag129 (2026), [DOI](https://doi.org/10.1093/bioinformatics/btag129); [full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC13218381/).

UNRESOLVED — The repository license is not an audit of all upstream genome/phenotypic-data redistribution terms. Preserve source attribution and per-source terms; do not assume all fetched NCBI/BV-BRC-derived annotations can be relicensed as project-owned data.

## Actual schema and counts

VERIFIED — Main TSV has these **18 exact fields**, in order, from the pinned file:

`Species_DBs`, `Strain_DBs`, `Origin DB`, `Taxonomy ID`, `Species abb.`, `Assembly Accession Genbank`, `FTP path genbank`, `Assembly Accession RefSeq`, `FTP path refseq`, `TaxID refseq`, `Organism Name Refseq`, `Infraspecific Name Refseq`, `version_status_refseq`, `assembly_level_refseq`, `seq_rel_date_refseq`, `Partition`, `Protein Count`, `PathoPhenotype`.

VERIFIED — Later TSV has **16 fields**: remove `Partition` and `Protein Count`, and replace the two main-cohort accession headers with `assembly_accession_genbank` and `assembly_accession_refseq`. All other header names remain as above. Do not assume the docs' “same format” means identical accession column spelling.

| Status | Cohort/partition | Pathogenic | No Pathogenic | Total |
|---|---|---:|---:|---:|
| VERIFIED | PF2 partition 1 | 3,256 | 977 | 4,233 |
| VERIFIED | PF2 partition 2 | 3,261 | 977 | 4,238 |
| VERIFIED | PF2 partition 3 | 3,261 | 976 | 4,237 |
| VERIFIED | PF2 partition 4 | 3,260 | 976 | 4,236 |
| VERIFIED | Development, partitions 1–4 | 13,038 | 3,906 | 16,944 |
| VERIFIED | PF2 partition 5 | 3,259 | 976 | 4,235 |
| VERIFIED | PF2 total | 16,297 | 4,882 | 21,179 |
| VERIFIED | Later test-only file | 3,703 | 174 | 3,877 |

VERIFIED — Standard-library `csv.DictReader(delimiter='\t')` and Counter recounted these values; no empty/unrecognized `PathoPhenotype`, missing partition or exact duplicate metadata rows were found. Both accession namespaces have valid `GC[AF]_digits.version` strings in every row of each file; no duplicate accession keys or conflicting labels within either file. FTP-path columns are populated throughout. These checks establish metadata completeness, not live availability.

VERIFIED — Main-cohort missing values under trimmed case-insensitive `'', na, nan, none, -`: Species_DBs 20; Species abb. 20; Strain_DBs 769; Taxonomy ID 667; Infraspecific Name Refseq 736. Other columns have zero such missing values. Later file: Strain_DBs 42 and Infraspecific Name Refseq 70; all other fields zero under that definition. TaxID refseq and organism-name fields are populated in both. Main/later organism-name string cardinalities are 5,794/302; these are **not normalized species counts**.

| Status | Assembly level | Main | Later |
|---|---|---:|---:|
| VERIFIED | Complete Genome | 2,464 | 583 |
| VERIFIED | Chromosome | 317 | 26 |
| VERIFIED | Scaffold | 7,289 | 722 |
| VERIFIED | Contig | 11,109 | 2,546 |

VERIFIED — Every row says `version_status_refseq=latest` **in this historical metadata**. UNRESOLVED — Current suppression/replacement status, retrieval success fraction, FASTA length, contig-count, GC, N-content, contamination/completeness and annotation coverage remain unmeasured. The TSVs do not supply these sequence-quality distributions. No accession-by-accession live resolver or genome URL download was run.

## Label contract

RECOMMENDATION — Prediction unit: accession-versioned bacterial assembly/biological isolate with all contig windows grouped together. Describe the target as **source-defined bacterial pathogenic capacity in the human context**, never universal pathogen detection or diagnosis. Apply this mapping without inventing relabelled examples:

| Status | Project label | Source and handling |
|---|---|---|
| RECOMMENDATION | `PATHOGEN_CAPACITY_HUMAN_CONTEXT` | PF2 `PathoPhenotype == 'Pathogenic'`; preserve source, phenotype rationale and context limitations. |
| RECOMMENDATION | `NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT` | PF2 `PathoPhenotype == 'No Pathogenic'`; preserve the affirmative source operational criteria; never infer from absent database hits. |
| RECOMMENDATION | `UNCERTAIN_OR_CONFLICTING` | Missing/unrecognized label, conflicting biological-group assertions or unresolved curation. Exclude from binary fitting; retain for review/abstention. No such label is explicitly present in the two raw TSV label columns. |

VERIFIED — The paper's positive criterion concerns infection-site isolates; negatives must meet all three source criteria (not reported pathogenic, not from a sick human, and defined non-pathogenic), with microbiome/probiotic/extremophile categories among them. Curation includes metadata mining; these labels are operational and context-limited, not clinical ground truth. [Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC13218381/).

## Official partitions and leakage findings

VERIFIED — Docs assign 1–4 to development and 5 to testing. The paper uses homology reduction and SpanSeq with k=18/minimizer=16 and a shared-k-mer threshold above 70%; this is not an ANI percentage. The later set was not homology-partitioned. [Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC13218381/).

VERIFIED — Corrected accession-column matching finds **14 exact shared GenBank assembly versions and the corresponding 14 shared RefSeq versions** between the two TSVs. These represent 14 records, not 28 independent overlaps. All are positive in both files. Main partition breakdown: 1:4; 2:6; 3:0; 4:2; 5:2. Thus 12 overlap development and two overlap the main test set. Source: direct join of pinned TSVs.

VERIFIED — Shared RefSeq IDs: `GCF_015499735.1`, `GCF_014931295.1`, `GCF_015499835.1`, `GCF_015537245.1`, `GCF_009684735.1`, `GCF_015499625.1`, `GCF_009721145.1`, `GCF_016530605.1`, `GCF_015499665.1`, `GCF_009650055.1`, `GCF_014361285.1`, `GCF_015499615.1`, `GCF_015499745.1`, `GCF_015535675.1`.

VERIFIED — There are also 38 exact `Organism Name Refseq` strings shared across main development/test. INFERRED — This warrants taxonomy normalization and sequence checks; string identity alone neither proves sequence leakage nor supports an unqualified species-disjoint claim.

RECOMMENDATION — Preserve raw cohorts and original partitions. Do not tune on partition 5 or the temporal file. Predeclare partition 3 as validation and 1/2/4 as training for a simple capped experiment. Exclude overlaps from a **derived later-test evaluation manifest**, with reasons, rather than editing the source metadata. Keep all windows, matched RefSeq/GenBank assemblies, BioSample/isolate aliases and near-identical genomes in one biological component. If a component crosses official partitions, quarantine it from the capped comparison and document the effect; do not shift test examples into development.

UNRESOLVED — Sequence hash/near-identity leakage, BioSample joins and strain-alias collisions are not measurable from the current TSVs alone. RECOMMENDATION — On approved pilot sequences, hash raw FASTA and canonical assembly sequences, retain per-contig/ordered and order-independent fingerprints, compare reverse-complement-aware identity, then use a documented bacterial sketch/similarity procedure. Audit linked groups across **both labels**, source/taxon, length, GC, assembly quality and dates. Official split provenance does not remove the need for these checks.

## BacSPaD: optional external evaluation only

VERIFIED — [Zenodo record 13235447](https://zenodo.org/records/13235447) and [API metadata](https://zenodo.org/api/records/13235447) identify `Genomes_labeled.csv` (5,167,469 bytes; MD5 `deabb2ceb23c64fc785f3dafd6a3a4c5`) and `Virulence_Factors.csv` (1,717,088 bytes; MD5 `dbf1fdd06d9d4ff8cf70ef5a66bd3feb`), CC BY-NC-SA 4.0. The record labels its release v1, published 6 August 2024; the API version field is null. The associated description is a preprint, [10.20944/preprints202407.0837.v1](https://doi.org/10.20944/preprints202407.0837.v1), not verified here as a peer-reviewed article.

VERIFIED — The [metadata CSV](https://zenodo.org/api/records/13235447/files/Genomes_labeled.csv/content) was inspected in memory; its MD5 matches the API, SHA-256 `ddb073d2112f53eb682b7ede353c811ce8b2e9ce0840d260353b9ac8e69289d8`. Standard comma CSV parsing gives 6,039 records: 5,502 HP, 490 NHP, and 47 blank-label records. There are 85 headers, including genome_id, biosample_accession, assembly_accession, genbank_accessions, refseq_accessions, strain, taxonomy, genome_length, contigs, gc_content, CheckM and contextual evidence fields. The 5,992 labelled records match the advertised class totals; **6,039 is not a clean cohort size**.

VERIFIED — Parser integrity checks find 62 short records, including 15 labelled records, and no records with excess fields. Of the labelled rows, 5,977 have all 85 fields structurally present, and 5,335 have a versioned assembly_accession matching the strict regex. Across all parsed rows, 689 lack assembly_accession. UNRESOLVED — Whether short records arise from malformed multiline fields or other export issues needs a dedicated raw-record review; do not silently drop/repair them or claim all remaining labels are adjudicated.

VERIFIED — A preliminary exact versioned-accession scan across assembly/genbank/refseq metadata fields finds 832 main-PF2 rows and one later-PF2 row overlapping BacSPaD's parsed metadata. This is metadata overlap, not a sequence-independence audit. RECOMMENDATION — Treat these counts as provisional until structurally defective records are resolved; exclude affected records from any approved external cohort and repeat with BioSample, aliases, accession-without-version and exact/near-sequence matches. Never merge BacSPaD into training now. Its different curation and licensing require separate provenance and claim wording.

VERIFIED — A subsequent null-safe check restricted BacSPaD to the 5,977 structurally complete labelled rows and still found 832 main-PF2 rows and one later-PF2 row with exact versioned-accession overlap. Thus the substantial overlap does not depend on the short/blank-labelled records. This restriction validates CSV shape only, not biological label quality or full independence of the remainder.

## Pilot, retrieval and storage budget — proposed, not executed

VERIFIED — [NCBI Datasets genome download documentation](https://www.ncbi.nlm.nih.gov/datasets/docs/v2/how-tos/genomes/download-genome/) supports accession-based sequence and annotation packages. RECOMMENDATION — Prefer exact versioned RefSeq; use GenBank only with documented reason. First query assembly reports/status; do not silently substitute a new version. Then a later approved acquisition can use `datasets download genome accession <approved accession> --include genome,gff3 --filename <package.zip>`; this command was **not run**. Annotation absence must remain visible.

RECOMMENDATION — Start with 50–100 records selected by label, development partition, taxa and assembly level, with balanced classes for engineering checks; do not spend the untouched test cohort on repeated smoke tests. Record every request/resolution, URL, date, checksum, length, contigs, assembly level, status and exclusion. Human reviews label mapping, source terms and retrieval estimates before expansion.

RECOMMENDATION — Smallest engineering demonstration: 100 records, explicitly underpowered for broad claims. Initial useful capped evaluation target: 1,000 records (600 training across partitions 1/2/4, 200 validation from 3, 200 sealed test from 5), aiming roughly 75:25 class proportions and taxonomic diversity. Select by reproducible identifiers/strata and leakage groups, not model scores; if insufficient independent negatives/groups, reduce claims or enlarge only after measured budget review. Reserve a 2,000-genome hard cap pending pilot measurements.

INFERRED — Assuming 5 Mb/genome and about one byte/base plus FASTA overhead, 100/1,000/2,000 records require roughly 0.5/5/10 GB uncompressed sequence. An illustrative 1–3 MB compressed per genome gives 0.1–0.3/1–3/2–6 GB transfer; actual distributions are unmeasured. Reserve 20–30 GB for a 1,000–2,000 record working set, packages, annotations, caches and logs, then adjust from the pilot. The full 21,179-record cohort would be about 106 GB sequence alone at this assumption; the observed free D: space is not enough for a comfortable full working set.

RECOMMENDATION — Manifest additions beyond source columns: record/group ID, requested/resolved version, BioSample, source commit/hash, label mapping/rationale, reviewer, retrieval timestamp/status, FASTA and sequence hashes, quality fields, original and effective split, exclusion reasons, feature configuration and artifact versions. Commit no fabricated example rows. The manifest is a Phase 1 artifact after approval, not created here.

RECOMMENDATION — Conditional GO for a capped bacterial feasibility pilot; NO-GO for immediate bulk acquisition/training or claims of an independent temporal/BacSPaD benchmark. Remaining gates: repository identity, live resolution, source terms, sequence quality/leakage and model smoke test.
