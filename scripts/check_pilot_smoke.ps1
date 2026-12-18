param([switch] $ApiOnly)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root
$health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 15
if ($health.status -ne 'ok') { throw 'The API health check did not return ok.' }
Write-Host 'API health: passed'

if (-not $ApiOnly) {
    $dashboard = Invoke-WebRequest -Uri 'http://localhost:3000' -UseBasicParsing -TimeoutSec 20
    if ($dashboard.StatusCode -ne 200) { throw 'The dashboard did not return HTTP 200.' }
    Write-Host 'Dashboard page: passed'
}

$output = "evals\results\pilot_smoke_$(Get-Date -Format 'yyyyMMdd_HHmmss_fff').jsonl"
& (Join-Path $PSScriptRoot 'run_local_eval.ps1') -DatasetPath 'evals/pilot_smoke_questions.jsonl' -OutputPath $output
$results = @(Get-Content -LiteralPath (Join-Path $root $output) | ForEach-Object { $_ | ConvertFrom-Json })
if ($results.Count -ne 6 -or @($results | Where-Object status -ne 'passed').Count -gt 0) {
    throw "Pilot answer checks need review. See $output"
}
Write-Host "Pilot smoke checks passed. Report saved to $output"
