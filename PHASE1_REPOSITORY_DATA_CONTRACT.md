# HelixGuard Phase 1 — repository connection and bacterial data contract

VERIFIED — 6 November 2026, Asia/Calcutta. Executed Phase 1 only under the owner's pasted authorization at `C:\Users\shiven\.codex\attachments\987ef96a-aa8d-4879-9d38-31e0d81034df\Pasted text.txt`. One operator/workspace; no delegated agents. Phase 2 is not started. Machine-readable final verification is `docs/data/phase1_validation.json`; exact shell commands, outcomes and tool-write actions are in `docs/data/PHASE1_COMMAND_LOG.md`.

## Repository outcome

VERIFIED — All five Phase 0 documents were read completely and their baseline SHA-256 hashes matched. Rendering of the combined read was truncated; stored complete bacterial/model report text was subsequently displayed separately. Master title/task sections were reread. Initial inventory contained only those five files, no `.git` and no official university-approved problem statement. No contradiction between the supplied master/clean-room/current bacterial target was identified; no university approval was invented.

VERIFIED — Both required remote checks succeeded **before** initialization, exit 0, empty stdout and empty stderr:

```powershell
git ls-remote --symref https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git HEAD
git ls-remote https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git
```

VERIFIED — This is a successfully reached empty repository, not an authentication failure. Immediately before mutation the working path, absence of `.git`, exact five-file inventory and all five hashes were rechecked. The explicitly authorized commands then returned exit 0:

```powershell
git init -b main
git remote add origin https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git
git rev-parse --show-toplevel
git branch --show-current
git remote -v
git status --short --branch
```

VERIFIED — Root is `D:/complete CSE/projects/capstone-final`, branch `main`; both fetch/push origin URLs are the exact trailing-hyphen `.git` URL above. Initial status was “No commits yet on main” with all five baseline documents untracked. No clone, nested checkout, merge, reset, rename, commit, stage or push occurred. Final repeated remote checks also returned 0 with empty stdout/stderr; remote remained empty.

VERIFIED — The preliminary `git remote -v` before initialization returned exit 128, “fatal: not a git repository (or any of the parent directories): .git”; this was the expected local baseline, not a remote error. The mixed inspection shell returned 1 because `rg` found no AGENTS.md. No authentication/network/not-found error occurred in Phase 1's exact remote checks. Git commands in the wrapper captured individual exit codes, so the outer Python/PowerShell success is not substituted for Git outcomes.

## Source provenance and task integrity

VERIFIED — Title remains **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**. Target remains source-defined bacterial pathogenic capacity in the human context. No species/AMR/virulence-only target substitution occurred. The absence of an official university statement remains a limitation; contract details are in `docs/data/BACTERIAL_DATA_CONTRACT.md`.

VERIFIED — Only these public files were downloaded at revision `3837caf6710da5da3038f5d1246dd82ab26e003a`: main/later metadata TSVs, DataPF2.md and LICENSE. Both supplied expected hashes matched before saving. Source bytes were saved without conversion and marked read-only; all URLs, sizes, timestamps and hashes are in `docs/data/DATA_SOURCE_PROVENANCE.md` and `phase1_source_receipt.json`.

| File | SHA-256 |
|---|---|
| METADATA_PF2DB.tsv | `a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645` |
| METADATA_2024strain.tsv | `7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc` |
| DataPF2.md | `638919f49b0cb237e21c3e9898beae8e315e2a779a5c7893913c944b8ab15f7e` |
| LICENSE.PathogenFinder2.txt | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |

VERIFIED — Main metadata recount: 21,179 = 16,297 Pathogenic + 4,882 No Pathogenic. Later: 3,877 = 3,703 + 174. All original partition/label counts match Phase 0. The two TSVs' differently spelled accession headers are handled explicitly. No unknown labels were turned into negatives; no invented uncertain records were added. Real conflicting metadata groups are excluded without overwriting raw phenotype or its exact source mapping.

## Proposed cohort and overlaps

VERIFIED — Seed `20261106`, deterministic algorithm `helixguard-phase1-v1`: conservative metadata components; conflicting/cross-partition components excluded; lowest SHA-256-ranked representative per eligible component; exact rational largest-remainder label quotas of 154 positive/46 negative in each of the five 200-record partition samples. SHA-256 ranking input is documented verbatim in the selection report/helper. No prediction or performance was consulted.

| Proposed split | Official partitions | Positive | Negative | Total |
|---|---|---:|---:|---:|
| Training | 1, 2, 4 | 462 | 138 | 600 |
| Validation | 3 | 154 | 46 | 200 |
| Sealed test | 5 | 154 | 46 | 200 |

VERIFIED — Proposed manifest SHA-256: `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`. Source prevalence is approximated by integer rounding (77.0% positive); this is not a balanced-class experiment. All selected rows have distinct metadata components; original partitions remain unchanged.

VERIFIED — All 14 known main/later shared assemblies are flagged; their labels agree and main partition counts are 1:4, 2:6, 4:2, 5:2. None was selected by this seed. Later metadata is not independent and is not a training/tuning input. No BacSPaD was used in this phase.

VERIFIED — Full selection audit accounts for every main row: 1,000 proposed; 2 cross-partition strain-linked rows; 4 label-conflicting strain-linked rows; 122 nonrepresentatives; 20,051 remaining eligible representatives not selected. Six conflict/cross-partition rows are separately reviewable. A placeholder-handling defect in the initial **derived draft** was corrected after inspecting raw strain values; no selected ID changed and no Phase 0/source bytes changed. Final details and taxonomic intersections are in the selection report.

## Files created and preserved

VERIFIED — Created these 20 non-Git files (all paths below are relative to the verified root):

1. `PHASE1_REPOSITORY_DATA_CONTRACT.md` — this report.
2. `data/source_metadata/METADATA_PF2DB.tsv` — pinned raw main metadata.
3. `data/source_metadata/METADATA_2024strain.tsv` — pinned raw later metadata.
4. `data/source_metadata/DataPF2.md` — pinned upstream documentation.
5. `data/source_metadata/LICENSE.PathogenFinder2.txt` — pinned upstream license text.
6. `data/manifests/bacterial_cohort_proposed.csv` — 1,000 proposed records, all required provenance fields.
7. `data/manifests/bacterial_selection_audit.csv` — every main source record and proposal/exclusion reason.
8. `data/manifests/bacterial_main_later_overlaps.csv` — 14 source overlaps.
9. `data/manifests/bacterial_metadata_group_review.csv` — six quarantined records.
10. `docs/data/BACTERIAL_DATA_CONTRACT.md` — task, mapping, eligibility, split policy and data dictionary.
11. `docs/data/BACTERIAL_COHORT_SELECTION_REPORT.md` — algorithm, counts, exclusions and limitations.
12. `docs/data/DATA_SOURCE_PROVENANCE.md` — source URLs, hashes, licenses and limits.
13. `docs/data/phase1_data_contract.py` — offline stdlib metadata derivation/check helper; no application/model pipeline.
14. `docs/data/phase1_source_receipt.json` — retrieval receipt.
15. `docs/data/phase1_selection_summary.json` — final machine-readable selection summary.
16. `docs/data/PROJECT_STATE_PHASE0_BASELINE.md` — byte-exact snapshot of the original state before its required update.
17. `docs/data/phase0_baseline_hashes.json` — all five original document hashes and original state byte length.
18. `docs/data/PHASE1_COMMAND_LOG.md` — exact commands and individual outcomes, including draft correction.
19. `docs/data/phase1_validation.json` — final checks, Git outcomes and complete worktree/Git-metadata inventories.
20. `docs/data/phase1_artifact_hashes.json` — SHA-256 identity of worktree files, excluding its own self-hash.

VERIFIED — Created directories `data/source_metadata/`, `data/manifests/`, `docs/data/` and their needed parent directories. Git init created `.git/` administrative files/templates, and remote addition changed its new config; their exact inventory is recorded in the validation receipt. No earlier Git history existed or was altered.

VERIFIED — The four PHASE0 audit reports remain byte-identical. The original PROJECT_STATE.md is preserved byte-for-byte as both an unchanged prefix of the current file and the baseline snapshot; the required Phase 1 checkpoint is appended rather than replacing/deleting its Phase 0 text. No preexisting file was deleted, moved or replaced. New helper/derived drafts were corrected before finalization; no raw metadata was overwritten.

## Phase-end validation and next action

VERIFIED — Final validation reruns offline deterministic regeneration, independent CSV/source joins, hashes/read-only checks, exact repository/remote/branch checks, empty index/zero commits, complete allowlisted file inventory and the preserved Phase 0 prefix/snapshot. Exact pass results and command exit codes are recorded in `phase1_validation.json`; no model/CKKS/application test result is claimed. All source hashes, row/class counts, original partitions and 14 overlap flags are checked. No unknown source label is accepted as negative.

UNRESOLVED — Live genome availability, sequence-level duplicates/homology/quality and BioSample relationships remain unchecked. Two taxonomy IDs/organism names appear across selected train/test; no species-disjoint claim is made. Three selected records lack both strain fields. Source label/context and taxonomic/source confounding remain limitations. Source-specific downstream redistribution terms still need review. No official university statement was available.

UNRESOLVED — Model/runtime and CKKS feasibility remain untested. Eight-versus-64 windows is unresolved and unimplemented. There were no installs/environment changes, pretrained weights or FASTA downloads, BacSPaD/viral/fungal acquisition, embeddings, training, CKKS keys, application or PDA implementation, commits or pushes.

RECOMMENDATION — Exact next action: owner reviews the data contract, fixed proposal/hash, six metadata review rows, taxonomy overlap limitations and sealed-test policy, then provides explicit Phase 2 scope/approval. After approval, begin only the authorized Phase 2 step; Phase 0's proposed environment/model smoke plan is a reference, not standing authorization. Until that instruction, stop. No automatic Phase 2 action is scheduled or running.
