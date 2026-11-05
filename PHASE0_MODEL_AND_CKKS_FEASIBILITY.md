# HelixGuard Phase 0 — encoder, CKKS and evidence feasibility

VERIFIED — Date: 6 November 2026, Asia/Calcutta. Public text configuration/tokenizer/source metadata was read in memory. No pretrained weights were fetched, remote model code executed, model instantiated, embeddings generated, or cryptographic keys created. This is a feasibility audit, not a benchmark.

## DNABERT-S identity and architecture

VERIFIED — [Hugging Face API](https://huggingface.co/api/models/zhihan1996/DNABERT-S) resolves `zhihan1996/DNABERT-S` to revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`, with Apache-2.0 metadata. Pin model, tokenizer and custom code to that same revision after approval. Listed weights are `pytorch_model.bin`; no safetensors entry was listed at inspection. Weight checksum and actual tensor census remain UNRESOLVED because weights were not read.

VERIFIED — [Pinned config](https://huggingface.co/zhihan1996/DNABERT-S/blob/00e47f96cdea35e4b6f5df89e5419cbe47d490c6/config.json): custom BertModel, 12 layers, 12 attention heads, hidden size 768, intermediate size 3,072, vocabulary 4,096, float32, recorded transformers version 4.28.0. `_name_or_path` references DNABERT-2-117M. [Pinned architecture](https://huggingface.co/zhihan1996/DNABERT-S/blob/00e47f96cdea35e4b6f5df89e5419cbe47d490c6/bert_layers.py) uses ALiBi attention biases, gated GELU MLPs and no learned positional embeddings.

INFERRED — Default BertModel parameter count from the inspected layer shapes is approximately **117.1 million**, specifically 117,068,544 if the default pooler is included: embeddings 3,148,800 + 12 × 9,444,096 + pooler 590,592. This is a static architectural calculation, not a verified count of checkpoint tensors. A later permitted `sum(p.numel() ...)` must confirm the actual loaded encoder; avoid confusing the contrastive training projection dimension 128 with the 768-dimensional exported hidden state.

VERIFIED — The [official README](https://github.com/MAGICS-LAB/DNABERT_S/blob/main/README.md) describes species-aware DNA embeddings based on DNABERT-2 and demonstrates 768-dimensional mean-pooled output. INFERRED — Species-oriented representation can learn taxonomic/source confounding rather than pathogenic capacity; held-out groups and a k-mer baseline are essential.

## Context and tokenizer: no single verified universal maximum

| Status | Source | Finding |
|---|---|---|
| VERIFIED | Pinned config above | `max_position_embeddings=512`, `alibi_starting_size=512`; these values alone do not establish a hard runtime ceiling. |
| VERIFIED | [Pinned tokenizer config](https://huggingface.co/zhihan1996/DNABERT-S/blob/00e47f96cdea35e4b6f5df89e5419cbe47d490c6/tokenizer_config.json) | `model_max_length=1000000000000000019884624838656`, a practical no-limit sentinel rather than a usable length guarantee. |
| VERIFIED | Pinned architecture, BertEncoder.forward | ALiBi tensor rebuilds when sequence length exceeds its current allocation. BertModel.forward creates full-size zero token-type IDs. A buffer of length 512 inside BertEmbeddings is therefore not by itself a public BertModel.forward limit. |
| VERIFIED | Official README training example | Uses max_length=2,000; describes ~0.2 tokens/base as a heuristic. It does not benchmark this laptop or prove an arbitrary maximum. |
| UNRESOLVED | Actual usable token limit | Must be measured with the pinned loader, tokenizer, masks, attention backend, dtype and batch size. No finite global maximum or guaranteed long-context biological accuracy was verified. |

VERIFIED — [Pinned tokenizer.json](https://huggingface.co/zhihan1996/DNABERT-S/blob/00e47f96cdea35e4b6f5df89e5419cbe47d490c6/tokenizer.json), 168,203 bytes, SHA-256 `667f5a0e6e9630f7052b004784dda7c7aeba395cc4ca3c01b11b02e6aa29d7b1`: BPE with 4,096 entries, whitespace pre-tokenization, no normalizer, `[CLS] sequence [SEP]` post-processing. Non-special vocabulary characters are uppercase A/C/G/T only. This is variable-length subword tokenization, not a fixed k-mer or fixed bases/token ratio.

VERIFIED — Special IDs in that tokenizer are UNK=0, CLS=1, SEP=2, PAD=3, MASK=4. The model config instead says pad_token_id=0. RECOMMENDATION — Treat this as an explicit compatibility check: use tokenizer-derived attention masks, distinguish padding from unknown bases, record special-token pooling policy, and compare padded-batch with individual inference. Do not silently assume config padding is correct.

INFERRED — Lowercase, N, other ambiguity codes and U lack ordinary vocabulary coverage and may become unknown tokens without explicit preprocessing; exact runtime token outputs are UNRESOLVED. RECOMMENDATION — Uppercase DNA explicitly, measure ambiguity fraction, reject invalid characters and preserve coordinates. Predeclare handling of N-runs (split/skip/report) without joining biological regions; no silent RNA U-to-T conversion or RNA-compatibility claim.

## Candidate comparison

| Status | Candidate | Verified properties and limits | Assessment |
|---|---|---|---|
| RECOMMENDATION | DNABERT-S, pinned above | 768-dimensional output; BPE/ACGT; Apache-2.0 metadata; ~117M parameters inferred; ALiBi and conflicting length indicators described above. | First candidate per controlling prompt; start with total length <=512 tokens, including specials, and batch 1. This is a project policy, not the verified model ceiling. |
| VERIFIED / INFERRED | [NT-v2-50m-multi-species](https://huggingface.co/InstaDeepAI/nucleotide-transformer-v2-50m-multi-species) | [API](https://huggingface.co/api/models/InstaDeepAI/nucleotide-transformer-v2-50m-multi-species): revision `81b29e5786726d891dbf929404ef20adca5b36f1`, 55,905,164 listed safetensors parameters; [config](https://huggingface.co/InstaDeepAI/nucleotide-transformer-v2-50m-multi-species/blob/81b29e5786726d891dbf929404ef20adca5b36f1/config.json): hidden 512, 12 layers, 16 heads, max positions 2,050; tokenizer config limit 2,048. Card describes non-overlapping 6-mers with single-base fallback and CC BY-NC-SA 4.0. | Smaller fallback candidate; <=512-token smoke first, then measured longer contexts. Different tokenization/dimension/licensing require a new feature schema and recomputation. Runtime compatibility/alphabet edge cases remain untested. |

RECOMMENDATION — Do not spend the deadline benchmarking many foundation models. If DNABERT-S cannot pass a time-boxed smoke test, document the failure and request a scoped fallback decision. Do not remove the required pretrained DNA encoder silently or train one from scratch.

VERIFIED — The NT-v2 card also describes 1,000-token pretraining sequences, whereas its current tokenizer configuration declares 2,048 and model configuration declares 2,050 positions. These are different quantities; the larger configuration values do not establish validated performance beyond its documented training length. Its card vocabulary description (4,105) also differs from the inspected model config (4,107). UNRESOLVED — The exact tokenizer/model compatibility and usable context require a pinned smoke test if this fallback is considered. [Model card](https://huggingface.co/InstaDeepAI/nucleotide-transformer-v2-50m-multi-species).

## Runtime and GPU feasibility

VERIFIED — [Official requirements](https://github.com/MAGICS-LAB/DNABERT_S/blob/main/requirements.txt) pin transformers==4.27 and include torch, einops and many training/evaluation extras; README suggests Python 3.9 and removing Triton for non-A100 GPUs. The model config records transformers 4.28.0. Current active Python 3.13.15 has none of torch/transformers/tokenizers/numpy installed (local audit).

VERIFIED — Custom source imports torch, einops and Transformers BERT internals, attempts local flash_attn_triton, and provides explicit PyTorch attention fallback on ImportError. [PyTorch's Blackwell release note](https://pytorch.org/blog/pytorch-2-7/) documents Blackwell support with CUDA 12.8-era builds. UNRESOLVED — A tested combination of current Python, Blackwell-enabled torch and this older custom Transformers API is not established. GPU presence does not establish framework/kernel compatibility. Do not blindly install the old training requirements or assume every Triton failure is an ImportError.

RECOMMENDATION — In a later approved isolated environment, prefer a supported Python 3.11/3.12 candidate and a verified Blackwell-enabled torch build; review/pin custom source before trusting it. Use a minimal inference dependency set and the documented fallback first. Select exact versions through smoke testing, then lock them. No environment was created now.

INFERRED — 117.1M weights need roughly 0.47 GB float32 or 0.23 GB float16/bfloat16, excluding framework/temporary allocations. A single float32 attention matrix at batch 1, 12 heads, L=512 is ~12 MiB; at L=2,000 it is ~183 MiB, and multiple matrices/bias/workspaces coexist. Frozen inference at batch 1–4, L<=512 plausibly fits 16 GB, with an engineering budget of roughly 1–4 GiB to be measured; it is not a peak-memory result. Arbitrary long windows remain quadratic in the fallback backend. No fine-tuning memory feasibility is claimed.

RECOMMENDATION — After approval, smoke-test short ACGT, ambiguity/lowercase/invalid input, mixed-length batches, padding mask, deterministic repeated runs, finite 768-vector output, backend/dtype, 512 and cautiously longer token counts, GPU peak allocated/reserved memory and throughput. Use `eval()` and inference/no-grad mode. Stop expansion on loader/kernel/OOM/unknown-token problems. No model smoke test was permitted or run in Phase 0.

## Deterministic windowing, caches and deadline

RECOMMENDATION — Split at contig boundaries and preserve accession.version, contig and 0-based half-open coordinates. Fit each window to an explicit token budget (initially 510 payload tokens + two specials), splitting by tokenizer offsets rather than silently truncating. Fix stride, ambiguous-base policy, reverse-complement policy, short-tail behavior and special-token mask. Pool valid nucleotide tokens, then length-weight record vectors; compare simple mean versus length weighting using validation only. Never concatenate unrelated contigs or infer local biological mechanisms from global mean pooling.

RECOMMENDATION — For deadline control, a label-independent deterministic cap of 64 evenly spaced windows per genome is a candidate **sampled-genome** experiment, not complete genome coverage. Measure coverage and preserve a coordinate map. Compare a small full-window subset if affordable; do not claim all virulence regions were examined. Fix this policy before evaluating the test subset.

INFERRED — At an illustrative 2.5 kb/window, a 5 Mb genome has ~2,000 non-overlapping windows; 1,000 full genomes would require ~2M windows. A 64-window cap gives 64,000. At unmeasured 5/20/100 windows per second these represent ~3.56h/0.89h/0.18h versus ~111h/28h/5.6h for full coverage, excluding overhead. Throughput must be measured on this **laptop** before budgeting. Under low token compression 510 payload tokens can cover far less than 2.5 kb.

INFERRED — Float32 768-vectors require 3,072 bytes/window: 64,000 windows ~197 MB; 2M ~6.14 GB, before coordinates/formats. Per-record vectors for 1,000 records ~3.1 MB. RECOMMENDATION — Cache per record/shard with atomic completion, input/config hashes and errors. Cache identity includes sequence hash, model/code/tokenizer revision, dtype/backend, window/strand/pooling policy. Train a regularized linear/logistic head and k-mer baseline on development only; cache reuse is valid only when these feature settings remain identical.

RECOMMENDATION — Frozen embeddings + linear head are plausible within 10–11 November only for a capped cohort with measured throughput and a working environment. Biological performance is entirely UNRESOLVED. Cut fine-tuning, complex pooling and secondary domains first.

## Smallest CKKS scoring route

VERIFIED — [TenSEAL README](https://github.com/OpenMined/TenSEAL/blob/main/README.md) documents CKKS real vectors, encrypted/plain arithmetic, dot products and serialization over Microsoft SEAL; Apache-2.0. [PyPI API](https://pypi.org/pypi/tenseal/json) at inspection lists 0.3.18, Python >=3.11, and `tenseal-0.3.18-cp313-cp313-win_amd64.whl` (also 3.11/3.12 Windows wheels). Wheel availability is not an installed/tested runtime result. The checked local interpreter has no TenSEAL.

RECOMMENDATION — Use one packed encrypted record vector and a plaintext server-held linear head: `Enc(z)` -> encrypted/plain dot(w) -> add plaintext b -> `Enc(score)`. Keep calibration/sigmoid/review thresholds client-side after decryption. If standardizing features, fold the fixed training scaler into w,b, or version an equivalent client transform. Transformer inference is local plaintext; plaintext production head scoring is prohibited. Plaintext scoring remains isolated to training/evaluation and cryptographic fidelity benchmarks.

VERIFIED — [SEAL's CKKS example](https://github.com/microsoft/SEAL/blob/main/native/examples/5_ckks_basics.cpp) and TenSEAL README provide a reference with polynomial degree 8,192, coefficient bits [60,40,40,60] and scale 2^40. SEAL documents a 218-bit maximum at that degree in its example; the example chain totals 200 bits. INFERRED — N/2=4,096 slots accommodate 768 values with padding; a shallow linear circuit is a favorable candidate. These are **documented candidates for later validation, not selected production parameters or a security certification**. No keys/context were generated and no benchmark tolerance was met.

RECOMMENDATION — Client creates/retains secret context and encryption keys; serialize only public/evaluation context with explicit `save_secret_key=False`, including Galois rotation material as required. [TenSEAL context API](https://github.com/OpenMined/TenSEAL/blob/main/tenseal/enc_context.py) exposes serialization and public-context operations. On the server independently verify absence of secret key, dimension, parameter ID and head/feature version; deserialize ciphertext with public context, return only encrypted score. Never log embeddings, secret keys or decrypted outputs. Prototype two processes; a same-process mock alone does not establish the remote boundary.

RECOMMENDATION — Later benchmarks: fresh-key repetitions on actual embedding/head ranges; maximum/mean absolute error and RMSE; class/review agreement, especially near thresholds; context/ciphertext sizes, keygen/encrypt/evaluate/decrypt timings and RAM; malformed payload, context/dimension/version mismatch, server inability to decrypt. A provisional validation target is max logit error <=1e-4 with review for threshold margins within measured numerical error; preregister and justify against actual calibration before test use. Do not tune tolerance to test outcomes.

VERIFIED — The master section 5 scopes privacy to honest-but-curious classifier-head input protection. Metadata/timing/payload size, server-held weights, training data, client security and malicious-server correctness remain outside that guarantee. INFERRED — Evidence queries can independently reveal record identity; keep evidence lookup client-side/local or disclose this separate boundary. TLS/authentication and version checks are still required later; CKKS provides no service authentication or proof of correct scoring.

UNRESOLVED — Actual installation/API compatibility, CKKS numerical range/scale, serialization interoperability, latency/memory and a deployed remote scorer are not tested. No fully encrypted Transformer, hidden server weights, production security or end-to-end genomic privacy claim is supported.

## Evidence and honest verifier decision

VERIFIED — The audited PF2 metadata contains phenotype/accession/taxonomy fields, **not gene coordinates, operon membership, curated mechanism roles or hierarchical biological evidence**. [NCBI genome packages](https://www.ncbi.nlm.nih.gov/datasets/docs/v2/how-tos/genomes/download-genome/) can include GFF3 when annotation is available, but generic annotation alone is not experimental virulence evidence.

VERIFIED — [VFDB download documentation](https://www.mgc.ac.cn/VFs/download.htm) distinguishes experimentally verified representative core factors from the full known/predicted set. Neither a match nor absence creates a pathogenic-capacity label. Resource terms, a frozen release, mapping quality and target-assembly coordinates still need review; no VFDB database was acquired.

VERIFIED — A concrete candidate biological relationship exists: [Klein, Fahlen and Jones, Infect Immun 68:3368–3376 (2000)](https://pmc.ncbi.nlm.nih.gov/articles/PMC97603/), DOI 10.1128/iai.68.6.3368-3376.2000, experimentally investigates the prg/org invasion operon within Salmonella Typhimurium SPI-1. It supports scoped gene roles and operon relationships; it does not supply an approved HelixGuard rule or universal virulence requirement.

RECOMMENDATION — First candidate only: assembly -> SPI-1 region -> supported prg/org operon -> coordinate/provenance-linked gene assertions, with taxon-specific required/supportive roles adjudicated from primary evidence. Do not encode a gene checklist, arbitrary maximum distance, AB5 stoichiometry or whole-organism verdict from this preliminary reading. Require a real accession-matched annotated bundle and human biological review before approving any rule pack.

INFERRED — A finite, fixed-depth region/operon/gene hierarchy can be validated with ordinary rules/FSM plus coordinate checks; encoding it as nested events does not demonstrate a need for a PDA. Expression/functional assembly is not established by gene presence. There is currently **no evidence of stack necessity or PDA benefit**.

RECOMMENDATION — Ship a typed flat-rule/FSM evidence verifier first, with `INCOMPLETE`, `CONFLICT`, `UNSUPPORTED`, `VIOLATION` and qualified formal-completeness statuses. Missing annotations mean unknown/review, not biological negative. Only attempt a PDA after genuine biological scope nesting, membership/provenance, and useful stack behavior are demonstrated on real bundles; compare flat/FSM/full/stack-disabled variants if attempted. Keep neural score, evidence status, cryptographic receipt and disposition separate. No rule pack is approved in Phase 0.
