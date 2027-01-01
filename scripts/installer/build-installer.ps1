# Build the Windows installer with version+build naming (ai-profile-hub-VERSION-buildN-windows-x64-setup.exe)
# and keep only the current one: scripts/build.py resets setups/installers, and any older file left there
# is removed. The build number is the git commit count, embedded in the package and shown in the Hub UI.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\installer\build-installer.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Missing virtual environment: $python. Create .venv and install requirements-dev.txt first." }
& $python (Join-Path $root 'scripts\build.py')
if ($LASTEXITCODE -ne 0) { throw "scripts/build.py failed (exit $LASTEXITCODE)." }
$installers = Join-Path $root 'setups\installers'
$current = Get-ChildItem $installers -Filter '*.exe' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $current) { throw "No installer was produced in $installers." }
Get-ChildItem $installers -File | Where-Object { $_.FullName -ne $current.FullName } | Remove-Item -Force
Write-Host "Installer: $($current.FullName)"
Write-Host "SHA-256:   $((Get-FileHash $current.FullName -Algorithm SHA256).Hash)"
