"""Finalize Phase 2A receipts and state without ML imports, model loading or inference."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / "environment"
spec = importlib.util.spec_from_file_location("recovery_bytes_only", ENV / "recover_pinned_model_weights.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
r = json.loads((ENV / "recovery_download_report.json").read_text(encoding="utf-8"))
m.report = r
command = {"command": [sys.executable, "-B", str(Path(__file__).resolve())],
           "started_at_utc": m.now(), "exit_code": None}
command["display_command"] = subprocess.list2cmdline(command["command"])
r["commands"].append(command)
tick = time.perf_counter()

def verify():
    m.require(r["status"] == "PASS_CHECKPOINT_RECOVERED_NOT_LOADED_AWAIT_PHASE2B_APPROVAL", "Recovery did not pass")
    current = m.state_snapshot()
    prior = r["state_before"]
    for key in prior:
        if key != "project_files":
            m.require(current[key] == prior[key], "Preservation mismatch: " + key)
    for name, record in prior["project_files"].items():
        if name in {"environment/model_revision.json", "PROJECT_STATE.md"}:
            continue
        m.require(current["project_files"].get(name) == record, "Previous artifact changed: " + name)
    previous = prior["project_files"]["PROJECT_STATE.md"]
    state = (ROOT / "PROJECT_STATE.md").read_bytes()
    m.require(len(state) >= previous["bytes"] and hashlib.sha256(state[:previous["bytes"]]).hexdigest() == previous["sha256"],
              "Previous state bytes changed")
    final = m.observed(m.FINAL)
    rejected = m.observed(Path(r["rejected_artifact_preserved"]["path"]))
    m.require(final["bytes"] == m.SIZE and final["sha256"] == m.SHA, "Final artifact invalid")
    m.require(rejected["bytes"] == m.REJECTED_SIZE and rejected["sha256"] == m.REJECTED_SHA, "Rejected original invalid")
    m.require(not Path(r["temporary_artifact_path"]).exists(), "Temporary file still exists after promotion")
    model = json.loads((ENV / "model_revision.json").read_text(encoding="utf-8"))
    m.require(model["all_upstream_hashes_verified"] and not model["model_loaded"] and not model["remote_model_code_executed"],
              "Model receipt must remain unexecuted")
    for item in model["files"]:
        path = m.DIRECTORY / item["name"]
        m.require(item["upstream_hash_matches"] and path.stat().st_size == item["bytes"] and m.sha(path) == item["sha256"],
                  "Final model artifact verification failed")
    for path in [m.FINAL, Path(rejected["path"])]:
        m.run(["git", "check-ignore", "--no-index", str(path)])
    chunks = r["completed_chunks"]
    m.require(len(chunks) == (m.SIZE + m.CHUNK - 1) // m.CHUNK, "Incomplete chunk count")
    offset = 0
    with m.FINAL.open("rb") as stream:
        for chunk in chunks:
            m.require(chunk["start"] == offset and chunk["end"] == offset + chunk["bytes"] - 1, "Chunk order invalid")
            payload = stream.read(chunk["bytes"])
            m.require(len(payload) == chunk["bytes"] and hashlib.sha256(payload).hexdigest() == chunk["sha256"], "Final chunk invalid")
            offset += chunk["bytes"]
        m.require(offset == m.SIZE and not stream.read(1), "Final size invalid")
    etag = r["head_checks"][-1]["etag"]
    for request in r["range_requests"]:
        if request["status"] == "PASS":
            h = request["response_headers"]
            m.require(request["http_status"] == 206 and request["observed_bytes"] == request["expected_bytes"], "Invalid range response")
            m.require(h["content-range"] == f"bytes {request['start']}-{request['end']}/{m.SIZE}" and h["etag"] == etag,
                      "Inconsistent Content-Range or ETag")
    m.require(all(x["exact_revision_size_sha256_verified"] for x in r["upstream_metadata_checks"]), "Upstream check missing")
    m.require(r["upstream_metadata_checks"][-1]["stage"] == "after_transfer_before_promotion", "Post-transfer upstream check missing")
    serialized = json.dumps(r)
    for marker in ["X-Amz-Signature=", "X-Amz-Credential=", "Policy=", "Signature=", "Key-Pair-Id="]:
        m.require(marker not in serialized, "Signed CDN query found in receipt")
    m.require(not re.search(r'hf_[A-Za-z0-9]{24,}', serialized), "Possible credential found in receipt")
    return {"status": "PASS", "validated_at_utc": m.now(),
            "runtime_all_27_packages_lock_cuda_receipt_and_small_model_files_unchanged": True,
            "baseline_commit_remote_index_and_remote_refs_unchanged": True,
            "all_previous_project_files_preserved_except_authorized_model_receipt_and_state_append": True,
            "all_final_chunk_hashes_reverified": True, "final_artifact": final,
            "rejected_artifact": rejected, "model_loaded": False, "custom_model_code_executed": False,
            "inference_or_benchmark_run": False, "genome_or_embedding_artifacts": [],
            "phase2_complete": False, "phase2b_started": False, "phase3_started": False}

try:
    r["final_acceptance_validation"] = verify()
    t = r["transfer"]
    h = r["head_checks"][-1]
    p = r["promoted_artifact"]
    rejected = r["rejected_artifact_preserved"]
    primary = "\n".join(f"- {c['display_command']} — exit {0 if c is command else c['exit_code']}." for c in r["commands"])
    markdown = f"""# HelixGuard Phase 2A checkpoint recovery report

VERIFIED — **Phase 2A PASS. Phase 2 remains incomplete.** Only the one pinned weight file was reacquired and verified. No model loading, custom-code execution, DNA inference or benchmark ran. Explicit Phase 2B approval is required to continue.

## Artifact and upstream integrity

- Model: {m.MODEL_ID}
- Revision: {m.REV}
- File: pytorch_model.bin
- Expected and observed final size: **{m.SIZE:,} bytes**
- Expected and observed final SHA-256: **{m.SHA}**
- Pinned metadata: {m.METADATA}
- Pinned weight URL: {m.URL}

VERIFIED — Metadata matched the exact revision, LFS size and SHA-256 during preflight, immediately before transfer and after whole-file verification before promotion. The expected digest was never changed. Selected upstream file metadata and raw API-response SHA-256 values are in recovery_download_report.json.

## HTTP and sequential range recovery

VERIFIED — Both HEAD requests followed HTTPS redirects to {h["final_endpoint"]["host"]}: HTTP {h["http_status"]}, Content-Length {h["content-length"]}, Accept-Ranges {h["accept-ranges"]}, ETag {h["etag"]}, no Content-Encoding. The CDN ETag was checked for object consistency; the LFS SHA-256 was independently required for whole-file integrity. Signed CDN query parameters and credentials were never printed or persisted.

VERIFIED — Sequential 8 MiB ({m.CHUNK:,}-byte) chunks; {t["chunk_count"]} completed chunks and {t["request_count"]} range requests. Every accepted response was HTTP 206 with exact Content-Range start/end/total, Content-Length, returned count and consistent ETag. Every chunk has offsets, sizes, SHA-256, attempts and timing in JSON. Chunk hashes were checked again locally before promotion and against the final file during final acceptance.

VERIFIED — {t["retry_count"]} retries, {t["failed_attempt_count"]} failed range attempts. Policy allows an initial attempt plus at most four retries per chunk with bounded 1/2/4/8-second backoff. HTTP 200 is never accepted for a range. Failed or interrupted temporary files cannot be promoted. A fresh exclusive temporary file is used per invocation; partial bytes are not reused.

VERIFIED — Transfer duration **{t["duration_seconds"]:.3f} seconds**; throughput **{t["mib_per_second"]:.3f} MiB/s** ({t["bytes_per_second_including_retries_validation_and_local_flush"]:.0f} bytes/s). Timing includes range validation, receipt writes and local flush overhead; it excludes initial preflight and final whole-file/upstream/promotion checks.

## Rejected original and atomic promotion

VERIFIED — Rejected original preserved without byte changes:
- Path: {rejected["path"]}
- Bytes: {rejected["bytes"]:,}
- SHA-256: {rejected["sha256"]}

VERIFIED — New download temporary path: {r["temporary_artifact_path"]}. The temporary file passed exact whole-file size and SHA-256, local chunk revalidation and a repeated upstream metadata check before promotion. Only then was the rejected original renamed to its explicit rejected-artifact name and the verified temporary file atomically promoted on the same volume.

VERIFIED — Promoted path: {p["path"]}. Its exact size and SHA-256 were checked after promotion and independently rechecked during final acceptance. No rejected bytes were reused, loaded, executed or deleted.

## Exact commands and acceptance

{primary}

VERIFIED — Primary commands, numerical exit codes, timestamps and durations, plus all read-only Git validation commands/stdout/stderr/exits, are in recovery_download_report.json. An AST parse check passed before preflight. A preparatory in-memory tool expression had a JavaScript syntax error; it executed no shell command and changed no files. The actual preflight and transfer each exited 0.

VERIFIED — Python 3.11.9 runtime and isolation, all 27 installed package versions, dependency lock, package receipt and CUDA receipt unchanged. Model sources, tokenizer/config files, previous reports, metadata and manifests are byte-identical. The old downloader and smoke script were not modified or executed. Only the authorized model_revision.json was updated and PROJECT_STATE.md appended.

VERIFIED — Baseline {m.BASELINE}, branch main, exact trailing-hyphen private remote, one commit and empty index preserved. Read-only remote-ref checks returned exit 0 with no refs. No commit or push. Project/cache scans found no genome or embedding artifacts; third-party .venv and .git internals are excluded from that scan.

## Stop and remaining uncertainty

VERIFIED — No model loading, custom-code execution, DNA inference, benchmark, genome acquisition, embedding generation, training, CKKS keys, application/PDA implementation or Phase 3 work occurred. Previous smoke/benchmark NOT_RUN records remain unchanged historical evidence. model_revision.json explicitly records model_loaded=false and remote_model_code_executed=false.

UNRESOLVED — The transport/CDN cause of the earlier full-download truncation was not established. Successful ranged recovery does not prove that cause. Verified bytes do not establish model-runtime compatibility, PAD behavior, 768-dimensional output or inference performance.

NEXT — **STOP and wait for owner review and explicit Phase 2B authorization.** Phase 2 is incomplete; Phase 2B and Phase 3 are not started.
"""
    path = ENV / "PHASE2A_CHECKPOINT_RECOVERY_REPORT.md"
    m.require(not path.exists(), "Recovery Markdown report already exists")
    path.write_text(markdown, encoding="utf-8")
    state_path = ROOT / "PROJECT_STATE.md"
    prefix = state_path.read_bytes()
    original = r["state_before"]["project_files"]["PROJECT_STATE.md"]
    m.require(len(prefix) == original["bytes"] and hashlib.sha256(prefix).hexdigest() == original["sha256"], "State changed before append")
    state = f"""

---

# LATEST STATE — Phase 2A checkpoint recovered; STOP awaiting Phase 2B (6 November 2026)

VERIFIED — **Phase 2A PASS. Phase 2 remains INCOMPLETE. Wait for explicit Phase 2B approval.** Owner authorized recovery/integrity verification of ONLY pinned DNABERT-S weights. No model loading, custom-code execution, DNA inference or benchmark ran.

VERIFIED — {m.MODEL_ID}, revision {m.REV}, pytorch_model.bin: final {m.SIZE} bytes / SHA-256 {m.SHA}, exactly matching unchanged upstream metadata. Pinned metadata checked before and after transfer. HEAD 200 / Content-Length {m.SIZE} / Accept-Ranges bytes; strong CDN ETag consistent across chunks. Signed CDN query parameters and credentials were not persisted.

VERIFIED — Sequential 8 MiB ranges: {t["chunk_count"]} chunks, {t["request_count"]} requests, {t["retry_count"]} retries and {t["failed_attempt_count"]} failures. Transfer {t["duration_seconds"]:.3f} seconds, {t["mib_per_second"]:.3f} MiB/s including validation/local flush overhead. All 206 statuses, exact ranges/counts/ETags and chunk SHA-256 values verified. Whole-file checks preceded atomic promotion and were repeated afterward.

VERIFIED — Rejected original preserved at {rejected["path"]}, unchanged {rejected["bytes"]} bytes / SHA-256 {rejected["sha256"]}; never reused, loaded, executed or deleted. Final verified path: {p["path"]}. Recovery uses environment/recover_pinned_model_weights.py; old downloader untouched.

VERIFIED — Reports: environment/recovery_download_report.json and environment/PHASE2A_CHECKPOINT_RECOVERY_REPORT.md. JSON records upstream metadata, HEAD headers, per-chunk/request checks, timing/throughput, retries, preserved original, final artifact, exact primary/read-only validation commands and exits. model_revision.json now marks all hashes verified but model_loaded=false and remote_model_code_executed=false. Smoke/benchmark NOT_RUN receipts unchanged.

VERIFIED — Python 3.11.9, all 27 packages, dependency lock, CUDA receipt and small model files unchanged. Baseline {m.BASELINE}, main, exact trailing-hyphen private remote, one local commit, empty index and empty remote refs preserved. No commit or push. Previous state bytes and protected Phase 0/1 artifacts preserved. No genomes, real embeddings, training, CKKS keys, application/PDA or Phase 3 work.

UNRESOLVED — Original truncation's transport/CDN cause remains unknown. Runtime compatibility, PAD handling, actual 768-dimensional outputs and model performance remain untested. Successful byte recovery does not complete Phase 2.

NEXT — STOP. Wait for owner review and explicit Phase 2B authorization before loading the model or running synthetic CUDA tests. Phase 2B not started, Phase 3 not authorized. No download job remains.
"""
    with state_path.open("ab") as stream:
        stream.write(state.encode("utf-8"))
    m.require(state_path.read_bytes().startswith(prefix), "Previous state prefix changed")
    r["project_state_append"] = {"previous_bytes": len(prefix), "previous_sha256": hashlib.sha256(prefix).hexdigest(),
                                 "appended_bytes": len(state.encode("utf-8")), "previous_prefix_preserved": True}
    r["markdown_report"] = {"path": str(path), "sha256": m.sha(path)}
    r["final_acceptance_validation"] = verify()
    r["documentation_complete"] = True
    command.update(exit_code=0, completed_at_utc=m.now(), elapsed_seconds=time.perf_counter()-tick)
    m.save()
    print(json.dumps({"status": r["status"], "documentation_complete": True, "final_acceptance": "PASS",
                      "final_artifact": p, "model_loaded": False, "exit_code": 0}, indent=2))
except BaseException as error:
    command.update(exit_code=1, completed_at_utc=m.now(), elapsed_seconds=time.perf_counter()-tick, error=m.safe_error(error))
    r["finalization_failure"] = m.safe_error(error)
    m.save()
    print(json.dumps({"status": "STOP_FINALIZATION_FAILED", "error": m.safe_error(error), "exit_code": 1}))
    sys.exit(1)
