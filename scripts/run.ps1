<#
.SYNOPSIS
  Serves the application (API and built interface) on http://localhost:8000.

.DESCRIPTION
  RE_PORT changes the port.  RE_HOST changes the address it listens on; there is no
  authentication, so only use an address other than this machine on a network you trust.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'No .venv yet: run scripts\setup.ps1 first.' }
if (-not (Test-Path (Join-Path $root 'frontend\dist\index.html'))) {
    Write-Warning 'The interface is not built, so only the API will answer. Run scripts\setup.ps1.'
}

$port = if ($env:RE_PORT) { $env:RE_PORT } else { '8000' }
$address = if ($env:RE_HOST) { $env:RE_HOST } else { '127.0.0.1' }
Write-Host "Reality Engine on http://localhost:$port  (Ctrl+C stops it)" -ForegroundColor Cyan
& $python -m uvicorn app.main:create_app --factory --app-dir (Join-Path $root 'backend') --host $address --port $port
