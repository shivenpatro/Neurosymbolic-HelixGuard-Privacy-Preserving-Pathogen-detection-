# Publication finalisation record

Completed 13 November 2026 on `codex/paper-final-six-pages`, starting from `8331928`. This implements the approved paper/project consistency and five-table plan. Mock author names, affiliations and email addresses are intentionally retained at the owner's request. No commit, push or submission was performed.

## Final deliverables

- `helixguard_ieee.pdf`: **six US-letter IEEE conference pages including references**, exactly five tables and three figures. The exact requested project title is retained. Standard ten-point body text/margins are used, with nine-point numeric table bodies and vector plots using 8.5-9.5 point labels. Times font encoding is explicit; no missing/substituted-font or overfull-box warnings remain. Ordinary underfull-line warnings were inspected visually.
- `helixguard_supplement.pdf`: separate three-page companion, with detailed development methods/intervals, LoRA epochs, audit provenance and exploratory permutation diagnostics. It is not part of the six-page submission PDF. Use it only where the venue permits a supplement or as companion project evidence.
- `generated/`: five main numerical tables and two supplementary tables generated from saved JSON/CSV. The main paper contains no pilot permutation p-values.
- Corrected model/data cards, citation check, figures index and current project/app documentation; the old cards, original results and original evidence manifest remain historical records.

## Plan implementation

| Planned change | Completed result |
|---|---|
| Five main tables | I: roles including 1,115 unused; II: development comparison; III: full holdout metrics/intervals/thresholds/confusion plus separately labelled post hoc strata; IV: verifier ablation counts; V: pilot n/P/N and both feature sets' AUROC intervals |
| Reduce repeated prose/plots | Removed duplicated holdout bars and pilot plots; LoRA epochs moved to the supplement. Results prose explains trade-offs rather than listing complete table rows. |
| Scope and generalisation | Bacteria is primary. Virus/fungi are small, weakly labelled, separate pilots. Overall unseen-genus AUROC is distinguished from the cluster-residual diagnostic; global dataset scarcity and universal-first claims are avoided. |
| Similarity correction | Sketch-estimated ANI, 9,067 retained reference including unused, 52/30/118 versus training-only 82/30/88, two v1-training holdout near-matches and post hoc status are explicit. |
| Frozen decision | Original full-cohort results and failed specificity promotion condition retained. The old subset guard is qualified; post hoc strata do not become a new confirmatory evaluation. |
| Statistical precision | Original unstratified group-bootstrap deviation disclosed; bootstrap fraction is not a posterior probability; small negative strata and independent-validation limits stated. Pilot p-values/100-200 denominators and assumptions are confined to the supplement. |
| Verifier/privacy claims | Controlled event corruption is not formal soundness or biological validation. Review routing does not imply biological contradiction. Uploaded annotations are not authenticated against FASTA identity. CKKS covers linear scoring, and its agreement flag checks raw-logit signs at zero. Runtime scopes and honest-but-curious assumptions are explicit. |
| Citations | Single-author published PathoLM; direct Virus-Host DB/WHO/SpanSeq attribution; prior encrypted viral classification; ordered references. Supplement cites the plus-one permutation convention. Metadata checks and full-text novelty review are distinguished. |
| App/report compatibility | Invalid old 78-record result removed; full-cohort sensitivity and corrected strata shown. New generalisation/review wording emitted; frozen reports with the legacy limitation sentence still validate. Schema shape and decision thresholds unchanged. |
| Regression coverage | Unique-winner shared-hash case catches the original lookup bug. Tests cover new wording, legacy report validation and publication-table drift. |
| Preservation | Baseline hashes bind 220 protected files; all still match. Additive finalisation manifest records current artifacts without replacing original manifests. |

## Verification

| Suite | Tests run | Passed | Skipped |
|---|---:|---:|---:|
| Analysis/report/CLI | 42 | 41 | 1 |
| Application API | 21 | 21 | 0 |
| Biological | 38 | 38 | 0 |
| Evidence | 26 | 26 | 0 |
| Model interface | 11 | 11 | 0 |
| Training utilities | 11 | 11 | 0 |
| Privacy | 12 | 12 | 0 |
| Data utilities | 11 | 11 | 0 |
| Publication consistency | 3 | 3 | 0 |
| **Total** | **175** | **174** | **1** |

The skipped test is the explicitly opt-in GPU/real-encoder v2 development smoke. No new real-model evaluation was run. Initial sandbox application/privacy failures were localhost socket restrictions (WinError 10013); both suites then passed with localhost access enabled. Node syntax and frontend structural checks pass. The table checker confirms seven generated files, five main tables, ordered references, pilot p-value denominators and all 220 hashes. The PDF checker confirms six main pages, five table captions, three figures, clean extracted text/references, embedded fonts and no overfull/missing-font errors. Every final page of both PDFs was rendered and visually inspected for clipping, overlap and legibility.

No study/release model was trained or refitted and no sequence was encoded; utility tests use synthetic fixtures. No new permutations or sealed evaluation were run. Plotting reads cached representations with unchanged heads and checks full-cohort AUROC against the original result. This reproduces curves, not a second independent evaluation. No frozen JSON, model, calibrator, threshold, configuration, data manifest or original evidence-pack manifest changed.

## Architecture-diagram refinement (13 November 2026)

In response to the PDF review comment, Figure 1 was redrawn as a detailed native-vector architecture with distinct trusted-client and separate-scorer boundaries. It now shows guarded input, token-capped windows, DNABERT-S/LoRA, training-derived standardisation, encrypted 21-head scoring and return, calibration, a separate FASTA-derived familiarity branch, annotation verification and non-overriding review/report routing. The caption is one short line. The references were rebalanced after the figure's additional height changed pagination. The revised six-page main PDF was rendered and checked page by page; all five tables, embedded fonts, source-derived metrics and 220 protected hashes pass. The supplement and experimental artifacts are unchanged, and the additive manifest was refreshed.

## Reproduction and remaining submission work

From the root, use the pinned Python environment:

```powershell
python tools/paper/finalize_paper.py build
python tools/paper/build_figures.py
python tools/paper/finalize_paper.py check
```

Compile from `paper/`, keeping logs for the checker:

```powershell
Push-Location paper
& ..\.cache\tools\tectonic\tectonic.exe --keep-logs helixguard_ieee.tex
& ..\.cache\tools\tectonic\tectonic.exe --keep-logs helixguard_supplement.tex
Pop-Location
```

Run `tools/paper/check_pdf.py` using the bundled PDF Python environment (requires `pypdf`), render every page and inspect it, then run `python tools/paper/finalize_paper.py seal`. Do not rerun the sealed evaluation or historical manifest/figure builders. The original source clone omits large weights, genomes and embedding caches; access requires the separately retained local artifacts.

The requested technical revision is complete. Before actual submission, replace the deliberately retained mock authors, choose a venue/template/anonymity policy, arrange artifact access and determine whether a separate supplement is accepted. Language/originality review is the later pass requested by the owner. No plagiarism/AI-detector score, conference acceptance, independent biological validity or absolute error-free guarantee is asserted.
