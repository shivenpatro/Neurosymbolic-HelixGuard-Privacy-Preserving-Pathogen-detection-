# Post-hoc corrections: change log (12 November 2026)

Publication finalisation on 13 November 2026 is recorded in `FINALIZATION_NOTES.md`: six-page/five-table main paper, separate supplement, corrected current documentation/app copy, stronger regression coverage and an additive manifest. This does not replace the original result or evidence manifest; all 220 protected hashes match the publication baseline. Mock authors are deliberately retained.

Branch `fix/post-hoc-corrections`. Scope rules followed: no retraining, no threshold change, no re-run of the sealed
evaluation (`tools/training/v2_sealed_holdout.py` was not run), frozen result files, manifests, receipts, models and
calibrators unchanged. Every recomputed number is labelled **post hoc** because it was computed after the holdout was opened.
A hash-verified read-only snapshot of the whole working tree (including ignored weights, caches and outputs) was taken
first: `capstone-final-BACKUP-2026-11-12-pre-correction` (SHA-256 manifest inside).

New files only (nothing overwritten):

| File | Purpose |
|---|---|
| `tools/analysis/post_hoc_overlap_audit.py` | exact multi-owner overlap audit, corrected ANI subsets, v1 overlap, cross-role integrity |
| `data/reports/post_hoc_corrections/overlap_audit.json` | audit output |
| `outputs/v2_familiarity_evidence_corrected.json` | familiarity bands, exact lookup (cut-offs unchanged) |
| `tools/pilot/post_hoc_null.py` | corrected pilot permutation null |
| `data/reports/pilot/pilot_permutation_null_post_hoc.{json,md}` | corrected null output |
| `docs/make_paper_figures_v3.py` | figures drawn at print size |
| `tests/analysis/test_familiarity_lookup.py` | unit test for the lookup fix |

## A. Numerical corrections (values or subsets that changed)

| # | Defect | Before | After (post hoc) |
|---|---|---|---|
| A1 | "Novel" holdout subset. `v2_group.py` stored only edges with ANI >= 0.98, so genomes with no such edge were written as ANI 0 and counted as `< 0.95`. | 78 novel / 0 mid / 122 close | recomputed against retained development genomes: 52 (`< 0.95`) / 30 (`0.95-0.98`) / 118 (`>= 0.98`); against training only: 82 / 30 / 88. 28 of the 78 had a neighbour at ANI >= 0.95. |
| A2 | Subset AUROC (v2 tuned) | novel 0.892, close 0.758 | `< 0.95`: 0.923 (n=52); `0.95-0.98`: 0.816 (n=30, 5 negatives, CI 0.55-1.00); `>= 0.98`: 0.750 (n=118). v1 and v2 frozen also in the audit JSON. |
| A3 | Novel-subset promotion guard (macro-F1 not below v1) was evaluated on the mislabelled subset | passed | still passes on the recomputed 52-genome subset (0.800 vs 0.745). All other recorded gate values unchanged; decision stays NOT_PROMOTED. |
| A4 | Familiarity lookup credited a shared hash only to its first owner (`pipeline_v2.py::nearest`, `v2_familiarity.py::nearest`) | development AUROC by band 0.964 / 0.907 / 0.758 / 0.691 (n 103/387/718/1144) | exact lookup: 0.968 / 0.917 / 0.760 / 0.674 (n 235/331/818/968). Cut-offs 0.30 / 0.05 / 0.005 unchanged. Application behaviour change: more genomes land in the familiar bands. |
| A5 | Holdout accuracy by band | 0.872 / 0.783 / 0.724 / 0.821 (n 86/46/29/39) | 0.821 / 0.920 / 0.750 / 0.806 (n 112/25/32/31). Not monotonic; small n. |
| A6 | Holdout confidence-tier accuracies (HIGH/MEDIUM/LOW) | reported | **withdrawn** (tier depends on the lookup; not recomputed). |
| A7 | Same first-owner lookup in the v2-vs-v1 comparison of `v2_group.py` | near-identical (ANI >= 0.99, containment >= 0.90) development genomes matched to v1 train: 150 | 312 (exact). Two holdout genomes are near-identical to v1 training genomes (original lookup found none). Disclosed; no regrouping, no manifest change. |
| A8 | Cross-role integrity | not checked | no selection or calibration genome has ANI >= 0.98 to a training genome; 5 selection genomes have ANI >= 0.95; calibration-unseen 0. |
| A9 | Pilot permutation null assigned a random 0/1 label per clade and reused one all-virus null for every subset ("no run exceeded shuffled labels", null 95th pct 0.609-0.693) | withdrawn | independent analysis per subset, full label permutation (first three rows 200 runs, the rest 100). DNABERT-S AUROC / null p95 / p: fungi 0.554 / 0.672 / 0.343; virus 0.590 / 0.562 / 0.015; virus vs vertebrate-host negatives 0.554 / 0.566 / 0.099; virus >= 6,000 b 0.541 / 0.580 / 0.218. 4-mer baseline: 0.504 (p 0.517); 0.649 (p 0.010); 0.559 (p 0.089); 0.609 (p 0.020). The full virus set is weakly above its null, but the 4-mer baseline is higher, so these point estimates do not establish a language-model advantage. The harder subset remains uncertain; a non-small p-value does not prove absence of signal. Global label exchangeability is assumed, and these exploratory p-values are unadjusted. The old statement "no signal beyond chance" was therefore also too strong in the other direction; the paper now says "does not establish dependable cross-clade performance". Subset AUROCs in the paper differ slightly from the original pilot files because each subset is now trained and evaluated on its own. |

Not changed: every number in the sealed-holdout result table (AUROC 0.713 / 0.792 / 0.814, sensitivity, specificity, MCC, ECE, Brier), the ten
gate values, the development tables, the CKKS results, the mutation study.

Known limitation of the audit: the "original lookup reproduced" columns in `overlap_audit.json` for the familiarity sets and holdout bands were
computed on an index that contains all development genomes, not the 5,600-genome training index of the release, so they do not
faithfully reproduce the released bands. Only the exact-lookup columns and the released numbers are used in the paper.

## B. Wording changes (no number changed)

1. "independent unseen-genus calibration set" -> not fully independent: the release manifest says head choice used selection and unseen-genus calibration data.
2. Overlapping separate AUROC intervals are not a paired test; the paired bootstrap interval is the evidence. "P(macro-F1 improves) = 0.98" -> "bootstrap fraction", not a posterior probability.
3. Taxonomy diagnostic described as a pooled AUROC after subtracting each cluster mean (a proxy), not strict within-cluster discrimination.
4. Learning curve: "did not rise in this experiment"; does not prove more data cannot help unseen genera.
5. "Conflict" described as a conservative routing outcome; evidence provenance caveat (public reference annotations).
6. Pilot conclusions: "does not establish dependable cross-clade performance" instead of "no signal beyond chance".
7. Novelty narrowed to the integration of components; related work added (PathoLM, DeePaC, DeePaC-F, Akavia et al. CSF 2023).
8. "Sealed" holdout caveat: 118 of 200 holdout genomes have a development relative at ANI >= 0.98.

## C. Format changes

IEEEtran `[conference]` class; four-author block (**placeholder data, replace before submission**); workflow diagram now takes the annotation file, not
the FASTA, as verifier input; Figures 2, 3 and 4 redrawn at print size (7.1 in wide, 6.5-8.5 pt text, no LaTeX down-scaling); no running header.
