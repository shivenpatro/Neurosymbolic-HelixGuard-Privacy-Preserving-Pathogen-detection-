"""Supplement two un-hashed official-index wheel receipts without reinstalling packages."""
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
assert Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
report = json.loads((ROOT / "environment/torch_install_report.json").read_text(encoding="utf-8"))
output = {}
for item in report["install"]:
    if item["download_info"]["archive_info"].get("hashes", {}).get("sha256"):
        continue
    name, version = item["metadata"]["name"], item["metadata"]["version"]
    assert name.lower() in {"jinja2", "markupsafe"}
    url = item["download_info"]["url"]
    filename = url.rsplit("/", 1)[1]
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as response:
        metadata = json.load(response)
    expected = next(f["digests"]["sha256"] for f in metadata["urls"] if f["filename"].lower() == filename.lower())
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read()
    actual = hashlib.sha256(payload).hexdigest()
    assert actual == expected
    archive = zipfile.ZipFile(io.BytesIO(payload))
    verified = 0
    for member in archive.infolist():
        if member.is_dir() or member.filename.endswith(".dist-info/RECORD"):
            continue
        installed = ROOT / ".venv/Lib/site-packages" / member.filename
        assert installed.is_file() and installed.read_bytes() == archive.read(member), member.filename
        verified += 1
    output[name.lower()] = {"version": version, "wheel_url": url, "sha256": actual,
                            "matched_official_pypi_digest": True, "installed_wheel_files_verified": verified}
(ROOT / "environment/supplemental_wheel_hashes.json").write_text(json.dumps(output, indent=2)+"\n", encoding="utf-8")
print(json.dumps(output, indent=2))
