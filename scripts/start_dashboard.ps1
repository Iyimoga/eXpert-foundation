$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location (Join-Path $root 'apps/dashboard')
if (-not (Test-Path -LiteralPath 'node_modules')) {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Dashboard dependency installation failed.' }
}
& npm.cmd run dev
if ($LASTEXITCODE -ne 0) { throw 'The dashboard stopped with an error.' }
