<#
.SYNOPSIS
    Starts DealMind AI backend (FastAPI) and frontend (Next.js) locally.
#>
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPy)) {
    throw "Backend virtual environment not found. Run .\scripts\setup.ps1 first."
}

$BackendPort = 8000
$FrontendPort = 3000
$EnvFile = Join-Path $RootDir ".env"
if (Test-Path $EnvFile) {
    foreach ($line in Get-Content $EnvFile) {
        if ($line -match "^BACKEND_PORT=(\d+)") { $BackendPort = [int]$Matches[1] }
        if ($line -match "^FRONTEND_PORT=(\d+)") { $FrontendPort = [int]$Matches[1] }
    }
}

Write-Host "Starting DealMind AI Backend on port $BackendPort..." -ForegroundColor Cyan
$beProc = Start-Process -FilePath $VenvPy `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "$BackendPort" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "Starting DealMind AI Frontend on port $FrontendPort..." -ForegroundColor Cyan
$feProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "-p", "$FrontendPort" `
    -WorkingDirectory $FrontendDir `
    -PassThru

try {
    Write-Host "Waiting for backend health check..."
    $beReady = $false
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health" -TimeoutSec 2
            if ($resp.status -eq "ok") { $beReady = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $beReady) { throw "Backend did not become healthy on port $BackendPort." }

    Write-Host "Waiting for frontend health check..."
    $feReady = $false
    for ($i = 0; $i -lt 45; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://127.0.0.1:$FrontendPort/login" -UseBasicParsing -TimeoutSec 2
            if ($r.StatusCode -eq 200) { $feReady = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $feReady) { throw "Frontend did not respond on port $FrontendPort." }

    Write-Host ""
    Write-Host "=== DealMind AI is Running ===" -ForegroundColor Green
    Write-Host "Frontend UI: http://localhost:$FrontendPort"
    Write-Host "Backend API: http://localhost:$BackendPort"
    Write-Host "API Docs:    http://localhost:$BackendPort/docs"
    Write-Host "Demo Login:  admin@dealmind.demo / DemoAdmin!2026"
    Write-Host "Press Ctrl+C to stop both servers."

    while (-not $beProc.HasExited -and -not $feProc.HasExited) {
        Start-Sleep -Seconds 2
    }
} finally {
    if ($beProc -and -not $beProc.HasExited) { Stop-Process -Id $beProc.Id -Force -ErrorAction SilentlyContinue }
    if ($feProc -and -not $feProc.HasExited) { Stop-Process -Id $feProc.Id -Force -ErrorAction SilentlyContinue }
}
