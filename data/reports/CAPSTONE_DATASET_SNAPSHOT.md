# HelixGuard capstone dataset snapshot

**Status:** `FROZEN_AVAILABLE_COHORT`  
**Original manifest:** `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`  
**Acquisition receipt:** `1bb75ab8741a68d6777a09432e49aecd7f54fba7710434a73f1b7493927a15e9`

## Population

| Split | Included | Pathogenic | No Pathogenic |
|---|---:|---:|---:|
| Train | 554 | 434 | 120 |
| Validation | 191 | 150 | 41 |
| Test | 188 | 147 | 41 |

Original records: 1000. Included exact assemblies after availability and exact-sequence deduplication: 933.

## Exclusions and leakage boundary

Status counts: `{"EXCLUDED_UNAVAILABLE": 67, "INCLUDED": 933}`.

Exact duplicate groups: 0; cross-split exact duplicate groups: 0. Only the first original-manifest occurrence of identical normalized sequence content is retained. No accession version is substituted.

The official split is preserved for every included record. Exact duplication is addressed, but sequence-homology independence is **not established**; that limitation must remain in model and report claims.

## Label and test boundary

Labels remain the PathogenFinder2 operational labels for bacterial pathogenic capacity in the human context. No taxonomy, annotation hit or model output changes them. The test split is acquired and frozen but is not used for development selection.
