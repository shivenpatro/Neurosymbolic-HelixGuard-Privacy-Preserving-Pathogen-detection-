# Phase 2 environment report — installed stack; stopped at model integrity

VERIFIED — 6 November 2026, Asia/Calcutta. Phase 2 is **incomplete**. The owner explicitly authorized side-by-side Python 3.11 and continuation of Phase 2. Runtime installation and CUDA validation passed; DNABERT-S weights failed integrity verification, so model execution and benchmarks did not run.

## Python installation and preservation

VERIFIED — Python.org identifies 3.11.9 as the last 3.11 release with Windows binary installers; later security releases are source-only. The official x64 installer was downloaded from https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe. Its published SHA-256 was extracted from the official .sigstore message digest and cross-checked with that bundle's log body; this is a checksum comparison, not a claim of independently verifying the entire Sigstore transparency proof.

VERIFIED — Expected and observed installer SHA-256: `5ee42c4eee1e6b4464bb23722f90b45303f79442df63083f05322f1785f5fdde`; size 26,216,840 bytes. Windows Authenticode was Valid, signer Python Software Foundation. Installation returned 0 with InstallAllUsers=0, PrependPath=0, AppendPath=0, AssociateFiles=0, Include_launcher=0 and Shortcuts=0. PATH/PATHEXT (user and machine), checked file associations and Python313 executable SHA-256 remained unchanged. Receipts: python311_installer_provenance.json and python311_installation.json.

VERIFIED — New interpreter: `C:/Users/shiven/AppData/Local/Programs/Python/Python311/python.exe`, Python 3.11.9, x64. `py -3.11 --version` returned 0 and Python 3.11.9 in the unrestricted user-registry execution context. Earlier sandboxed launcher commands returned 112, although the same command outside that restricted context succeeded. INFERRED — This was a sandbox registry-visibility restriction, not a failed installation. An early venv command issued before checking that failure also returned 112 and created nothing; the successfully verified interpreter was then used to create .venv.

VERIFIED — Virtual environment: `D:/complete CSE/projects/capstone-final/.venv`; Python executable under .venv/Scripts; base prefix points to Python311; include-system-site-packages is false. Git ignore checks pass. Existing Python 3.13.15 was not replaced and no global inference packages were installed. Pip/build-tool upgrades were confined to .venv.

UNRESOLVED — 3.11.9 does not include subsequent source-only 3.11 security updates. It was selected to meet the explicit official Windows installer constraint; no newer runtime or source build was substituted.

## Verified inference environment

| Component | Installed version |
|---|---|
| PyTorch | 2.14.1+cu132 |
| CUDA runtime bundled with PyTorch | 13.2 |
| Transformers | 4.28.1 |
| tokenizers | 0.13.3 |
| NumPy | 1.26.4 |
| einops | 0.8.1 |
| huggingface-hub | 0.25.2 |
| pip / setuptools / wheel | 26.3 / 84.2.1 / 0.48.0 |

VERIFIED — Official stable wheel index: https://download.pytorch.org/whl/cu132. Selected CPython 3.11 Windows x64 torch wheel SHA-256 `fe2730eb5199a680d389045d1871762a1a296c48457869c3788574272e3b21c6`; pip's actual archive hash matches. No nightly, source compilation, torchvision, torchaudio, Triton, PEFT, training/evaluation framework, frontend or CKKS package was installed. The minimum direct inference pins and required transitives form 27 packages including build tooling.

VERIFIED — requirements-inference.lock.txt pins all 27 installed packages and exact wheel SHA-256 values; package_versions.json records their source URLs. Two official-index runtime wheels (Jinja2/MarkupSafe) had empty archive hash fields in pip's report. Their same wheel URLs were read, compared against official PyPI digests, and all 40 installed wheel files excluding rewritten RECORD files matched; no packages were reinstalled. `pip check` returned 0, “No broken requirements found.”

VERIFIED — Actual GPU: NVIDIA GeForce RTX 5080 Laptop GPU; compute capability [12,0]. Compiled wheel architectures include sm_120. CUDA availability and an actual CUDA matrix multiplication/synchronization passed. PyTorch reports 17,066,360,832 bytes usable device memory. See cuda_stack_verification.json. This establishes basic CUDA execution, not model inference throughput. No system CUDA toolkit was installed or inferred from nvidia-smi.

## Model source, hashes and exact blocker

VERIFIED — Model `zhihan1996/DNABERT-S`, pinned revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`. Custom imports, top-level statements/call targets and the embedding, masking, ALiBi and forward paths were reviewed before allowing any custom-code execution. MODEL_SOURCE_REVIEW.md and model_source_review_receipt.json record that review. No custom model code has actually executed.

VERIFIED — Nine config/tokenizer/source/README files matched upstream Git blob identities, with SHA-256 recorded for every file. The pinned weights did not match:

| Check | Upstream expectation | Observed file |
|---|---|---|
| Bytes | 468,320,053 | 384,811,184 |
| SHA-256 | `f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f` | `44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de` |

VERIFIED — Downloader exited 1 at the LFS SHA-256 assertion. A read-only metadata recheck confirmed the same pinned upstream size/hash. No expected hash was changed, no weight retry/substitution occurred, and the rejected file remains only in ignored .model_cache for inspection. model_revision.json explicitly sets all_upstream_hashes_verified=false and model_loaded=false.

INFERRED — The received weights are truncated because the byte count is shorter. UNRESOLVED — The transport/CDN reason for the shortened response is unknown. No model loader was run, so model-load compatibility itself is untested.

VERIFIED — dnabert_s_smoke.py and run_activated_smoke.ps1 are prepared only. They enforce CUDA, frozen/eval/inference mode, masked pooling, 512 total-token cap, synthetic fixtures, PAD tests, repeated/padded-batch comparisons and batch sizes 1/2. They were not executed after the integrity failure. Actual parameter count, 768-output confirmation, raw tokenizer runtime behavior, PAD compatibility, model memory/latency/throughput and activated-environment rerun remain NOT_RUN/null. The static config hidden size 768 is not substituted for an observed output.

## Failures and warnings retained

VERIFIED — Exact core commands, exit codes/stdout/stderr are in phase2_resume_commands.jsonl; reconnaissance/acquisition scripts are in phase2_resume_recon_commands.json. Prior Phase 2 stop diagnostics and command log remain as historical evidence.

- VERIFIED — Sandboxed launcher verification/version/early venv calls: underlying exit 112; unrestricted same-interpreter verification/version and venv creation: exit 0.
- VERIFIED — First CUDA verification: exit 1 due to the report helper reading a UTF-8 pip JSON with the Windows default encoding. Imports and CUDA operation had already passed; explicit UTF-8 report reading corrected only the harness. Rerun exited 0 with unchanged packages.
- VERIFIED — Two lock-report helper attempts: exit 1 on absent archive hash fields. Inspection found two empty upstream report entries; supplemental exact-wheel verification resolved the report gap. Final lock creation exited 0; packages were unchanged.
- VERIFIED — Initial Transformers import printed an empty cache migration notice. Subsequent checks set Hugging Face cache paths under ignored repository directories; no pretrained data were fetched by that import.
- VERIFIED — Weight download: exit 1, real unresolved integrity blocker. No model smoke run, hidden CPU fallback, alternate model, reinstallation or silent hash acceptance followed it.

## Repository and next step

VERIFIED — Baseline commit remains `d8b35ebe24106f244c2f3f41cf30a9f8e385886f`; no additional commit/push or remote change. Protected Phase 0/1 reports, metadata and cohort remain unchanged; PROJECT_STATE.md is append-only. .gitignore remains exactly as committed. Previous LF/CRLF checkout warnings remain a limitation; current protected bytes match.

RECOMMENDATION — Stop here. The exact next action requires owner direction to investigate/reacquire only the failed pinned weight artifact, verify the unchanged upstream size/SHA-256, then resume Phase 2 model tests. Do not run the prepared smoke script against the rejected file or begin Phase 3. No bacterial FASTA, real-record embeddings, training, keys, application or PDA work occurred.
