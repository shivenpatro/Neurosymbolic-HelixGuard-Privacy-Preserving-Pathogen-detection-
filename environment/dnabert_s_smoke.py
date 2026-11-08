"""Synthetic-only frozen DNABERT-S CUDA smoke test. No FASTA, cohort cache or head."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["HF_HOME"] = str(ROOT / ".hf_cache")
os.environ["TRANSFORMERS_CACHE"] = str(ROOT / ".hf_cache/transformers")
os.environ["HF_MODULES_CACHE"] = str(ROOT / ".hf_cache/modules")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"

import datetime
import hashlib
import importlib.metadata
import io
import json
import logging
import random
import statistics
import sys
import time
import traceback
import warnings

REVISION = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
MODEL = ROOT / ".model_cache/DNABERT-S" / REVISION
TOLERANCE = {"absolute": 1e-5, "relative": 1e-5}
report = {"phase": "PHASE2B", "status": "RUNNING", "synthetic_only": True,
          "model_id": "zhihan1996/DNABERT-S", "revision": REVISION,
          "stage": "pre_import_integrity", "model_loaded": False,
          "remote_model_code_executed": False, "warnings": [], "network_attempts": [],
          "custom_source_execution": [], "checkpoint_open_paths": [],
          "synthetic_fixtures": [], "input_behavior": [], "measurements": [],
          "pathogenicity_predictions_made": False, "tolerance": TOLERANCE,
          "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
receipt = None
transformer_log = io.StringIO()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_local_files():
    global receipt
    receipt = json.loads((ROOT / "environment/model_revision.json").read_text(encoding="utf-8"))
    review = json.loads((ROOT / "environment/model_source_review_receipt.json").read_text(encoding="utf-8"))
    assert receipt["revision"] == review["revision"] == REVISION
    assert receipt["all_upstream_hashes_verified"]
    assert Path(receipt["model_directory"]).resolve() == MODEL.resolve()
    verified = []
    for item in receipt["files"]:
        path = MODEL / item["name"]
        assert path.name == item["name"] and path.parent == MODEL
        assert item["upstream_hash_matches"] and path.stat().st_size == item["bytes"]
        assert digest(path) == item["sha256"]
        if item["name"] == "pytorch_model.bin":
            assert item["bytes"] == item["expected_bytes"] == 468320053
            assert item["sha256"] == item["upstream_expected_digest"] == "f3cfc3d0541859df64759e758cc4bc40fe1d5760799a7d098a9f9f09501c1e5f"
        verified.append({"name": item["name"], "bytes": item["bytes"], "sha256": item["sha256"]})
    assert len(verified) == 10 and any(f["name"] == "pytorch_model.bin" for f in verified)
    for item in review["files"]:
        assert digest(MODEL / item["file"]) == item["sha256"]
        assert (MODEL / item["file"]).stat().st_size == item["bytes"]
    rejected = Path(receipt["rejected_artifact"]["path"])
    assert rejected.resolve() != (MODEL / "pytorch_model.bin").resolve()
    assert rejected.stat().st_size == receipt["rejected_artifact"]["bytes"] == 384811184
    assert digest(rejected) == receipt["rejected_artifact"]["sha256"] == "44a46912571a97f1a348c9a6a737adb68ac3575b479e50f7b44b6d5c72ddc6de"
    report["pre_import_integrity"] = {"status": "PASS", "files": verified,
                                      "source_review_revision": review["revision"],
                                      "rejected_file_separate_and_hash_verified": True}
    expected_source = {f["name"]: f["sha256"] for f in verified if f["name"].endswith(".py")}

    def execution_boundary(event, args):
        if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo"}:
            report["network_attempts"].append({"event": event})
            raise RuntimeError("Network access forbidden during local synthetic smoke test")
        if event == "exec":
            path = Path(args[0].co_filename)
            if path.name in expected_source and (path.is_relative_to(MODEL) or path.is_relative_to(ROOT / ".hf_cache/modules")):
                assert digest(path) == expected_source[path.name], "Custom source execution hash mismatch"
                report["custom_source_execution"].append({"path": str(path), "sha256": expected_source[path.name]})
                report["remote_model_code_executed"] = True
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0]))
            if path.name.startswith("pytorch_model.rejected"):
                raise RuntimeError("Rejected checkpoint access forbidden after pre-import hash check")
            if path.name == "pytorch_model.bin":
                assert path.resolve() == (MODEL / "pytorch_model.bin").resolve()
                report["checkpoint_open_paths"].append(str(path))
    sys.addaudithook(execution_boundary)


original_showwarning = warnings.showwarning
def record_warning(message, category, filename, lineno, file=None, line=None):
    report["warnings"].append({"message": str(message), "category": category.__name__,
                               "filename": filename, "line": lineno})
    original_showwarning(message, category, filename, lineno, file, line)
warnings.showwarning = record_warning
warnings.simplefilter("always")


def save_report():
    report["transformers_loading_log"] = transformer_log.getvalue()
    (ROOT / "environment/model_smoke_test.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    verify_local_files()
    save_report()
    report["stage"] = "dependency_import_and_cuda"
    import torch
    from transformers import AutoModel, AutoTokenizer
    handler = logging.StreamHandler(transformer_log)
    logging.getLogger("transformers").addHandler(handler)
    assert torch.cuda.is_available(), "CUDA is required; CPU substitution forbidden"
    assert torch.cuda.get_device_capability(0) == (12, 0)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.manual_seed(20261106)
    torch.cuda.manual_seed_all(20261106)
    report["deterministic_settings"] = {"seed": 20261106, "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "cublas_workspace_config": os.environ["CUBLAS_WORKSPACE_CONFIG"], "tf32_matmul": False,
        "tf32_cudnn": False, "cudnn_benchmark": False, "tolerance": TOLERANCE}
    report["device"] = torch.cuda.get_device_name(0)
    report["compute_capability"] = list(torch.cuda.get_device_capability(0))
    report["packages"] = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    def memory():
        torch.cuda.synchronize()
        free, total = torch.cuda.mem_get_info()
        return {"allocated_bytes": torch.cuda.memory_allocated(), "reserved_bytes": torch.cuda.memory_reserved(),
                "device_free_bytes": free, "device_total_bytes": total}
    report["gpu_memory_before_loading"] = memory()
    report["stage"] = "tokenizer_loading"
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL), trust_remote_code=True, local_files_only=True)
    report["tokenizer_loaded"] = True
    report["stage"] = "model_loading"
    save_report()
    tick = time.perf_counter()
    model, loading_info = AutoModel.from_pretrained(str(MODEL), trust_remote_code=True,
                                                   local_files_only=True, output_loading_info=True)
    report["model_loading_seconds_including_local_file_access"] = time.perf_counter() - tick
    report["model_loaded"] = True
    report["checkpoint_loading_info"] = loading_info
    save_report()
    assert not loading_info.get("error_msgs") and not loading_info.get("mismatched_keys")
    missing_encoder = [key for key in loading_info.get("missing_keys", []) if not key.startswith("pooler.")]
    assert not missing_encoder, "Pretrained encoder keys missing: " + repr(missing_encoder)
    model.requires_grad_(False)
    model.eval()
    model.to("cuda")
    assert not model.training and not any(p.requires_grad for p in model.parameters())
    assert all(p.device.type == "cuda" for p in model.parameters())
    report["gpu_memory_after_loading_on_cuda"] = memory()
    report["actual_loaded_parameter_count"] = sum(p.numel() for p in model.parameters())
    report["actual_layers"] = len(model.encoder.layer)
    report["actual_attention_heads_per_layer"] = [layer.attention.self.num_attention_heads for layer in model.encoder.layer]
    report["embedding_weight_shape"] = list(model.embeddings.word_embeddings.weight.shape)
    report["model_eval_enabled"] = not model.training
    report["all_parameters_frozen"] = not any(p.requires_grad for p in model.parameters())
    report["all_parameter_devices"] = sorted({str(p.device) for p in model.parameters()})
    assert report["actual_layers"] == 12 and report["actual_attention_heads_per_layer"] == [12] * 12
    assert model.config.hidden_size == 768
    assert tokenizer.pad_token_id == 3 and model.config.pad_token_id == 0
    assert model.embeddings.word_embeddings.padding_idx == 0
    module = sys.modules[model.__class__.__module__]
    assert module.flash_attn_qkvpacked_func is None, "Expected reviewed PyTorch CUDA attention path"
    report["attention_backend"] = "reviewed_upstream_pytorch_attention_on_cuda_no_triton"
    report["stage"] = "synthetic_fixtures"
    save_report()

    def normalize(sequence):
        if not isinstance(sequence, str) or not sequence:
            raise ValueError("DNA input must be a nonempty string")
        normalized = sequence.upper()
        bad = sorted(set(normalized) - set("ACGT"))
        if bad:
            raise ValueError("Unsupported DNA characters: " + ",".join(bad))
        return normalized

    def encode(sequences):
        sequences = [normalize(s) for s in sequences]
        encoded = tokenizer(sequences, padding=True, truncation=False,
                            return_special_tokens_mask=True, return_tensors="pt")
        if encoded["input_ids"].shape[1] > 512:
            raise ValueError("Smoke policy permits at most 512 tokens including special tokens")
        assert not (encoded["input_ids"] == tokenizer.unk_token_id).any()
        return {key: value.to("cuda") for key, value in encoded.items()}

    def pool(hidden, encoded):
        keep = encoded["attention_mask"].bool() & ~encoded["special_tokens_mask"].bool()
        assert (keep.sum(dim=1) > 0).all()
        return (hidden * keep.unsqueeze(-1)).sum(dim=1) / keep.sum(dim=1, keepdim=True)

    def infer(encoded, validate=True):
        with torch.inference_mode():
            assert torch.is_inference_mode_enabled()
            hidden = model(**{k: v for k, v in encoded.items() if k != "special_tokens_mask"})[0]
            # The same mask/denominator can be prepared outside the timed scope.
            keep = encoded["attention_mask"].bool() & ~encoded["special_tokens_mask"].bool()
            vector = (hidden * keep.unsqueeze(-1)).sum(dim=1) / keep.sum(dim=1, keepdim=True)
            if validate:
                assert hidden.shape[-1] == 768 and torch.isfinite(hidden).all()
                assert vector.shape == (encoded["input_ids"].shape[0], 768) and torch.isfinite(vector).all()
                report["observed_hidden_dimension"] = hidden.shape[-1]
            return hidden, vector

    rng = random.Random(20261106)
    short = "ACGTAGCATCGGATCT" * 4
    long_dna = "".join(rng.choice("ACGT") for _ in range(4096))
    # Use original A/C/G/T bases directly, never vocabulary token text reconstruction.
    boundary = None
    for base_count in range(len(short) + 1, len(long_dna) + 1):
        candidate = long_dna[:base_count]
        token_count = len(tokenizer.encode(candidate, add_special_tokens=True, truncation=False))
        if token_count == 512:
            boundary = candidate
            break
    assert boundary is not None, "Could not construct a valid 512-token synthetic fixture"
    fixtures = [short, boundary]
    assert all(sequence and set(sequence) <= set("ACGT") for sequence in fixtures + [long_dna])
    report["fixture_generation"] = {"method": "deterministic ACGT base strings; direct prefix search for exactly 512 total tokens",
                                     "only_ACGT_confirmed": True, "boundary_total_tokens": len(tokenizer.encode(boundary)),
                                     "no_real_sequence_source": True}
    individuals = []
    fixture_info = []
    for name, sequence in zip(("short_synthetic", "bounded_synthetic"), fixtures):
        encoded = encode([sequence])
        hidden, vector = infer(encoded)
        individuals.append(vector.clone())
        repeated_hidden, repeated = infer(encoded)
        fixture_info.append({"name": name, "sequence": sequence, "bases": len(sequence),
                             "tokens_including_specials": int(encoded["attention_mask"].sum()),
                             "pooled_token_count": int((encoded["attention_mask"].bool() &
                                                        ~encoded["special_tokens_mask"].bool()).sum()),
                             "hidden_shape": list(hidden.shape), "embedding_shape": list(vector.shape),
                             "repeat_max_abs_error": float((vector - repeated).abs().max()),
                             "embedding_sha256": hashlib.sha256(vector.cpu().numpy().tobytes()).hexdigest()})
        report["synthetic_fixtures"] = fixture_info
        save_report()
        assert torch.allclose(vector, repeated, atol=1e-5, rtol=1e-5)
    batch = encode(fixtures)
    batch_hidden, batch_vector = infer(batch)
    reference = torch.cat(individuals)
    report["individual_vs_padded_batch_max_abs_error"] = float((reference-batch_vector).abs().max())
    report["padded_batch"] = {"input_ids": batch["input_ids"].cpu().tolist(),
                              "attention_mask": batch["attention_mask"].cpu().tolist(),
                              "special_tokens_mask": batch["special_tokens_mask"].cpu().tolist(),
                              "hidden_shape": list(batch_hidden.shape), "embedding_shape": list(batch_vector.shape)}
    save_report()
    assert torch.allclose(reference, batch_vector, atol=1e-5, rtol=1e-5)
    assert (batch["attention_mask"] == 0).any()
    assert (batch["input_ids"][batch["attention_mask"] == 0] == 3).all()
    alternate = {k: v.clone() for k, v in batch.items()}
    alternate["input_ids"][alternate["attention_mask"] == 0] = 0
    _, alternate_vector = infer(alternate)
    report["masked_pad3_vs_masked_id0_max_abs_error"] = float((batch_vector-alternate_vector).abs().max())
    save_report()
    assert torch.allclose(batch_vector, alternate_vector, atol=1e-5, rtol=1e-5)
    perturbed = batch_hidden.clone()
    excluded = ~(batch["attention_mask"].bool() & ~batch["special_tokens_mask"].bool())
    perturbed[excluded] = 1e6
    assert torch.equal(pool(perturbed, batch), batch_vector)
    report["pooling_exclusion_perturbation_test"] = "PASS"
    lowercase = encode([short.lower()])
    _, lowercase_vector = infer(lowercase)
    assert torch.allclose(individuals[0], lowercase_vector, atol=1e-5, rtol=1e-5)
    report["lowercase_matches_uppercase"] = True
    report["lowercase_max_abs_error"] = float((individuals[0]-lowercase_vector).abs().max())
    report["stage"] = "input_validation"

    behavior = []
    for name, sequence in [("lowercase", "acgtacgt"), ("ambiguity_N", "ACGTNNACGT"),
                           ("invalid_X", "ACGTXACGT"), ("punctuation", "ACGT!"), ("empty", "")]:
        raw_ids = tokenizer.encode(sequence)
        entry = {"case": name, "input": sequence, "raw_tokenizer_ids": raw_ids,
                 "raw_tokenizer_tokens": tokenizer.convert_ids_to_tokens(raw_ids),
                 "raw_contains_unk": tokenizer.unk_token_id in raw_ids}
        try:
            entry["normalized"] = normalize(sequence)
            entry["wrapper_behavior"] = "ACCEPT_UPPERCASE_NORMALIZATION"
            assert name == "lowercase"
        except ValueError as error:
            entry["wrapper_behavior"] = "REJECT"
            entry["error"] = str(error)
            assert name != "lowercase"
        behavior.append(entry)
        report["input_behavior"] = behavior
    try:
        encode([long_dna])
        raise AssertionError("Over-budget input should have been rejected")
    except ValueError as error:
        assert "512 tokens" in str(error)
        budget_rejection = str(error)
    report["over_budget_input"] = {"bases": len(long_dna), "tokens_including_specials": len(tokenizer.encode(long_dna)),
                                  "outcome": "REJECT", "error": budget_rejection, "silent_truncation": False}
    report["stage"] = "benchmark"
    save_report()

    measurements = []
    for batch_size, sequences in [(1, [boundary]), (2, fixtures)]:
        encoded = encode(sequences)
        for _ in range(3):
            infer(encoded, validate=False)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        allocated_before = torch.cuda.memory_allocated()
        samples = []
        for _ in range(20):
            torch.cuda.synchronize()
            tick = time.perf_counter()
            hidden, vector = infer(encoded, validate=False)
            torch.cuda.synchronize()
            samples.append(time.perf_counter() - tick)
            assert torch.isfinite(hidden).all() and torch.isfinite(vector).all()
        nonpad_tokens = int(encoded["attention_mask"].sum())
        mean_seconds = statistics.mean(samples)
        measurements.append({"batch_size": batch_size, "input_shape": list(encoded["input_ids"].shape),
                             "nonpadding_tokens_including_specials": nonpad_tokens,
                             "latency_mean_ms": 1000 * mean_seconds,
                             "latency_median_ms": 1000 * statistics.median(samples),
                             "latency_min_ms": 1000 * min(samples),
                             "tokens_per_second": nonpad_tokens / mean_seconds,
                             "sequences_per_second": batch_size / mean_seconds,
                             "allocated_before_bytes": allocated_before,
                             "peak_allocated_gpu_memory_bytes": torch.cuda.max_memory_allocated(),
                             "peak_reserved_gpu_memory_bytes": torch.cuda.max_memory_reserved(),
                             "samples": 20, "warmup_runs": 3,
                             "individual_latency_ms": [1000*s for s in samples]})
        report["measurements"] = measurements
        save_report()
    packages = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    report.update(status="PASS", success=True, model_loaded=True, cuda_required=True,
                  model_eval_enabled=True, inference_mode_enabled=True,
                  all_parameters_frozen=True, actual_loaded_parameter_count=sum(p.numel() for p in model.parameters()),
                  hidden_dimension=report["observed_hidden_dimension"], dtype=str(next(model.parameters()).dtype),
                  device=torch.cuda.get_device_name(0), compute_capability=list(torch.cuda.get_device_capability()),
                  attention_backend="reviewed_upstream_pytorch_attention_on_cuda_no_triton",
                  pooling_method="mean over attention_mask==1 and special_tokens_mask==0",
                  preprocessing_behavior="uppercase ACGT; reject non-ACGT and empty; no silent truncation; max 512 total tokens",
                  synthetic_fixtures=fixture_info, input_behavior=behavior, packages=packages,
                  individual_vs_padded_batch_max_abs_error=float((reference-batch_vector).abs().max()),
                  masked_pad3_vs_masked_id0_max_abs_error=float((batch_vector-alternate_vector).abs().max()),
                  pad_compatibility={"tokenizer_pad_id": 3, "model_config_pad_id": 0,
                                     "embedding_padding_idx": 0, "upstream_configuration_changed": False,
                                     "explicit_tokenizer_attention_mask": True,
                                     "special_and_padding_exclusion_perturbation_test": "PASS"},
                  lowercase_matches_uppercase=True, over_budget_rejection=budget_rejection,
                  completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    report["stage"] = "complete"
    receipt.update(status="LOADED_AND_SYNTHETIC_CUDA_SMOKE_PASSED", remote_model_code_executed=True,
                   model_loaded=True, phase2b_owner_approval_required=False, phase2b_owner_approval_received=True,
                   actual_loaded_parameter_count=report["actual_loaded_parameter_count"], actual_hidden_dimension=report["observed_hidden_dimension"])
    (ROOT / "environment/model_revision.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    benchmark = {"phase": "PHASE2B", "status": "PASS", "synthetic_only": True,
                 "gpu_name": torch.cuda.get_device_name(0), "compute_capability": list(torch.cuda.get_device_capability()),
                 "pytorch_version": torch.__version__, "pytorch_cuda_runtime": torch.version.cuda,
                 "dtype": "float32", "measurements": measurements,
                 "gpu_memory_before_loading": report["gpu_memory_before_loading"],
                 "gpu_memory_after_loading_on_cuda": report["gpu_memory_after_loading_on_cuda"],
                 "timing_scope": "synchronized CUDA model forward plus masked pooling; excludes tokenization, host/device input transfer, file access, loading and external finite checks; upstream model may internally synchronize",
                 "memory_scope": "process allocated/reserved peaks include loaded model and live test tensors; not total device usage",
                 "completed_at_utc": report["completed_at_utc"]}
    (ROOT / "environment/gpu_benchmark.json").write_text(json.dumps(benchmark, indent=2)+"\n", encoding="utf-8")
    save_report()
    print(json.dumps({"status": "PASS", "parameters": report["actual_loaded_parameter_count"],
                      "fixtures": [{k: v for k, v in f.items() if k != "sequence"} for f in fixture_info],
                      "batch_error": report["individual_vs_padded_batch_max_abs_error"],
                      "measurements": measurements}, indent=2))


try:
    main()
except Exception as error:
    report.update(status="FAIL_STOP", success=False, error=repr(error), traceback=traceback.format_exc(),
                  completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    if receipt is not None:
        receipt.update(status="PHASE2B_FAIL_STOP", model_loaded=report["model_loaded"],
                       remote_model_code_executed=report["remote_model_code_executed"],
                       phase2b_owner_approval_required=False, phase2b_owner_approval_received=True,
                       phase2b_failure_stage=report["stage"], phase2b_error=repr(error),
                       actual_loaded_parameter_count=report.get("actual_loaded_parameter_count"),
                       actual_hidden_dimension=report.get("observed_hidden_dimension"))
        (ROOT / "environment/model_revision.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    benchmark = {"phase": "PHASE2B", "status": "NOT_RUN_OR_PARTIAL_PHASE2B_FAILED", "synthetic_only": True,
                 "failure_stage": report["stage"], "error": repr(error),
                 "gpu_memory_before_loading": report.get("gpu_memory_before_loading"),
                 "gpu_memory_after_loading_on_cuda": report.get("gpu_memory_after_loading_on_cuda"),
                 "measurements": report["measurements"], "model_loaded": report["model_loaded"],
                 "actual_cuda_stack_validation": "PASS_HISTORICAL_NOT_A_MODEL_BENCHMARK"}
    (ROOT / "environment/gpu_benchmark.json").write_text(json.dumps(benchmark, indent=2)+"\n", encoding="utf-8")
    save_report()
    raise
