# Neuro-Symbolic HelixGuard: Complete Project Guide

**Privacy-preserving AI-based pathogen detection (bacterial pathogenic-capacity screening, human context)**

Audience: teammates, faculty reviewers, and anyone who needs the whole project in one document.
Status date: publication revision, 13 November 2026. Historical results are preserved; current passages below incorporate the later audit. Research prototype. **Not a clinical or diagnostic tool.**

Companion documents (more detail on each topic):
`README.md` · `docs/training/CAPSTONE_MODEL_CARD_V2_CORRECTED.md` · `docs/data/V2_DATA_SHEET_CORRECTED.md` · `configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md` · `docs/V2_DELIVERABLES_INDEX.md` · `MODEL_COMPARISON_*.md` · `paper/helixguard_ieee.pdf` (6-page IEEE paper) · `figures/`

---

## 1. One-paragraph summary

HelixGuard takes a bacterial genome (a FASTA file) and returns a **screening lean**: pathogenic capacity likely, unlikely or uncertain, with a probability, a confidence tier, a "how familiar is this genome to the training data" band, and rule-based gene-level evidence where available. The genome is turned into a numeric embedding by a DNA language model (DNABERT-S). The embedding is scored by linear classifier heads **under CKKS homomorphic encryption**, so the scoring server never sees the embedding in plaintext and holds no secret key. The project has two releases. **v1** (933 genomes, frozen) is the default. **v2** (7,952 active development genomes from 9,200 candidates, LoRA-tuned encoder, calibration, familiarity index) was evaluated once on a sealed 200-genome holdout. v2 scored better on most metrics (AUROC 0.814 vs 0.713) but **failed one pre-declared gate (specificity)**, so by the rules written beforehand **v2 was not promoted and v1 remains the default**. v2 is available as a labelled research release.

---

## 2. The problem, and what is new here

### 2.1 Problem
Given a bacterial assembly, estimate whether the organism has the capacity to cause disease in humans, and say how far the answer can be trusted, without sending a readable copy of the sequence to a server.

### 2.2 Why existing numbers are hard to trust
- **Taxonomy shortcut.** Genus nearly decides the label in available data: 452 of 694 development taxon clusters are 100% non-pathogenic and the 20 largest clusters hold 72% of pathogenic genomes. A model can score well just by recognising the genus.
- **Near-duplicates across splits.** Random splits put almost identical genomes in train and test.
- **Privacy.** Uploading a raw sequence to a service may be unacceptable.

### 2.3 Contributions (what is novel)
1. **Versioned evaluation.** Protocol, gates, seeds and development amendments are recorded; active roles use homology grouping and genus-disjoint selection/unseen calibration. The 200-record holdout was locally hash-sealed and evaluated once. Close relatives and later subset corrections limit independence. The failed promotion condition is retained.
2. **Taxonomy diagnostic.** A genus prior and a cluster-residual diagnostic examine taxonomic association. Overall unseen-genus development performance and residualised mixed-cluster AUROC are different analyses; the latter does not establish that all unseen-genus performance is near chance.
3. **Familiarity index and confidence tier.** A data-driven trust signal: how close is the query genome (FracMinHash containment) to the 5,600 training genomes. Corrected development AUROC ranges from 0.968 (very familiar) to 0.674 (unfamiliar); this does not guarantee individual accuracy.
4. **Encrypted 21-head ensemble.** One primary head and 20 bootstrap heads scored under CKKS, with a versioned bundle and fail-closed validation (bad version, malformed ciphertext, extra field, wrong dimension and short bundle are all rejected).
5. **Neuro-symbolic evidence.** Pushdown-automaton (PDA) checks of gene order and hierarchy for type III secretion system (T3SS), antimicrobial resistance (AMR) and AB5 toxin (cholera toxin) evidence packs. Evidence supports the lean and never overrides the score.

We do **not** claim the model works on novel genera. We claim a reproducible pipeline and an honest account of where it does and does not generalise.

---

## 3. System architecture

```
FASTA ──► clean + size guard ──► 64 windows x 2,000 bp ──► DNABERT-S (+LoRA in v2) ──► 768-d genome embedding
                                                                                   │
                                          CLIENT: CKKS encrypt ◄───────────────────┘
                                                   │  ciphertext only
                                                   ▼
                              SERVER: 21 encrypted dot products (1 primary + 20 bootstrap heads), no secret key
                                                   │  encrypted logits
                                                   ▼
                              CLIENT: decrypt ► temperature calibration ► bootstrap spread
                                       ► familiarity band (sketch containment to training set)
                                       ► confidence tier ► three-way screening lean
FASTA/annotation ──► evidence packs (T3SS / AMR / AB5) ──► PDA structural check ──► evidence section
                                                   ▼
                                       Report (JSON + Markdown), schema-validated, verifiable
```

Figure: `figures/fig_g_architecture_workflow.svg` (also drawn in the paper).

### 3.1 Components
| Layer | What it does | Where |
|---|---|---|
| Ingest + guards | Parses FASTA, cleans bases, enforces 0.5 to 13 Mb, at least 250,000 clean bases, at least 16 windows | `src/helixguard/analysis/` |
| Encoder | DNABERT-S (117,068,544 parameters), revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`; 768-d window vectors, pooled to a genome vector | `src/helixguard/training/dnabert_v2.py` |
| LoRA (v2) | Local low-rank adapter wrapper (no PEFT), merged into base weights for inference | `src/helixguard/training/lora.py` |
| Calibration (v2) | Temperature scaling, operating threshold, selective policy | `src/helixguard/training/calibration.py` |
| Assessment (v2) | Lean, tier, familiarity band, size guard | `src/helixguard/analysis/assessment_v2.py` |
| Privacy | CKKS bundle (TenSEAL), client/server split, fail-closed checks | `src/helixguard/privacy/ckks_bundle_v2.py` |
| Symbolic evidence | Typed gene events, PDA, reconciliation | `src/helixguard/biological/` |
| Application | CLI and local web server | `src/helixguard/cli.py`, `src/helixguard/application/server.py` |
| Frontend | Local browser UI | `frontend/` |

### 3.2 Privacy model
Honest-but-curious server. The client embeds and encrypts; the server computes dot products on ciphertext and returns ciphertext; only the client decrypts. Verified: no secret key on the server. Not claimed: security against a malicious server, hiding input size or timing, or clinical data protection.

---

## 4. What it does (inputs, outputs, scope)

**Input:** a bacterial genome FASTA plus a small metadata JSON (declared domain: bacteria).
**Router:** trusts the user-declared domain; it does not infer biology from the sequence. Viral and fungal inputs are `DISABLED_BY_SCOPE`.

**Output (v2 report):**
- Screening lean: `PATHOGEN_CAPACITY_LIKELY`, `PATHOGEN_CAPACITY_UNLIKELY` or `UNCERTAIN`
- Calibrated probability (operating threshold 0.35)
- Confidence tier: HIGH, MEDIUM or LOW (exploratory 15% policy)
- Familiarity band: VERY_FAMILIAR, FAMILIAR, DISTANT or UNFAMILIAR
- Bootstrap spread over 20 resampled heads, alongside one primary head (head disagreement only, not total uncertainty)
- Symbolic evidence (when an annotation pack applies)
- A small review disclaimer (`requires_review` stays true)

**Example (smoke test, `GCF_000018285.1`, a Shewanella genome):** lean UNLIKELY, probability 0.184, tier MEDIUM, band DISTANT, about 11.4 s end to end on an RTX 5080.

---

## 5. Frontend and user workflow

The local browser console has a **Bacteria** screening workspace and separate **Viruses** and **Fungi** pilot workspaces. The pilot pages show saved cohort counts, AUROC, and bootstrap intervals from `GET /api/pilot-results`.

1. Start the server: `python -B src/helixguard/application/server.py --port 4173`, open the printed localhost address.
2. In **Bacteria**, upload a bacterial FASTA and fill the metadata form.
3. The app runs the pipeline: guard checks → windows → embedding → encrypted scoring → calibration → familiarity and tier → evidence.
4. The result page shows the **screening lean as the headline**, probability, confidence tier, familiarity band, uncertainty spread and evidence panel. The "review required" wording is a small disclaimer, not the headline.
5. Reports are saved (`outputs/user_analyses_v2/` for v2) and can be re-verified with the CLI (`verify-report`).

API: v1 default endpoint unchanged; v2 is `POST /api/v2/analyses`.
CLI:
```powershell
$env:PYTHONPATH = "$PWD\src"
python -m helixguard.cli analyze --release v2 --fasta record.fna --metadata metadata.json --out output   # v2
python -m helixguard.cli analyze --fasta record.fna --metadata metadata.json --out output_v1              # v1 (default)
python -m helixguard.cli verify-report output\report.json
```
`demo --release v2` is not supported; use `analyze --release v2`.

---

## 6. Datasets

### 6.1 Labels and source
Labels come from **PathogenFinder2** (Ferrer Florensa et al., Bioinformatics 2026). They are **operational proxies for pathogenic capacity toward humans, not clinical outcomes**. Genome assemblies come from NCBI. BacSPaD was **not** used (optional future external test).

### 6.2 v1 dataset (frozen)
- 1,000 planned records (600/200/200); exact versions resolved for all; **933 usable** (67 suppressed by NCBI, excluded without substitution).
- Roles: **554 train / 191 validation / 188 test**. No exact duplicates; 12 cross-split pairs at ANI ≥ 0.95; none at the high-risk threshold (ANI ≥ 0.99 plus containment ≥ 0.90).
- Validation was genus-shifted. A separate temporal cohort of 200 records was also evaluated.

### 6.3 v2 dataset
- PathogenFinder2 development partitions 1 to 4: **16,944 records** (13,038 pathogenic / 3,906 non-pathogenic), **745 genera**.
- Quality filter: current assembly, taxonomy check not failed, length 0.5 to 13 Mb, at most 2,000 contigs.
- Seeded, ranked selection of **9,200 candidates** (6,400 pathogenic / 2,800 non-pathogenic, 719 genera); all downloaded (27 initial HTTP 503 failures retried successfully).
- Seeds: development 20261109, promotion 20261110, training 20261111 (second seed 20261112).
- **Grouping:** FracMinHash sketches (sourmash, k=31, scale 1000); genomes with ANI ≥ 0.98 form groups that are never split across roles. ANI is estimated as max-containment^(1/31).
- **Holdout exclusion:** development genomes that were near-identical copies of a holdout genome (max-containment ≥ 0.90) were dropped (39). The original ANI ≥ 0.98 rule would have dropped 3,167 genomes and was relaxed before any model use (deviation log).
- 94 genomes with ambiguity fraction above 0.02 excluded → 9,067 eligible.

| Role | n | Pathogenic | Non-pathogenic | Constraint |
|---|---|---|---|---|
| Train | 5,600 | 3,920 | 1,680 | 421 genera |
| Selection | 1,200 | 656 | 544 | genus-disjoint from train |
| Calibration, unseen genera | 552 | 260 | 292 | genus-disjoint |
| Calibration, seen genera | 600 | 454 | 146 | group-disjoint |
| Unused | 1,115 | | | |
| **Sealed holdout** | **200** | **144** | **56** | 84 genera; SHA-256 `a9f8e512f…5359ed90f` |

The original 78/122 subset labels were defective. The post hoc corrected sketch-estimated ANI strata against all 9,067 retained development records, including unused, contain **52 / 30 / 118** records below 0.95 / 0.95 to below 0.98 / at least 0.98 (P/N 33/19, 25/5, 86/32). Against training alone counts are 82/30/88. Forty-nine holdout genomes have genera absent from training; no separate result is established here.

A first role draft was rejected before any use (a check failed); its files are kept as `bacterial_v2_roles_rejected_draft1.*`.
Manifests: `data/manifests/v2/`. Full data sheet: `docs/data/V2_DATA_SHEET_CORRECTED.md`.

---

## 7. Machine-learning training: how it was done

### 7.1 v1 (frozen)
- Frozen DNABERT-S embeddings, 16 windows per genome; canonical 6-mer frequencies as a comparison model.
- Deterministic logistic head (768 weights + bias = 769 parameters, about 3 KB), decision threshold 0.6, selected on validation.
- One-time overwrite-protected test evaluation.

### 7.2 v2 step by step
1. **Frozen baseline (v2a):** logistic head on frozen DNABERT-S embeddings of 64 windows per genome.
2. **Window ablation** (frozen head, selection AUROC): 16 windows 0.597 · 32 windows 0.646 · 64 windows 0.644 · length-weighted pooling 0.654.
3. **LoRA fine-tuning (v2 tuned):**
   - Rank 16, alpha 32, dropout 0.1, on the fused query/key/value and attention-output projections of all 12 layers: **1,327,104 trainable parameters** on a frozen 117 M encoder.
   - 16 random windows per genome per epoch, 50% reverse-complement augmentation, bf16 autocast, AdamW (adapter lr 2e-4, head lr 1e-3, weight decay 0.01), 10% warm-up then cosine decay, inverse-class-frequency weighted BCE on the pooled genome logit, batch of 8 genomes.
   - About 30 minutes per epoch.
   - **Variants declared in advance:** A (plain), B (cluster-capped sampling, 100 genomes per cluster per epoch), C (B plus adapters on feed-forward layers, 2,949,120 parameters, lr 1e-4).
   - **Selection rule (declared before any run):** selection-set AUROC, then macro-F1, then MCC.
4. **Selection AUROC per epoch:** A 0.680 / 0.723 / 0.619 (best epoch 2) · B best 0.688 (epoch 1) · C best 0.687 (epoch 1) · A seed 2: 0.610 / 0.701 / 0.727 / 0.655. Epoch and seed noise is about 0.05 to 0.10, so the A/B/C ranking is within noise. A was kept per the declared rule.
5. **Deployed head:** the jointly trained LoRA head (selection AUROC 0.733), not a refit head (0.672). Logged as a deviation.
6. **Calibration:** temperature scaling fitted on the calibration sets; operating threshold 0.35.
7. **Bootstrap heads:** 20 resampled heads for a spread estimate (head only).
8. **Rejected experiments (kept honest):** DNABERT-S + 6-mer concatenation (AUROC 0.627); late fusion of both scores (helps known genera slightly, worse on unseen genera); bigger encoders and full fine-tuning (cost, pipeline rebuild, overfitting risk); averaging the two seeds (gain inside noise, doubles encrypted scoring).
9. **Final model:** v2 tuned = LoRA variant A, seed 1, epoch 2. v2 frozen is the ablation.

### 7.3 Confidence tier
The strict policy (accepted error ≤ 10% per class) accepted nothing (`ALL_ABSTAIN`). An **exploratory 15%-cap** policy was adopted afterwards (chosen after seeing calibration data, therefore labelled exploratory): on calibration data it covers 63.4% with 14.8% error (known genera 84% coverage / 7.4% error; unseen genera 41.5% / 31%).

### 7.4 Familiarity bands
Maximum containment of the query sketch in any of the 5,600 training sketches:

| Band | Containment | Dev AUROC | n |
|---|---|---|---|
| VERY_FAMILIAR | ≥ 0.30 | 0.968 | 235 |
| FAMILIAR | 0.05 to 0.30 | 0.917 | 331 |
| DISTANT | 0.005 to 0.05 | 0.760 | 818 |
| UNFAMILIAR | < 0.005 | 0.674 | 968 |

---

## 8. Evaluation protocol

Written and frozen on 9 November 2026 before any v2 training (`configs/CAPSTONE_EXPERIMENT_PROTOCOL_V2.md`, deviation log inside).

**Promotion rule (ten conditions, holdout scored once, no tuning afterwards):**
| Type | Condition |
|---|---|
| Must | Paired group-bootstrap P(macro-F1 improves) ≥ 0.90 |
| Must | Macro-F1 gain ≥ 0.03 |
| Must | MCC gain ≥ 0.03 |
| Must | Specificity ≥ v1 and ≥ 0.60 |
| Must | CKKS decision agreement 100% and logit error < 1e-3 |
| Guard | Sensitivity loss ≤ 0.05 |
| Guard | AUROC loss ≤ 0.02 |
| Guard | Calibrated Brier not worse than raw |
| Guard | Calibrated ECE ≤ 0.12 and not worse than raw |
| Guard | Novel-subset macro-F1 not below v1 |

---

## 9. Results (all metrics)

### 9.1 v1 historical results (frozen, own test sets)
| Set | n | AUROC | Macro-F1 | MCC | Accuracy |
|---|---|---|---|---|---|
| Test (DNABERT-S) | 188 | 0.898 | 0.825 | 0.655 | 0.872 |
| Test (6-mer baseline) | 188 | 0.835 | 0.807 | | |
| Validation (genus-shifted) | 191 | 0.738 | 0.522 | | |
| Temporal | 200 | 0.747 | 0.734 | 0.480 | |

Source: `data/reports/CAPSTONE_FINAL_RESULTS.md`. These are different sets from the v2 tables and are not directly comparable.

### 9.2 v2 development sets (calibrated AUROC)
| Model | Selection (unseen genera, n=1,200) | Calibration unseen (n=552) | Calibration seen (n=600) |
|---|---|---|---|
| v2 frozen | 0.644 [0.574, 0.713] | 0.635 | 0.925 |
| v2 tuned | 0.733 [0.639, 0.812] | 0.662 [0.570, 0.738] | 0.907 |
| 6-mer + linear | 0.710 [0.619, 0.782] | 0.571 | 0.917 |

Note: tuned selection AUROC is 0.723 in the training receipt (16 windows), 0.733 in the development table (64 windows) and 0.727 in the head-to-head (1,142 genomes). Always cite with the protocol.

### 9.3 Learning curve (frozen head; known-genus / unseen-genus AUROC)
| Training genomes | Known genera | Unseen genera |
|---|---|---|
| 700 | 0.866 | 0.743 |
| 1,400 | 0.895 | 0.652 |
| 2,800 | 0.911 | 0.682 |
| 5,600 | 0.922 | 0.650 |

In this frozen-encoder experiment, the trend is clearer for known genera. Three smaller subsamples and one full-size fit do not establish a general law about data volume.

### 9.4 Taxonomy diagnostic
- Known genera: model AUROC **0.907** vs genus-prior alone **0.877**.
- Cluster-residual AUROC: **0.652** on known genera, **0.495 / 0.503** on selected mixed-label clusters from unseen calibration/selection. Each cluster mean logit is subtracted before pooling; this is not pure same-cluster pairwise AUROC or overall unseen-genus performance.

### 9.5 v1 vs v2 on development genomes v1 never saw
| Subset | n | v1 | v2 tuned |
|---|---|---|---|
| Known-genus set | 600 | 0.792 | 0.912 (diff +0.120, CI +0.075 to +0.179) |
| Unseen-genus calibration (all) | 552 | 0.749 | 0.656 |
| Unseen by both: selection | 400 | 0.481 | 0.568 |
| Unseen by both: calibration | 262 | 0.668 | 0.608 |

v1 had seen some genera absent from v2 training, so these are not equivalent novelty tests. The smaller shared-unseen subsets have different, uncertain results; they do not establish that all unseen-genus performance is near chance.

### 9.6 Sealed holdout (n=200; 144 P / 56 N), one-time result
| Metric | v1 | v2 frozen | v2 tuned |
|---|---|---|---|
| AUROC | 0.713 | 0.792 | **0.814** |
| AUPRC | 0.813 | 0.898 | **0.907** |
| Accuracy | 0.705 | 0.805 | **0.820** |
| Sensitivity | 0.722 | 0.938 | 0.938 |
| Specificity | **0.661** | 0.464 | 0.518 |
| Macro-F1 | 0.668 | 0.723 | **0.750** |
| MCC | 0.353 | 0.475 | **0.521** |
| Brier (lower better) | 0.220 | 0.158 | **0.156** |
| ECE (lower better) | 0.203 | **0.082** | 0.110 |

AUROC 95% group-bootstrap CIs (full 200): v1 0.615 to 0.805 · v2 frozen 0.713 to 0.866 · v2 tuned 0.740 to 0.883. Paired bootstrap: 0.9814 of resamples favour v2 macro-F1, difference CI [+0.006,+0.155]. This is not a posterior probability. Groups were not class-stratified despite the protocol; separate AUROC intervals are not a paired difference test.

**Corrected post hoc strata: sketch-estimated ANI to all retained development, including unused records.**

| Estimated ANI | n (P/N) | v1 AUROC | Frozen v2 | Tuned v2 [95% CI] |
|---|---:|---:|---:|---:|
| Below 0.95 | 52 (33/19) | 0.872 | 0.887 | 0.923 [0.842,0.984] |
| 0.95 to below 0.98 | 30 (25/5) | 0.536 | 0.856 | 0.816 [0.551,1.000] |
| At least 0.98 | 118 (86/32) | 0.652 | 0.735 | 0.750 [0.641,0.859] |

Source: corrected overlap audit, with 2,000-resample group-bootstrap intervals. These descriptive strata were defined post hoc; differences were not tested. Original 78/122 subset results remain in historical files but are superseded for interpretation.

**Holdout confidence-tier accuracies are withdrawn** after the lookup correction; no new tier evaluation was performed. Corrected familiarity counts are 112/25/32/31 and binary operating-threshold accuracies 0.821/0.920/0.750/0.806, which are not monotonic.

### 9.7 Promotion decision
Nine of ten conditions passed. **The specificity condition failed (0.518 vs required ≥ 0.661 and ≥ 0.60).**
Decision: **`NOT_PROMOTED_V1_REMAINS_ACTIVE`**. v2 tuned is retained as a research release (`--release v2`). Nothing was tuned after seeing the result because the holdout cannot be reused.

| Condition | Result |
|---|---|
| Bootstrap fraction favouring macro-F1 improvement ≥ 0.90 | 0.9814, original pass |
| Macro-F1 gain ≥ 0.03 | +0.082, pass |
| MCC gain ≥ 0.03 | +0.168, pass |
| Specificity ≥ v1 and ≥ 0.60 | 0.518, **fail** |
| CKKS agreement 100%, error < 1e-3 | pass |
| Sensitivity loss ≤ 0.05 | pass (gain) |
| AUROC loss ≤ 0.02 | pass |
| Calibrated Brier not worse than raw | pass |
| Calibrated ECE ≤ 0.12 and not worse | pass |
| Original subset macro-F1 guard | recorded pass; subset label defective, corrected strata post hoc only |

### 9.8 Privacy and performance
- Development check (5 genomes): max logit error 2.67e-6.
- Holdout (200 genomes, 21 heads): max error **1.09e-5**, all raw-logit signs agree at zero with plaintext (not a separate check of every calibrated cut-off), **no secret key on the server**.
- Server compute about 0.39 s, wall about 1.75 s per genome after embedding; full analysis about 11.4 s on one RTX 5080.
- Fail-closed tests (version mismatch, malformed ciphertext, extra field, wrong dimension, short bundle): all rejected.

### 9.9 Symbolic evidence packs
- T3SS (Salmonella SPI-1, `GCF_002242285.1`), AMR (`GCF_000147475.1`, MicroBIGG-E derived), and **AB5 cholera toxin** (Vibrio cholerae N16961, `GCF_000006745.1`): ctxB 1566967-1567341, ctxA 1567338-1568114, zot 1568213-1569412, ace 1569409-1569702.
- On the AB5 pack the full PDA uniquely rejects 6 hierarchical errors that weaker checks accept (`data/reports/AB5_PDA_ABLATION_REPORT.md`).
- Evidence supports the lean; it does not prove virulence and never alters the score.

---

## 10. v1 versus v2 at a glance

| | v1 (default) | v2 (research release) |
|---|---|---|
| Training genomes | 554 (of 933 usable) | 5,600 (of 9,200 candidates) |
| Encoder | Frozen DNABERT-S | DNABERT-S + LoRA (1.33 M trainable) |
| Windows per genome | 16 | 64 (16 sampled per epoch for training) |
| Head | 1 logistic head (769 params), threshold 0.6 | 21 heads (1 + 20 bootstrap), calibrated, threshold 0.35 |
| Calibration | none | temperature scaling |
| Uncertainty / trust | none | bootstrap spread, tier, familiarity band |
| Leakage control | split audit (ANI/containment) | ANI grouping, genus-disjoint selection/calibration, sealed hashed holdout |
| Encrypted scoring | yes (single head) | yes (21 heads, versioned bundle) |
| Holdout AUROC / macro-F1 / specificity | 0.713 / 0.668 / 0.661 | 0.814 / 0.750 / 0.518 |
| Status | **Active default** | Not promoted (specificity gate failed) |

---

## 11. Limitations (read before presenting)

1. **Taxonomic association.** Overall unseen-genus development AUROC is 0.733/0.662; the approximately 0.50 cluster-residual diagnostic is a different analysis. Corrected low-similarity strata are post hoc and do not mean absent genus.
2. **Small negative class.** The holdout has 56 source-negative genomes; corrected strata have 19/five/32. Specificity and subgroup estimates are uncertain.
3. **Specificity failure.** v2 over-calls pathogenic capacity (specificity 0.518). Fixing the threshold would require a new holdout.
4. **Exploratory tier.** The 15% confidence policy was chosen after seeing calibration data.
5. **Uncertainty covers the head only,** not the encoder.
6. **Selection noise.** Epoch/seed variation (0.05 to 0.10 AUROC) is as large as several gaps between variants; seed 2 peaked slightly higher (0.727) than the deployed adapter (0.723).
7. **Labels are operational proxies,** not clinical outcomes.
8. **Privacy scope.** Honest-but-curious server only; input size and timing are not hidden.
9. **Scope.** Bacteria only. Not validated clinically. Not for diagnosis.
10. **Not yet done:** BacSPaD external test; v2 on report-only cohorts (partition 5, v1 temporal 200); analysis of the 49 holdout genomes from genera absent from training.

### Known documentation inconsistencies (disclosed, not hidden)
- The config SHA-256 differs between role/seal receipts (`c29f964a…`) and training/holdout receipts (`406a4b42…`): the config was amended on 2026-11-10 after roles were frozen.
- Calibration set is 1,152 genomes (600 seen + 552 unseen), not the 1,200 originally planned; realised non-pathogenic shares are 45.3% (selection) and 52.9% (unseen calibration), above the allowances in the deviation log. Corrected by erratum in the protocol file.
- "8,552 genomes" in an earlier section title could not be reproduced; role-assigned development genomes total 7,952 (8,152 with the holdout).
- Full list: `docs/V2_DELIVERABLES_INDEX.md`.

---

## 12. Repository map

| Path | Contents |
|---|---|
| `src/helixguard/` | Library: analysis (v1 + v2), biological evidence/PDA, privacy (CKKS), training (LoRA, calibration), application server, CLI |
| `frontend/` | Local web UI |
| `tools/data/`, `tools/training/`, `tools/privacy/`, `tools/evidence/`, `tools/demo/` | Data acquisition, grouping, roles, sealing, training, holdout, CKKS checks, demos |
| `configs/` | Frozen configs, protocol (v1, v2), evidence pack configs |
| `data/manifests/` | v1 and v2 manifests, groups, roles, receipts |
| `data/reports/` | Final results, AB5 ablation, evidence manifest |
| `outputs/` | Result and receipt JSONs (weights and embeddings are not stored in git) |
| `docs/` | Model card, data sheet, plans, citation audit, schemas, figure scripts |
| `figures/` | Six result figures + architecture SVG |
| `paper/` | IEEE paper source (`helixguard_ieee.tex`) and PDF |
| `tests/` | Analysis, application, biological, evidence, model-interface, training tests |

**Not in git (too large / ignored):** model weights (`*.pt`, `*.bin`), embeddings (`*.npz`, `*.npy`), genome FASTA files, virtual environments. To run v2 inference a teammate needs `outputs/v2_release/` weight files and the DNABERT-S cache shared separately.

---

## 13. How to reproduce / run

```powershell
# environment (from repo root)
$env:PYTHONPATH = "$PWD\src"

# analyze a genome (v2)
python -m helixguard.cli analyze --release v2 --fasta record.fna --metadata metadata.json --out output

# local web app
python -B src\helixguard\application\server.py --port 4173

# tests (examples)
python -m pytest tests\analysis tests\application tests\biological -q
node frontend\smoke-check.mjs

# publication-only tables / figures / consistency (no model is fitted)
python tools\paper\finalize_paper.py build
python tools\paper\build_figures.py
python tools\paper\finalize_paper.py check
```
**Never re-run** `tools/training/v2_sealed_holdout.py`; it is overwrite-protected and the holdout is spent.
Publication revision verification: **175 Python tests run, 174 passed and one opt-in real-model smoke test skipped**. Suites: analysis 42 (one skipped), application 21, biological 38, evidence 26, model interface 11, training 11, privacy 12, data 11, paper consistency 3. Application/privacy loopback tests pass with localhost access enabled. Frontend syntax/structural checks and PDF/numeric checks pass. These checks do not establish independent biological validity. Do not regenerate the original evidence manifest; use the additive finalisation manifest after PDF verification.

---

## 14. Future work
1. BacSPaD as an external test cohort.
2. More non-pathogenic genomes from distinct genera to fix the class imbalance and specificity.
3. Threshold selection for specificity on a fresh holdout.
4. Analyse the 49 holdout genomes from absent genera; run v2 on the report-only cohorts.
5. Encoder-level uncertainty (not only head bootstrap).

---

## 15. Glossary
- **AUROC:** probability that a random pathogenic genome scores above a random non-pathogenic one (0.5 = chance, 1 = perfect).
- **Macro-F1 / MCC:** class-balanced summary scores for imbalanced data.
- **Sensitivity / specificity:** fraction of pathogenic / non-pathogenic genomes correctly called.
- **ECE / Brier:** how well probabilities match reality (lower is better).
- **ANI:** average nucleotide identity between two genomes (here estimated from sketches).
- **Containment:** fraction of one genome's sketch found in another.
- **Sealed holdout:** a test set locked by hash and used exactly once.
- **Genus-disjoint:** no genus appears in both training and evaluation sets.
- **LoRA:** training a small low-rank add-on instead of the whole network.
- **CKKS:** a homomorphic encryption scheme that allows approximate arithmetic on encrypted numbers.
- **PDA:** pushdown automaton, a rule engine that checks gene order and nesting.
- **Tier:** HIGH / MEDIUM / LOW confidence label from the selective policy.
- **Familiarity band:** how close a query genome is to the training genomes.


---

## 16. Addendum (12 November 2026): neuro-symbolic strengthening, virus/fungi pilot, final paper

This addendum covers work finished after sections 1 to 15 were written. Nothing here changes any bacterial v1 or v2 model, threshold, or metric: the bacterial release files were compared byte for byte against a read-only backup after all of this work, with 0 differences.

### 16.1 Neuro-symbolic layer: what is now implemented and measured
**Reconciliation policy.** The neural lean and the hierarchical verifier (pushdown automaton, PDA) are combined into a review outcome. The policy is total over three leans and five verifier statuses, and is covered by tests (`tests/analysis/test_reconciliation_v2.py`).

| Neural lean \ verifier status | FORMALLY_COMPLETE | INCOMPLETE or UNSUPPORTED (including no annotation supplied) | VIOLATION or CONFLICT |
|---|---|---|---|
| LIKELY | EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |
| UNLIKELY | CONFLICT_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |
| UNCERTAIN | NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW | INCOMPLETE_EVIDENCE_REVIEW | CONFLICT_REVIEW |

The verdict string and probability pass through unchanged. Evidence only decides the review outcome and is never used as a label. The `NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW` outcome is new: previously an UNCERTAIN verdict with complete evidence was labelled `INCOMPLETE_EVIDENCE_REVIEW`, which was misleading.

**Mutation study** (`tools/evidence/neurosymbolic_mutation_study.py`, results in `data/reports/neurosymbolic/`). The three real evidence bundles (T3SS SPI-1, AMR control, AB5 cholera toxin) were corrupted in 144 controlled, schema-valid ways, plus 12 harmless rewrites. A corruption counts as detected when the verifier's status is not FORMALLY_COMPLETE.

| Error class | n | Flat rules | Order only | Count only | Full PDA |
|---|---|---|---|---|---|
| Missing parts | 13 | 100% | 100% | 100% | 100% |
| Order and balance | 31 | 0% | 61% | 39% | 100% |
| Hierarchy and binding | 100 | 4% | 4% | 4% | 100% |
| Harmless rewrites wrongly flagged | 12 | 0% | 0% | 0% | 0% |

The full verifier detects all tested corruptions; comparators deliberately omit checks. This does not establish formal soundness or a general theoretical expressiveness advantage. What it does not show: independent validation (the corruptions target checks the PDA implements) or any improvement in detection accuracy (only three reference genomes carry rule packs). Evidence must be supplied as an annotation file; it is not derived from the uploaded DNA. Details and wording for the defence: `docs/NEUROSYMBOLIC_DESIGN_AND_EVIDENCE.md`.

### 16.2 Virus and fungi: exploratory studies
Scripts and receipts are under `tools/pilot/` and `data/reports/pilot/`. The browser workspaces display aggregate results from the corrected receipt. The analysis router accepts bacterial assemblies for live screening.

- **Encoder:** frozen base DNABERT-S (no LoRA adapter, which was trained on bacterial labels). **Head:** class-balanced ridge linear classifier. **Evaluation:** whole virus families or fungal genera held out; these pilots use clade-held-out cross-validation rather than a sealed holdout.
- **Virus labels:** Virus-Host DB (human recorded as a host) after removing bacteriophages and unclassified families, because the database also lists phages and gut-metagenome entries with a human "host". Labels are weak and partly noisy.
- **Fungal labels:** hand-curated from the WHO Fungal Priority Pathogens List plus established human pathogens, against model, industrial and plant species.
- **Minimum genome length:** 2,000 clean bases, fixed in advance on coverage grounds (one full window); a 6,000-base run is reported only as a sensitivity check.

| Set | n (P/N) | DNABERT-S AUROC [95% CI] | 4-mer AUROC [95% CI] |
|---|---:|---:|---:|
| Fungi, genus held out | 52 (24/28) | 0.554 [0.355,0.776] | 0.504 [0.311,0.769] |
| Virus, at least 2,000 bases | 384 (155/229) | 0.590 [0.516,0.661] | 0.649 [0.588,0.709] |
| Virus, vertebrate-host negatives | 307 (155/152) | 0.554 [0.487,0.619] | 0.559 [0.491,0.626] |
| Virus, at least 6,000 bases | 286 (128/158) | 0.541 [0.467,0.617] | 0.609 [0.541,0.680] |

Current source: `pilot_permutation_null_post_hoc.json`, with subset-specific fitting. Earlier shared-null plots and "no run exceeds shuffled labels" wording are superseded. These small, weakly labelled sets do not establish dependable cross-clade transfer. A higher baseline point estimate does not establish a mechanism. Exploratory global-label permutation diagnostics, actual 100/200 draw counts, exchangeability assumptions and unadjusted p-values are in the separate supplement. Absence from WHO priorities is not a negative pathogenicity label; larger published resources exist.

### 16.3 Frontend
**Bacteria** runs v2 screening with optional annotations. **Viruses** and **Fungi** show saved study results with cohort counts, baselines, and uncertainty intervals. **How it works** and **Bacterial model results** document the deployed research pipeline and its evaluation. The historical `frontend_test_report.json` records an earlier 36-case run.

### 16.4 Paper
`output/pdf/capstone_final_version.pdf` is the submitted six-page version. The earlier `paper/helixguard_ieee.pdf` contains five source-generated tables and has a separate supplement with methods, LoRA epochs and permutation diagnostics. The [deliverables index](docs/V2_DELIVERABLES_INDEX.md) identifies both versions and their sources.

### 16.5 Safety net
A read-only snapshot of all models, results, manifests, code and the paper exists at `capstone-final-BACKUP-2026-11-11-v2-final` (created by `tools/maintenance/backup_snapshot.ps1`, SHA-256 manifest included), and the git tag `v2-final-2026-11-11` marks the finished bacterial state before this addendum.


---

## 17. Addendum (12 November 2026): post-hoc corrections after the external review

An external review of the paper found defects that were checked in the code and confirmed. They were corrected on branch `fix/post-hoc-corrections` under these rules:
no retraining, no threshold retuning, no re-run of the sealed evaluation (`tools/training/v2_sealed_holdout.py` is overwrite-protected and was not run),
frozen results, manifests, receipts, models and calibrators unchanged, and every recomputed number labelled post hoc. A hash-verified snapshot was taken first
(`capstone-final-BACKUP-2026-11-12-pre-correction`).

What was wrong and what changed (full before/after table: `paper/CHANGELOG_POST_HOC_CORRECTIONS.md`):

1. **Holdout "novel" subset.** `tools/data/v2_group.py` stores only edges with ANI >= 0.98, so a genome with no such edge was written with nearest ANI 0 and counted as "< 0.95". Recomputed against retained development genomes the holdout is 52 / 30 / 118 genomes at ANI < 0.95 / 0.95-0.98 / >= 0.98 (not 78 / 0 / 122). v2 tuned AUROC is 0.923 / 0.816 / 0.750 on these. The promotion decision is unchanged.
2. **Familiarity lookup.** A hash shared by several training genomes was credited to the first only. Fixed to exact counting in `src/helixguard/analysis/pipeline_v2.py` and `tools/training/v2_familiarity.py`. Band cut-offs are unchanged, so more genomes fall in the familiar bands. The application's probability and verdict are unaffected; only the familiarity band and anything derived from it change. Holdout confidence-tier accuracies were withdrawn rather than recomputed.
3. **v1 overlap.** The same lookup error undercounted near-identical v1/v2 genome pairs (312 instead of 150 development genomes; 2 holdout genomes). Disclosed in the paper; groups and manifests were not regenerated.
4. **Pilot permutation null.** The old null gave each clade a random label. The new one (`tools/pilot/post_hoc_null.py`) permutes the observed labels across genomes within each analysed subset. See `data/reports/pilot/pilot_permutation_null_post_hoc.md`; the conclusion is worded "does not establish dependable cross-clade performance".
5. **Wording and format.** Statistical wording fixed, related work added, IEEE conference template, redrawn figures; see the change log.

Viva points: v2 was not promoted; unseen-genus generalisation is limited and the residual diagnostic must not be confused with overall performance; 118 of 200 holdout genomes have a close development relative; the holdout is "sealed" but not fully independent; the pilot is exploratory; the corrections were made after the holdout was opened and are labelled as such.
