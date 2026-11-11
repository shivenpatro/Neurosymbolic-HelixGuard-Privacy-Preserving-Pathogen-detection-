# HelixGuard v2 training progress
Updated: 2026-11-11 06:28:17 (refreshes every minute)

## Overall
**A: finished** | **B: finished** | **C: finished** | **chain finished**

Pass mark to be worth keeping: selection AUROC above the 6-mer baseline (0.710) on never-seen genera.

## Variant A: planned run: random genome order
Adapter parameters: 1,327,104 | LoRA learning rate 0.0002 | sampling: random

| Epoch | Genomes | Train loss | Selection AUROC | Macro-F1 | MCC | Minutes (total) | Best so far |
|---|---|---|---|---|---|---|---|
| 1 | 5600 | 0.5373 | 0.6799 | 0.5689 | 0.2459 | 37 |  |
| 2 | 5600 | 0.4801 | 0.7229 | 0.6641 | 0.3878 | 72 | BEST |
| 3 | 5600 | 0.4483 | 0.6186 | 0.5445 | 0.1609 | 103 |  |

Finished: best epoch 2 of 3 run, total 103 min.

## Variant B: A plus diversity-balanced sampling (at most 100 genomes per taxon cluster per epoch, rotating)
Adapter parameters: 1,327,104 | LoRA learning rate 0.0002 | sampling: cluster_capped

| Epoch | Genomes | Train loss | Selection AUROC | Macro-F1 | MCC | Minutes (total) | Best so far |
|---|---|---|---|---|---|---|---|
| 1 | 4089 | 0.5660 | 0.6880 | 0.6349 | 0.3116 | 22 | BEST |
| 2 | 4089 | 0.5052 | 0.6040 | 0.4870 | 0.1390 | 44 |  |

Finished: best epoch 1 of 2 run, total 44 min.

## Variant C: B plus adapters on attention output (dense) and FFN input (gated_layers), lower learning rate
Adapter parameters: 2,949,120 | LoRA learning rate 0.0001 | sampling: cluster_capped

| Epoch | Genomes | Train loss | Selection AUROC | Macro-F1 | MCC | Minutes (total) | Best so far |
|---|---|---|---|---|---|---|---|
| 1 | 4089 | 0.5598 | 0.6869 | 0.6574 | 0.3311 | 27 | BEST |
| 2 | 4089 | 0.4920 | 0.6320 | 0.5059 | 0.1490 | 53 |  |

Finished: best epoch 1 of 2 run, total 53 min.

## Reference points (selection set, never-seen genera)
| Model | AUROC | Macro-F1 | MCC |
|---|---|---|---|
| Frozen DNABERT-S, 64 windows (v2a) | 0.6435 | 0.4756 | 0.1564 |
| 6-mer baseline | 0.7097 | 0.6263 | 0.3707 |
| **Best LoRA so far (variant A)** | **0.7229** | | |

## Winner chosen: variant A
- A: AUROC 0.7229, macro-F1 0.6641, MCC 0.3878
- B: AUROC 0.6880, macro-F1 0.6349, MCC 0.3116
- C: AUROC 0.6869, macro-F1 0.6574, MCC 0.3311

Notes: AUROC is measured on 1,200 never-seen-genus genomes and is used for epoch and variant choice. The sealed holdout is not used. Epoch times are about 30 min for A, shorter for B and C.
