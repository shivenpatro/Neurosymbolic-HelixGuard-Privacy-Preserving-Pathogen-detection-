# Neuro-symbolic layer: design, evidence and honest limits

This document is the reference for defending the "neuro-symbolic" part of the project title.

## 1. What the two channels are

| Channel | What it produces | Where |
|---|---|---|
| Neural | A calibrated probability and a three-way screening lean (likely, unlikely, uncertain) from DNABERT-S embeddings scored under CKKS | `src/helixguard/analysis/pipeline_v2.py`, `assessment_v2.py` |
| Symbolic | A verification status for gene-annotation evidence, produced by a hierarchical pushdown automaton (PDA) over typed events: record, region, cluster, mechanism, gene | `src/helixguard/biological/pda.py` |

The PDA keeps a stack of nested scopes and checks containment of coordinates, accession and contig binding, source allow-lists, role cardinality, strand-aware role order, and balanced closing. It has four comparators for ablation: `FLAT_RULES` (role presence only), `FSM` (event order only), `STACK_DISABLED` (open and close counts only) and `FULL_PDA`.

## 2. How they meet: non-overriding reconciliation

The channels are reconciled into a **review disposition**. The neural verdict and probability pass through unchanged, and the evidence is never used as a label. This is a design rule, tested in `tests/analysis/test_reconciliation_v2.py`.

| Neural lean \ verifier status | FORMALLY_COMPLETE | INCOMPLETE or UNSUPPORTED (including no annotation supplied) | VIOLATION or CONFLICT |
|---|---|---|---|
| PATHOGEN_CAPACITY_LIKELY | EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |
| PATHOGEN_CAPACITY_UNLIKELY | CONFLICT_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |
| PATHOGEN_CAPACITY_UNCERTAIN | NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |

Why this is defensible: the evidence can only add a reason to look closer. It cannot flip a negative screen into a positive one or the reverse, so a rule pack validated on one reference genome cannot silently bias predictions on other genomes. All outcomes keep `requires_review = true`.

A fix made in this study: an UNCERTAIN verdict with complete evidence was previously labelled `INCOMPLETE_EVIDENCE_REVIEW`, which was misleading. It now has its own disposition.

## 3. Evidence that the hierarchy matters: mutation study

Script: `tools/evidence/neurosymbolic_mutation_study.py`. Results: `data/reports/neurosymbolic/mutation_study.md` and `.json`.

Method: the three real evidence bundles (T3SS SPI-1, AMR control, AB5 cholera toxin) were corrupted in controlled, schema-valid ways. 144 mutants were produced in three classes, plus 12 harmless rewrites. A mutant is detected when the verifier's status is not `FORMALLY_COMPLETE`.

| Error class | FLAT_RULES | FSM | STACK_DISABLED | FULL_PDA |
|---|---|---|---|---|
| Completeness (missing required gene, contradiction or unknown marker), n=13 | 100% | 100% | 100% | 100% |
| Order and balance (gene before mechanism opens, dropped or swapped or doubled closing events), n=31 | 0% | 61% | 39% | 100% |
| Hierarchy and binding (gene outside region, wrong accession or contig, unlisted source, other record, cardinality, role order, strand, wrong rule, duplicate id), n=100 | 4% | 4% | 4% | 100% |
| Benign rewrites wrongly flagged (new ids, refreshed metadata, extra notes, all coordinates shifted by 1000), n=12 | 0% | 0% | 0% | 0% |

Reading: every verifier catches missing parts. Only the full PDA catches structural errors in nesting, containment and binding (100 of 100), and it raises no false alarms on harmless rewrites. The same pattern holds in each pack separately (see the report).

## 4. What this does and does not show

Shows:
- the full verifier detects all 144 tested event corruptions; its comparators deliberately omit some of the checks, so this does not isolate a general theoretical expressiveness advantage;
- harmless rewrites, including a consistent coordinate shift, are not flagged;
- the reconciliation policy is total (every verdict and status combination is defined and tested).

Does not show:
- **Independent validation.** The event corruptions were written by the project team to target checks that the verifier implements. This is controlled fault injection and ablation evidence, not a proof of formal soundness or evidence from an outside biological benchmark.
- **That evidence improves detection accuracy.** With only three reference genomes carrying rule packs, no accuracy ablation is possible. The neural score is not altered by evidence, by design.
- **Generality of the rule packs.** The T3SS pack is supported for the pinned Salmonella package, the AMR pack is a single-gene control for one genome, and the AB5 pack covers V. cholerae N16961. An uploaded T3SS annotation uses a draft generic rule.
- **Automatic evidence.** Evidence is not derived from the uploaded DNA. It needs a user-supplied annotation file, otherwise the outcome is "No complete evidence supplied".

## 5. Safe wording for the defence

> The symbolic component is a hierarchical, stack-based verifier for gene-level evidence. In a mutation study on three real evidence bundles it detected 100% of structural errors, against 4% for flat, order-only or count-only checks, with no false alarms on harmless rewrites. A fail-closed reconciliation policy combines it with the neural screening lean into a review outcome, and neither channel can override the other. We do not claim that the evidence improves detection accuracy.
