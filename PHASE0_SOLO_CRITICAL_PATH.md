# HelixGuard Phase 0 — sequential critical path

VERIFIED — Date: 6 November 2026, Asia/Calcutta. Deadline supplied by the operator: 10–11 November. One operator, one Codex workspace, sequential phases. Sources: [solo prompt](D:/UserFolders/Downloads/HELIXGUARD_PHASE0_SOLO_KICKOFF_PROMPT.md), sections 1–4 and 8. This is a proposed plan, not authorization to execute it.

RECOMMENDATION — **Conditional GO** for a capped bacterial route. Immediate NO-GO for implementation in the current unverified repository, bulk cohorts, foundation-model training, a validated three-domain claim, or an asserted PDA contribution. The empty workspace is not a Git checkout; model runtime, usable sequence cohort and CKKS fidelity remain untested. Sources: companion Phase 0 audits.

## Exact next action after explicit Phase 1 approval

RECOMMENDATION — First resolve repository identity: confirm the owner-intended repository is accessible and whether to establish its checkout at `D:\complete CSE\projects\capstone-final` or use another verified path. Re-run `Get-Location`, `git rev-parse --show-toplevel`, `git remote -v`, `git branch --show-current`, and `git status --short --branch`. No cloning or initialization is implied by this report. Once identity is established under approval, persist only pinned metadata and a proposed capped cohort/label/split manifest for review, before any genome acquisition. A model/environment smoke test is the next technical gate, before cohort expansion.

## Ordered phases and human gates

RECOMMENDATION — The following names describe proposed future phase boundaries. Finish each phase, update PROJECT_STATE.md with commands/artifacts/failures, and stop for human approval. The operator may revise boundaries; completing a gate never automatically authorizes the next one.

| Proposed phase | One operator's ordered work | Exit evidence / stop condition | Effort estimate |
|---|---|---|---|
| 1 — Repository and data contract | Verify checkout; create minimal clean-room provenance; persist pinned metadata; robust exact schemas; label mapping; quarantine temporal overlaps; define capped train/validation/test IDs and retrieval budget; review source terms. | Correct remote/root; immutable metadata hashes; no invented labels; original partitions retained; data contract approved. Stop if repository/terms or enough independent negative groups cannot be resolved. | INFERRED: 2–4 focused hours. |
| 2 — Environment and tiny encoder/CKKS smoke | Establish isolated dependency environment only after authorization; review pinned custom model code; acquire one approved encoder; validate tokenizer/padding, deterministic shape, GPU kernels/memory on tiny DNA fixtures. Separately validate a tiny serialized encrypted linear score and public-only server context. | Real 768-vector, finite/deterministic output; measured backend/memory/throughput; server cannot decrypt; basic fidelity/mismatch tests. No cohort expansion on failure. Time-box compatibility troubleshooting to ~2–3 hours before fallback review. | INFERRED: 3–6 hours including environment risk. |
| 3 — Acquisition pilot and leakage gate | Retrieve only approved 50–100 development assemblies; log statuses, checksums/quality/annotations; exact/group/near-similarity checks; measure bytes and windows/sec. Then review proposed 1,000-record cap, 2,000 absolute ceiling, budget and representative groups. | Retrieval/quality/exclusion report; no accepted cross-split biological components; explicit coverage/throughput estimate; human expansion approval. | INFERRED: 2–4 active hours plus transfer/compute. |
| 4 — Capped features, baseline and held-out evaluation | Acquire approved cap; hash/filter; lock splits; deterministic cached windows; fit k-mer and frozen-DNABERT-S linear heads; calibrate/review policy using validation only; lock artifacts; evaluate sealed partition-5 subset once. | Confusion matrix, sensitivity/specificity/precision, macro-F1/MCC, AUROC/AUPRC, prevalence, calibration/review behavior and group-level uncertainty intervals. No unsupported superiority or universal-detection claim. | INFERRED: 5–8 active hours plus measured embedding jobs, which may range from hours to over a day. |
| 5 — Real encrypted service, evidence and integration | Use frozen trained linear head; client/server serialized CKKS; benchmark actual vectors; provenance-linked evidence fixtures; flat/FSM verification unless PDA gate passes; reconciliation/report; minimal end-to-end interface. | FASTA -> local vector -> remote encrypted logit -> local calibration -> evidence/report; malformed requests fail closed; conflicts/uncertainty review; keys stay client; no local production head score. | INFERRED: 6–10 focused hours. |
| 6 — Reproducible release and demonstration | Freeze versions/configs/hashes; run targeted end-to-end checks; prepare supported, conflict, incomplete-evidence and CKKS-fidelity demonstrations; limitations/report/model card. | Another operator can reproduce from state and manifests; every claim maps to measurements; unsupported routes disabled. | INFERRED: 3–5 hours. |

INFERRED — Approximately 21–37 focused hours plus transfer/embedding and compatibility delays. Five calendar days do not imply five days of uninterrupted operator time. RECOMMENDATION — Use 6 November for review/repository/data contract, 7 November for tiny smoke/pilot, 8 November for capped feature jobs and heads, 9 November for CKKS/evidence/integration, 10 November for release checks, and 11 November only as contingency. Adjust only through explicit phase gates; a late gate failure narrows scope rather than justifying false claims.

## Productive waiting without multiple operators

RECOMMENDATION — During an already-approved download or embedding job, the same operator can read source terms, prepare label/evidence review notes, write report explanations and inspect completed shard logs. Avoid simultaneous edits to a running job's input manifest, config, environment or output files. A single Codex session monitors one active heavy job; no four-person allocation or delegated agents is planned.

RECOMMENDATION — Do CPU-sized classifier fitting after immutable feature shards exist. Small documentation/evidence reviews can occupy GPU waiting time, but dependency decisions remain serial. Do not install/change packages while a model job runs. Reserve operator review time rather than scheduling all hours as computation.

## Checkpoint and handover contract

RECOMMENDATION — For each long job, record command, interpreter/environment lock, PID/run ID, start time/timezone, input/feature hashes, seed, model revision, output path, completed/failed IDs, throughput, peak memory and retry policy. Write per-record/shard outputs atomically and mark completion only after checksum/schema checks. Resume by comparing immutable config/input hashes and skipping validated completed items; never append blindly or mix configurations. Store no secret keys or raw private payloads in logs/state/Git.

RECOMMENDATION — Update PROJECT_STATE.md at every phase end and before/after long jobs with exact next command, stop gate and known errors. Keep source metadata immutable; place every exclusion/replacement in a derived manifest. Another operator begins by reading state and the named audit/config/log files, verifying Git and environment, then resuming only the approved step. Do not require conversational memory.

## Cut order and non-negotiable checks

RECOMMENDATION — Cut in this order if time is short: viral and fungal extensions; all fine-tuning/MLPs/complex pooling; large/full genome coverage; extra evidence mechanisms and PDA experimentation; decorative UI and deployment polish. Keep the minimum evaluated bacteria/linear head/k-mer comparison, explicit data provenance/split integrity, actual encrypted remote scoring, uncertainty/conflict semantics and reproducible report. A working UI alone does not meet the scope.

RECOMMENDATION — Freeze a deterministic window cap rather than allowing an embedding job to overrun the deadline. If no pretrained encoder works, stop for scope review instead of calling a k-mer-only system the requested Transformer route. If CKKS fails, report a plaintext research baseline and withhold the privacy claim; do not pretend integration passed. If no defensible biological mechanism bundle exists, retain provenance/unknown handling and explicitly limit the neuro-symbolic claim to rules/FSM.

## Conditional additional heads

VERIFIED — Adding a route normally means new data, embeddings and a separate small trained head with the same frozen encoder; it does **not** require foundation-model retraining or refitting the bacterial head. Cache reuse assumes unchanged encoder/tokenizer/window/pooling semantics. Source: solo prompt section 3.

| Status | Extension after bacterial acceptance | Minimum extra work and proposed cut gate |
|---|---|---|
| VERIFIED / RECOMMENDATION | Viral: [Virus-Host-Genomes](https://huggingface.co/datasets/hiyata/Virus-Host-Genomes) | Card supplies host/standardized_host, family/genus, zoonotic, isolation and processing/AI-annotation provenance fields. Target remains human-host association versus non-human-host association. Audit host disagreements and molecule type, group segments/strains and homologs, approve a small cohort, test DNA/RNA representation, cache new embeddings, fit/calibrate a separate head and test separately. No automatic U-to-T policy. |
| INFERRED | Viral effort | At least 4–8 active hours plus approved sequence acquisition/embedding and curation; a conflicting-host dataset may take longer. The viewer already displays an example with host=non-human and standardized_host=Homo sapiens (AB308374.1), so raw label trust cannot be assumed. No extension unless all bacterial release gates passed and at least one spare workday remains. |
| VERIFIED / RECOMMENDATION | Fungal: [curated database/DeePaC-F resource](https://zenodo.org/records/7425539) | Resource v1.2 includes unresolved/putatively assigned records as well as curated pathogens; metadata files are not themselves a clean binary benchmark. Reconstruct only the paper-defined human-pathogen-associated versus comparison-group cohort, preserve host/reference provenance, exclude unresolved records, audit genome/taxon grouping, test encoder compatibility, embed new sequences and fit a separate head. Negative means not reported to infect humans in that comparison, not harmless. |
| INFERRED | Fungal effort | At least 6–12 active hours plus acquisition and potentially larger sequence/embedding jobs. Cohort reconstruction and larger genomes can exceed this. Default disabled for this deadline unless bacterial route is stable and real spare time remains. |

UNRESOLVED — Viral/fungal actual usable counts, route-specific licenses/overlaps, RNA handling and benchmark transfer performance are not fully audited. These estimates are not authorization to retrieve or train either route. A model change requires recomputing affected caches and revalidating encrypted head dimensions, not silently reusing old vectors.

## Decision at the Phase 0 stop

RECOMMENDATION — Approve only a staged bacterial pilot after repository identity and data-contract review; defer all secondary domains. The highest risks are the absent checkout, older DNABERT-S custom-code compatibility on Blackwell/current Python, unmeasured sequence retrieval/embedding throughput, label/taxon confounding and leakage, untested CKKS fidelity, and unsupported PDA necessity. Phase 0 ends here. No Phase 1 action has been executed.
