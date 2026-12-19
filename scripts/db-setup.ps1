<#
.SYNOPSIS
    Helper script to initialize PostgreSQL 15+ database, user, and pgvector extension on Windows.
#>
param(
    [string]$PgUser = "postgres",
    [string]$DbName = "dealmind",
    [string]$AppUser = "dealmind",
    [string]$AppPassword = "dealmind_local_dev"
)

$psql = Get-Command psql -ErrorAction SilentlyContinue
if (-not $psql) {
    $candidates = Get-ChildItem "C:\Program Files\PostgreSQL\*\bin\psql.exe" -ErrorAction SilentlyContinue
    if ($candidates) { $psql = $candidates | Select-Object -Last 1 }
}

if (-not $psql) {
    Write-Host "psql.exe not found. Install PostgreSQL 15+ and pgvector, or use SQLite fallback in .env:" -ForegroundColor Yellow
    Write-Host "  DATABASE_URL=sqlite:///./dealmind.db"
    exit 1
}

Write-Host "Using psql: $($psql.FullName)" -ForegroundColor Cyan
Write-Host "Creating user '$AppUser', database '$DbName', and enabling pgvector extension..."
$sql = @"
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$AppUser') THEN
    CREATE ROLE $AppUser WITH LOGIN PASSWORD '$AppPassword';
  END IF;
END \$\$;
SELECT 'CREATE DATABASE $DbName OWNER $AppUser' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DbName')\gexec
\c $DbName
CREATE EXTENSION IF NOT EXISTS vector;
"@
$sql | & $psql.FullName -U $PgUser -h localhost
Write-Host "Done. Set DATABASE_URL=postgresql+psycopg://$AppUser`:$AppPassword@localhost:5432/$DbName in .env" -ForegroundColor Green
