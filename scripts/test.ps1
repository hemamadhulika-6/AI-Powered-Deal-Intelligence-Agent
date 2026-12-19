$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host "=== Running Backend Pytest Suite ===" -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $VenvPy -m pytest -v
} finally {
    Pop-Location
}

Write-Host "=== Running Frontend Unit Tests ===" -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    npm test
} finally {
    Pop-Location
}
