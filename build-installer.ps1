param([string]$Compiler)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$source = Join-Path $PSScriptRoot 'dist\FloofyWallet'
if (!(Test-Path (Join-Path $source 'FloofyWallet.exe')) -or !(Test-Path (Join-Path $source '_internal'))) { throw 'Build the complete one-folder application first.' }
if (Get-ChildItem -LiteralPath $source -Recurse -Force -File | Where-Object { $_.Extension -in '.floofvault','.sqlite','.sqlite3','.db','.wif','.pem','.key' -or $_.Name -match '^\.env($|\.)' }) { throw 'Potential private data found in dist. Use a clean build.' }
if (!$Compiler) {
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { $Compiler = $cmd.Source }
    else {
        $roots = @(${env:ProgramFiles},${env:ProgramFiles(x86)},(Join-Path $env:LOCALAPPDATA 'Programs')) | Where-Object { $_ }
        foreach ($root in $roots) {
            foreach ($version in @('Inno Setup 7','Inno Setup 6')) {
                $candidate = Join-Path $root "$version\ISCC.exe"
                if (Test-Path $candidate) { $Compiler = $candidate; break }
            }
            if ($Compiler) { break }
        }
    }
}
if (!$Compiler -or !(Test-Path $Compiler)) { throw 'Install Inno Setup or supply -Compiler with the full ISCC.exe path.' }
$out = Join-Path $PSScriptRoot 'release'
$zip = Join-Path $out 'FloofyWallet-1.0.0-Windows.zip'
if (!(Test-Path $zip)) { throw 'Run package-windows.ps1 first.' }
& $Compiler (Join-Path $PSScriptRoot 'FloofyWallet.iss')
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed: $LASTEXITCODE" }
$setup = Join-Path $out 'FloofyWallet-1.0.0-Setup.exe'
if (!(Test-Path $setup)) { throw 'Installer not found.' }
@($zip,$setup) | ForEach-Object { '{0}  {1}' -f (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash.ToLowerInvariant(), (Split-Path $_ -Leaf) } | Set-Content -Encoding ascii (Join-Path $out 'SHA256SUMS.txt')
Write-Host "Installer created: $setup"
