$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
Set-Location $PSScriptRoot
function Run-Python { & $script:Python @args; if ($LASTEXITCODE -ne 0) { throw "Python command failed: $LASTEXITCODE" } }
$script:Python = 'python'
Run-Python -m venv .build-venv
$script:Python = Join-Path $PSScriptRoot '.build-venv\Scripts\python.exe'
Run-Python -m pip install -r requirements-desktop.txt 'pyinstaller>=6,<7'
Run-Python -m unittest discover -s tests -q
Run-Python -m PyInstaller --noconfirm --clean --windowed --onedir --name FloofyWallet --icon floofywallet/assets/Floofy_Icon.ico --add-data 'floofywallet/assets;floofywallet/assets' desktop_entry.py
Write-Host 'Build complete: dist\FloofyWallet\FloofyWallet.exe'
