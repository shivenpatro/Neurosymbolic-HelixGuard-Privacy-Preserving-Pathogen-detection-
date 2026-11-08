"""Validate preserved scope and a safe Phase 2 stop; never load the failed weights."""
import datetime
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
assert Path.cwd().resolve() == ROOT
assert Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
BASELINE = "d8b35ebe24106f244c2f3f41cf30a9f8e385886f"
REMOTE = "https://github.com/shivenpatro/Neurosymbolic-HelixGuard-Privacy-Preserving-Pathogen-detection-.git"
checks = {}
commands = []


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(args):
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=50,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never"})
    commands.append({"command": subprocess.list2cmdline(args), "exit_code": r.returncode,
                     "stdout": r.stdout, "stderr": r.stderr})
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.rstrip("\r\n")


assert Path(run(["git", "rev-parse", "--show-toplevel"])).resolve() == ROOT
assert run(["git", "rev-parse", "HEAD"]) == BASELINE
assert run(["git", "branch", "--show-current"]) == "main"
assert run(["git", "remote", "get-url", "origin"]) == REMOTE
assert run(["git", "remote", "get-url", "--push", "origin"]) == REMOTE
assert run(["git", "rev-list", "--all", "--count"]) == "1"
assert run(["git", "diff", "--cached", "--name-only"]) == ""
assert run(["git", "diff", "--name-only"]) == "PROJECT_STATE.md"
checks["baseline_main_remote_unchanged_one_commit_empty_index"] = "PASS"

baseline_hashes = json.loads((ROOT / "docs/data/phase1_artifact_hashes.json").read_text(encoding="utf-8"))["files"]
for name, expected in baseline_hashes.items():
    if name == "PROJECT_STATE.md":
        original = subprocess.check_output(["git", "show", "HEAD:PROJECT_STATE.md"], cwd=ROOT)
        assert hashlib.sha256(original).hexdigest() == expected
        assert (ROOT / name).read_bytes().startswith(original)
    else:
        assert digest(ROOT / name) == expected, name
assert (ROOT / ".gitignore").read_bytes() == subprocess.check_output(["git", "show", "HEAD:.gitignore"], cwd=ROOT)
assert digest(ROOT / "docs/data/phase1_artifact_hashes.json") == "22eae98b521553c31d9746fbe1948837acea1f2131af6c81b0b88b88dbca02d7"
checks["protected_phase0_phase1_metadata_manifests_reports_preserved"] = "PASS"

installer = json.loads((ROOT / "environment/python311_installation.json").read_text(encoding="utf-8-sig"))
assert installer["installer_exit_code"] == 0 and all(installer["preservation_checks"].values())
assert digest(Path(os.environ["LOCALAPPDATA"]) / "Programs/Python/Python313/python.exe").upper() == installer["python313_sha256_before"]
assert run([str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Python/Python313/python.exe"), "--version"]) == "Python 3.13.15"
assert run(["py", "-3.11", "--version"]) == "Python 3.11.9"
assert "include-system-site-packages = false" in (ROOT / ".venv/pyvenv.cfg").read_text(encoding="utf-8")
checks["python311_current_user_python313_preserved_isolated_venv"] = "PASS"

normalize = lambda value: re.sub(r"[-_.]+", "-", value).lower()
installed = {normalize(d.metadata["Name"]): d.version for d in importlib.metadata.distributions()}
lock = (ROOT / "environment/requirements-inference.lock.txt").read_text(encoding="utf-8")
locked = {name: version for name, version in re.findall(r"^([a-z0-9-]+)==([^ ]+) --hash=sha256:[0-9a-f]{64}$", lock, re.M)}
assert installed == locked and len(installed) == 27
packages = json.loads((ROOT / "environment/package_versions.json").read_text(encoding="utf-8"))["packages"]
assert {p["name"]: p["version"] for p in packages} == installed
assert all(re.fullmatch("[0-9a-f]{64}", p["wheel_sha256"]) for p in packages)
assert "triton" not in installed and "torchvision" not in installed and "scikit-learn" not in installed
assert run([sys.executable, "-m", "pip", "--isolated", "check"]) == "No broken requirements found."
checks["all_27_installed_package_versions_match_wheel_hash_lock"] = "PASS"
stack = json.loads((ROOT / "environment/cuda_stack_verification.json").read_text(encoding="utf-8"))
assert stack["status"] == "PASS" and stack["cuda_available"] and stack["cuda_matrix_operation"] == "PASS"
assert stack["compute_capability"] == [12, 0] and "sm_120" in stack["compiled_architectures"]
checks["recorded_actual_blackwell_cuda_execution"] = "PASS"

model = json.loads((ROOT / "environment/model_revision.json").read_text(encoding="utf-8"))
assert model["revision"] == "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
assert model["status"] == "FAIL_STOP_MODEL_WEIGHT_SHA256_MISMATCH"
assert not model["all_upstream_hashes_verified"] and not model["model_loaded"] and not model["remote_model_code_executed"]
model_dir = Path(model["model_directory"])
for item in model["files"]:
    assert (model_dir / item["name"]).stat().st_size == item["bytes"]
    assert digest(model_dir / item["name"]) == item["sha256"]
failed = [f for f in model["files"] if not f["upstream_hash_matches"]]
assert len(failed) == 1 and failed[0]["name"] == "pytorch_model.bin"
assert failed[0]["upstream_expected_digest"] == "f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f"
assert failed[0]["expected_bytes"] == 468320053 and failed[0]["bytes"] == 384811184
assert failed[0]["sha256"] == "44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de"
checks["failed_weight_preserved_unchanged_expected_hash_no_model_execution"] = "PASS_SAFE_STOP"
smoke = json.loads((ROOT / "environment/model_smoke_test.json").read_text(encoding="utf-8"))
gpu = json.loads((ROOT / "environment/gpu_benchmark.json").read_text(encoding="utf-8"))
assert smoke["status"].startswith("NOT_RUN") and not smoke["model_loaded"]
assert gpu["status"].startswith("NOT_RUN") and gpu["tokens_per_second"] is None
checks["no_fabricated_model_parameters_shapes_pad_or_benchmark_results"] = "PASS"

for p in [ROOT / ".venv/Scripts/python.exe", model_dir / "pytorch_model.bin", ROOT / ".cache/installers/python-3.11.9-amd64.exe"]:
    assert subprocess.run(["git", "check-ignore", "--no-index", str(p)], cwd=ROOT, capture_output=True).returncode == 0
assert run(["git", "ls-files", "*.bin", "*.safetensors", "*.fasta", "*.fna", "*.npy", "*.npz"]) == ""
files = []
excluded_dirs = {".git", ".venv", ".cache", ".model_cache", ".hf_cache", "__pycache__"}
for directory, subdirs, names in os.walk(ROOT):
    subdirs[:] = [name for name in subdirs if name not in excluded_dirs]
    for name in names:
        p = Path(directory) / name
        rel = p.relative_to(ROOT).as_posix()
        assert p.suffix.lower() not in {".fasta", ".fa", ".fna", ".fastq", ".fq", ".npy", ".npz"}, rel
        if rel not in {"PROJECT_STATE.md", "PHASE2_ENVIRONMENT_MODEL_REPORT.md"} and rel not in baseline_hashes and rel != "docs/data/phase1_artifact_hashes.json" and rel != ".gitignore":
            assert rel.startswith("environment/"), rel
        if p.suffix in {".json", ".jsonl", ".md", ".py", ".ps1", ".txt", ".in"}:
            p.read_text(encoding="utf-8-sig")
        files.append({"path": rel, "bytes": p.stat().st_size})
checks["runtime_installer_and_weights_ignored_no_genome_or_embedding_artifacts"] = "PASS"
assert run(["git", "ls-remote", "origin"]) == ""
checks["remote_has_no_refs_nothing_pushed"] = "PASS"
run(["git", "status", "--short", "--branch"])
report = {"phase": "PHASE2", "phase2_complete": False,
          "status": "SAFE_STOP_AT_MODEL_WEIGHT_INTEGRITY_BLOCKER",
          "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "checks": checks, "commands": commands, "baseline_commit": BASELINE,
          "model_loading_attempted": False, "synthetic_model_test_run": False,
          "dnabert_gpu_benchmark_run": False, "phase3_started": False,
          "project_file_inventory_excluding_generated_caches": sorted(files, key=lambda x: x["path"]),
          "inventory_excludes_this_new_validation_file_and_append_only_command_journal_changes": True}
(ROOT / "environment/phase2_resume_validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
print(json.dumps({"status": report["status"], "phase2_complete": False, "checks": checks,
                  "artifact_count_before_receipt": len(files)}, indent=2))
