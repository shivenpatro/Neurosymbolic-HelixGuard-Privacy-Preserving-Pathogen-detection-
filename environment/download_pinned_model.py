"""Acquire only the reviewed, pinned DNABERT-S files and verify upstream hashes."""
import datetime
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVISION = "00e47f96cdea35e4b6f5df89e5419cbe47d490c6"
MODEL_ID = "zhihan1996/DNABERT-S"
TARGET = ROOT / ".model_cache/DNABERT-S" / REVISION
REVIEW = ROOT / ".cache/source_review/DNABERT-S" / REVISION
NAMES = ["config.json", "tokenizer_config.json", "special_tokens_map.json", "tokenizer.json",
         "configuration_bert.py", "bert_layers.py", "bert_padding.py", "flash_attn_triton.py",
         "README.md", "pytorch_model.bin"]

metadata_url = f"https://huggingface.co/api/models/{MODEL_ID}/revision/{REVISION}?blobs=true"
with urllib.request.urlopen(metadata_url, timeout=40) as response:
    metadata = json.load(response)
assert metadata["sha"] == REVISION
siblings = {item["rfilename"]: item for item in metadata["siblings"]}
review_receipt = json.loads((ROOT / "environment/model_source_review_receipt.json").read_text())
review_hashes = {item["file"]: item["sha256"] for item in review_receipt["files"]}
TARGET.mkdir(parents=True, exist_ok=True)
files = []
for name in NAMES:
    target = TARGET / name
    assert not target.exists(), "Refusing to replace a model artifact"
    upstream = siblings[name]
    if name in review_hashes:
        source = REVIEW / name
        assert hashlib.sha256(source.read_bytes()).hexdigest() == review_hashes[name]
        shutil.copyfile(source, target)
    else:
        temporary = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}",
                                    timeout=90) as response, temporary.open("xb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        temporary.replace(target)
    payload = target.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if upstream.get("lfs"):
        expected = upstream["lfs"]["sha256"]
        assert digest == expected, "LFS SHA-256 mismatch: " + name
        method = "upstream_lfs_sha256"
    else:
        expected = upstream["blobId"]
        git_hash = hashlib.sha1(b"blob " + str(len(payload)).encode() + b"\0" + payload).hexdigest()
        assert git_hash == expected, "Git blob mismatch: " + name
        method = "upstream_git_blob_sha1_plus_recorded_sha256"
    files.append({"name": name, "bytes": len(payload), "sha256": digest,
                  "upstream_expected_digest": expected, "upstream_verification_method": method,
                  "source_url": f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}"})
    print(json.dumps({"file": name, "bytes": len(payload), "sha256": digest, "verified": True}), flush=True)
receipt = {
    "phase": "PHASE2", "status": "DOWNLOADED_HASH_VERIFIED_NOT_YET_LOADED",
    "model_id": MODEL_ID, "revision": REVISION, "requested_revision": REVISION,
    "metadata_url": metadata_url, "license_from_hub_metadata": metadata.get("cardData", {}).get("license"),
    "downloaded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "model_directory": str(TARGET), "files": files, "all_upstream_hashes_verified": True,
    "pinned_custom_source_review_completed_this_phase": True, "remote_model_code_executed": False,
    "actual_loaded_parameter_count": None, "actual_hidden_dimension": None,
}
(ROOT / "environment/model_revision.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
