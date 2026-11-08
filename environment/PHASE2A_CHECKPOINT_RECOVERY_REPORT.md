# HelixGuard Phase 2A checkpoint recovery report

VERIFIED — **Phase 2A PASS. Phase 2 remains incomplete.** Only the one pinned weight file was reacquired and verified. No model loading, custom-code execution, DNA inference or benchmark ran. Explicit Phase 2B approval is required to continue.

## Artifact and upstream integrity

- Model: zhihan1996/DNABERT-S
- Revision: 00e47f96cdea35e4b6f5df89e5419cbe47d490c6
- File: pytorch_model.bin
- Expected and observed final size: **468,320,053 bytes**
- Expected and observed final SHA-256: **f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f**
- Pinned metadata: https://huggingface.co/api/models/zhihan1996/DNABERT-S/revision/00e47f96cdea35e4b6f5df89e5419cbe47d490c6?blobs=true
- Pinned weight URL: https://huggingface.co/zhihan1996/DNABERT-S/resolve/00e47f96cdea35e4b6f5df89e5419cbe47d490c6/pytorch_model.bin

VERIFIED — Metadata matched the exact revision, LFS size and SHA-256 during preflight, immediately before transfer and after whole-file verification before promotion. The expected digest was never changed. Selected upstream file metadata and raw API-response SHA-256 values are in recovery_download_report.json.

## HTTP and sequential range recovery

VERIFIED — Both HEAD requests followed HTTPS redirects to us.aws.cdn.hf.co: HTTP 200, Content-Length 468320053, Accept-Ranges bytes, ETag "2148a698b7f4d34759bb80675dc934b1be30a04c92675f2099936ee1efba1a7a", no Content-Encoding. The CDN ETag was checked for object consistency; the LFS SHA-256 was independently required for whole-file integrity. Signed CDN query parameters and credentials were never printed or persisted.

VERIFIED — Sequential 8 MiB (8,388,608-byte) chunks; 56 completed chunks and 56 range requests. Every accepted response was HTTP 206 with exact Content-Range start/end/total, Content-Length, returned count and consistent ETag. Every chunk has offsets, sizes, SHA-256, attempts and timing in JSON. Chunk hashes were checked again locally before promotion and against the final file during final acceptance.

VERIFIED — 0 retries, 0 failed range attempts. Policy allows an initial attempt plus at most four retries per chunk with bounded 1/2/4/8-second backoff. HTTP 200 is never accepted for a range. Failed or interrupted temporary files cannot be promoted. A fresh exclusive temporary file is used per invocation; partial bytes are not reused.

VERIFIED — Transfer duration **308.855 seconds**; throughput **1.446 MiB/s** (1516311 bytes/s). Timing includes range validation, receipt writes and local flush overhead; it excludes initial preflight and final whole-file/upstream/promotion checks.

## Rejected original and atomic promotion

VERIFIED — Rejected original preserved without byte changes:
- Path: D:\complete CSE\projects\capstone-final\.model_cache\DNABERT-S\00e47f96cdea35e4b6f5df89e5419cbe47d490c6\pytorch_model.rejected-sha256-44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de.bin
- Bytes: 384,811,184
- SHA-256: 44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de

VERIFIED — New download temporary path: D:\complete CSE\projects\capstone-final\.model_cache\DNABERT-S\00e47f96cdea35e4b6f5df89e5419cbe47d490c6\pytorch_model.phase2a-20261105T225953Z-1e50f80943.partial. The temporary file passed exact whole-file size and SHA-256, local chunk revalidation and a repeated upstream metadata check before promotion. Only then was the rejected original renamed to its explicit rejected-artifact name and the verified temporary file atomically promoted on the same volume.

VERIFIED — Promoted path: D:\complete CSE\projects\capstone-final\.model_cache\DNABERT-S\00e47f96cdea35e4b6f5df89e5419cbe47d490c6\pytorch_model.bin. Its exact size and SHA-256 were checked after promotion and independently rechecked during final acceptance. No rejected bytes were reused, loaded, executed or deleted.

## Exact commands and acceptance

- "D:\complete CSE\projects\capstone-final\.venv\Scripts\python.exe" -B "D:\complete CSE\projects\capstone-final\environment\recover_pinned_model_weights.py" --preflight — exit 0.
- "D:\complete CSE\projects\capstone-final\.venv\Scripts\python.exe" -B "D:\complete CSE\projects\capstone-final\environment\recover_pinned_model_weights.py" --recover — exit 0.
- "D:\complete CSE\projects\capstone-final\.venv\Scripts\python.exe" -B "D:\complete CSE\projects\capstone-final\environment\finalize_phase2a_recovery.py" — exit 0.

VERIFIED — Primary commands, numerical exit codes, timestamps and durations, plus all read-only Git validation commands/stdout/stderr/exits, are in recovery_download_report.json. An AST parse check passed before preflight. A preparatory in-memory tool expression had a JavaScript syntax error; it executed no shell command and changed no files. The actual preflight and transfer each exited 0.

VERIFIED — Python 3.11.9 runtime and isolation, all 27 installed package versions, dependency lock, package receipt and CUDA receipt unchanged. Model sources, tokenizer/config files, previous reports, metadata and manifests are byte-identical. The old downloader and smoke script were not modified or executed. Only the authorized model_revision.json was updated and PROJECT_STATE.md appended.

VERIFIED — Baseline d8b35ebe24106f244c2f3f41cf30a9f8e385886f, branch main, exact trailing-hyphen private remote, one commit and empty index preserved. Read-only remote-ref checks returned exit 0 with no refs. No commit or push. Project/cache scans found no genome or embedding artifacts; third-party .venv and .git internals are excluded from that scan.

## Stop and remaining uncertainty

VERIFIED — No model loading, custom-code execution, DNA inference, benchmark, genome acquisition, embedding generation, training, CKKS keys, application/PDA implementation or Phase 3 work occurred. Previous smoke/benchmark NOT_RUN records remain unchanged historical evidence. model_revision.json explicitly records model_loaded=false and remote_model_code_executed=false.

UNRESOLVED — The transport/CDN cause of the earlier full-download truncation was not established. Successful ranged recovery does not prove that cause. Verified bytes do not establish model-runtime compatibility, PAD behavior, 768-dimensional output or inference performance.

NEXT — **STOP and wait for owner review and explicit Phase 2B authorization.** Phase 2 is incomplete; Phase 2B and Phase 3 are not started.
