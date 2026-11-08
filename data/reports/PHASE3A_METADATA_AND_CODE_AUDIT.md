# HelixGuard Phase 3A local metadata and code audit

**Outcome: FAIL; see recorded checks. Real biological sequence acquisition remains pending the appropriate research-access authorization and applicable restrictions.** This is an execution blocker, not a change to the project objective. No blocked operation was retried and no alternative acquisition route was implemented or executed.

The locked objective remains **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**, investigating genomic sequence-based bacterial pathogenic-capacity classification with pretrained DNABERT-S and PathogenFinder2 source-labelled research data. The target remains source-defined pathogenic capacity in the human context. It has not been replaced by species, taxonomy, AMR, virulence-only or synthetic-data classification.

## Preserved pilot and audit method

- Pilot SHA-256: 83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f.
- Original 1,000-record manifest SHA-256: 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a.
- Pilot algorithm: helixguard-phase3a-pilot20-v1; seed 20261107.
- Partition 1: 5 positive, 2 negative; partition 2: 5 positive, 2 negative; partition 4: 5 positive, 1 negative.
- Total: 20 unique training records, 15 PATHOGEN_CAPACITY_HUMAN_CONTEXT and 5 NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT. No validation partition 3 or sealed-test partition 5 records.
- Rank input: helixguard-phase3a-pilot20-v1|20261107|<original_partition>|<mapped_project_label>|<record_id>, UTF-8 SHA-256; ascending digest then record ID.

The audit independently compared ranks and existing selected IDs in memory, then called only the pure select_rows() function on forward and reversed training metadata. It never called selection(), wrote a cohort CSV, regenerated the manifest, installed a tool, issued a metadata request or retrieved a sequence. Original row fields, both versioned accession namespaces, source phenotypes, mapping, raw provenance JSON and IDs were compared against local metadata. The source training list was checked for mutation. No prediction, sequence property or retrieval success enters the rank.

| Local metadata check | Result |
|---|---|
| locked_manifest_hashes | PASS |
| twenty_unique_training_records_only | PASS |
| predeclared_partition_and_15_positive_5_negative_quotas | PASS |
| every_original_manifest_field_preserved | PASS |
| raw_labels_and_mapping_preserved | PASS |
| versioned_accessions_preserved | PASS |
| seed_algorithm_and_source_seal | PASS |
| independent_SHA256_rank_audit | PASS |
| pure_selector_reversed_input_and_nonmutation | PASS |
| original_PathogenFinder2_raw_metadata_join | PASS |
| no_silent_record_replacement | PASS |
| selection_does_not_use_sequences_predictions_or_retrieval_success | PASS |

## Retrieval design review: no execution

The current phase3a_pilot.py implements deterministic selection and standalone CLI setup only. Its main() permits select and install-tool; it does not contain a completed 20-record retrieval pipeline. Importing it for the pure selector did not invoke either command. The existing command/download functions were inspected, not called.

| Design area | Current implementation and unresolved engineering requirement |
|---|---|
| Input identity | Manifest preserves exact RefSeq/GenBank accession.version and original metadata. Exact-version regular expressions pass for the saved pilot. Retrieval-time response validation is not implemented. |
| Expected response metadata | Exact returned accession/version; paired accession/version; organism, taxonomy, strain, assembly level; current/retired/suppressed status and reason; source URL and timestamp would be required. No new response was requested. |
| Assembly identity gate | No general resolver validates the response or package against a requested assembly. A version or paired-accession mismatch must not be silently accepted or replaced. This remains unimplemented and untested. |
| Archive integrity/extraction | zipfile is imported, but CRC/member/catalog validation, safe path extraction, package accession checks and expected-file allowlists are not implemented. No archive was opened or downloaded in this restricted task. |
| Provenance receipts | Selection and CLI receipts exist. Per-assembly raw-FASTA/archive hashes, byte sizes, timestamps, source metadata and tool/version linkage are not implemented as a complete retrieval receipt. |
| Failure logging | command() logs arguments, exits and stderr. download() lacks the complete per-assembly failure/identity protocol; command() can replace the original subprocess result with a wrapper exception if an existing stdout file triggers its late assertion. No failure/replacement recovery path was executed. |
| Mutation/resumption guards | Selection has normal-execution existence assertions. Future retrieval would need explicit immutable-manifest verification, fresh temporary paths, partial-file handling and fail-closed identity checks. Python assertions alone are disabled under -O. None of these observations authorizes acquisition work now. |
| Duplicate/QC handling | The separate parser returns raw/normalized hashes and within-file identical-contig groups. Cohort-wide duplicate reporting and structured per-assembly failure aggregation are not integrated. Exact hashes cannot establish homology independence. |

No fallback, mirror, FTP sequence route or access-restriction workaround was added. The CLI was not run in this restricted task. The preserved earlier ledger records CLI setup and one metadata-only summary command; it records 0 actual genome-download commands and 0 completed sequence-retrieval records. Its historical summary still says SELECTION_FIXED_BEFORE_RETRIEVAL and is intentionally left unchanged.

Already saved local metadata identifies GCF_000176475.1 as suppressed; its recorded reason concerns an unverified source organism. This is a pre-existing metadata observation, not a new lookup or a basis for rewriting a phenotype or substituting a different assembly. Live availability and suitability of all 20 remain unvalidated.

## Scientific and preservation boundaries

The university-approved synopsis remains unavailable/unverified in the inspected records. This audit does not assert university approval of the benchmark. Existing source-label, taxonomic-overlap, metadata grouping, biological validity and homology limitations remain. No biological-data quality or model-performance conclusion is inferred from software fixtures.

Existing pilot/source manifests, helper/parser/original tests, PathogenFinder2 metadata, environment/model receipts and earlier reports are preserved byte-for-byte. Local Git checks confirm baseline d8b35ebe24106f244c2f3f41cf30a9f8e385886f, main, unchanged fetch/push URL and empty index; no remote network request, commit or push was made. Installed inference package versions were read from distribution metadata only; no ML library/model was imported. DNABERT-S revision remains unchanged in its preserved receipt.

## Commands and stopping point

- python -B docs/data/phase3_restricted_audit.py — expected exit 1, actual outer command outcome is recorded in the returned execution result and machine-readable primary command receipt.
- The same invocation executes the original six unittest methods in process with their source unchanged and fresh labelled retained fixture directories.
- Allowlisted local Git commands and their numerical exits are in PHASE3_SYNTHETIC_TEST_RESULTS.json. No datasets, curl, HTTP or genome-retrieval command executes.

STOP for owner review. Real sequence acquisition is blocked pending appropriate research-access authorization and applicable safety/access requirements; an owner approval is not permission to bypass a restriction. Any future authorized acquisition work would also require review of the unimplemented integrity/identity/failure gates. The current objective and architecture remain intact.


---

## Latest corrected software-validation result

The initial 43/45 result above is preserved. Its two failures were test-harness KeyError exceptions: longest_N_run is a per-contig field, not a top-level field. The original parser and original test files were not changed. A versioned harness corrected only that metric lookup; the complete offline suite then passed 45/45 checks. See PHASE3A_METADATA_AND_CODE_AUDIT_v2.md and PHASE3_SYNTHETIC_TEST_RESULTS_v2.json for the authoritative corrected run. PHASE3_SYNTHETIC_TEST_RESULTS.json remains unchanged evidence of the first failed run. The independently reproduced UnicodeDecodeError remains a documented strict-ASCII parser interface limitation. No biological validation or real-data retrieval was performed; real acquisition remains pending appropriate research-access authorization and applicable restrictions.
