<#
.SYNOPSIS
  Creates the Python environment, installs both sets of packages and builds the interface.

.EXAMPLE
  powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1
  powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1 -Dev   # also tests and linters
#>
param([switch]$Dev)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Invoke-Checked([string]$What, [scriptblock]$Command) {
    Write-Host "`n== $What" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE" }
}

$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Invoke-Checked 'Creating .venv (Python 3.11)' { py -3.11 -m venv .venv }
    } else {
        Invoke-Checked 'Creating .venv' { python -m venv .venv }
    }
}

$requirements = if ($Dev) { 'backend\requirements-dev.txt' } else { 'backend\requirements.txt' }
Invoke-Checked 'Installing Python packages' { & $python -m pip install --quiet -r $requirements }

Set-Location (Join-Path $root 'frontend')
# Keeps the build from asking for more memory than a busy 8 GB laptop can promise.
if (-not $env:NODE_OPTIONS) { $env:NODE_OPTIONS = '--max-old-space-size=1024' }
Invoke-Checked 'Installing interface packages' { & npm.cmd ci --no-audit --no-fund }
Invoke-Checked 'Building the interface' { & npm.cmd run build }

Write-Host "`nReady. Start the application with:  powershell -ExecutionPolicy RemoteSigned -File scripts\run.ps1" -ForegroundColor Green
