# Capstone model size and runtime explanation

## Is the model small?

The pretrained DNABERT-S encoder is not tiny: it has **117,068,544 parameters**.
Its active PyTorch weight file is **468,320,053 bytes (446.6 MiB)**. However,
those 117 million parameters were frozen and were never updated during capstone
training.

Only the downstream heads were trained:

| Component | Trainable coefficients | Artifact size |
|---|---:|---:|
| DNABERT-S logistic head | 768 weights + 1 bias = 769 | 3,204 bytes |
| Canonical 6-mer logistic head | 2,080 weights + 1 bias = 2,081 | 8,452 bytes |

So the system uses a large pretrained encoder, but the capstone optimization
problem is a small linear-classifier problem.

## Is the dataset small?

The included cohort has 933 bacterial assemblies and approximately
3,588,699,652 assembled bases. Its compressed FASTA archives total about
1.06 GB (0.985 GiB). This is a reasonable capstone dataset and enough for a
linear baseline, but it is small for training or fine-tuning a 117M-parameter
sequence transformer from scratch.

The encoder did not read every base. It sampled 16 deterministic windows per
assembly:

- development: 745 × 16 = 11,920 windows;
- test: 188 × 16 = 3,008 windows;
- total: 14,928 windows;
- maximum encoded tokens across all windows: 7,643,136.

That sampling design is why feature extraction is tractable, but it is also a
scientific limitation: a sampled window representation can miss signals outside
the selected regions.

## Why did the run finish quickly?

1. **No transformer fine-tuning.** DNABERT-S ran only forward inference.
2. **Window sampling.** Sixteen windows were encoded per assembly rather than
   every possible window across 3.59 billion bases.
3. **A fast GPU.** Extraction ran on an NVIDIA RTX 5080 Laptop GPU with 16 GB VRAM.
4. **Small cached matrices.** The final DNABERT matrices are only about 2.29 MB
   for development and 0.58 MB for test. The 6-mer matrices are about 6.20 MB
   and 1.56 MB.
5. **Tiny optimization task.** Logistic training used 554 rows and either 768
   or 2,080 columns. Even 1,200 Adam iterations across five L2 choices is small
   compared with transformer training.
6. **Evaluation is arithmetic, not training.** Validation/test scoring, metrics,
   bootstrapping, hashing and sealing operate on small cached arrays and JSON
   receipts.
7. **Parallel/resumable preparation.** Downloads used concurrent workers, and
   features were cached per accession.

The speed therefore does not mean a fake run occurred. It means this is a
**frozen-encoder transfer-learning experiment**, not end-to-end DNABERT training.
The receipt hashes, feature sizes, trained weights, predictions and one-time
evaluation artifacts provide reproducibility evidence.

## Viva wording

“DNABERT-S has about 117 million frozen parameters, but we trained only a
769-parameter logistic head. We encoded 16 deterministic windows per assembly
on an RTX 5080 and cached the resulting 768-dimensional vectors. Therefore the
expensive transformer step was inference, while classifier training was a very
small convex-like optimization problem. The fast runtime is expected, but the
window sampling and 933-assembly cohort limit generalization.”

