"""Create a hash-locked record of the actual isolated inference environment."""
import importlib.metadata
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
assert Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
normalize = lambda name: re.sub(r"[-_.]+", "-", name).lower()
records = {}
supplemental = json.loads((ROOT / "environment/supplemental_wheel_hashes.json").read_text(encoding="utf-8"))
for name in ["build_tool_install_report.json", "torch_install_report.json", "inference_install_report.json"]:
    report = json.loads((ROOT / "environment" / name).read_text(encoding="utf-8"))
    for item in report["install"]:
        records[(normalize(item["metadata"]["name"]), item["metadata"]["version"])] = item
installed = sorted((normalize(d.metadata["Name"]), d.version) for d in importlib.metadata.distributions())
lines = ["# Verified Python 3.11 Windows x64 inference environment; exact wheel hashes.",
         "# Recreate in an isolated environment: python -m pip install --require-hashes -r this-file",
         "# Includes requested build tooling; no training/frontend/CKKS dependencies.",
         "--index-url https://pypi.org/simple",
         "--extra-index-url https://download.pytorch.org/whl/cu132", "--only-binary=:all:", ""]
packages = []
for name, version in installed:
    item = records[(name, version)]
    download = item["download_info"]
    assert ".whl" in download["url"]
    archive = download["archive_info"]
    digest = archive.get("hashes", {}).get("sha256")
    if digest is None and archive.get("hash"):
        algorithm, digest = archive["hash"].split("=", 1)
        assert algorithm == "sha256"
    if digest is None:
        extra = supplemental[name]
        assert extra["version"] == version and extra["wheel_url"] == download["url"]
        assert extra["matched_official_pypi_digest"] and extra["installed_wheel_files_verified"] > 0
        digest = extra["sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", digest)
    lines.append(f"{name}=={version} --hash=sha256:{digest}")
    packages.append({"name": name, "version": version, "wheel_url": download["url"], "wheel_sha256": digest})
(ROOT / "environment/requirements-inference.lock.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")
(ROOT / "environment/package_versions.json").write_text(json.dumps({"python_executable": sys.executable,
    "python_version": sys.version, "virtual_environment": sys.prefix, "base_prefix": sys.base_prefix,
    "packages": packages}, indent=2)+"\n", encoding="utf-8")
print(json.dumps({"package_count": len(packages), "all_exact_wheel_hashes_recorded": True,
                  "packages": [{"name": p["name"], "version": p["version"]} for p in packages]}, indent=2))
