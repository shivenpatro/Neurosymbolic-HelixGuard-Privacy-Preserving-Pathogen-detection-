$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
if ((Get-Location).Path -ne $taskRoot) { throw 'Wrong workspace' }
. "$taskRoot\.venv\Scripts\Activate.ps1"
$expectedPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if ((Get-Command python).Source -ne $expectedPython) { throw 'Activated interpreter mismatch' }
& python -B "$PSScriptRoot\dnabert_s_smoke.py"
exit $LASTEXITCODE
