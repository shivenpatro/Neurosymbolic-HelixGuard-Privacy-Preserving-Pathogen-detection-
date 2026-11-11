# HelixGuard v2 data sheet

Scope: the bacterial genome collections used by the v2 study (development roles and the sealed promotion cohort). v1 data are described in
`docs/data/BACTERIAL_DATA_CONTRACT.md` and `data/reports/CAPSTONE_DATASET_SNAPSHOT.md` and are not repeated here.
Counts come from `data/manifests/v2/*` (receipts and CSVs), recomputed by reading those files; hashes are SHA-256.

## 1. Sources

| Source | What was used | Pinned by |
|---|---|---|
| PathogenFinder2 main partitions 1-4, `METADATA_PF2DB.tsv` | accessions and labels ("Pathogenic" / "No Pathogenic") for the development candidates | sha256 `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645` (selection receipt) |
| PathogenFinder2 `METADATA_2024strain.tsv` | accessions and labels for the promotion pool | sha256 `7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc`; upstream commit `3837caf6710da5da3038f5d1246dd82ab26e003a` (`docs/data/DATA_SOURCE_PROVENANCE.md`) |
| NCBI assembly metadata (`ncbi_dev.csv`, `ncbi_later.csv`) | assembly status, taxonomy check status, length, contig count | sha256 values in `inputs_sha256` of `bacterial_v2_selection_receipt.json` |
| NCBI RefSeq / GenBank genome FASTA | sequences (8,393 + 378 development downloads from RefSeq / GenBank, 429 reused from the v1 cache; promotion 498 RefSeq + 27 GenBank) | per-file `archive_sha256` and `sequence_sha256` in the acquisition receipts |
| v1 files | exclusion list (1,000 v1 accessions, 300 v1 temporal candidates, 188 v1 test records) and 429 reusable FASTA files | `bacterial_v2_selection_receipt.json` |
| BacSPaD (Ribeiro et al. 2024) | **NOT USED.** Named only as future external-cohort work | n/a |

Citation for the labels and partitions: Ferrer Florensa et al., Bioinformatics 42(5):btag129 (2026), doi 10.1093/bioinformatics/btag129
(see `docs/references/V2_CITATION_AUDIT.csv`).

## 2. Licences and attribution

- The PathogenFinder2 repository is licensed Apache-2.0 (README and the retrieved LICENSE file, SHA-256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` per `DATA_SOURCE_PROVENANCE.md`). Attribution to Ferrer Florensa et al. is required.
- The Apache-2.0 licence does not clear the underlying genomes or the source phenotype annotations. Genomes are public NCBI RefSeq / GenBank records; each record keeps its own submitter terms and NCBI's data-use policy applies. Review redistribution terms before sharing FASTA files or per-genome labels outside the project. The repository ignores large genome files through `.gitignore`.
- BacSPaD was not downloaded or used. Its article is CC BY 4.0 according to Crossref, but the database terms were not reviewed.
- DNABERT-S weights: Apache-2.0 per the cached model README (the pinned revision is `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`).

## 3. Selection algorithm

1. **Candidates (seed 20261109).** From PathogenFinder2 partitions 1-4, round-robin over genera within each label, ranked by a seeded order, with an effective per-genus-and-label cap of 43 non-pathogenic and 261 pathogenic. Targets 2,800 non-pathogenic and 6,400 pathogenic (9,200 total). Eligible counts before ranking: 3,504 non-pathogenic and 12,176 pathogenic.
2. **Quality filters (metadata-only, fixed before ranking).** NCBI assembly status `current`; NCBI taxonomy check not `Failed`; total length 0.5-13 Mb; at most 2,000 contigs.
3. **Exclusions before ranking.** 1,088 assemblies not current, 154 taxonomy check failed, 22 species + strain overlaps with the holdout files.
4. **Promotion pool (seed 20261110).** From `METADATA_2024strain.tsv`, genus-capped round-robin, excluding every v1 record, all v1 temporal candidates and PathogenFinder2 main accessions. Eligible before ranking: 105 non-pathogenic and 3,407 pathogenic. Exclusions: 293 used in v1, 49 assembly not current, 14 overlap with PathogenFinder2 main accessions, 7 taxonomy failed, 1 species + strain overlap with the v1 cohort, 1 without NCBI metadata. First draw: 297 records (97 non-pathogenic, 200 pathogenic, 85 genera).
5. **Pool extension `ext1` (one time, before any v2 inference).** +228 records (220 pathogenic, 8 non-pathogenic, same seed family, no scores). Reason, from the protocol deviation log: near-identical clone removal had left only 108 pathogenic and 55 non-pathogenic of the first 297. Pool total 525.
6. **Roles (seed 20261109).** Taxon clusters with at least 120 retained records go to training; remaining clusters, ordered by SHA-256(seed | cluster), fill selection first and calibration-unseen next; calibration-seen is drawn as whole groups from training clusters (clusters with at least 40 retained records); the remainder is trimmed by download rank to 5,600 training genomes. A first role draft was rejected before any use (selection 976, calibration-unseen 324, one integrity check false) and is kept as `bacterial_v2_roles_rejected_draft1.*`.
7. **Sealing.** The sealed 200 are the retained promotion records after homology filtering, with negatives = min(60, available). All 56 available non-pathogenic records and 144 pathogenic records were taken. Sealed before any v2 inference on them.

## 4. Acquisition outcomes

| Collection | Records | Outcome | Notes |
|---|---|---|---|
| Development | 9,200 | 8,771 downloaded, 429 reused from the v1 cache, 0 failed | all 9,200 passed gzip / FASTA validation; zero invalid bases; 3,777 records contain ambiguity (N / IUPAC) bases, up to 661,516 bases |
| Promotion pool | 297 | 297 acquired, 0 failed | 2 from GenBank |
| Promotion extension | 228 | 228 acquired, 0 failed | 25 from GenBank |

Retries: the receipts record an attempt count per file. For development files, 4,008 succeeded on the first attempt, 4,736 needed 2-12 attempts and 456 show 0 attempts (cache reuse). Promotion pool: 171 first-attempt, 116 with 2-10 attempts, 10 with 0. Extension: 83 first-attempt, 145 with 2-12 attempts. The downloader uses its own timeout-aware fetch (protocol deviation 2026-11-09), and the receipts do not record why each retry happened. Every record was eventually acquired (0 failed), so no next-ranked substitution was needed. Development genomes: median 3.59 Mb, range 0.50-12.36 Mb; median 49 contigs, maximum 1,986.
Assembly levels of the development candidates: 4,732 Contig, 3,031 Scaffold, 1,300 Complete Genome, 137 Chromosome.

## 5. Homology grouping and exclusions

- Edges: identical BioSample; identical non-placeholder species + strain; identical normalized sequence hash; FracMinHash estimated ANI >= 0.98 (sourmash, k=31, scaled=1000; ANI = max-containment^(1/31); containment threshold 0.5346). Cross-genus ANI >= 0.98 edges merge genus names into taxon clusters.
- Totals: 9,725 records; 3,149 groups; 709 taxon clusters; 729 genera; 179,548 v2-v2 edges; 3,801 v2-v1 edges. Largest groups 245, 169, 158, 156, 136 genomes.
- Exclusions: 39 development records near-identical (max-containment >= 0.90) to the promotion cohort; 307 promotion records removed as group duplicates (one representative kept); 3 promotion records near-identical to a v1 assembly (ANI >= 0.99 and containment >= 0.90). Result after exclusion: development 9,161 (6,368 pathogenic, 2,793 non-pathogenic), promotion 215 (159, 56).
- Eligible for roles: 9,067 (6,325 pathogenic, 2,742 non-pathogenic).
- Deviation worth knowing: the stricter rule (removing development records at ANI >= 0.98 to the promotion cohort) would have removed 3,167 of 9,173 development genomes, so it was replaced by the near-identical (containment >= 0.90) rule. Each sealed genome's nearest development ANI is recorded instead (`nearest_dev_ani`) and results are stratified by it.

## 6. Role counts

| Role | Records | Pathogenic | Non-pathogenic | Non-pathogenic share | Genera | Taxon clusters |
|---|---|---|---|---|---|---|
| train | 5,600 | 3,920 | 1,680 | 0.300 | 421 | 405 |
| selection | 1,200 | 656 | 544 | 0.453 | 190 | 189 |
| calibration_unseen | 552 | 260 | 292 | 0.529 | 100 | 100 |
| calibration_seen | 600 | 454 | 146 | 0.243 | 44 | 34 |
| unused | 1,115 | 1,035 | 80 | 0.072 | 27 | 26 |
| sealed promotion cohort | 200 | 144 | 56 | 0.280 | 84 | 79 |

Training records come from original PathogenFinder2 partitions 1 (1,693), 2 (1,239), 3 (1,170) and 4 (1,498). The most frequent training genera are Enterococcus (207), Streptococcus (200), Pseudomonas (200), Staphylococcus (196), Corynebacterium (193) and Bacteroides (185).

## 7. Sealed cohort composition

- 200 genomes: 144 pathogenic, 56 non-pathogenic; 84 genera, 79 taxon clusters, 189 groups, 200 distinct BioSamples. File SHA-256 `a9f8e512bc9d22eaabd55c004d933fc6e0d5575a8e9886605d2c6875359ed90f` (matches its receipt and the holdout result file); receipt `bacterial_v2_promotion_cohort_SEALED_receipt.json`, status `SEALED_BEFORE_ANY_V2_INFERENCE_ON_THESE_RECORDS`.
- Nearest-development ANI: 78 below 0.95 (55 pathogenic, 23 non-pathogenic), none from 0.95 to 0.98, 122 at 0.98 or above (89, 33).
- Largest genera: Bacillus 9, Enterobacter 8, Segatella 8, Helicobacter 7, Fusobacterium 6, Burkholderia 6, Providencia 6, Corynebacterium 6. Non-pathogenic genomes concentrate in Fusobacterium (6), Bacillus (4), Lacticaseibacillus, Enterococcus, Limosilactobacillus and Eubacterium (3 each).
- 49 of the 200 sealed genomes belong to genera absent from the 5,600 training genomes (11 belong to genera absent from every development role). No result was computed for that subset in the frozen files.

## 8. Report-only cohorts

PathogenFinder2 partition 5 (188 records, the v1 test set) and the v1 temporal cohort (200 records) are already inspected for v1 and are not gates for v2. v1 numbers on them are in `MODEL_COMPARISON_V1_HISTORICAL.md` (AUROC 0.898 on partition 5, 0.747 on the temporal cohort). No v2 numbers on these cohorts were found in the frozen outputs.

## 9. Known biases and caveats

- Genus carries the label: 72% of pathogenic genomes sit in the 20 largest genus clusters (protocol deviation log), 303 of 405 training clusters are purely non-pathogenic, none purely pathogenic. See the model card.
- Class balance differs by role (24% to 53% non-pathogenic), so raw accuracy is not comparable across sets.
- Selection and calibration-unseen negative shares (45.3% and 52.9%) exceed the 42% and 45% allowances written in the protocol deviation log.
- Assemblies are mostly short-read drafts (Contig and Scaffold levels are 84% of candidates), with up to 661,516 ambiguity bases in one record.
- Source labels are operational (metadata and literature derived), not experimentally verified per strain.
- The sealed cohort comes from a later metadata file of the same source, so it is not independent of the PathogenFinder2 labelling process. 61% of it (122 of 200) has a close development relative.
- FracMinHash ANI is an estimate. Grouping at ANI >= 0.98 keeps close relatives together inside one role, but the sealed cohort still contains genomes with development neighbours at ANI >= 0.98 by design of the near-identical (containment >= 0.90) exclusion rule.
