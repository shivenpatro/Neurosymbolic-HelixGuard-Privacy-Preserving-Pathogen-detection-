# HelixGuard owner decision record — 7 November 2026

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection
**Decision date:** 7 November 2026
**Latest completed phase:** Phase 3C.2 p3
**Status:** Seven owner decisions recorded. No Phase 3D or training execution is authorized by this record.

## 1. Project lock

The owner decisions below do not change the original project title, research objective, PathogenFinder2 source, proposed 1,000-record cohort, official source labels or partitions, DNABERT-S model/revision, frozen-encoder and downstream-head design, k-mer baseline, CKKS architecture, project root, Git repository or chronological phase plan.

- Fixed title: **Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection**.
- Dataset source: PathogenFinder2, pinned source revision `3837caf6710da5da3038f5d1246dd82ab26e003a`.
- Proposed cohort: `data/manifests/bacterial_cohort_proposed.csv`; 1,000 records; train 600, validation 200, sealed test 200.
- Encoder: `zhihan1996/DNABERT-S`, revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`.
- Initial downstream direction: frozen encoder, regularized linear/logistic head and the original k-mer baseline.
- Existing project root and Git origin remain unchanged.

## 2. Owner-approved decisions

### D1 — GCF_000176475.1 modelling eligibility

**OWNER APPROVED:** Provisionally quarantine `GCF_000176475.1` from modelling. Preserve its original accession, source label `Pathogenic`, original partition 1, archive, metadata and original manifest entries. Do not replace the accession, relabel it or regenerate the cohort.

The decision is an eligibility disposition only. It does not establish a new species identity and does not alter the source assertion. A separate versioned derived eligibility record must carry this disposition before any later feature or modelling use. Reinstatement would require stronger authoritative provenance evidence and a new owner decision.

### D2 — N-containing records and eligibility accounting

**OWNER APPROVED:** Preserve all original sequence bases. Do not substitute, invent, silently delete or reinterpret ambiguous bases. Maintain transparent eligibility and coverage accounting, including reasons for excluded or unsupported material and the limitations of any resulting representation.

This approves the preservation and reporting principles. It does not yet specify the exact deterministic rule for whether an ambiguity-affected window, a larger segment or an entire record is ineligible. That precise rule must be resolved in the feature contract before feature generation. The tested wrapper's rejection of N-containing inputs remains the compatibility evidence; no unsupported N-token behaviour is assumed.

### D3 — Window policy

**OWNER APPROVED:** Use **64 evenly spaced windows per genome as a provisional sampled-coverage cap**, consistent with the candidate direction in the original Phase 0 feasibility report.

This is a cap for a sampled-genome experiment, not complete-genome coverage. It does not establish that all relevant genomic regions are represented. The exact deterministic selection procedure, contig handling, coordinate map, token budget, short-tail policy and coverage calculation still require a versioned feature specification. The policy must be label-independent and fixed without using sealed-test outcomes.

### D4 — Strand policy

**OWNER APPROVED:** Reference orientation only for the initial declared scope. Do not silently add reverse-complement augmentation. Do not claim orientation-invariant performance. Any later strand experiment requires a separate recorded decision and must not be introduced into the initial feature cache implicitly.

### D5 — Symbolic verifier and novelty boundary

**OWNER APPROVED:** Preserve the neuro-symbolic research objective. Use typed, provenance-bearing evidence with the simplest scientifically justified finite-state or rule-based verifier as the initial direction. Do not claim PDA novelty or implement a pushdown automaton without genuine nested evidence and demonstrated benefit over simpler verification.

No biological rule pack or verifier implementation is approved by this decision record. Unknown, incomplete, conflicting or unsupported evidence must not be converted into a biological negative.

### D6 — Privacy and CKKS claim boundary

**OWNER APPROVED:** Preserve the original CKKS client/server architecture. Do not claim that the CKKS service, encrypted scoring or privacy-preserving inference has been implemented or validated.

The intended boundary remains limited: sequence handling and the frozen Transformer encoder are on the trusted client; the client retains the secret key; the proposed remote service evaluates the encrypted representation using its plaintext linear-head weights and returns an encrypted score for client-side decryption/calibration. This is not an encrypted Transformer or end-to-end genomic privacy guarantee. Implementation, key management, numerical fidelity, service isolation, transport and telemetry controls remain later work.

### D7 — Clarification of the earlier warning

**OWNER APPROVED:** Append the following clarification to the project history without rewriting or deleting the earlier Phase 3C blocker report:

> **OWNER CLARIFICATION — 7 November 2026:** The previously reported warning originated from ChatGPT biological-safety guardrails in a newer model. It was not an external NCBI denial, documented university restriction or institutional notice. This clarification corrects the interpretation of the historical warning without deleting or rewriting the original record. It does not establish university approval or resolve source attribution, licensing, redistribution or other applicable research requirements.

The owner has identified the warning's origin. No independent external restriction notice was supplied or evidenced in the inspected project records. Source-specific data-use/redistribution terms and any applicable institutional requirements remain separate review matters.

## 3. What these decisions do not authorize

These decisions are policy approvals only. They do NOT authorize:

- starting Phase 3D or executing a biological sequence-processing job;
- opening, decompressing, transforming or otherwise processing genome archive contents;
- generating real embeddings or training a classifier;
- downloading the remaining 980 proposed assemblies or making any other new acquisition;
- changing the original 1,000-record manifest, source labels, official partitions, sampling seed or accessions;
- using the sealed test split for tuning, feature decisions, calibration or model selection;
- generating CKKS keys or deploying a cryptographic service;
- implementing a biological evidence/rule pack or claiming an operational verifier;
- staging, committing or pushing Git changes.

The user explicitly instructed: **Do not start Phase 3D or training.**

## 4. Decisions that remain technically underspecified

1. The exact deterministic eligibility rule for N-containing / ambiguity-affected material.
2. The precise window selection method, contig-boundary handling, token budget, tokenizer-offset mapping, short-tail behaviour, coordinate convention and record-level aggregation.
3. The versioned derived eligibility disposition for `GCF_000176475.1` and the other pilot records.
4. Whether the 19 `NOT_VERIFIED` pilot records may be used for a narrowly bounded engineering-feasibility assessment before detailed provenance is resolved, or must remain excluded pending evidence.
5. The approved scope and source-term review for future acquisition of the remaining original cohort records.
6. The evidence and grouping requirements needed for the biological generalisation claims intended for the paper.

These details must be resolved against the original project specification before any feature-generation instruction is approved.

## 5. Preserved evidence and project state

- Original proposed cohort manifest remains unchanged; recorded SHA-256: `192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a`.
- Pilot manifest remains unchanged; recorded SHA-256: `83ad69dffa7c64d7eeaba777e124d569281b8fb60c596fe866969ee7e536913f`.
- Pilot has 20 records (15 positive, 5 negative), all from the original training subset.
- Provenance v3 remains 19 `NOT_VERIFIED` and one `REVIEW_REQUIRED`; this record does not rewrite those flags.
- The 1,000-record proposal remains 600 train / 200 validation / 200 sealed test. The recorded local acquisition inventory is 20 pilot records and 980 outstanding proposed assemblies.
- Model revision, checkpoint, environment lock, parser code, prior reports and historical validation receipts remain unchanged.

## 6. Approval scope and next gate

This record documents the owner's seven decisions. It is not an execution authorization. The next task is a documentation-only feature-contract/readiness reconciliation. Phase 3D requires a separate explicit execution approval after that review. Classifier training requires a later separate approval after the original cohort data, eligibility, feature and evaluation prerequisites are satisfied.

---

**End of owner decision record.**