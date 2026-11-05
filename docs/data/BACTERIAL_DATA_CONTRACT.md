# Bacterial data contract — Phase 1 proposal

VERIFIED — 6 November 2026, Asia/Calcutta. Scope is the owner-authorized Phase 1: repository connection and a proposed metadata-only cohort. This contract does not authorize acquisition, environment setup, embeddings or training. Approval of the cohort and Phase 2 is pending.

## Problem-statement integrity gate

VERIFIED — Locked title: **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**. The supplied [master specification](D:/UserFolders/Downloads/HELIXGUARD_MASTER_SPEC.md), sections 1–4, permits a context-qualified bacterial primary route; the clean-room addendum and Phase 1 request refine its target to **source-defined bacterial pathogenic-capacity screening in the human context**. No material contradiction between those supplied definitions was identified. No official university-approved synopsis/proposal/problem statement exists in the inspected workspace; its wording and approval status cannot be verified. This is not a claim that the university has approved this benchmark.

VERIFIED — Prediction unit is a versioned bacterial assembly record, with biological isolate/group relationships retained where metadata supports them. It is not a species/taxonomy label, antimicrobial-resistance target, virulence-hit target or universal pathogen verdict. Later neural representation, privacy boundary and evidence-verifier claims remain conditional on experiments. No sequence-level prediction unit or window policy is implemented now.

## Source and label semantics

VERIFIED — Only the pinned PathogenFinder2 main metadata is eligible for the proposal: revision `3837caf6710da5da3038f5d1246dd82ab26e003a`; SHA-256 `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645`. The later metadata is retained for provenance/overlap audit only, never for fitting or tuning. Exact URLs, source schema and license receipt are in DATA_SOURCE_PROVENANCE.md in this directory.

| Status | Raw `PathoPhenotype` | `mapped_project_label` | Meaning and eligibility |
|---|---|---|---|
| VERIFIED | `Pathogenic` | `PATHOGEN_CAPACITY_HUMAN_CONTEXT` | Preserve the source's operational bacterial capacity label, interpreted in its human context; eligible only if other checks pass. |
| VERIFIED | `No Pathogenic` | `NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT` | Preserve the source's comparison-group definition; not proof of universal harmlessness. |
| RECOMMENDATION | Missing/unrecognized or adjudicated unresolved source assertion | `UNCERTAIN_OR_CONFLICTING` | Never convert to a negative; exclude from binary fitting pending review. No missing/unrecognized raw labels occur in the audited TSVs and no synthetic uncertain rows were created. |

VERIFIED — As recorded in the Phase 0 bacterial audit, source positives concern infection-site isolates; source negatives require affirmative operational criteria, including microbiome/probiotic/extremophile categories. These are context-limited source labels, not independently adjudicated clinical truth. Source: [PathogenFinder2 methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC13218381/) and the unchanged Phase 0 audit. CARD/VFDB hits, absent hits and model outputs are not label sources.

VERIFIED — Four real metadata rows belong to two strain-linked groups with opposite source phenotypes. Their **raw phenotype and its exact mapped value remain preserved** in the full audit. Those groups are treated as uncertain/conflicting for eligibility and all four rows are excluded pending review; the project does not silently choose a winning phenotype or rewrite source labels. Two further real rows in a strain-linked component spanning partitions are excluded. All six are in `data/manifests/bacterial_metadata_group_review.csv`.

## Split, sampling and test contract

RECOMMENDATION — Adopt this proposed 1,000-record allocation, subject to owner review. No record is reassigned across official partitions.

| Source partition | Proposed role | Selected | Pathogenic | No Pathogenic |
|---|---|---:|---:|---:|
| 1 | Train | 200 | 154 | 46 |
| 2 | Train | 200 | 154 | 46 |
| 4 | Train | 200 | 154 | 46 |
| 3 | Validation | 200 | 154 | 46 |
| 5 | Sealed test | 200 | 154 | 46 |

VERIFIED — Seed `20261106`; algorithm `helixguard-phase1-v1`. Source-label prevalence is preserved through largest-remainder integer quotas within each original partition. Deterministic SHA-256 ranking, not model behavior, chooses records. The exact implementation is `docs/data/phase1_data_contract.py`; details and byte-level manifest identity are in BACTERIAL_COHORT_SELECTION_REPORT.md.

RECOMMENDATION — “Sealed test” means a predeclared evaluation-only subset: no tuning, calibration, window-count choice, model selection or threshold adjustment from its outcomes. Its metadata/labels are necessarily visible for the authorized selection/audit; there is no file-access isolation claim. The proposed CSV hash is the selection seal. If future retrieval/leakage failures require a revised manifest, record exclusions/replacements and obtain review before evaluation; never silently resample for better results.

VERIFIED — The later set shares 14 versioned assemblies with the main set; all are flagged in the full main audit and dedicated overlap CSV. None were selected by this seed. The later cohort is **not an independent test cohort**, even though the capped proposal happens not to select those exact overlaps. BacSPaD is not used, downloaded or added in Phase 1.

## Metadata grouping and exclusions

VERIFIED — Candidate links are shared accession stems (version omitted but GCA/GCF namespace retained) or normalized exact strain strings paired with either exact RefSeq taxonomy ID or normalized exact organism name. Normalization is case-folding, whitespace collapse and removing a leading `strain=`; it does not invent aliases, split comma-separated names, merge taxa or establish sequence identity. Missing-value placeholders are ignored, including `Not applicable`. Transitive connected components define conservative metadata groups.

RECOMMENDATION — Quarantine components spanning official partitions or carrying conflicting source labels. For a remaining component, select only its lowest seeded-rank representative. This is conservative metadata deduplication, not a claim that all linked assemblies are biologically identical. Species/taxon ID alone is not a linkage key. No BioSample column exists in these TSVs; no BioSample check was claimed. Sequence hashes, ANI/homology, strain aliases missed by exact normalization and assembly live availability remain UNRESOLVED.

VERIFIED — The full main audit accounts for every one of 21,179 records: 1,000 proposed; 2 excluded for a cross-partition component; 4 for conflicting-source-label components; 122 nonrepresentatives; 20,051 not selected by the fixed ranking. Source partition IDs and source labels are unmodified in every audit row. Reasons apply to this proposal and do not delete source records.

## Data dictionary

VERIFIED — All generated CSVs use UTF-8, comma separation, an explicit header and LF record terminators; Python's CSV quoting preserves embedded commas/newlines. Boolean values are lowercase `true`/`false`. Empty strings mean absent/not applicable to that field, never a negative label. Proposed and full-audit CSVs share the following columns:

| Field(s) | Type | Contract |
|---|---|---|
| `record_id` | String | `pf2_` plus exact versioned RefSeq assembly; stable identifier. |
| `genbank_accession_version`, `refseq_accession_version` | String | Exact source GCA/GCF accession.version; no resolution or replacement implied. |
| `organism` | String | Raw `Organism Name Refseq`; not a normalized species annotation. |
| `strain` | String | Raw RefSeq infraspecific name if nonempty, otherwise raw `Strain_DBs`; provenance-specific originals remain below. |
| `taxonomy_id` | String | Raw `TaxID refseq`; do not coerce into a new taxonomy assignment. |
| `source_phenotype` | String | Exact raw `PathoPhenotype`. |
| `mapped_project_label` | Enum | Exact source mapping above; grouping conflicts separately exclude records without overwriting the source assertion. |
| `original_partition` | Enum 1–5 | Exact original main-cohort partition, retained even for excluded rows. |
| `proposed_split` | Enum | `train`, `validation`, `test` for proposed rows; otherwise `not_selected`. |
| `sampling_seed` | String | `20261106`; no machine-global RNG state. |
| `later_cohort_overlap` | Boolean | Exact versioned accession join to pinned later metadata. |
| `source_repository_revision` | SHA-1 string | Pinned upstream commit, not a HelixGuard commit. |
| `source_metadata_sha256` | SHA-256 string | Hash of the exact main TSV bytes. |
| `exclusion_uncertainty_reason` | String | Empty only for proposed rows; explicit metadata conflict/cross-partition/nonrepresentative/rank reason otherwise. |
| `source_metadata_file`, `source_row_number` | String, integer | TSV basename; 1-based logical CSV/TSV record position including header (first data record=2), not necessarily physical text line. |
| `strain_source_dbs`, `strain_refseq` | String | Unmodified source strain fields; missingness retained. |
| `organism_source_dbs`, `phenotypic_taxonomy_id` | String | Raw Species_DBs and Taxonomy ID; keep historical formatting such as `.0`. |
| `origin_db`, `assembly_level_refseq` | String | Raw provenance/quality category; repeated source names are not deduplicated. |
| `metadata_component_id` | String | `meta_` plus first 24 hex digits of SHA-256 over sorted group RefSeq IDs joined by `|`; a metadata grouping identifier, not sequence hash. |
| `metadata_group_partitions` | String | Sorted distinct official partitions joined by `;`. |
| `metadata_group_label_conflict` | Boolean | More than one raw phenotype in the metadata component; excludes it from the proposal. |
| `selection_status` | Enum | `proposed` or `excluded_from_proposal`; no acquisition approval implied. |
| `sampling_rank` | SHA-256 string | Seeded deterministic ordering value, not a biological score. |
| `live_genome_resolution_status` | Enum | Always `NOT_CHECKED` in Phase 1. |
| `sequence_leakage_status` | Enum | Always `NOT_CHECKED_NO_SEQUENCE` in Phase 1. |

VERIFIED — `bacterial_main_later_overlaps.csv` records both source row positions, both phenotypes, original partition, paired assembly versions, label agreement, selected flag, both source hashes and the explicit `later_cohort_independent=false` field. `bacterial_metadata_group_review.csv` is the six-record subset requiring conflict/cross-partition review; its schema matches the full audit.

## Outstanding gates

UNRESOLVED — Official university statement, metadata alias adjudication, sequence-level leakage/quality, live genome files, encoder compatibility, CKKS fidelity and biological evidence validity. Two taxonomy IDs/organism-name strings still appear in both selected training and test subsets; this is not a verified species-disjoint benchmark. Source and label confounding remain possible.

VERIFIED — Eight-versus-64 windows remains unresolved. No windowing, preprocessing, model loading, acquisition, training, application/PDA work or CKKS key generation is implemented. Phase 1 ends at the metadata contract and proposed manifest.
