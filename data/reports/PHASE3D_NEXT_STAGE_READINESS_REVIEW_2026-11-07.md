# HelixGuard next-stage readiness review — 7 November 2026

**Basis:** Owner-approved decisions recorded in `data/reports/PHASE3C2_OWNER_DECISION_RECORD_2026-11-07.md`.
**Latest completed phase:** Phase 3C.2 p3.
**Current decision:** Phase 3C.2 remains closed. Phase 3D is prepared for further specification review but **has not started and is not authorized**. Classifier training is **not ready and not authorized**.

## 1. Fixed project identity — unchanged

- Title: **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**.
- Operational task: source-defined bacterial pathogenic-capacity screening in the human context, using PathogenFinder2 labels.
- Source: PathogenFinder2 pinned at `3837caf6710da5da3038f5d1246dd82ab26e003a`.
- Cohort: original 1,000-record proposal with 600 train / 200 validation / 200 sealed test; original source labels and partitions remain immutable.
- Encoder: `zhihan1996/DNABERT-S`, revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`.
- Initial modelling direction: frozen encoder, regularized linear/logistic head and original k-mer baseline.
- Privacy and symbolic directions remain the original CKKS and neuro-symbolic design, with the owner-approved claim boundaries.
- Repository root, Git history, branch and original remote remain unchanged.

No alternative dataset, model, architecture, accession or project objective is introduced.

## 2. Owner decisions now recorded

| Decision | Current status | What remains before implementation |
|---|---|---|
| GCF_000176475.1 | OWNER-APPROVED provisional modelling quarantine | Create a separate versioned eligibility disposition; leave source manifests and labels unchanged |
| N-containing records | OWNER-APPROVED preservation and transparent eligibility/coverage accounting | Specify the exact deterministic eligibility rule; no base substitution |
| Window cap | OWNER-APPROVED provisional 64-window cap | Specify exact selection, contig, coordinates, token budget, short-tail and coverage rules |
| Strand | OWNER-APPROVED reference orientation only initially | Freeze in the feature specification; no silent reverse-complement augmentation |
| Symbolic direction | OWNER-APPROVED typed evidence + simplest justified FSM/rules | No evidence pack or PDA claim approved; biological evidence and verifier remain later work |
| Privacy boundary | OWNER-APPROVED original CKKS design and limited claims | No service, keys, fidelity or deployment implemented |
| Earlier warning | OWNER-CLARIFIED as ChatGPT guardrail, not an external restriction | Original report remains historical; source terms and applicable institutional requirements remain separate |

## 3. Current data availability

Recorded proposal and acquisition inventory:

| Split | Proposed | Pilot acquired | Outstanding | Outstanding positive | Outstanding negative |
|---|---:|---:|---:|---:|---:|
| Training | 600 | 20 | 580 | 447 | 133 |
| Validation | 200 | 0 | 200 | 154 | 46 |
| Sealed test | 200 | 0 | 200 | 154 | 46 |
| **Total** | **1,000** | **20** | **980** | **755** | **225** |

The 20 acquired pilot records all belong to the original training subset. The validation and sealed-test genome archives are not present in the recorded pilot inventory. The 1,000-row metadata proposal is not equivalent to 1,000 locally available genome assemblies.

The latest local directory inventory found 20 `.fna.gz` pilot archive files under `data/genomes/pilot20_v1/`. The expected `data/embeddings/` directory was absent. This inventory did not open or inspect archive contents.

## 4. Readiness by workstream

| Workstream | Status | Explanation |
|---|---|---|
| Phase 3C.2 parser/software closure | RESOLVED WITH EVIDENCE | 102/102 synthetic regression tests recorded as passing; no new test run in this review |
| Git/repository identity | RESOLVED WITH EVIDENCE | Existing root, branch, HEAD and origin verified in prior read-only inspection; no Git mutations here |
| Python/model environment | RESOLVED WITH EVIDENCE within Phase 2B scope | Locked 27-package environment and synthetic CUDA smoke recorded; not a biological performance result |
| Original cohort manifest identity | RESOLVED WITH EVIDENCE | 1,000-record proposal and recorded SHA-256 preserved |
| GCF_000176475.1 disposition | OWNER DECISION RECORDED | Quarantine policy approved; derived eligibility ledger not yet created |
| N handling | POLICY PRINCIPLES APPROVED; IMPLEMENTATION RULE OPEN | Preservation and reporting approved; exact deterministic eligibility criterion still required |
| Window budget | PROVISIONAL OWNER DECISION RECORDED | 64-window cap approved; detailed selection/coordinate/coverage contract still required |
| Strand | OWNER DECISION RECORDED | Reference orientation only initially |
| Pilot provenance | DOCUMENTED LIMITATION / ELIGIBILITY REVIEW OPEN | 19 `NOT_VERIFIED`, one `REVIEW_REQUIRED`; hashes and FASTA QC do not establish biological identity |
| Full cohort acquisition | BLOCKING FOR FULL-COHORT TRAINING | 980 proposed assemblies outstanding; no acquisition authorized by this record |
| Homology/BioSample grouping | OPEN | Independence/generalisation claims are not established |
| Real feature generation | NOT STARTED | No real embeddings or feature receipts; no execution authorization |
| Frozen-head fitting | NOT STARTED | No real approved feature matrix and no training authorization |
| K-mer baseline | NOT STARTED | No baseline fitting or evaluation performed |
| Symbolic verifier | DESIGN DIRECTION APPROVED; IMPLEMENTATION OPEN | Typed evidence/FSM direction retained; no approved evidence bundle or verifier |
| CKKS service | DESIGN ONLY | No keys, encrypted scoring service, fidelity tests or deployment |

## 5. Access-history interpretation

The owner has clarified that the previously reported warning originated from ChatGPT biological-safety guardrails, not from an external NCBI denial, documented university restriction or institutional notice. That clarification is recorded in the separate owner decision record. The historical `PHASE3C_ACCESS_AUTHORIZATION_BLOCKER.md` is deliberately not rewritten.

This resolves the recorded warning's origin as an owner clarification. It does not establish that source-specific data-use/redistribution terms have been reviewed, that underlying genome/phenotype data may be redistributed, or that any institutional approval exists. Those matters remain separate and must be handled on their actual documentary basis.

## 6. What remains before a bounded Phase 3D proposal

Phase 3D was originally bounded as a pilot feature-feasibility stage, not classifier training. Before issuing a separate Phase 3D execution instruction, the following documentation must be finalised against the original Phase 0 and Master Spec requirements:

1. A versioned derived eligibility disposition for `GCF_000176475.1`, preserving all original source data and labels.
2. An exact, deterministic N-affected-material eligibility rule compatible with the tested DNABERT-S wrapper. It must preserve source bytes and report exclusions/coverage; the owner-approved principles alone do not define this implementation rule.
3. The exact 64-window selection specification, including label-independent selection, contig-boundary behaviour, coordinate map and measured-coverage definition.
4. Tokenisation/window contract. Phase 0 records an initial candidate of 510 payload tokens plus two special tokens, but the full policy must be checked against the pinned tokenizer and original spec before being frozen.
5. Short-tail handling, stride/selection details, special-token/padding-mask behaviour and record-level aggregation/pooling, all fixed before looking at sealed-test outcomes.
6. A clear disposition for the 19 `NOT_VERIFIED` pilot records: evidence required, or a separately justified engineering-only scope. Do not silently treat `NOT_VERIFIED` as `OK`.
7. A written scope for a pilot-only Phase 3D feasibility review and a separate explicit owner instruction authorising its execution.

No feature extractor or biological sequence operation is authorised by this readiness review.

## 7. What remains before the original 600/200/200 classifier experiment

The planned full-cohort experiment requires, at minimum:

- acquisition and QC of the remaining original manifest records under an approved source-term and project scope;
- availability and eligibility review of training, validation and sealed-test records, with the original splits preserved;
- provenance review for the pilot and newly acquired records;
- adequate BioSample/group and sequence-similarity evidence for the evaluation claims intended in the paper;
- a frozen, versioned feature specification and auditable feature receipts;
- an approved reproducibility and training protocol for the frozen representation, regularized head and original k-mer baseline;
- development-only selection/calibration and a locked evaluation protocol before any sealed-test use;
- a later separate owner approval to begin classifier fitting.

The 20-record pilot is training-partition engineering material only; it is not a substitute for the proposed 600/200/200 study and cannot support independent biological performance claims.

## 8. Seeds, epochs and model training

The existing seeds `20261106` and `20261107` are the cohort and pilot selection seeds, respectively. They are not a training seed. A separate training reproducibility seed belongs in the later approved experiment protocol.

The initial plan keeps DNABERT-S frozen and fits a downstream regularized linear/logistic head. An arbitrary Transformer epoch count is therefore not a current readiness requirement. No training parameters should be selected before eligible data, features and the evaluation protocol are fixed.

## 9. Symbolic, CKKS and paper-claim boundaries

- The neuro-symbolic direction is preserved. The initial supported direction is typed evidence and the simplest justified FSM/rule verifier. A PDA claim requires actual hierarchical evidence and comparative benefit.
- CKKS remains the original intended privacy boundary for embedding transfer and remote head scoring. The Transformer remains client-side plaintext. No implemented encrypted service or end-to-end genomic privacy claim is supported.
- Source-defined bacterial pathogenic-capacity screening is not clinical diagnosis or universal pathogen detection.
- A strong paper claim about generalisation requires evidence beyond the current pilot and cannot be inferred from successful parser tests or synthetic model smoke tests.

## 10. Next-step recommendation

**Current status: owner policy decisions recorded; Phase 3D is not started and is not authorized; classifier training remains not ready.**

Recommended next task is a documentation-only feature-contract reconciliation using the original Phase 0 feasibility specification, clean-room addendum and Master Spec. That task should resolve the remaining token/window/contig/coordinate/aggregation and pilot-eligibility details and prepare a narrowly scoped Phase 3D proposal. It must not execute Phase 3D. A separate explicit owner instruction is still required before any execution.

After an approved pilot feasibility review, the original remaining cohort acquisition and provenance/evaluation work must be addressed before the full 600/200/200 study. No alternate dataset or accession replacement is proposed.

## 11. Non-execution declaration

This review only records owner decisions and readiness status. It did not open, decompress or process genome archive contents; load the model; generate embeddings; train or evaluate a classifier; acquire data; generate CKKS keys; implement a biological verifier; alter manifests, source labels, partitions, model files or dependencies; or perform Git staging, commit, push or remote changes.

---

**End of next-stage readiness review.**