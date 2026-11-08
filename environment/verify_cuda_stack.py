"""Fail closed unless the selected official inference stack runs on CUDA sm_120."""
import importlib.metadata
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["HF_HOME"] = str(ROOT / ".hf_cache")
os.environ["TRANSFORMERS_CACHE"] = str(ROOT / ".hf_cache/transformers")
os.environ["HF_MODULES_CACHE"] = str(ROOT / ".hf_cache/modules")
assert Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
assert sys.version_info[:2] == (3, 11) and struct.calcsize("P") == 8
import torch
import transformers
import tokenizers
import numpy
import einops
import huggingface_hub

expected = {"torch": "2.14.1+cu132", "transformers": "4.28.1", "tokenizers": "0.13.3",
            "numpy": "1.26.4", "einops": "0.8.1", "huggingface-hub": "0.25.2"}
for name, version in expected.items():
    assert importlib.metadata.version(name) == version
assert torch.version.cuda == "13.2"
assert torch.cuda.is_available(), "CUDA unavailable; CPU substitution forbidden"
assert torch.cuda.get_device_capability() == (12, 0), "Unexpected GPU capability"
matrix = torch.ones((16, 16), device="cuda")
result = matrix @ matrix
torch.cuda.synchronize()
assert result.device.type == "cuda" and float(result.sum()) == 4096.0
install = json.loads((ROOT / "environment/torch_install_report.json").read_text(encoding="utf-8"))
torch_item = next(item for item in install["install"] if item["metadata"]["name"].lower() == "torch")
wheel_hash = torch_item["download_info"]["archive_info"]["hashes"]["sha256"]
assert wheel_hash == "fe2730eb5199a680d389045d1871762a1a296c48457869c3788574272e3b21c6"
receipt = {"status": "PASS", "python_executable": sys.executable, "python_version": sys.version,
           "architecture_bits": struct.calcsize("P") * 8, "virtual_environment": sys.prefix,
           "base_prefix": sys.base_prefix, "packages": expected, "cuda_available": True,
           "cuda_runtime_from_torch_wheel": torch.version.cuda,
           "gpu_name": torch.cuda.get_device_name(), "compute_capability": list(torch.cuda.get_device_capability()),
           "compiled_architectures": torch.cuda.get_arch_list(),
           "total_gpu_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
           "cuda_matrix_operation": "PASS", "torch_wheel_sha256": wheel_hash,
           "torch_wheel_url": torch_item["download_info"]["url"],
           "torch_index": "https://download.pytorch.org/whl/cu132",
           "system_cuda_toolkit_installed_or_assumed": False}
(ROOT / "environment/cuda_stack_verification.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
print(json.dumps(receipt, indent=2))
