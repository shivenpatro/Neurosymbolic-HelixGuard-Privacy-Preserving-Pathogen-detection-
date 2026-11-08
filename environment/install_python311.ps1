$ErrorActionPreference = 'Stop'
$taskRoot = 'D:\complete CSE\projects\capstone-final'
if ((Get-Location).Path -ne $taskRoot) { throw 'Wrong workspace' }
$installerPath = Join-Path $taskRoot '.cache\installers\python-3.11.9-amd64.exe'
$targetPath = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311'
if (Test-Path -LiteralPath $targetPath) { throw 'Python311 target unexpectedly exists' }
$expectedHash = '5ee42c4eee1e6b4464bb23722f90b45303f79442df63083f05322f1785f5fdde'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $installerPath).Hash.ToLowerInvariant() -ne $expectedHash) { throw 'Installer hash mismatch' }
$signature = Get-AuthenticodeSignature -LiteralPath $installerPath
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Installer Authenticode check failed' }
$before = @{
  user_path = [Environment]::GetEnvironmentVariable('Path', 'User')
  machine_path = [Environment]::GetEnvironmentVariable('Path', 'Machine')
  user_pathext = [Environment]::GetEnvironmentVariable('PATHEXT', 'User')
  machine_pathext = [Environment]::GetEnvironmentVariable('PATHEXT', 'Machine')
  python313_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe").Hash
}
$associationKeys = @('Registry::HKEY_CURRENT_USER\Software\Classes\.py', 'Registry::HKEY_CURRENT_USER\Software\Classes\.pyw', 'Registry::HKEY_CURRENT_USER\Software\Classes\Python.File\shell\open\command', 'Registry::HKEY_CURRENT_USER\Software\Classes\Python.NoConFile\shell\open\command')
$before.associations = @{}
foreach ($key in $associationKeys) {
  $before.associations[$key] = if (Test-Path -LiteralPath $key) { (Get-Item -LiteralPath $key).GetValue('') } else { $null }
}
$arguments = @('/quiet', 'InstallAllUsers=0', ('TargetDir="' + $targetPath + '"'), 'PrependPath=0', 'AppendPath=0', 'AssociateFiles=0', 'Shortcuts=0', 'Include_launcher=0', 'InstallLauncherAllUsers=0', 'Include_pip=1', 'Include_doc=0', 'Include_test=0', 'Include_tcltk=0', 'Include_tools=0', 'Include_dev=1', 'Include_exe=1', 'Include_lib=1', '/log', ('"' + "$taskRoot\.cache\installers\python311-install.log" + '"'))
$process = Start-Process -FilePath $installerPath -ArgumentList $arguments -WindowStyle Hidden -PassThru -Wait
$after = @{
  user_path = [Environment]::GetEnvironmentVariable('Path', 'User')
  machine_path = [Environment]::GetEnvironmentVariable('Path', 'Machine')
  user_pathext = [Environment]::GetEnvironmentVariable('PATHEXT', 'User')
  machine_pathext = [Environment]::GetEnvironmentVariable('PATHEXT', 'Machine')
  python313_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe").Hash
}
$after.associations = @{}
foreach ($key in $associationKeys) {
  $after.associations[$key] = if (Test-Path -LiteralPath $key) { (Get-Item -LiteralPath $key).GetValue('') } else { $null }
}
$unchanged = @{}
foreach ($name in @('user_path','machine_path','user_pathext','machine_pathext','python313_sha256')) { $unchanged[$name] = $before[$name] -ceq $after[$name] }
$unchanged.file_associations = $true
foreach ($key in $associationKeys) { if ($before.associations[$key] -cne $after.associations[$key]) { $unchanged.file_associations = $false } }
$receipt = @{
  installer_exit_code = $process.ExitCode
  installer_sha256 = $expectedHash
  authenticode_status = $signature.Status.ToString()
  signer = $signature.SignerCertificate.Subject
  target = $targetPath
  arguments = $arguments
  preservation_checks = $unchanged
  python313_sha256_before = $before.python313_sha256
  python313_sha256_after = $after.python313_sha256
}
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$taskRoot\environment\python311_installation.json" -Encoding utf8
$receipt | ConvertTo-Json -Depth 5
if ($process.ExitCode -ne 0) { exit $process.ExitCode }
if ($unchanged.Values -contains $false) { throw 'PATH, association or Python313 preservation check failed' }
