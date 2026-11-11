# Neuro-Symbolic HelixGuard: Privacy-Preserving AI-Based Pathogen Detection

> **DRAFT FOR THE STUDENT TO REWRITE IN THEIR OWN WORDS.**
> This is a structured scaffold with verified numbers. Before submission, rewrite every paragraph in your own voice (the plagiarism check carries 10 marks), re-check each number against the file named in brackets, and read the full text of each cited paper (the citation audit only verified metadata, not full text).
> Not a clinical tool. No diagnosis claims.

---

## Abstract

HelixGuard screens a bacterial genome for pathogenic capacity toward humans. It combines a DNA language model (DNABERT-S) with a calibrated classifier, an uncertainty and familiarity layer, rule-based biological evidence checks, and encrypted scoring with CKKS homomorphic encryption. We built a second study (v2) on top of an immutable first release (v1): 9,200 development genomes, homology-aware splits, LoRA fine-tuning of the encoder, temperature calibration, a confidence tier, and a 200-genome sealed holdout opened once.

On the sealed holdout, v2 tuned reached AUROC 0.814 against 0.713 for v1, and macro-F1 0.750 against 0.668. On the 78 holdout genomes least similar to development data, AUROC was 0.892 against 0.788. The pre-declared promotion rule had ten gates; nine passed. The specificity gate failed (0.518 for v2 against 0.661 for v1, minimum 0.60). The pre-declared decision was therefore **not to promote v2**; v1 stays the default release and v2 is offered as a labelled research release. Diagnostics show that most of the signal comes from taxonomy: on genera absent from training, AUROC is close to chance (0.61 to 0.73 across development sets). The encrypted pipeline reproduces plaintext scores to within 1.1e-5 on 200 genomes.

## 1. Introduction

- Problem: given a bacterial assembly, estimate whether the organism has pathogenic capacity in humans, and say how far the answer can be trusted.
- Why it is hard: labels are operational (derived from a curated resource), and genus nearly decides the label in available data. In our development data, 452 of 694 clusters are entirely non-pathogenic and the 20 largest clusters hold 72% of pathogenic genomes [`data/manifests/v2/bacterial_v2_grouping_summary.json`].
- Why privacy: a sequence submitted to a remote service may be sensitive; CKKS lets the server score an encrypted embedding without the secret key.
- Why symbolic evidence: gene-level rules (type III secretion system, antimicrobial resistance, AB5 toxins) give inspectable support that a black-box score cannot.
- Contributions:
  1. A leakage-controlled v2 data pipeline with a once-only sealed holdout and pre-declared promotion gates.
  2. An honest negative result: the stronger model did not pass the pre-declared rule.
  3. Diagnostics that separate taxonomic memory from genuine generalisation.
  4. A 21-head encrypted scoring bundle and a three-way screening verdict with confidence tier and familiarity band.

## 2. Related work

(Citations from `docs/references/V2_CITATION_AUDIT.csv`. Describe each in your own words after reading the full paper.)

- **PathogenFinder2** (Ferrer Florensa et al., 2026): protein-language-model prediction of bacterial pathogenic capacity on novel bacteria. We use its partitions and labels, not its method.
- **WSPC** (Naor-Hoffmann et al., 2022): random-forest classifier over widely spread protein families, 641 curated genomes.
- **BacSPaD** (Ribeiro et al., 2024): curated pathogenicity resource. Not used in this work; kept as a future external test.
- **DNABERT-S** (Zhou et al., 2024/2025): species-aware DNA embeddings; our frozen encoder.
- **LoRA** (Hu et al., 2021): low-rank adapters; we use a local implementation.
- **CKKS** (Cheon et al., 2017) and **TenSEAL** (Benaissa et al., 2021): approximate homomorphic encryption and the library used.
- **Sourmash / FracMinHash** (Irber et al., 2024): sketches for ANI estimates and homology grouping. **SpanSeq** (Ferrer Florensa et al., 2024): background on similarity-based splitting.
- **AB5 toxins** (Brown et al., 2023) and cholera toxin (Sanchez and Holmgren, 2011): background for the AB5 evidence pack.

## 3. Methods

### 3.1 Data and labels
- Source: PathogenFinder2 development partitions 1 to 4: 16,944 records (13,038 pathogenic, 3,906 non-pathogenic), 745 genera.
- Metadata from NCBI; quality filter: current assembly, taxonomy check not failed, length 0.5 to 13 Mb, at most 2,000 contigs.
- Candidates: 9,200 development genomes (6,400 pathogenic, 2,800 non-pathogenic, 719 genera), all downloaded.
- Labels are operational proxies for human pathogenic capacity, not clinical outcomes.

### 3.2 Leakage control and splits
- FracMinHash sketches (k=31, scaled=1000). Genomes with ANI ≥ 0.98 are grouped together.
- Development genomes that were near-identical copies of holdout genomes (containment ≥ 0.90) were dropped (39). The original rule, ANI ≥ 0.98, would have dropped 3,167 and was relaxed before any model use; this is logged as a deviation.
- Roles after grouping (9,067 eligible; 94 excluded for ambiguity fraction > 0.02):

| Role | n | Pathogenic / non-pathogenic | Notes |
|---|---|---|---|
| train | 5,600 | 3,920 / 1,680 | 421 genera |
| selection | 1,200 | 656 / 544 | genus-disjoint from train |
| calibration, unseen genera | 552 | 260 / 292 | genus-disjoint |
| calibration, seen genera | 600 | 454 / 146 | group-disjoint |
| unused | 1,115 | | |

- Sealed holdout: 200 genomes (144 / 56, 84 genera), manifest hash `a9f8e512…5359ed90f`. 78 genomes have nearest-development ANI < 0.95 ("novel"); 122 are close (ANI ≥ 0.98).
- A first role draft was rejected before any use; the files are kept.

### 3.3 Model
- Encoder: DNABERT-S (revision `00e47f96…`, 117,068,544 parameters). Each genome is represented by a bank of 64 windows of 2,000 bases; window embeddings are pooled.
- v2 frozen: logistic head on frozen embeddings.
- v2 tuned: LoRA (rank 16, alpha 32, dropout 0.1, on Wqkv and wo in 12 layers, 1,327,104 trainable parameters), 16 windows per genome per epoch, with the head trained jointly. Epoch and variant were chosen by selection-set AUROC, then macro-F1, then MCC, declared before any run.
- Variants compared: A (plain), B (cluster-capped sampling), C (B plus dense layers). A won. A second seed was run to estimate noise.
- Deployed head: the jointly trained head. A refit head scored lower on the selection set (0.672 against 0.733); logged as a deviation.
- Rejected add-ons: 6-mer concatenation (AUROC 0.627) and late fusion of DNABERT-S and 6-mer scores.

### 3.4 Calibration, uncertainty, confidence tier, familiarity
- Temperature scaling; operating threshold 0.35.
- Twenty bootstrap heads give a spread over the head only (not over the encoder).
- Confidence tier: the strict policy (10% error cap) accepted nothing. An exploratory policy with a 15% cap was chosen after seeing the data and is labelled exploratory. On calibration sets it covers 63.4% with 14.8% error (known genera 84% coverage and 7.4% error; unseen genera 41.5% and 31%).
- Familiarity: nearest containment of the query sketch to the 5,600 training sketches, in four bands (VERY_FAMILIAR ≥ 0.30, FAMILIAR 0.05 to 0.30, DISTANT 0.005 to 0.05, UNFAMILIAR < 0.005).
- Size guard: 0.5 to 13 Mb, at least 250k clean bases, at least 16 windows.
- Verdict: PATHOGEN_CAPACITY_LIKELY, UNLIKELY or UNCERTAIN, with a small review disclaimer.

### 3.5 Encrypted scoring
- Client embeds the genome and encrypts the embedding (CKKS, TenSEAL). Server holds only the 21 heads (1 primary + 20 bootstrap) and returns encrypted scores. No secret key on the server. Threat model: honest-but-curious server, not malicious.
- Fail-closed checks: version mismatch, malformed ciphertext, extra field, wrong dimension and short bundle are all rejected.

### 3.6 Biological evidence and symbolic rules
- Evidence packs for T3SS (SPI-1, GCF_002242285.1), AMR (GCF_000147475.1) and AB5 cholera toxin (N16961, GCF_000006745.1; ctxA, ctxB, zot, ace).
- A pushdown-automaton style check of gene order and hierarchy; on the AB5 pack, the full automaton uniquely rejects 6 hierarchical errors.
- The router trusts the declared domain; viral and fungal inputs are disabled by scope.

### 3.7 Pre-declared promotion rule
Ten gates, fixed before opening the holdout, including AUROC, macro-F1, MCC, calibration, specificity (at least v1 and at least 0.60), and a novelty guard (v2 must not be worse than v1 on the 78 novel genomes). Holdout opened once. No tuning after the result.

## 4. Results

### 4.1 Development sets (selection and calibration)
Calibrated AUROC, genomes of unseen genera on the selection set (95% CI):

| Model | Selection (unseen genera) | Unseen-genus calibration (n=552) | Known-genus calibration (n=600) |
|---|---|---|---|
| v2 frozen | 0.644 [0.574, 0.713] | 0.635 | 0.925 |
| v2 tuned | 0.733 [0.639, 0.812] | 0.662 [0.570, 0.738] | 0.907 |
| 6-mer baseline | 0.710 [0.619, 0.782] | 0.571 | 0.917 |

Note: tuned AUROC on the selection set is 0.723 in the training receipt (16 windows), 0.733 in the development table (64 windows) and 0.727 in the head-to-head run. Cite with the protocol. The second seed peaked at 0.727 against 0.723, and epoch-to-epoch noise is about 0.05 to 0.1, so the A/B/C ranking is within noise.

### 4.2 Ablations
- Windows per genome, frozen head, selection AUROC: 16 → 0.597; 32 → 0.646; 64 → 0.644; length-weighted → 0.654.
- Learning curve (training size → known / unseen AUROC): 700 → 0.866 / 0.743; 1,400 → 0.895 / 0.652; 2,800 → 0.911 / 0.682; 5,600 → 0.922 / 0.650. More data helps known genera only.

### 4.3 Taxonomy diagnostic
On known genera the model scores 0.907 against 0.877 for a genus-prior alone. Within-cluster AUROC is 0.652 on known genera and 0.495 and 0.503 on the two unseen sets, which is chance. Interpretation: most of the signal is taxonomic.

### 4.4 v1 against v2 on development data v1 never saw
- Known-genus set: v1 0.792, v2 tuned 0.912 (difference +0.120, CI +0.075 to +0.179).
- Genera unseen by both models: selection (n=400) v1 0.481 and v2 0.568; unseen calibration (n=262) v1 0.668 and v2 0.608. Both are near chance.
- On the unseen-genus calibration set as a whole, v1 scored 0.749 and v2 0.656, but v1 had already seen many of those genera.

### 4.5 Familiarity bands (development, nearest training containment)
| Band | AUROC | n |
|---|---|---|
| VERY_FAMILIAR | 0.964 | 103 |
| FAMILIAR | 0.907 | 387 |
| DISTANT | 0.758 | 718 |
| UNFAMILIAR | 0.691 | 1,144 |

On the sealed holdout the bands were not monotonic (accuracy 0.872, 0.783, 0.724, 0.821 for n = 86, 46, 29, 39); report this as is.

### 4.6 Sealed holdout (n=200; 144 pathogenic, 56 non-pathogenic)

| Metric | v1 | v2 frozen | v2 tuned |
|---|---|---|---|
| AUROC | 0.713 | 0.792 | 0.814 |
| AUPRC | 0.813 | 0.898 | 0.907 |
| Accuracy | 0.705 | 0.805 | 0.820 |
| Sensitivity | 0.722 | 0.938 | 0.938 |
| Specificity | 0.661 | 0.464 | 0.518 |
| Macro-F1 | 0.668 | 0.723 | 0.750 |
| MCC | 0.353 | 0.475 | 0.521 |
| Brier | 0.220 | 0.158 | 0.156 |
| ECE | 0.203 | 0.082 | 0.110 |

Subsets, AUROC (v1 / v2 frozen / v2 tuned): novel 78 genomes 0.788 / 0.864 / 0.892; close 122 genomes 0.662 / 0.747 / 0.758. Macro-F1 on novel: 0.675 / 0.759 / 0.798.

Paired group bootstrap: probability that v2 macro-F1 exceeds v1 is 0.98; the difference CI is [+0.006, +0.155], so the lower end is close to zero.

Confidence tiers on the holdout: HIGH n=102 accuracy 0.853; MEDIUM n=16 accuracy 0.875; LOW n=82 accuracy 0.768.

### 4.7 Promotion decision
Nine of ten gates passed. The failed gate is specificity (v2 tuned 0.518; needed at least v1's 0.661 and at least 0.60). Pre-declared outcome: **NOT_PROMOTED, v1 remains active**. v2 tuned is selected as the research release (`--release v2`); v2 frozen is the ablation. Higher sensitivity (0.938 against 0.722) was paid for with lower specificity: v2 labels many non-pathogens as pathogenic.

### 4.8 Encrypted scoring
- Development check: 5 genomes, max error 2.67e-6.
- Holdout: 200 genomes, max error 1.09e-5, decisions agree with plaintext.
- Server time about 0.39 s, wall about 1.75 s per genome after embedding. End-to-end analysis about 11.4 s on an RTX 5080.

### 4.9 Evidence packs
Describe what the T3SS, AMR and AB5 packs detect on the reference genomes and what they cannot say (they support the screening lean; they do not prove virulence).

## 5. Discussion and limitations

1. **Genus effect.** The model mostly recognises taxonomy. On genera it never saw it is near chance (within-cluster AUROC about 0.5). The claim "works on novel bacteria" is only supported by the 78-genome holdout subset, where the sample is small.
2. **Small negative class.** The holdout has 56 non-pathogenic genomes. Specificity estimates carry wide intervals.
3. **Specificity failure.** The pre-declared gate failed; we did not tune after seeing it. A threshold change could help but would need a fresh holdout.
4. **Exploratory tier.** The 15% policy was chosen after seeing calibration data.
5. **Uncertainty covers the head only.** Bootstrap heads do not capture encoder variation.
6. **Label proxy.** Labels come from PathogenFinder2 and mean operational pathogenic capacity.
7. **Selection noise.** Seed and epoch variation (0.05 to 0.1 AUROC) is as large as several of the gaps between variants.
8. **Holdout cannot be reused.** Any further change needs a new cohort. BacSPaD is a candidate external test, not yet done.
9. **Not yet evaluated:** the 49 sealed genomes from genera absent from training (no separate result), and the report-only cohorts (partition 5, the v1 temporal set) under v2.
10. **Privacy scope.** CKKS protects the embedding against an honest-but-curious server; it does not protect against a malicious one and does not hide the input size or timing.
11. **Scope.** Bacteria only. Not clinical, not for diagnosis.

## 6. Conclusion
A leakage-controlled, pre-declared evaluation showed that fine-tuning DNABERT-S improved AUROC and macro-F1 over v1 on a sealed holdout, but not the specificity gate, so v1 remains the default. The main finding is methodological: most apparent skill is taxonomic, and an honest protocol is what exposed it. Future work: BacSPaD external test, more non-pathogenic genomes from distinct genera, threshold selection on a new holdout.

## 7. Reproducibility
- Seeds: development 20261109, promotion 20261110, training 20261111 (second seed 20261112).
- Key files: `outputs/v2_holdout_RESULT.json`, `MODEL_COMPARISON_HOLDOUT_V2.md`, `MODEL_COMPARISON_V1_VS_V2_DEV.md`, `outputs/v2_release/release_manifest.json`, `data/reports/capstone_v2_evidence_pack_manifest.json`, `docs/training/CAPSTONE_MODEL_CARD_V2.md`, `docs/data/V2_DATA_SHEET.md`.
- Run: `helixguard analyze --release v2 --fasta X --metadata Y --out Z`.
- Known documentation inconsistencies to fix or disclose: the config hash differs between role receipts (`c29f964a…`) and training receipts (`406a4b42…`) because the config was amended after roles were frozen; the calibration set is 1,152 genomes (600 + 552); role-assigned development genomes total 7,952, not 8,552.

## References
Take the full entries from `docs/references/V2_CITATION_AUDIT.csv` (14 rows). Metadata was checked; full text was not. FracMinHash (bioRxiv) and the Hugging Face model page are marked unverified there; confirm or drop them.
