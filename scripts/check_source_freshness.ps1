param(
    [ValidateRange(1, 8760)] [int] $MaximumAgeHours = 24,
    [ValidateRange(1, 1440)] [int] $IntervalMinutes = 60,
    [switch] $Watch,
    [switch] $DryRun,
    [switch] $Force
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'source_freshness.psm1') -Force
$api = 'http://127.0.0.1:8000/api/v1'

function Invoke-SourceFreshnessCheck {
    $workspaces = Invoke-RestMethod -Uri "$api/workspaces" -TimeoutSec 20
    $failures = 0
    $dueCount = 0
    foreach ($workspace in $workspaces.workspaces) {
        foreach ($assistant in $workspace.assistants) {
            $base = "$api/organizations/$($workspace.organization.id)/assistants/$($assistant.id)/sources"
            $response = Invoke-RestMethod -Uri $base -TimeoutSec 20
            foreach ($source in $response.sources) {
                $due = Test-SourceRefreshDue -Source $source -Now ([datetimeoffset]::UtcNow) -MaximumAge ([timespan]::FromHours($MaximumAgeHours))
                if ($Force -and $source.status -eq 'ready' -and $source.url) { $due = $true }
                if (-not $due) { continue }
                $dueCount++
                if ($DryRun) {
                    Write-Host "Due for refresh: $($source.title)"
                    continue
                }
                try {
                    $result = Invoke-RestMethod -Method Post -Uri "$base/$($source.id)/refresh" -TimeoutSec 180
                    Write-Host "Refreshed $($source.title) ($($result.pages_indexed) pages)."
                } catch {
                    $failures++
                    Write-Warning "Refresh failed for $($source.title): $($_.Exception.Message)"
                }
            }
        }
    }
    Write-Host "Freshness check complete. Due $dueCount, failed $failures."
    if ($failures -gt 0) { throw "$failures source refreshes failed." }
}

do {
    try { Invoke-SourceFreshnessCheck }
    catch {
        if (-not $Watch) { throw }
        Write-Warning $_.Exception.Message
    }
    if ($Watch) { Start-Sleep -Seconds ($IntervalMinutes * 60) }
} while ($Watch)
