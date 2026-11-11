# Snapshot every irreplaceable artifact (models, adapters, heads, results, manifests, paper) to a sibling folder,
# write a SHA-256 manifest, then mark the copy read-only. Safe to re-run: it only ever copies FROM the project.
param([string]$Tag = "2026-11-11-v2-final")

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$dest = Join-Path (Split-Path $root -Parent) ("capstone-final-BACKUP-" + $Tag)
if (Test-Path $dest) { throw "Backup folder already exists: $dest (refusing to overwrite). Choose another -Tag." }
New-Item -ItemType Directory -Path $dest | Out-Null

# Folders to copy. Genomes and large feature matrices are excluded on purpose: they are re-creatable from the
# accession lists and receipts in data/manifests.
$items = @("outputs", ".model_cache", ".hf_cache", "data\manifests", "data\reports", "data\evidence", "data\demo",
           "configs", "docs", "figures", "paper", "src", "tools", "tests", "frontend", "environment", "test_inputs",
           ".cache\v2\holdout")
foreach ($item in $items) {
    $src = Join-Path $root $item
    if (-not (Test-Path $src)) { "skip (missing): $item" | Tee-Object -FilePath (Join-Path $dest "_backup_log.txt") -Append; continue }
    $dst = Join-Path $dest $item
    robocopy $src $dst /E /COPY:DAT /R:2 /W:2 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $item (exit $LASTEXITCODE)" }
    "copied: $item" | Tee-Object -FilePath (Join-Path $dest "_backup_log.txt") -Append
}
foreach ($file in @("README.md", "HELIXGUARD_COMPLETE_PROJECT_GUIDE.md", "PROJECT_STATE.md", ".gitignore",
                    "MODEL_COMPARISON_HOLDOUT_V2.md", "MODEL_COMPARISON_V2_DEV.md", "MODEL_COMPARISON_V1_VS_V2_DEV.md",
                    "MODEL_COMPARISON_V1_HISTORICAL.md", "TRAINING_PROGRESS.md", "pyproject.toml")) {
    $src = Join-Path $root $file
    if (Test-Path $src) { Copy-Item $src (Join-Path $dest $file) }
}

# SHA-256 manifest of everything copied.
$manifest = Join-Path $dest "MANIFEST_SHA256.txt"
$files = Get-ChildItem $dest -Recurse -File | Where-Object { $_.Name -ne "MANIFEST_SHA256.txt" -and $_.Name -ne "_backup_log.txt" }
$lines = foreach ($f in $files) {
    $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash.ToLower()
    "$h  " + $f.FullName.Substring($dest.Length + 1)
}
$lines | Set-Content -Path $manifest -Encoding ascii

# Verify copy against source for the model-critical folders (byte count + file count).
$report = @()
foreach ($item in @("outputs", ".model_cache", "data\manifests")) {
    $a = Get-ChildItem (Join-Path $root $item) -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum
    $b = Get-ChildItem (Join-Path $dest $item) -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum
    $ok = ($a.Count -eq $b.Count) -and ($a.Sum -eq $b.Sum)
    $report += ("{0,-18} source {1} files / {2} bytes ; backup {3} files / {4} bytes ; match={5}" -f $item, $a.Count, $a.Sum, $b.Count, $b.Sum, $ok)
}
$report | Set-Content (Join-Path $dest "_verify.txt") -Encoding ascii

"BACKUP COMPLETE: $dest ; files hashed: $($files.Count)" | Add-Content (Join-Path $dest "_verify.txt")
# Read-only protection against accidental edits or deletes (done last so the log above can still be written).
Get-ChildItem $dest -Recurse -File | ForEach-Object { $_.IsReadOnly = $true }
Write-Output "BACKUP COMPLETE: $dest"
