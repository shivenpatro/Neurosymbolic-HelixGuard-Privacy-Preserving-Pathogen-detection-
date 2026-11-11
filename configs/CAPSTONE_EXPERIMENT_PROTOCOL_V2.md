# HelixGuard capstone experiment protocol v2

**Frozen:** 9 November 2026, before any v2 model training, embedding, calibration or promotion-cohort inference.  
**Configuration:** `configs/capstone_training_v2.json` (SHA-256 recorded in every v2 receipt).  
**v1 status:** immutable. v1 data, splits, weights, metrics and reports are not modified. v2 replaces v1 as the active model only if the promotion gate below passes.

## 1. Purpose and scope

Improve the bacterial pathogenic-capacity classifier of the capstone by (a) enlarging and diversifying the development data, (b) increasing genome coverage from 16 to 64 windows, (c) lightly adapting the DNABERT-S encoder with LoRA, and (d) adding calibration, head-bootstrap uncertainty and a selective-prediction policy. The label semantics remain the PathogenFinder2 operational label (human-context bacterial pathogenic capacity). This is a research prototype, not a diagnostic tool.

## 2. Data and cohorts

| Role | Source | Selection | Use |
|---|---|---|---|
| Development candidates | PathogenFinder2 partitions 1-4 (`METADATA_PF2DB.tsv`) | Seed 20261109; label/genus round-robin; ranked download order | training, selection, calibration |
| Promotion pool | `METADATA_2024strain.tsv` | Seed 20261110; excludes every v1 record, all v1 temporal candidates, PF2 main accessions; genus-capped round-robin | one-time v1-vs-v2 gate |
| Report-only 1 | PF2 partition 5 (v1 held-out test, 188 records) | already inspected for v1 | reported, not gated |
| Report-only 2 | v1 temporal cohort (200 records) | already inspected for v1 | reported, not gated |

Quality filters (metadata, fixed before ranking): NCBI assembly status `current`; NCBI taxonomy check not `Failed`; total length 0.5-13 Mb; at most 2,000 contigs. Source labels are never changed. Candidate lists are SHA-256 hashed in `data/manifests/v2/bacterial_v2_selection_receipt.json`.

## 3. Grouping and leakage control

Records are connected into biological groups by: identical BioSample; identical non-placeholder species+strain text; identical normalized sequence hash; FracMinHash estimated ANI >= 0.98 (sourmash k=31, scaled=1000; ANI = max-containment^(1/31)). Genus names joined by cross-genus ANI >= 0.98 edges are merged into one taxon cluster. Groups never cross roles.

Exclusions (recorded, never silent): dev records with ANI >= 0.98 to any promotion-pool record; promotion records with ANI >= 0.98 to any v1 assembly; dev records with ANI >= 0.99 and containment >= 0.90 to a v1 partition-5 record; promotion near-duplicates (one representative kept).

## 4. Role assignment (deterministic, seed 20261109)

Targets: 5,600 training / 1,200 selection / 1,200 calibration with about 30% negatives (tolerance 25-35%) [erratum: realised calibration is 1,152 = 600 seen-genus + 552 unseen-genus; see deviation log]. Training stops if fewer than 6,000 eligible records can be frozen.

1. Taxon clusters with at least 120 retained records are always training clusters.
2. Remaining taxon clusters are ordered by SHA-256(seed|cluster). The first clusters fill the **selection** set (1,200, genus-disjoint from training), the next fill **calibration-unseen** (600).
3. **Calibration-seen** (600): whole groups drawn deterministically from training-cluster groups and removed from training.
4. All remaining records form the training set, trimmed by download rank to 5,600.
Selection and calibration data never influence the encoder, head or epoch choice except where stated in sections 6-8.

## 5. Features

64 evenly spaced windows per assembly over non-overlapping A/C/G/T runs, target 2,000 bases, minimum 256 bases, maximum 512 tokens including special tokens, reference strand. Records whose windows contain N/IUPAC symbols use only A/C/G/T runs (original bases are never altered). Masked token-mean pooling per window; equal mean across windows gives a 768-dimensional record vector. Per-window embeddings are retained for ablations (16/32/64 windows; mean vs length-weighted pooling).

## 6. Models

| Id | Description |
|---|---|
| v1 | frozen v1 head on frozen DNABERT-S, 16 windows (unchanged) |
| kmer-v2 | canonical 6-mer frequencies, logistic head, trained on the v2 training set |
| v2a | frozen DNABERT-S, 64 windows, regularized logistic head (L2 chosen on the selection set) |
| v2b | DNABERT-S + LoRA (rank 16, alpha 32, dropout 0.10, targets `Wqkv` and `wo`, 12 layers, 1,327,104 trainable adapter parameters), record-level loss after pooling windows, then the same logistic head on the adapted embeddings |

LoRA is implemented as a small local wrapper inside the existing inference environment (no downgrade of transformers, no PEFT dependency); the adapter is merged into the base weights and all final embeddings, CKKS scoring and application inference run in the same environment as v1. Merged versus adapter-wrapped embeddings must agree (max absolute difference <= 1e-3 on 64 test windows) before use.

Training (v2b): 16 windows per genome per epoch [erratum: originally written as 8; raised to 16 in the deviation log of 2026-11-09, and all training receipts use 16] (seeded rotation, never reused until the 64-window bank is exhausted), 50% reverse-complement augmentation, BF16 autocast, inverse-class-frequency weighted BCE on the pooled record logit, AdamW (LoRA lr 2e-4, head lr 1e-3, weight decay 0.01), 10% warm-up then cosine decay, effective batch 8 genomes, at most 6 epochs, at least 2, early stopping after one non-improving epoch. Epoch choice and variant choice by selection-set AUROC, then macro-F1, then MCC (amended 2026-11-10, before any LoRA run). Three pre-declared variants are run in sequence and the best by that rule is the only one embedded for the final model: **A** (planned run, random genome order, adapters on `Wqkv`+`wo`, 1,327,104 parameters), **B** (A plus diversity-balanced sampling: at most 100 genomes per taxon cluster per epoch, rotating), **C** (B plus adapters on attention-output `dense` and FFN-input `gated_layers`, 2,949,120 parameters, LoRA learning rate 1e-4). Choosing one of three on the selection set adds a small optimism that is reported; the sealed holdout is not used. No retraining on combined data. If a 200-step benchmark projects more than 24 GPU hours, windows per genome per epoch fall to 4; nothing else changes.

Candidate rule: v2b becomes the promotion candidate only if its selection-set macro-F1 exceeds v2a by at least 0.01; otherwise v2a is the candidate.

## 7. Calibration, uncertainty and selective prediction

* Calibration set (1,200) scores the frozen encoder and head once. Temperature scaling and Platt scaling are compared by five-fold biological-group cross-validation: Brier score first, adaptive 10-bin ECE as tie-break, temperature preferred when the Brier difference is below 0.002. The calibrator is applied only after CKKS decryption on the client.
* Operating threshold: grid 0.30-0.70 on calibrated probability, maximizing macro-F1 on the calibration set.
* Uncertainty: 20 class-stratified biological-group-bootstrap logistic heads on the same embeddings. Reported as `HEAD_BOOTSTRAP_DISAGREEMENT` (standard deviation, 5-95% interval, vote agreement). It is not total model or biological uncertainty.
* Selective policy searched on the calibration set only (grid search over positive, negative and disagreement thresholds; at least 50 accepted per class; accepted error at most 10% per class; maximize coverage). If infeasible the policy is all-abstain. `requires_review` is always true.

## 8. Promotion gate (one-time, overwrite-protected)

Promotion cohort: 200 records from the frozen pool after homology filtering, negatives = min(60, available). If fewer than 35 negatives are available the comparison is exploratory and v2 is not promoted on it. The manifest is hashed and sealed before any v2 inference.

**Must pass:** paired biological-group bootstrap (5,000 replicates, resampling groups within class) gives P(macro-F1 improves) >= 0.90; macro-F1 gain >= 0.03; MCC gain >= 0.03; specificity >= v1 specificity and >= 0.60; CKKS decision agreement 100% with every head's absolute logit error < 1e-3.  
**Novelty guard (added 2026-11-10 before any v2 scoring):** the sealed cohort contains 78 genomes whose nearest development genome has ANI < 0.95 (23 non-pathogenic, 55 pathogenic) and 122 with ANI >= 0.98. All metrics are reported on the full 200 and on the 78 novel genomes. v2 must not be worse than v1 on the novel subset in macro-F1 (point estimate); the subset is not a stand-alone hard gate because it has only 23 negatives.  
**Guard rails:** sensitivity loss <= 0.05; AUROC loss <= 0.02; calibrated Brier no worse than raw; calibrated ECE <= 0.12 and no worse than raw.

If any condition fails, v1 stays active and v2 is published as a mixed or negative result with all numbers. No tuning after the promotion cohort is scored.

## 9. Required ablations (reported regardless of outcome)

kmer-v2 vs v2a vs v2b vs v1; 16/32/64-window coverage; mean vs length-weighted pooling; each on the selection set (genus-disjoint), partition 5 (report-only) and the promotion cohort.

## 10. Known limitations (declared in advance)

PathogenFinder2 labels are operational; genus strongly predicts the label in the source data; selection and calibration sets measure novel-genus behaviour but are not external cohorts; assembly sampling covers about 3% of a typical genome at 64 windows; FracMinHash ANI is an estimate; head-bootstrap uncertainty ignores encoder and label uncertainty; CKKS covers the linear head only; AB5 and T3SS evidence packs are annotation-evidence demonstrations, not labels; all outputs are screening aids and require expert review.

## 11. Deviation log

| Date | Deviation | Reason |
|---|---|---|
| 2026-11-09 | Grouping edge defined by ANI >= 0.98 only (containment >= 0.534); the separate containment >= 0.80 clause in the first config draft was removed | ANI = containment^(1/31) makes the 0.80 clause stricter than intended and redundant with the ANI rule |
| 2026-11-09 | Selective-policy search uses a 48-point quantile grid | exhaustive three-way loop is O(n^3) at 1,200 records |
| 2026-11-09 | v2 downloader uses its own timeout-aware fetch | one NCBI connection stalled for 7 minutes in a smoke test |
| 2026-11-09 | LoRA windows per genome per epoch raised from 8 to 16 (fallback 8); fp32 deterministic embeddings, bf16 autocast only for LoRA training | measured throughput: 17 ms per training window (bf16), 16 ms per inference window (fp32); 5,600 x 16 windows is about 25 minutes per epoch, far inside the 24 h budget |
| 2026-11-09 | Promotion pool extended once (`ext1`: +220 pathogenic, +8 non-pathogenic, same seed family, no scores) | near-identical clone removal left only 108 pathogenic / 55 non-pathogenic of the first 297; the extension precedes any v2 inference |
| 2026-11-09 | Promotion records are removed for v1 near-identity only at ANI >= 0.99 and containment >= 0.90 (v1 temporal rule); dev records are removed if ANI >= 0.98 to any retained promotion record | the stricter rule removed 132 of 297 promotion records without improving fairness, because v2 can only benefit from relatives inside its own development data |
| 2026-11-10 | Development records are removed for proximity to the promotion cohort only when they are near-identical copies (max-containment >= 0.90, the v1 high-risk rule), not at ANI >= 0.98; each promotion record's nearest development ANI is recorded and results will be reported stratified by that novelty | the ANI >= 0.98 rule removed 3,167 of 9,173 development genomes (35%) because clonal species are densely sampled in both files; that would have shrunk and class-skewed the training population. Grouping (which keeps related genomes together in one role) still uses ANI >= 0.98. Holdout results will be stratified by nearest-neighbour ANI so leakage risk is visible, not hidden |
| 2026-11-10 | Genus-disjoint selection and unseen-genus calibration sets are allowed 42% / 45% negatives instead of 30% (training stays 30%) [erratum: the realised shares in the roles receipt are 45.3% (selection) and 52.9% (unseen calibration), above these allowances; the calibration set is 600 seen + 552 unseen = 1,152, not 1,200; reported as realised, no role was changed]; seen-genus calibration genomes are drawn only from clusters with at least 40 retained genomes and are moved to unused if their cluster has no training member. First role draft was rejected before any use (selection 976 records, unseen calibration 324, one integrity check false) | 72% of pathogenic genomes sit in the 20 largest genus clusters, which must stay in training; the genus-disjoint pool is therefore negative-heavy. Rejected draft kept as `bacterial_v2_roles_rejected_draft1.*`; no model, embedding fit or score was computed from it |
| 2026-11-10 | Epoch/variant selection order changed from macro-F1,MCC,AUROC to AUROC,macro-F1,MCC; three LoRA variants A/B/C declared; v2a window ablations on the selection set (AUROC 0.597 at 16 windows, 0.646 at 32, 0.644 at 64, 0.654 length-weighted at 64) recorded before any LoRA run | at a fixed 0.5 threshold macro-F1 is unstable on never-seen genera (v2a: 0.48 at 0.5 vs 0.51 at 0.3); AUROC is threshold-free and thresholds are set later on the calibration set. Declared before any variant ran |
| 2026-11-09 | Epoch-selection scoring uses 16 evenly spaced windows of the 64-window bank for the 1,200 selection genomes | cost control; final embeddings use all 64 windows |
