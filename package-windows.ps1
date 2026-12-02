$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$source = Join-Path $PSScriptRoot 'dist\FloofyWallet'
if (!(Test-Path (Join-Path $source 'FloofyWallet.exe'))) { throw 'Run build-windows.ps1 first.' }
$out = Join-Path $PSScriptRoot 'release'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$zip = Join-Path $out 'FloofyWallet-1.0.0-Windows.zip'
Compress-Archive -Path $source -DestinationPath $zip -Force
$hash = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLowerInvariant()
"$hash  FloofyWallet-1.0.0-Windows.zip" | Set-Content -Encoding ascii (Join-Path $out 'SHA256SUMS.txt')
Write-Host "Package created: $zip"
