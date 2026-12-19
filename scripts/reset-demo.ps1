param([switch]$Force)
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not $Force) {
    $ans = Read-Host "This will drop and reseed all tables in the configured database. Continue? (y/N)"
    if ($ans -ne "y" -and $ans -ne "Y") { Write-Host "Cancelled."; exit 0 }
}

Push-Location $BackendDir
try {
    & $VenvPy -m app.seed.seed_data --reset
} finally {
    Pop-Location
}
