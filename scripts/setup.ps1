<#
.SYNOPSIS
    DealMind AI local setup script (Windows PowerShell, no containers).
.EXAMPLE
    Set-ExecutionPolicy -Scope Process Bypass
    .\scripts\setup.ps1
#>
param(
    [switch]$SkipFrontendInstall
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$EnvFile = Join-Path $RootDir ".env"
$EnvExample = Join-Path $RootDir ".env.example"

Write-Host "=== DealMind AI Local Setup ===" -ForegroundColor Cyan

# 1. Check Python & Node
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) { throw "Python 3.11+ is required on PATH." }
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) { throw "Node.js 20+ is required on PATH." }

Write-Host "Python: $(python --version)"
Write-Host "Node:   $(node --version)"

# 2. Copy .env.example -> .env if missing
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created .env from .env.example" -ForegroundColor Green
}

# 3. Backend virtualenv & requirements
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "Creating Python virtual environment in backend\.venv..."
    python -m venv $VenvDir
}
Write-Host "Installing backend Python dependencies..."
& $VenvPy -m pip install --upgrade pip --quiet
& $VenvPy -m pip install -r (Join-Path $BackendDir "requirements.txt") --quiet

# 4. Check PostgreSQL reachability if configured in .env; fall back to SQLite if unreachable
$envContent = Get-Content $EnvFile -Raw
if ($envContent -match "DATABASE_URL=postgresql") {
    $pgReachable = $false
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $ar = $tcp.BeginConnect("127.0.0.1", 5432, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne(1500, $false) -and $tcp.Connected) {
            $pgReachable = $true
        }
        $tcp.Close()
    } catch { $pgReachable = $false }

    if (-not $pgReachable) {
        Write-Warning "PostgreSQL on localhost:5432 is not reachable. Switching .env DATABASE_URL to SQLite fallback (sqlite:///./dealmind.db)."
        $envContent = $envContent -replace "DATABASE_URL=postgresql[^\r\n]*", "DATABASE_URL=sqlite:///./dealmind.db"
        Set-Content -Path $EnvFile -Value $envContent -Encoding UTF8
    }
}

# 5. Alembic migrations & demo seed
Push-Location $BackendDir
try {
    Write-Host "Running Alembic database migrations..."
    & $VenvPy -m alembic upgrade head
    Write-Host "Seeding demonstration data (idempotent)..."
    & $VenvPy -m app.seed.seed_data
} finally {
    Pop-Location
}

# 6. Frontend npm install
if (-not $SkipFrontendInstall) {
    Push-Location $FrontendDir
    try {
        Write-Host "Installing frontend Node.js dependencies..."
        npm install --no-audit --no-fund
    } finally {
        Pop-Location
    }
}

# 7. Summary
$finalEnv = Get-Content $EnvFile -Raw
$dbLine = ($finalEnv -split "`n" | Where-Object { $_ -match "^DATABASE_URL=" } | Select-Object -First 1)
$aiLine = ($finalEnv -split "`n" | Where-Object { $_ -match "^AI_PROVIDER=" } | Select-Object -First 1)
Write-Host ""
Write-Host "=== Setup Complete ===" -ForegroundColor Green
Write-Host "Database: $dbLine"
Write-Host "AI Mode:  $aiLine (local deterministic when no external keys are set)"
Write-Host "Next step: .\scripts\start.ps1" -ForegroundColor Cyan
