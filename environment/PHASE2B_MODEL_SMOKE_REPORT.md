# HelixGuard Phase 2B model loading and synthetic CUDA smoke report

VERIFIED — **Phase 2B PASS. STOP awaiting owner review.** Exact local verified DNABERT-S weights loaded successfully, synthetic CUDA encoder tests passed, and the activated-venv reproduction passed. This completes the Phase 2 environment/model synthetic validation work; Phase 3 is not authorized or started. No biological performance claim follows from these tests.

## Provenance, integrity and execution boundary

- Model: zhihan1996/DNABERT-S.
- Revision: 00e47f96cdea35e4b6f5df89e5419cbe47d490c6.
- Exact final checkpoint: D:\complete CSE\projects\capstone-final\.model_cache\DNABERT-S\00e47f96cdea35e4b6f5df89e5419cbe47d490c6\pytorch_model.bin.
- Size: 468,320,053 bytes.
- SHA-256: f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f.
- Rejected partial remains separate at D:\complete CSE\projects\capstone-final\.model_cache\DNABERT-S\00e47f96cdea35e4b6f5df89e5419cbe47d490c6\pytorch_model.rejected-sha256-44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de.bin, unchanged 384,811,184 bytes / SHA-256 44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de.

VERIFIED — All ten downloaded model/source/tokenizer/config/README files passed recorded size/hash verification before any model import. Source-review revision and eight reviewed file hashes matched the pinned cache. Final checks repeated all model hashes and verified the rejected file remained separate. No model, tokenizer, source, config or checkpoint byte was changed.

VERIFIED — Both runs used local_files_only=True and repository-local HF caches with HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1. A process audit hook rejected network connects/DNS resolution; both network-attempt lists are empty. At custom-source execution, cached module hashes were checked against the reviewed originals. All four custom source filenames/hashes were observed; the only checkpoint path opened by the loader was the valid final pytorch_model.bin. Transformers generated local cache copies of those verified source files; no source was downloaded.

## Actual loading, architecture and warnings

VERIFIED — Both loading_info results: missing_keys=[], unexpected_keys=[], mismatched_keys=[], error_msgs=[]. There were no missing pretrained encoder parameters and no unexplained initialized parameters. Actual loaded parameter count: **117,068,544**. Observed module stack: **12 layers**, **12 attention heads in every layer**, embedding weight shape [4096, 768]. These counts came from loaded parameters/module attributes, not a static estimate.

VERIFIED — Every parameter was frozen and on cuda:0; model evaluation and torch.inference_mode() were confirmed. Dtype torch.float32; GPU NVIDIA GeForce RTX 5080 Laptop GPU, compute capability [12, 0]. Attention backend was the reviewed upstream ordinary PyTorch CUDA path. No CPU inference, Triton install, alternate attention code or model/source patch was used.

VERIFIED — Python warning:
- Unable to import Triton; defaulting MosaicBERT attention implementation to pytorch (this will reduce throughput when using this model).

VERIFIED — This warning was expected from the reviewed optional-Triton branch and selected the authorized PyTorch CUDA implementation. Transformers also emitted its generic recommendation to pass a revision explicitly when using custom code, once for configuration and once for model loading. Here the loader used the hash-verified local directory named by the exact pinned revision, offline mode and local_files_only=True; no floating branch was accessed. Full stderr and Transformers logs are retained for both runs in phase2b_validation.json; Python warnings are also in model_smoke_test.json.

## Synthetic fixtures and measured output

VERIFIED — Seed 20261106. The short fixture is a repeated synthetic 16-base A/C/G/T motif. The boundary fixture is a direct prefix of a deterministic random 4,096-base A/C/G/T string, selected to tokenize to exactly 512 total tokens. No real sequence source or proposed bacterial cohort was used. Fixture construction explicitly asserts nonempty A/C/G/T-only input; original strings are recorded in JSON.

| Fixture | Bases | Total tokens incl. specials | Pooled tokens | Observed hidden shape | Pooled shape |
|---|---:|---:|---:|---|---|
| short_synthetic | 64 | 19 | 17 | [1, 19, 768] | [1, 768] |
| bounded_synthetic | 2390 | 512 | 510 | [1, 512, 768] | [1, 768] |

VERIFIED — Finite-value assertions passed for actual hidden tensors and pooled embeddings. The padded batch had hidden shape [2,512,768] and pooled shape [2,768]. Thus 768 is an observed output dimension as well as an architecture value. Exactly 512 tokens was tested; no claim is made about longer model contexts.

## Padding, pooling, input validation and determinism

VERIFIED — Tokenizer PAD=3, model config PAD=0, and embedding padding_idx=0 were observed without upstream changes. Explicit tokenizer attention masks controlled which positions participated in attention. Mean pooling used attention_mask==1 AND special_tokens_mask==0, divided by the number of retained positions. It excluded padding and CLS/SEP.

- Repeated inference: maximum absolute difference 0 for both fixtures in both runs.
- Individual versus padded batch: maximum absolute difference 2.95042991638e-06; passed atol=1e-5, rtol=1e-5.
- Masked PAD substitution 3 to 0: maximum absolute embedding difference 0.0.
- Perturbing excluded padding/special hidden states to 1e6: pooled output stayed exactly equal.
- Uppercase versus wrapper-normalized lowercase: maximum absolute difference 0.0.
- Fixture embedding SHA-256 values matched across the two separate process runs: [True, True].

VERIFIED — The PAD-ID discrepancy was harmless in these frozen, explicitly masked synthetic tests. This does not establish behavior for missing masks, training, other inputs or untested lengths. The configuration was not changed to obtain a pass.

VERIFIED — Raw lowercase tokenization produces UNK tokens; the wrapper first uppercases valid DNA. Raw N, X and punctuation likewise produce UNK; the wrapper rejects those unsupported inputs before inference instead of accepting unknown bases. Empty input is rejected. The deterministic 4,096-base test tokenized to 882 total tokens and was rejected at the 512-token budget. truncation=False; no silent trimming or truncation. Exact raw tokenizer IDs/tokens, input strings, errors and wrapper outcomes are in JSON.

VERIFIED — Deterministic algorithms remained enabled, seed 20261106, CUBLAS_WORKSPACE_CONFIG=:4096:8, TF32 matmul/cuDNN disabled, cuDNN benchmark disabled. No deterministic-operation failure occurred and no setting or tolerance was relaxed.

## GPU memory and encoder benchmark

VERIFIED — PyTorch 2.14.1+cu132, bundled CUDA runtime 13.2, Python 3.11.9 and the existing 27-package lock. No dependency installation or change occurred.

VERIFIED — Before loading: allocated 0, reserved 0, device free 15,798,894,592 of 17,066,360,832 bytes. After model placement on CUDA: allocated 468,278,272 (446.58 MiB), reserved 513,802,240 (490.00 MiB), device free 15,236,857,856 bytes. Both runs recorded these same allocator figures. Device-free memory includes other GPU users/context overhead.

VERIFIED — Three warm-up calls and 20 measured repetitions per batch size per run. Synchronized wall-clock model forward plus masked pooling; tokenization, file access, model loading, input host/device transfer and external finite checks were outside the timer. Upstream forward can internally synchronize. These are actual DNABERT encoder measurements, not CUDA matrix timings.

| Run | Batch | Nonpad tokens incl. specials | Mean ms | Median ms | Tokens/s | Sequences/s | Peak allocated MiB | Peak reserved MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| direct | 1 | 512 | 18.845 | 17.879 | 27169.7 | 53.07 | 550.71 | 652.00 |
| direct | 2 | 531 | 29.119 | 29.161 | 18235.6 | 68.68 | 595.73 | 652.00 |
| activated | 1 | 512 | 20.774 | 20.552 | 24645.7 | 48.14 | 550.71 | 652.00 |
| activated | 2 | 531 | 30.655 | 29.968 | 17321.9 | 65.24 | 595.73 | 652.00 |

VERIFIED — Batch 1 used the 512-token fixture. Batch 2 combined the 19-token and 512-token fixtures, padded to [2,512], with 531 nonpadding tokens total. Throughput counts nonpadding tokens including specials; sequences/s describes these synthetic fixtures only. Batch compositions differ, so tokens/s is not a uniform-length scaling comparison. Raw repetition latencies are retained; ordinary timing variation between runs is visible. No genome/window acquisition-rate extrapolation or pathogen-prediction claim is made.

VERIFIED — Peak allocator values include the loaded model and live correctness-test tensors. They are process allocator peaks, not total physical VRAM usage or isolated theoretical model memory. Memory-before/after and benchmark scopes are recorded separately in gpu_benchmark.json.

## Harness changes, commands and deviations

VERIFIED — Only environment/dnabert_s_smoke.py was changed as executable test code. The old token-string reconstruction was replaced by direct A/C/G/T prefix construction and an explicit A/C/G/T-only assertion. Added complete pre-import integrity/rejected-file guards, execution/network audit evidence, warning capture, partial-failure receipts, actual architecture/device counts, GPU memory before/after load, raw timing repetitions and finite checks outside timed inference. Upstream sources, weights, tokenizer/config and dependency lock were not patched. Before/after harness hashes, original source and the complete unified diff are in phase2b_validation.json.

- .venv/Scripts/python.exe -B environment/dnabert_s_smoke.py — exit 0.
- pwsh -NoProfile -File environment/run_activated_smoke.ps1 — exit 0.

VERIFIED — Preflight and AST parse also returned exit 0; exact shell inputs are in phase2b_validation.json. Both model commands returned exit 0. The activated run used the existing run_activated_smoke.ps1, which activates .venv only in its child process and verifies the interpreter path. Direct-run JSON results and stdout/stderr were preserved before the activated run updated the required output files. No loading/inference command failed; the pre-run harness issues were fixed before execution.

VERIFIED — Required current outputs: model_smoke_test.json, gpu_benchmark.json, model_revision.json, this report, phase2b_validation.json and the append-only PROJECT_STATE.md checkpoint. Earlier reports remain historical and are superseded by this result/state checkpoint.

## Preservation and STOP

VERIFIED — Final checks: Python executable/base runtime, all 27 package versions, dependency lock, CUDA receipt, reviewed source receipt, checkpoint and small model-file hashes unchanged. Protected Phase 0/1 metadata/manifests/reports preserved. Baseline d8b35ebe24106f244c2f3f41cf30a9f8e385886f, main, exact private remote and empty index unchanged; one local commit remains, remote has no refs. No commit, push or remote mutation occurred. Rejected artifact preserved.

VERIFIED — No genome/embedding dataset was acquired or generated, no classifier was fit, no training/fine-tuning, pathogenicity prediction, CKKS key generation, application/PDA or viral/fungal work occurred. Only synthetic in-memory embeddings and their hashes were used for encoder tests.

NEXT — **STOP after Phase 2B and wait for explicit owner approval.** Phase 3/genome acquisition is not authorized. No inference/download job remains. Biological validity, real-data quality/leakage, classifier behavior, CKKS fidelity and application evidence remain later gates.
