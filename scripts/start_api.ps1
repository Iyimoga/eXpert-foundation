$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root
& (Join-Path $PSScriptRoot 'prepare_local.ps1')
& (Join-Path $root '.venv\Scripts\python.exe') -m uvicorn app.main:app --reload --app-dir apps/api
if ($LASTEXITCODE -ne 0) { throw 'The API stopped with an error.' }
