# HelixGuard model card — draft

> **Current status: UNTRAINED CLASSIFIER DRAFT.** The pinned pretrained DNABERT-S encoder exists and has passed synthetic compatibility checks. HelixGuard has not fitted a downstream bacterial classifier, generated real embeddings, evaluated a k-mer baseline or produced biological performance metrics.

## Model identity

**Project:** Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection  
**Card status:** Draft for a planned model; not a release card  
**Card date:** 7 November 2026  
**HelixGuard classifier version:** NOT AVAILABLE  
**Trained artifact hash:** NOT AVAILABLE

## Purpose

The planned system investigates whether a frozen pretrained DNA encoder plus a simple task-specific classifier can screen versioned bacterial assembly records for the PathogenFinder2 source-defined pathogenic-capacity label in the human context. It is university capstone research for computational classification/detection methodology.

It is not a clinical diagnostic, a universal pathogen detector, species identification, AMR prediction, direct virulence-gene detection, or proof of pathogenicity for an individual patient or isolate.

## Intended target

- Positive: PathogenFinder2 raw Pathogenic mapped to PATHOGEN_CAPACITY_HUMAN_CONTEXT.
- Comparison class: raw No Pathogenic mapped to NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT.
- Unit: one eligible versioned bacterial assembly record.

The labels are preserved source annotations with known context and provenance limitations. The negative label does not assert universal harmlessness.

## Architecture

1. **External pretrained component:** DNABERT-S, zhihan1996/DNABERT-S, pinned revision 00e47f96cdea35e4b6f5df89e5419cbe47d490c6. The intended use keeps all encoder parameters frozen and uses float32 CUDA inference.
2. **Planned representation:** up to 64 reference-orientation sampled windows per eligible assembly, each within 512 total tokens including special tokens, with masked-mean window pooling. Exact contig allocation, N eligibility, tails, fewer-than-cap handling and record aggregation are still open.
3. **Planned team-developed component:** a regularized linear/logistic classifier over one record-level 768-dimensional vector. It is not implemented or trained.
4. **Planned comparator:** a k-mer baseline using the same admitted records and split roles. It is not implemented.
5. **Planned symbolic component:** typed evidence with the simplest justified finite-state/rule-based verifier. No PDA claim or biological rule pack is supported.
6. **Planned privacy component:** CKKS client/server architecture. No keys, encrypted service or operational privacy claim exists.

## Pretrained component provenance and evidence

The local checkpoint identity and revision are documented in environment/PHASE2B_MODEL_SMOKE_REPORT.md. Synthetic ACGT-only tests loaded the frozen model on the recorded CUDA environment, returned 768-dimensional representations, tested the 512-token boundary, padding masks, determinism and rejection behavior. Those checks establish software compatibility only. They do not establish biological performance or train a HelixGuard classifier.

## Data governance

The proposed manifest contains 1,000 PathogenFinder2 source records:

| Split | Partitions | Proposed | Positive | Negative | Current acquired |
|---|---|---:|---:|---:|---:|
| Training | 1, 2, 4 | 600 | 462 | 138 | 20 |
| Validation | 3 | 200 | 154 | 46 | 0 |
| Sealed test | 5 | 200 | 154 | 46 | 0 |

The proposed manifest hash is 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a. The 20-record pilot is an engineering/provenance demonstration only: 19 records are NOT_VERIFIED; one, GCF_000176475.1, is REVIEW_REQUIRED and provisionally quarantined. No pilot record is established as eligible modelling evidence. The remaining 980 proposed records are not acquired.

Known taxonomy intersections exist between training/validation and training/test. BioSample and sequence-homology independence have not been established. No species-disjoint or independent-evaluation claim is supported.

## Intended users and context

Intended users are the capstone research team and qualified academic reviewers studying the documented computational experiment. Any future output requires human review and must retain model, dataset, evidence and uncertainty status.

Not intended for clinical decisions, patient care, biosafety clearance, public-health action, autonomous biological interpretation, wet-lab selection, or claims beyond the source-defined research endpoint.

## Evaluation status

| Evidence | Status |
|---|---|
| Synthetic encoder compatibility | AVAILABLE; Phase 2B only |
| Real biological embeddings | NOT AVAILABLE |
| Trained downstream classifier | NOT AVAILABLE |
| Validation metrics | NOT AVAILABLE |
| k-mer baseline metrics | NOT AVAILABLE |
| Sealed-test metrics | NOT AVAILABLE |
| Biological performance evidence | NOT AVAILABLE |
| Independent evaluation | NOT AVAILABLE |

No accuracy, precision, recall, specificity, F1, AUROC or confusion matrix may be inferred from synthetic software tests.

## Known limitations and open decisions

- Dataset acquisition/provenance/eligibility is incomplete.
- N-affected eligibility is not specified; original bases must not be replaced.
- Exact contig allocation, spacing, short-tail and fewer-than-64 policies are open.
- Record-level aggregation is not frozen.
- The 64-window policy is a sampled-coverage cap, not full-genome coverage.
- Reference orientation only is selected; no reverse-complement invariance claim is permitted.
- Source labels may contain taxonomy/source confounding and are not clinical truth.
- Known taxonomy intersections and unresolved BioSample/homology relationships limit independence claims.
- No qualified bioinformatics/ML specialist review is documented for the open Feature Contract items.
- Source-specific attribution, licensing and redistribution review remains open.

## Unimplemented components

- Versioned eligibility ledger and full provenance workflow.
- Biological feature extraction and record aggregation.
- Regularized downstream classifier.
- k-mer baseline.
- Evaluation pipeline and result reporting from genuine runs.
- Typed evidence schema and finite-state/rule verifier.
- CKKS cryptographic service and keys.
- Live client/server model integration.

## Integration behavior

The surrounding application must expose model status independently from prediction status. UNTRAINED, UNAVAILABLE, BLOCKED or ERROR states produce no biological result and must never be rendered as a negative prediction. Demonstration frontend records remain explicitly non-biological.

## Version and reproducibility requirements

A future release card must identify the proposed manifest and admitted eligibility-ledger hashes, source revision, Feature Contract version, encoder revision/artifact hashes, package lock, hardware/precision settings, classifier configuration/seeds/artifact hash, evaluation-protocol version, split counts, result-report hashes, deviations and approvals.

## Current conclusion

This is a truthful draft for a planned research model. The frozen external encoder is synthetically usable in the recorded environment; the HelixGuard classifier and its biological evidence do not yet exist.
