# Experiment scope, architecture status and limitations

## Evidence categories

“Recorded” means an existing local report states the result. “Proposed” means an intended experiment, not current authorization. “Unresolved” means adequate evidence is absent or a decision is pending. This documentation task does not rerun tests or inspect real sequence contents.

| Work | Recorded evidence/status | Limit of inference |
|---|---|---|
| Phase 0 | Workspace, source, encoder, CKKS and critical-path audits | Feasibility recommendations are not results or standing permission |
| Phase 1 | Pinned metadata, label contract, deterministic 1,000-record proposal and grouping exclusions | No guarantee of species/homology independence |
| Phase 2A | Recovered exact pinned weight after a truncated transfer; size/hash verified | Byte integrity alone does not validate biology |
| Phase 2B | Local frozen CUDA model loading and synthetic inference; direct and activated-venv reproduction | No bacterial classification accuracy measured |
| Restricted Phase 3A/3B | 45/45 corrected software checks including six original tests; initial 43/45 preserved | Artificial parser fixtures never become biological training/evaluation data |
| Phase 3C authorization assessment | Stopped before requests with original reported restriction unresolved | Not a new live provider denial; not proof of clearance |
| Later Phase 3C acquisition | Existing report records 20/20 transfers and parsing | Recorded acquisition is not independently reproduced or access authorization |
| Later Phase 3C.1 QC | Existing report records 20 gzip/hash matches, 20 parse passes and 29 unit-test passes | Detailed metadata unresolved for 19; one suppressed record needs eligibility review |

The earlier parser's strict ASCII reader raised UnicodeDecodeError rather than returning structured QC failure. That was distinct from two harness KeyError failures caused by reading a per-contig metric at the top level. Versioned harness correction passed 45/45 without changing the original parser. The later QC closure describes a separate v2 QC module with structured encoding/gzip failures and explicit invalid-alphabet handling. This package preserves that chronology; it does not claim new reproduction or that every parser version was repaired.

## Tested encoder scope

DNABERT-S revision 00e47f96cdea35e4b6f5df89e5419cbe47d490c6; recorded 117,068,544 parameters, 12 layers, 12 heads per layer, float32. The Phase 2B stack is Python 3.11.9, PyTorch 2.14.1+cu132, Transformers 4.28.1, tokenizers 0.13.3, NumPy 1.26.4, einops 0.8.1 and huggingface-hub 0.25.2, with 27 locked packages in total. This package leaves the environment unchanged.

Two deterministic artificial inputs used 64 bases/19 tokens and 2,390 bases/512 tokens. Hidden/pooled outputs were finite and 768-dimensional. Loading had no missing, unexpected or mismatched keys. All parameters were frozen on RTX 5080 Laptop CUDA, capability 12.0, eval/inference mode, using the reviewed PyTorch attention path without Triton.

Repeat difference was zero; individual versus padded-batch maximum absolute difference was 2.95042991638e-6. Tokenizer PAD=3 versus model/embedding PAD=0 was tested using explicit masks; masked substitution gave zero difference. Pooling excluded padding and specials. These are bounded software observations, not a general padding or biological-robustness guarantee.

With three warmups and 20 measured repetitions, mean batch-1 time was 18.845–20.774 ms and mixed-length batch-2 time 29.119–30.655 ms. Timers covered synchronized forward plus pooling, excluding tokenization, input transfer, loading, file access and external finite checks. Batch 2 had only 531 nonpadding tokens padded to two 512-token rows. These results do not establish real-genome throughput, a fixed base/token ratio or sufficiency of eight windows.

## Proposed experiments requiring later review

- Freeze ambiguity handling, context budget, strand treatment, window coverage and aggregation before real feature extraction. Compare justified coverage choices without tuning on sealed test outcomes.
- Assess exact and near-duplicate/group leakage before fitting; preserve original partitions and quarantine conflicts instead of moving test records.
- Compare a frozen-encoder regularized linear head with a k-mer baseline under the same accession/group splits. Fit scaling/calibration and model choices on development data only; sealed test remains evaluation-only.
- Predeclare classification metrics, class imbalance handling, confidence intervals and group-aware uncertainty/calibration analyses. Do not invent predictive results from parser/encoder tests.
- Independently evaluate CKKS numerical fidelity, serialization, timing, context/version/dimension rejection and inability of the server to decrypt.
- Evaluate biological evidence rules and any FSM/PDA contribution against simpler alternatives only with curated provenance and justified semantics.

These are intended directions, not instructions to execute them now. No classifier training, real embedding generation, CKKS keys, deployed app or biological decision service is established by the reviewed reports. GCF_000176475.1 eligibility and the 8-versus-64-window policy remain pending. No replacement is selected here.

## Privacy and telemetry boundary

The intended CKKS design protects a record embedding supplied to an honest-but-curious classifier-head service: client-side plaintext encoder and secret key; server-held plaintext weights with encrypted input/output; client-side decrypted calibration/decision. It does not encrypt the Transformer or hide training data, server weights, request metadata, timing, sizes or identity leakage from external evidence queries. Encrypted computation does not itself authenticate a service or prove correct evaluation. No implemented end-to-end privacy guarantee is claimed.

Recorded Phase 2B controls were local-files-only/offline model loading, local caches and an audit hook reporting no network attempts for those two runs. This is not a system-wide, provider-telemetry or production security audit. This documentation task makes no external calls; it does not alter tool/platform telemetry configuration.

Proposed operational controls still needing implementation/review: deny raw sequences, embeddings, keys and decrypted decisions in logs; permit minimized version/hash/status/timing records; redact credentials and signed URLs; isolate keys and biological artifacts from Git; use explicit retention/access rules and authenticated encrypted transport; assess any external evidence query separately. Git ignore rules are not encryption, access control or proof data were never shared. No patient-data approval, de-identification certification, retention schedule or telemetry assurance is established.

## Scientific limits

The source phenotype is context-qualified and may reflect source/taxonomy confounding. The 20-record training-only feasibility pilot is too small and selected for engineering checks, not an independent clinical validation study. Two taxonomy IDs overlap proposed train/test; the temporal source has known overlaps. Metadata grouping and exact sequence hashes do not prove homology independence. A syntax-valid, N-containing FASTA can remain incompatible with the tested A/C/G/T-only wrapper. No universal pathogenicity, diagnosis, viability, transmission, safety or engineered-activity claim is justified.

## Evidence and review boundary

Prepared from local records on 6 November 2026. Recorded results below are attributed to their reports, not newly reproduced experiments. This documentation task made no external request, read no genome archive/sequence, ran no model or classifier, and changed no existing project artifact. The package is not an access permit or a compliance certification.

Primary records: [project state](<D:/complete CSE/projects/capstone-final/PROJECT_STATE.md>); [Phase 1 contract](<D:/complete CSE/projects/capstone-final/docs/data/BACTERIAL_DATA_CONTRACT.md>); [Phase 2B report](<D:/complete CSE/projects/capstone-final/environment/PHASE2B_MODEL_SMOKE_REPORT.md>); [Phase 3A audit](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3A_METADATA_AND_CODE_AUDIT_v2.md>); [Phase 3B software report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3B_SYNTHETIC_FASTA_QC_REPORT_v2.md>); [Phase 3C blocker](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md>); [later acquisition report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_BACTERIAL_ACQUISITION_REPORT.md>); [later independent QC report](<D:/complete CSE/projects/capstone-final/data/reports/PHASE3C_INDEPENDENT_QC_CLOSURE_REPORT.md>). Chronology matters: early pending/not-acquired statements do not erase later recorded acquisition, and later acquisition does not establish clearance.

Additional historical basis: [Phase 0 repository audit](<D:/complete CSE/projects/capstone-final/PHASE0_REPOSITORY_AUDIT.md>), [bacterial audit](<D:/complete CSE/projects/capstone-final/PHASE0_BACTERIA_DATA_AUDIT.md>), [encoder/CKKS feasibility](<D:/complete CSE/projects/capstone-final/PHASE0_MODEL_AND_CKKS_FEASIBILITY.md>), [critical path](<D:/complete CSE/projects/capstone-final/PHASE0_SOLO_CRITICAL_PATH.md>), [Phase 1 report](<D:/complete CSE/projects/capstone-final/PHASE1_REPOSITORY_DATA_CONTRACT.md>) and [data provenance](<D:/complete CSE/projects/capstone-final/docs/data/DATA_SOURCE_PROVENANCE.md>). Historical plans and approvals are limited to their documented phase scope.
