# HelixGuard — resumable project state

VERIFIED — Updated 6 November 2026, Asia/Calcutta. Project title: **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**. Current phase: **Phase 0 complete; stopped awaiting explicit owner approval. Phase 1 not started.** One operator, one workspace, sequential phases.

## Authority and workspace

VERIFIED — Read all three files in `D:\UserFolders\Downloads\` completely: `HELIXGUARD_PHASE0_SOLO_KICKOFF_PROMPT.md` controls execution; `HELIXGUARD_CLEAN_ROOM_CODEX_KICKOFF.md` supersedes conflicting master legacy instructions; `HELIXGUARD_MASTER_SPEC.md` v2.1 supplies remaining scientific safeguards. Input hashes and conflict register: [repository audit](D:/complete%20CSE/projects/capstone-final/PHASE0_REPOSITORY_AUDIT.md).

VERIFIED — Workspace: `D:\complete CSE\projects\capstone-final`. Initially empty, no `.git`, **not a verified repository**. Intended remote is `https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection`; connector API read returned 404 (existence versus access unresolved). No clone/init/checkout/remote/history operation occurred. No earlier HelixGuard repository/artifact was consulted or reused.

## Completed artifacts and findings

VERIFIED — Created only these five files; no existing file modified or deleted:

- `PHASE0_REPOSITORY_AUDIT.md`: complete initial/final inventory, specification conflicts, environment, commands/failures and read-only compliance.
- `PHASE0_BACTERIA_DATA_AUDIT.md`: pinned schemas/counts, labels, partitions, accession overlap, BacSPaD parsing risks, pilot/storage plan.
- `PHASE0_MODEL_AND_CKKS_FEASIBILITY.md`: pinned encoder/tokenizer metadata, context ambiguity, runtime/memory estimates, CKKS boundary and evidence/FSM decision.
- `PHASE0_SOLO_CRITICAL_PATH.md`: proposed phase gates, deadline/cut strategy and optional route estimates.
- `PROJECT_STATE.md`: this handover checkpoint.

VERIFIED — PF2 metadata revision `3837caf6710da5da3038f5d1246dd82ab26e003a`: main 21,179 (16,297 positive/4,882 negative); later 3,877 (3,703/174). Every row has versioned RefSeq/GenBank IDs. Later accession header spelling differs. Fourteen assemblies overlap main/later (12 main development, two main test); no conflicting labels among them. No sequences acquired or biological near-duplicate checks performed. Metadata hashes and exact source URLs: bacterial audit.

VERIFIED — BacSPaD Zenodo 13235447: 5,992 labelled entries (5,502 HP/490 NHP), but comma parsing returns 6,039 records including 47 blank-labelled records and 62 short rows, 15 labelled. Preliminary exact metadata overlap: 832 main PF2 rows and one later row; not an independent cohort. CC BY-NC-SA 4.0 verified in API. No BacSPaD training merge is authorized.

VERIFIED — DNABERT-S candidate revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`, Apache-2.0 metadata, 768 hidden dimension, 12 layers/heads, BPE ACGT vocabulary. INFERRED — ~117.1M parameters from static source. UNRESOLVED — Loaded checkpoint count/runtime, actual usable context length, GPU throughput/memory, biological performance. Config 512 and tokenizer unlimited sentinel do not resolve maximum length; ALiBi dynamically grows. Tokenizer PAD=3 versus config pad=0 requires a smoke check. No model weights downloaded.

VERIFIED — Candidate CKKS library: TenSEAL; public PyPI metadata lists 0.3.18 and Windows Python 3.13 wheels. No library installed/context/keys generated; parameter candidates are references only. RECOMMENDATION — Encrypted 768-vector, remote plaintext linear head, encrypted logit, client-only secret/decryption/calibration; no production local head score. Evidence starts as typed rules/FSM; no approved biological PDA pack or proven stack value.

## Environment and known blockers

VERIFIED — Windows/PowerShell 7.6.5; Git 2.53.0.windows.3; active Python 3.13.15 at `C:\Users\shiven\AppData\Local\Programs\Python\Python313\python.exe`. Checked ML/CKKS packages absent in that interpreter. GPU: RTX 5080 Laptop, 16,303 MiB, driver 621.01. D: had 134,058,799,104 bytes free. CPU exact model/system RAM not independently verified because CIM reads were denied. No environment changed.

UNRESOLVED — Blocking implementation: repository identity/access/setup choice and explicit phase approval. Gating expansion: source terms, live accession resolution, sequence quality/identity leakage, model/custom-code compatibility and measured throughput, actual CKKS fidelity and real evidence provenance. Biological performance cannot be inferred from feasibility.

RECOMMENDATION — Default approved-scope proposal remains bacteria only: 50–100 development-genome pilot, then proposed 1,000-record cap (600 train from partitions 1/2/4, 200 validation from 3, 200 sealed test from 5) and 2,000 hard ceiling subject to pilot review. Frozen encoder + regularized linear head + k-mer baseline. Sampling/window coverage and exclusions must be fixed/versioned. Virus/fungus disabled; no fine-tuning or old artifacts.

## Exact next action / resume instructions

RECOMMENDATION — **Wait for explicit approval.** After approval, first resolve intended checkout/access with the owner and verify repository identity, without assuming this empty directory is connected. Read this state and the four audits; recheck input hashes if specifications changed. Resume with these read-only checks in PowerShell:

```powershell
Set-Location -LiteralPath 'D:\complete CSE\projects\capstone-final'
Get-Location
git rev-parse --show-toplevel
git remote -v
git branch --show-current
git status --short --branch
```

VERIFIED — These Git checks currently fail because the folder is not a repository. RECOMMENDATION — Establish the intended checkout only as explicitly authorized in Phase 1; preserve these five reports. Next produce pinned metadata and proposed label/capped-split/retrieval manifest for review. Do not jump directly to bulk acquisition/training. Proposed later phase sequence is in the critical-path report; every phase ends in a state update and owner approval.

VERIFIED — No long-running application/training/download job needs resuming, no run ID exists, and no acquired dataset/model/cache/key paths exist. Read-only public metadata requests used transient process memory only. Tests so far are reconnaissance, metadata checks and report verification; there are no executed model/CKKS/PDA/application tests or reported predictive metrics.

VERIFIED — No source/application changes, dependency installs, environment changes, local dataset/model-weight downloads, embeddings, training, CKKS keys, Git mutations or Phase 1 execution occurred. Phase 0 is the stopping point.


---

# LATEST STATE — Phase 1 checkpoint (6 November 2026, Asia/Calcutta)

VERIFIED — This appended checkpoint supersedes the historical Phase 0 status above without changing any original Phase 0 byte. Current phase: **Phase 1 complete; stopped awaiting explicit Phase 2 approval. Phase 2 not started.** All four PHASE0 audit reports remain byte-identical; original PROJECT_STATE.md is also preserved at docs/data/PROJECT_STATE_PHASE0_BASELINE.md. Baseline hashes are in docs/data/phase0_baseline_hashes.json.

VERIFIED — Exact private origin: https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git (trailing hyphen). Working/Git root: D:/complete CSE/projects/capstone-final. Both ls-remote checks succeeded with exit 0 and no refs before initialization and again at phase end. Local Git initialized on main in the existing folder; no commit, staging or push. Corrected repository identity supersedes the earlier no-hyphen URL; historical reports were not edited.

VERIFIED — Pinned public PathogenFinder2 metadata revision 3837caf6710da5da3038f5d1246dd82ab26e003a saved under data/source_metadata/ with DataPF2.md and LICENSE only. Main hash a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645; later hash 7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc. Source files are read-only and hash-checked. Counts unchanged: main 21,179 (16,297/4,882); later 3,877 (3,703/174). All 14 overlaps are explicitly flagged; later cohort is not independent. No BacSPaD was used this phase.

VERIFIED — Proposed cohort: data/manifests/bacterial_cohort_proposed.csv; SHA-256 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a. Seed 20261106; algorithm helixguard-phase1-v1. Train 600 from partitions 1/2/4 (462 positive,138 negative); validation 200 from 3 (154/46); sealed test 200 from 5 (154/46). No official partition reassignment, score-based selection or synthetic uncertainty records. Full 21,179-row selection audit, 14-row overlap table and six-row group review are in data/manifests/.

VERIFIED — Two strain-linked cross-partition rows and four opposite-label strain-group rows are excluded; source labels remain intact. Placeholder identity handling was corrected during draft review without changing the proposed cohort. Only metadata-level linkage is tested; two taxonomy IDs/organism strings still appear across selected train/test. No species-disjoint or sequence-independence claim.

VERIFIED — Contract, selection report and provenance: docs/data/BACTERIAL_DATA_CONTRACT.md; BACTERIAL_COHORT_SELECTION_REPORT.md; DATA_SOURCE_PROVENANCE.md. Phase-end summary: PHASE1_REPOSITORY_DATA_CONTRACT.md. Exact commands/outcomes: docs/data/PHASE1_COMMAND_LOG.md. Final checks/inventories: docs/data/phase1_validation.json; all worktree hashes except self-hash: docs/data/phase1_artifact_hashes.json. Offline stdlib helper: docs/data/phase1_data_contract.py. No application implementation exists.

RECOMMENDATION — Exact next action: WAIT for owner review of the contract, manifest/hash, six quarantined metadata records, taxonomy/source limitations and test policy, then explicit Phase 2 scope. Do not begin environment/model/genome work on inferred permission. Safe read-only resumption after reading the state and Phase 1 report:

```powershell
git rev-parse --show-toplevel
git remote get-url origin
git status --short --branch
python -B docs/data/phase1_data_contract.py check
```

UNRESOLVED — No official university statement was available. Live accession resolution, sequence quality/exact/homology leakage and BioSample joins are untested. Source-specific redistribution terms, model/runtime compatibility, CKKS fidelity and biological evidence validity remain gates. Eight-versus-64 windows is unresolved; no windowing implemented.

VERIFIED — Environment unchanged: active Python 3.13.15, no packages installed or environments created; Phase 0 hardware/runtime limits still apply. No FASTA/model-weight/BacSPaD/viral/fungal downloads, embeddings, training, CKKS keys, application or PDA work, commits or pushes. No long-running job exists. Every later phase still requires approval.
