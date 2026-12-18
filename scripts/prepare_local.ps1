$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
    throw "Docker Desktop is required for the local PostgreSQL database. Install and start Docker Desktop, then run this script again."
}

if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
    Write-Host "Created .env from .env.example. Review local settings if you changed them."
}

$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCommand) {
    throw "Python is not available. Activate the project environment with '.venv\Scripts\Activate.ps1', then retry."
}
$expectedVenv = (Join-Path $root ".venv")
$activePrefix = & python -c "import sys; print(sys.prefix)"
if ($LASTEXITCODE -ne 0 -or [System.IO.Path]::GetFullPath($activePrefix.Trim()) -ne [System.IO.Path]::GetFullPath($expectedVenv)) {
    throw "The project virtual environment is not active. Run '.venv\Scripts\Activate.ps1' first. If Python reports a missing installation, recreate .venv using the recovery steps in README.md."
}

Write-Host "Starting the local PostgreSQL/pgvector database..."
& docker compose up -d postgres
if ($LASTEXITCODE -ne 0) { throw "Docker could not start PostgreSQL. Confirm Docker Desktop is running, then retry." }

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    & docker compose exec -T postgres pg_isready -U postgres -d expert *> $null
    if ($LASTEXITCODE -eq 0) {
        $ready = $true
        break
    }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw "PostgreSQL did not become ready within 60 seconds. Check Docker Desktop and run 'docker compose logs postgres'." }

Write-Host "Applying any pending database migrations..."
& python (Join-Path $root "scripts\setup_local_database.py")
if ($LASTEXITCODE -ne 0) { throw "Database setup failed. Fix the reported configuration issue, then rerun scripts\prepare_local.ps1." }

Write-Host "Local database is ready. Start the API and dashboard in their usual PowerShell windows."
