# HelixGuard Phase 2 — runtime/CUDA passed; stopped at model integrity

VERIFIED — 6 November 2026, Asia/Calcutta. **Phase 2 is incomplete.** The explicit Python 3.11 prerequisite authorization was executed. Model-weight integrity failed, so execution stopped before model loading or synthetic DNA tests. No CPU/model substitution or automatic Phase 3 action occurred.

VERIFIED — Baseline commit is unchanged: `d8b35ebe24106f244c2f3f41cf30a9f8e385886f`. Branch main and exact origin `https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git` are retained. Nothing was pushed or newly committed.

## Completed work

- VERIFIED — Installed official Python 3.11.9 x64 for the current user alongside Python 3.13.15. It is the last 3.11 release with an official Windows installer. Installer SHA-256 matched Python.org's published Sigstore digest; Authenticode signer was valid Python Software Foundation.
- VERIFIED — Installation exit 0. User/machine PATH/PATHEXT, checked associations and Python313 executable hash remained unchanged. `py -3.11 --version` and exact executable verification passed in the user-registry context. Created ignored .venv using that interpreter.
- VERIFIED — Installed official stable PyTorch 2.14.1+cu132 and minimal pinned inference dependencies in .venv only. No nightly/source build or historical training extras. Exact 27-package wheel-hash lock and source reports saved.
- VERIFIED — CUDA support was measured: RTX 5080 Laptop GPU, capability 12.0, compiled sm_120, CUDA runtime 13.2, actual CUDA matrix operation PASS; `pip check` PASS.
- VERIFIED — Reviewed pinned DNABERT-S source before execution and verified nine source/config/tokenizer/README artifacts. Prepared synthetic-only smoke/retest scripts, but did not execute them.

## Exact unresolved blocker

VERIFIED — Model revision `00e47f96cdea35e4b6f5df89e5419cbe47d490c6`, file pytorch_model.bin:

| | Expected upstream LFS | Observed |
|---|---|---|
| Bytes | 468,320,053 | 384,811,184 |
| SHA-256 | `f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f` | `44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de` |

VERIFIED — Acquisition command returned exit 1 at the hash assertion. Read-only upstream metadata recheck agrees with the original expectation. The expected hash was not altered and the weights were not retried, replaced, accepted or executed. The invalid file is confined to ignored model cache. INFERRED — The transfer is truncated; its underlying network/CDN cause remains UNRESOLVED.

VERIFIED — Actual model parameter count, hidden output shape, tokenizer execution, PAD 3/config PAD 0 compatibility, synthetic inference determinism, padding/special-token pooling, memory, latency and throughput remain untested. JSON outputs explicitly record NOT_RUN/null. GPU matrix validation is not a DNABERT benchmark. The activated-venv model rerun was not attempted because the integrity gate failed first.

## Artifacts and commands

VERIFIED — Required current outputs exist: environment/ENVIRONMENT_REPORT.md; requirements-inference.lock.txt; model_revision.json; model_smoke_test.json; gpu_benchmark.json; and this report. PROJECT_STATE.md is updated by appending checkpoints.

VERIFIED — Supporting artifacts include installer and install receipts, minimal source-review receipt/report, exact package wheel/source reports and package_versions.json, supplemental two-wheel integrity receipt, CUDA verification receipt, command JSONL/reconnaissance JSON, and environment-only acquisition/test/reproduction helpers. Ignored .venv/.cache/.model_cache/.hf_cache contain generated/runtime artifacts. Complete non-cache inventory and final repository/protected-hash checks are recorded in environment/phase2_resume_validation.json.

VERIFIED — Exact primary commands and exits are in environment/phase2_resume_commands.jsonl. All successful runtime/package/CUDA/lock operations returned 0. Sandbox launcher checks returned underlying 112; one UTF-8 report-reader defect and two missing-pip-report-hash handling attempts returned 1, were recorded and corrected without changing the chosen stack. The unresolved model acquisition exited 1. Additional exact reconnaissance commands are in phase2_resume_recon_commands.json. Prior attempt records are retained, and PHASE2_COMMAND_LOG.md identifies both attempts.

## Scope, limitations and stop

VERIFIED — No source metadata, proposed cohort or Phase 0/1 audit was changed. No bacterial genome FASTA, real-genome embeddings, classifier fit/fine-tuning, CKKS keys, application/frontend/scoring service or PDA implementation occurred. No protected baseline/remote mutation or push. Prepared scripts are environment smoke utilities, not production implementation.

UNRESOLVED — Full DNABERT-S runtime compatibility is still unproven despite successful dependency imports and actual CUDA execution. Python 3.11.9 lacks later source-only security fixes; it was selected to satisfy the official Windows-installer requirement. Existing metadata-only label/homology/quality and LF/CRLF checkout limitations remain. Eight-versus-64 windows is not decided or implemented.

RECOMMENDATION — Wait for owner direction on the failed weight transfer. Any approved reacquisition must retain the same model revision and expected full size/hash, then complete the existing Phase 2 tests. The acquisition helper refuses to overwrite existing files, so do not blindly rerun it or change its hash checks. Phase 3 still requires separate approval.
