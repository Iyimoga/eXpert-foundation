$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Install and start Docker Desktop before starting eXpert.'
}
if (-not (Test-Path -LiteralPath (Join-Path $root '.env'))) {
    Copy-Item -LiteralPath (Join-Path $root '.env.example') -Destination (Join-Path $root '.env')
    Write-Host 'Created .env from .env.example.'
}
& (Join-Path $PSScriptRoot 'initialize_python.ps1')
$python = Join-Path $root '.venv\Scripts\python.exe'
Write-Host 'Starting PostgreSQL...'
& docker compose up -d postgres
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and retry.' }
$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    & docker compose exec -T postgres pg_isready -U postgres -d expert *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'PostgreSQL did not become ready within 60 seconds.' }
& $python (Join-Path $root 'scripts\setup_local_database.py')
if ($LASTEXITCODE -ne 0) { throw 'Database setup failed.' }
Write-Host 'Local database is ready.'
