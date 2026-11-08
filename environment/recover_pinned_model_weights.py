"""Phase 2A: recover one pinned checkpoint as bytes only; never import model code.

Run --preflight once, inspect its receipt, then --recover. Interrupted transfers
are never resumed: a fresh, exclusive temporary file is used on every invocation.
Only a complete upstream-verified file can be promoted. No ML imports or installs.
"""
import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / "environment"
REV = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
MODEL_ID = "zhihan1996/DNABERT-S"
SIZE = 468320053
SHA = "f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f"
REJECTED_SIZE = 384811184
REJECTED_SHA = "44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de"
DIRECTORY = ROOT / ".model_cache/DNABERT-S" / REV
FINAL = DIRECTORY / "pytorch_model.bin"
METADATA = f"https://huggingface.co/api/models/{MODEL_ID}/revision/{REV}?blobs=true"
URL = f"https://huggingface.co/{MODEL_ID}/resolve/{REV}/pytorch_model.bin"
REPORT = ENV / "recovery_download_report.json"
BASELINE = "d8b35ebe24106f244c2f3f41cf30a9f8e385886f"
REMOTE = "https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git"
CHUNK = 8 * 1024 * 1024
MAX_RETRIES = 4
EXCLUDED = {".git", ".venv", ".cache", ".model_cache", ".hf_cache", "__pycache__"}
report = {}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def observed(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path)}


def save():
    temporary = REPORT.with_suffix(".json.writing")
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    os.replace(temporary, REPORT)


def run(args):
    tick = time.perf_counter()
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=60,
                            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never"})
    report.setdefault("validation_commands", []).append({
        "command": args, "display_command": subprocess.list2cmdline(args),
        "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        "elapsed_seconds": time.perf_counter() - tick})
    require(result.returncode == 0, "Read-only validation command failed: " + args[0])
    return result.stdout.rstrip("\r\n")


def packages():
    normalize = lambda value: re.sub(r"[-_.]+", "-", value).lower()
    return {normalize(d.metadata["Name"]): d.version for d in importlib.metadata.distributions()}


def inventory():
    files = {}
    for directory, subdirs, names in os.walk(ROOT):
        subdirs[:] = [name for name in subdirs if name not in EXCLUDED]
        for name in names:
            path = Path(directory) / name
            rel = path.relative_to(ROOT).as_posix()
            if rel in {"environment/recovery_download_report.json", "environment/recovery_download_report.json.writing"}:
                continue
            files[rel] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    return files


def no_genomes_or_embeddings():
    # Scan all project caches too; skip only third-party runtime and Git internals.
    violations = []
    for directory, subdirs, names in os.walk(ROOT):
        subdirs[:] = [name for name in subdirs if name not in {".git", ".venv"}]
        for name in names:
            path = Path(directory) / name
            low = name.lower()
            if any(low.endswith(suffix) for suffix in
                   (".fa", ".fna", ".fasta", ".fas", ".fastq", ".fq", ".npy", ".npz",
                    ".fa.gz", ".fna.gz", ".fasta.gz", ".fastq.gz", ".fq.gz")):
                violations.append(path.relative_to(ROOT).as_posix())
    require(not violations, "Unexpected genome or embedding artifact detected")
    return {"status": "PASS", "project_and_cache_scan_excluding_git_and_third_party_venv": True,
            "matches": violations}


def state_snapshot():
    require(Path.cwd().resolve() == ROOT, "Unexpected working directory")
    require(Path(sys.prefix).resolve() == ROOT / ".venv", "Use existing isolated .venv")
    require(sys.version_info[:3] == (3, 11, 9), "Python runtime changed")
    require(Path(run(["git", "rev-parse", "--show-toplevel"])).resolve() == ROOT, "Git root changed")
    require(run(["git", "rev-parse", "HEAD"]) == BASELINE, "Baseline commit changed")
    require(run(["git", "branch", "--show-current"]) == "main", "Branch changed")
    for args in (["git", "remote", "get-url", "origin"], ["git", "remote", "get-url", "--push", "origin"]):
        require(run(args) == REMOTE, "Remote changed")
    require(run(["git", "rev-list", "--all", "--count"]) == "1", "Commit history changed")
    require(run(["git", "diff", "--cached", "--name-only"]) == "", "Index changed")
    require(run(["git", "diff", "--name-only"]) == "PROJECT_STATE.md", "Unexpected tracked changes")
    require(run(["git", "ls-remote", "origin"]) == "", "Remote refs changed; stop for review")
    protected = json.loads((ROOT / "docs/data/phase1_artifact_hashes.json").read_text(encoding="utf-8"))["files"]
    for name, expected in protected.items():
        if name == "PROJECT_STATE.md":
            original = subprocess.check_output(["git", "show", "HEAD:PROJECT_STATE.md"], cwd=ROOT)
            require((ROOT / name).read_bytes().startswith(original), "State baseline prefix changed")
            require(hashlib.sha256(original).hexdigest() == expected, "Committed state changed")
        else:
            require(sha(ROOT / name) == expected, "Protected Phase 0/1 artifact changed: " + name)
    require(sha(ROOT / "docs/data/phase1_artifact_hashes.json") ==
            "22eae98b521553c31d9746fbe1948837acea1f2131af6c81b0b88b88dbca02d7", "Baseline hash manifest changed")
    require((ROOT / ".gitignore").read_bytes() == subprocess.check_output(["git", "show", "HEAD:.gitignore"], cwd=ROOT),
            "Ignore file changed")
    locked = dict(re.findall(r"^([a-z0-9-]+)==([^ ]+) --hash=sha256:[0-9a-f]{64}$",
                            (ENV / "requirements-inference.lock.txt").read_text(encoding="utf-8"), re.M))
    installed = packages()
    require(installed == locked and len(installed) == 27, "Installed dependency versions changed")
    require("include-system-site-packages = false" in (ROOT / ".venv/pyvenv.cfg").read_text(encoding="utf-8"),
            "Environment isolation changed")
    runtime = [Path(sys.executable), Path(sys.base_prefix) / "python.exe", ROOT / ".venv/pyvenv.cfg"]
    preserved = ["requirements-inference.lock.txt", "package_versions.json", "cuda_stack_verification.json",
                 "model_source_review_receipt.json", "download_pinned_model.py", "dnabert_s_smoke.py",
                 "model_smoke_test.json", "gpu_benchmark.json"]
    runtime += [ENV / name for name in preserved]
    small_files = {}
    model = json.loads((ENV / "model_revision.json").read_text(encoding="utf-8"))
    require(model["revision"] == REV and not model["model_loaded"] and not model["remote_model_code_executed"],
            "Pinned model state changed or code executed")
    for item in model["files"]:
        if item["name"] != "pytorch_model.bin":
            path = DIRECTORY / item["name"]
            require(sha(path) == item["sha256"] and path.stat().st_size == item["bytes"], "Small model artifact changed")
            small_files[item["name"]] = observed(path)
    for path in (FINAL, ROOT / ".venv/Scripts/python.exe"):
        run(["git", "check-ignore", "--no-index", str(path)])
    return {"python_version": sys.version, "python_executable": sys.executable,
            "python_base_prefix": sys.base_prefix, "packages": installed,
            "unchanged_runtime_and_record_hashes": {str(path): sha(path) for path in runtime},
            "small_model_files": small_files, "git_baseline": BASELINE, "remote": REMOTE,
            "no_genomes_or_embeddings": no_genomes_or_embeddings(), "project_files": inventory()}


def safe_url(url):
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    require(parsed.scheme == "https" and not parsed.username and not parsed.password and parsed.port in (None, 443),
            "Unsafe redirect scheme, credentials or port")
    require(host == "huggingface.co" or host.endswith(".huggingface.co") or host == "hf.co" or host.endswith(".hf.co"),
            "Unexpected redirect hostname")
    return {"host": host, "path": parsed.path, "signed_query_omitted": bool(parsed.query)}


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SafeRedirect())


def http_headers(response):
    return {key.lower(): response.headers.get(key) for key in
            ("Content-Length", "Content-Range", "ETag", "Accept-Ranges", "Content-Encoding", "X-Linked-Size", "X-Linked-ETag")}


def upstream_metadata(label):
    tick = time.perf_counter()
    with OPENER.open(urllib.request.Request(METADATA, headers={"Accept-Encoding": "identity"}), timeout=45) as response:
        final_url = safe_url(response.geturl())
        status = response.status
        payload = response.read(4 * 1024 * 1024 + 1)
        require(len(payload) <= 4 * 1024 * 1024, "Metadata exceeds safety bound")
    metadata = json.loads(payload)
    matches = [item for item in metadata.get("siblings", []) if item.get("rfilename") == "pytorch_model.bin"]
    selected = matches[0] if len(matches) == 1 else {}
    lfs = selected.get("lfs", {})
    record = {"stage": label, "observed_at_utc": now(), "http_status": status,
              "metadata_url": METADATA, "final_endpoint": final_url, "revision": metadata.get("sha"),
              "file_metadata": selected, "response_sha256": hashlib.sha256(payload).hexdigest(),
              "elapsed_seconds": time.perf_counter() - tick}
    report.setdefault("upstream_metadata_checks", []).append(record)
    save()
    require(status == 200 and metadata.get("sha") == REV, "STOP: upstream pinned revision mismatch")
    require(selected.get("size") == SIZE and lfs.get("size") == SIZE and lfs.get("sha256") == SHA,
            "STOP: upstream pinned weight size or SHA-256 mismatch")
    record["exact_revision_size_sha256_verified"] = True
    save()


def head():
    tick = time.perf_counter()
    request = urllib.request.Request(URL, method="HEAD", headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
    with OPENER.open(request, timeout=45) as response:
        record = {"observed_at_utc": now(), "http_status": response.status,
                  "final_endpoint": safe_url(response.geturl()), **http_headers(response),
                  "elapsed_seconds": time.perf_counter() - tick}
    report.setdefault("head_checks", []).append(record)
    save()
    require(record["http_status"] == 200 and record["content-length"] == str(SIZE), "HEAD status or length mismatch")
    require(record["etag"] and not record["etag"].startswith("W/"), "HEAD lacks strong ETag")
    require(record["accept-ranges"] and record["accept-ranges"].lower() == "bytes", "HEAD lacks byte-range support")
    require(record["content-encoding"] in (None, "identity"), "HEAD is content-encoded")
    return record["etag"]


def safe_error(error):
    # Never serialize exception text/tracebacks: urllib errors may include signed URLs.
    result = {"type": type(error).__name__}
    if isinstance(error, urllib.error.HTTPError):
        result["http_status"] = error.code
    elif isinstance(error, RuntimeError):
        result["validation_error"] = str(error)
    elif isinstance(error, urllib.error.URLError):
        result["reason_type"] = type(error.reason).__name__
    return result


def transfer(etag):
    temporary = DIRECTORY / f"pytorch_model.phase2a-{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:10]}.partial"
    report["temporary_artifact_path"] = str(temporary)
    report["resume_policy"] = "No reuse; exclusive fresh temporary file per recovery invocation"
    report["range_requests"] = []
    report["completed_chunks"] = []
    report["status"] = "RANGED_TRANSFER_IN_PROGRESS"
    save()
    total_tick = time.perf_counter()
    transferred = 0
    with temporary.open("xb") as stream:
        for start in range(0, SIZE, CHUNK):
            end = min(start + CHUNK, SIZE) - 1
            length = end - start + 1
            succeeded = False
            for attempt in range(MAX_RETRIES + 1):
                tick = time.perf_counter()
                entry = {"start": start, "end": end, "expected_bytes": length, "attempt": attempt + 1,
                         "retry_number": attempt, "started_at_utc": now(), "range": f"bytes={start}-{end}"}
                report["range_requests"].append(entry)
                save()
                try:
                    request = urllib.request.Request(URL, headers={
                        "Range": entry["range"], "Accept-Encoding": "identity", "If-Range": etag,
                        "Cache-Control": "no-cache"})
                    with OPENER.open(request, timeout=60) as response:
                        entry.update(http_status=response.status, final_endpoint=safe_url(response.geturl()),
                                     response_headers=http_headers(response))
                        headers = entry["response_headers"]
                        require(response.status == 206, "Expected HTTP 206; HTTP 200 is never accepted")
                        require(headers["content-range"] == f"bytes {start}-{end}/{SIZE}", "Content-Range mismatch")
                        require(headers["content-length"] == str(length), "Range Content-Length mismatch")
                        require(headers["etag"] == etag, "ETag changed between HEAD and chunk")
                        require(headers["content-encoding"] in (None, "identity"), "Unexpected content encoding")
                        payload = response.read(length + 1)
                        entry["observed_bytes"] = len(payload)
                        require(len(payload) == length, "Returned byte count mismatch")
                    entry.update(status="PASS", chunk_sha256=hashlib.sha256(payload).hexdigest(),
                                 elapsed_seconds=time.perf_counter() - tick)
                    # Write only a fully validated range, in order, without duplication.
                    require(stream.tell() == start, "Temporary file offset mismatch")
                    require(stream.write(payload) == length, "Short local write")
                    stream.flush()
                    os.fsync(stream.fileno())
                    report["completed_chunks"].append({"start": start, "end": end, "bytes": length,
                        "sha256": entry["chunk_sha256"], "successful_attempt": attempt + 1,
                        "request_elapsed_seconds": entry["elapsed_seconds"]})
                    transferred += length
                    succeeded = True
                    save()
                    print(json.dumps({"completed_chunks": len(report["completed_chunks"]), "bytes": transferred,
                                      "expected_bytes": SIZE, "chunk_start": start, "retry_number": attempt}), flush=True)
                    break
                except Exception as error:
                    entry.update(status="FAIL", error=safe_error(error), elapsed_seconds=time.perf_counter() - tick)
                    if attempt < MAX_RETRIES:
                        entry["backoff_seconds"] = min(2 ** attempt, 8)
                    save()
                    if attempt < MAX_RETRIES:
                        time.sleep(entry["backoff_seconds"])
            require(succeeded, f"STOP: byte range {start}-{end} exhausted four retries")
    elapsed = time.perf_counter() - total_tick
    report["transfer"] = {"completed_bytes": transferred, "duration_seconds": elapsed,
                          "bytes_per_second_including_retries_validation_and_local_flush": transferred / elapsed,
                          "mib_per_second": transferred / elapsed / (1024 * 1024),
                          "request_count": len(report["range_requests"]), "chunk_count": len(report["completed_chunks"]),
                          "retry_count": sum(r["retry_number"] > 0 for r in report["range_requests"]),
                          "failed_attempt_count": sum(r["status"] == "FAIL" for r in report["range_requests"])}
    report["temporary_artifact"] = observed(temporary)
    save()
    require(report["temporary_artifact"]["bytes"] == SIZE and report["temporary_artifact"]["sha256"] == SHA,
            "STOP: whole temporary file size or SHA-256 mismatch; preserve for diagnosis")
    # Verify every local chunk again before promotion, as well as whole-file digest.
    with temporary.open("rb") as stream:
        for chunk in report["completed_chunks"]:
            require(stream.tell() == chunk["start"], "Chunk ordering mismatch during local verification")
            require(hashlib.sha256(stream.read(chunk["bytes"])).hexdigest() == chunk["sha256"], "Local chunk changed")
            chunk["local_reverification"] = "PASS"
        require(not stream.read(1), "Unexpected trailing bytes")
    upstream_metadata("after_transfer_before_promotion")
    original = observed(FINAL)
    require(original["bytes"] == REJECTED_SIZE and original["sha256"] == REJECTED_SHA, "Rejected original changed")
    rejected = DIRECTORY / f"pytorch_model.rejected-sha256-{REJECTED_SHA}.bin"
    require(not rejected.exists(), "Rejected backup already exists; refusing to overwrite")
    # Both paths are direct children of the explicitly named revision directory.
    require(temporary.parent.resolve() == rejected.parent.resolve() == FINAL.parent.resolve() == DIRECTORY.resolve(),
            "Promotion paths escaped pinned model directory")
    FINAL.rename(rejected)  # Windows rename refuses an existing destination.
    report["rejected_artifact_preserved"] = observed(rejected)
    report["status"] = "ORIGINAL_PRESERVED_PROMOTION_PENDING"
    save()
    require(not FINAL.exists(), "Final path unexpectedly occupied")
    os.replace(temporary, FINAL)  # Atomic same-volume rename of verified complete bytes.
    report["promoted_artifact"] = observed(FINAL)
    require(report["promoted_artifact"]["bytes"] == SIZE and report["promoted_artifact"]["sha256"] == SHA,
            "STOP: post-promotion verification failed")
    report["atomic_promotion_verified"] = True
    save()


def update_model_receipt():
    path = ENV / "model_revision.json"
    model = json.loads(path.read_text(encoding="utf-8"))
    report["model_revision_before"] = model
    for item in model["files"]:
        if item["name"] == "pytorch_model.bin":
            item.update(bytes=SIZE, expected_bytes=SIZE, sha256=SHA, upstream_expected_digest=SHA,
                        upstream_hash_matches=True, recovered_in_phase="PHASE2A")
    model.update(status="PHASE2A_WEIGHTS_RECOVERED_ALL_HASHES_VERIFIED_NOT_LOADED", recovery_phase="PHASE2A",
                 all_upstream_hashes_verified=True, retry_or_substitution_performed=True,
                 recovery_performed=True, model_substitution_performed=False,
                 recovered_at_utc=now(), recovery_report="environment/recovery_download_report.json",
                 rejected_artifact=report["rejected_artifact_preserved"], model_loaded=False,
                 remote_model_code_executed=False, actual_loaded_parameter_count=None, actual_hidden_dimension=None,
                 phase2b_owner_approval_required=True)
    temporary = path.with_suffix(".json.phase2a-writing")
    temporary.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main(mode):
    global report
    if mode == "preflight":
        require(not REPORT.exists(), "Recovery receipt exists; inspect before repeating preflight")
        report = {"phase": "PHASE2A", "status": "PREFLIGHT_RUNNING", "model_id": MODEL_ID, "revision": REV,
                  "expected_bytes": SIZE, "expected_sha256": SHA, "weight_url": URL, "metadata_url": METADATA,
                  "chunk_bytes": CHUNK, "max_retries_per_chunk": MAX_RETRIES, "concurrent_requests": 1,
                  "commands": [], "started_at_utc": now(), "model_loaded": False,
                  "custom_model_code_executed": False, "dna_inference_run": False, "phase2_complete": False,
                  "phase2b_started": False, "phase3_started": False}
    else:
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        require(report["status"] == "PREFLIGHT_PASS_READY_FOR_RECOVERY", "Only a successful preflight may start recovery")
    command = {"command": [sys.executable, "-B", str(Path(__file__).resolve()), "--" + mode],
               "started_at_utc": now(), "exit_code": None}
    command["display_command"] = subprocess.list2cmdline(command["command"])
    report["commands"].append(command)
    save()
    tick = time.perf_counter()
    try:
        if mode == "preflight":
            original = observed(FINAL)
            require(original["bytes"] == REJECTED_SIZE and original["sha256"] == REJECTED_SHA,
                    "Rejected artifact does not match prior receipt; stop")
            report["rejected_artifact_before"] = original
            report["state_before"] = state_snapshot()
            upstream_metadata("preflight")
            head()
            report["status"] = "PREFLIGHT_PASS_READY_FOR_RECOVERY"
        else:
            current = state_snapshot()
            require(current == report["state_before"], "Workspace or environment changed since preflight")
            upstream_metadata("immediately_before_transfer")
            etag = head()
            transfer(etag)
            # Acceptance checks before updating only the explicitly authorized records.
            after = state_snapshot()
            require(after == report["state_before"], "Environment or protected files changed during recovery")
            report["state_after_recovery_before_record_updates"] = after
            update_model_receipt()
            report["status"] = "PASS_CHECKPOINT_RECOVERED_NOT_LOADED_AWAIT_PHASE2B_APPROVAL"
            report["acceptance_checks"] = {
                "final_exact_size_and_sha256": "PASS", "rejected_original_preserved": "PASS",
                "all_chunk_ranges_counts_hashes_and_etags": "PASS", "upstream_metadata_reconfirmed": "PASS",
                "python311_runtime_and_all_27_package_versions_unchanged": "PASS",
                "dependency_lock_and_cuda_receipt_unchanged": "PASS", "small_model_files_unchanged": "PASS",
                "baseline_commit_remote_index_and_no_push": "PASS", "prior_project_artifacts_preserved": "PASS",
                "no_genome_or_embedding_artifacts": "PASS", "no_model_execution_or_inference": "PASS"}
            report["completed_at_utc"] = now()
        command.update(exit_code=0, elapsed_seconds=time.perf_counter() - tick, completed_at_utc=now())
        save()
        print(json.dumps({"status": report["status"], "head_checks": report["head_checks"],
                          "promoted_artifact": report.get("promoted_artifact"), "exit_code": 0}, indent=2), flush=True)
        return 0
    except BaseException as error:
        command.update(exit_code=130 if isinstance(error, KeyboardInterrupt) else 1,
                       elapsed_seconds=time.perf_counter() - tick, completed_at_utc=now(), error=safe_error(error))
        report.update(status="FAIL_STOP_PHASE2A_RECOVERY", failure=safe_error(error), stopped_at_utc=now())
        if report.get("temporary_artifact_path") and Path(report["temporary_artifact_path"]).exists():
            report["temporary_artifact_preserved_at_stop"] = observed(Path(report["temporary_artifact_path"]))
        save()
        print(json.dumps({"status": report["status"], "error": safe_error(error), "exit_code": command["exit_code"]}), flush=True)
        return command["exit_code"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--preflight", action="store_true")
    modes.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    sys.exit(main("preflight" if args.preflight else "recover"))
