$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'source_freshness.psm1') -Force
$now = [datetimeoffset]'2026-12-18T12:00:00Z'
$age = [timespan]::FromHours(24)

$cases = @(
    @{ Name = 'recent'; Status = 'ready'; Url = 'https://example.com'; Indexed = '2026-12-18T10:00:00Z'; Checked = $null; Due = $false }
    @{ Name = 'stale'; Status = 'ready'; Url = 'https://example.com'; Indexed = '2026-12-17T11:00:00Z'; Checked = $null; Due = $true }
    @{ Name = 'recent failed attempt'; Status = 'ready'; Url = 'https://example.com'; Indexed = '2026-12-16T12:00:00Z'; Checked = '2026-12-18T11:00:00Z'; Due = $false }
    @{ Name = 'no timestamp'; Status = 'ready'; Url = 'https://example.com'; Indexed = $null; Checked = $null; Due = $true }
    @{ Name = 'processing'; Status = 'processing'; Url = 'https://example.com'; Indexed = $null; Checked = $null; Due = $false }
    @{ Name = 'no website'; Status = 'ready'; Url = $null; Indexed = $null; Checked = $null; Due = $false }
)
foreach ($case in $cases) {
    $source = [pscustomobject]@{
        status = $case.Status
        url = $case.Url
        indexed_at = $case.Indexed
        checked_at = $case.Checked
    }
    $actual = Test-SourceRefreshDue -Source $source -Now $now -MaximumAge $age
    if ($actual -ne $case.Due) { throw "Failed: $($case.Name)" }
    Write-Host "Passed: $($case.Name)"
}
