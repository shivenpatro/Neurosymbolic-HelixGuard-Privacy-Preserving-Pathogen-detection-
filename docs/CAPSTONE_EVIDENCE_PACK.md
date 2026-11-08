# HelixGuard capstone evidence pack

**Release scope:** completed non-training bacterial implementation around the
unchanged frozen DNABERT-S feature protocol and fitted logistic head.

## Completion matrix

| Required capability | Status | Measured artifact |
|---|---|---|
| Arbitrary bacterial FASTA inference | Complete | Frozen-vector regression has maximum feature error `0.0` |
| Encrypted fitted-head scoring | Complete | 30/30 CKKS/plaintext decision agreement; maximum logit error `8.595264156197047e-06` |
| Scorer secret-key exclusion | Complete | Negative server-decryption control is rejected |
| Real T3SS evidence | Complete for pinned Salmonella research demonstration | PGAP 6.11 source package and complete PDA trace |
| Real AMR control | Complete | Deterministically selected GCF_000147475.1 MicroBIGG-E export; AMRFinderPlus 4.2.7/database 2026-05-15.1 |
| Four Review 3 cases | Complete | Supported, constructed conflict, derived incomplete and CKKS reports |
| CLI, localhost API and UI | Complete | Downloadable strict JSON/Markdown and four one-click demos |
| Existing-split homology audit | Complete | 933 assemblies; 12 cross-split pairs at estimated ANI ≥0.95; 0 high-risk pairs at the declared ≥0.99/containment ≥0.90 threshold |
| Frozen temporal evaluation | Complete | 200 overlap-reduced records; no model or threshold changes |
| Citation and artifact closure | Complete | Citation-audit CSV and generated SHA-256 evidence-pack manifest |

## Headline results

The frozen temporal cohort contains 154 positive and 46 negative records. Its
macro-F1 is `0.7344`, MCC `0.4801`, AUROC `0.7470` and AUPRC `0.8840`; the
confusion matrix is TP 143, TN 23, FP 23 and FN 11. Specificity is `0.50`, so
the result supports an overlap-reduced temporal research evaluation, not an
independent clinical benchmark.

The four shared-pipeline demonstrations resolve to:

| Case | PDA | Disposition |
|---|---|---|
| Supported bacterial screen | `FORMALLY_COMPLETE` | `EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW` |
| Deliberately constructed cross-accession conflict | `FORMALLY_COMPLETE` | `CONFLICT_REVIEW` |
| Derived missing-role bundle | `INCOMPLETE` | `INCOMPLETE_EVIDENCE_REVIEW` |
| CKKS fidelity | `FORMALLY_COMPLETE` | `EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW` |

## Exact reproduction commands

```powershell
.\.venv\Scripts\helixguard.exe verify-report outputs\review3_demos\supported\report.json
.\.venv\Scripts\python.exe tools\demo\run_review3_demos.py
.\.venv-ckks\Scripts\python.exe tools\privacy\benchmark_fitted_ckks.py
.\.venv\Scripts\python.exe tools\release\build_baseline_manifest.py
.\.venv\Scripts\python.exe tools\release\build_evidence_pack.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
node frontend\smoke-check.mjs
```

The temporal evaluation command is intentionally non-repeatable after its
exclusive inference-start receipt exists. This prevents an accidental second
model-scored pass over the frozen cohort.

## Changed-file rationale

- `src/helixguard/analysis`, `privacy`, and `biological`: reusable frozen
  inference, encrypted scoring, typed source adapters, PDA and reconciliation.
- `src/helixguard/application`, `frontend`, and CLI packaging: bounded local
  interfaces over the same report producer.
- `tools/data`, `tools/privacy`, `tools/evidence`, `tools/demo`, and
  `tools/release`: deterministic audits, demonstrations and release receipts.
- `tests`: contract, regression, privacy-boundary, evidence, API, temporal
  freeze and report-integrity verification.
- `docs` and `data/reports`: claim boundaries, citations and measured receipts.

## Novelty wording suitable for the report

HelixGuard’s defensible novelty is the integration of a frozen genomic
language-model representation, genuine CKKS evaluation of the fitted linear
head, source-versioned hierarchical biological evidence and a pushdown
automaton trace under a conservative reconciliation policy. The novelty is the
auditable combination and explicit conflict handling, not a claim of a new
foundation model, clinical diagnostic performance or new cryptographic scheme.

## Intentional limitations

Calibration, selective prediction, model strengthening, virus/fungus routes,
AB5 rules, prospective clinical validation and production deployment remain
open. All reports state `NOT_CALIBRATED`, `NOT_AVAILABLE` uncertainty and
`requires_review: true`.
