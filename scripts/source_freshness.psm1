function Test-SourceRefreshDue {
    param(
        [Parameter(Mandatory)] $Source,
        [Parameter(Mandatory)] [datetimeoffset] $Now,
        [Parameter(Mandatory)] [timespan] $MaximumAge
    )

    if ($Source.status -ne 'ready' -or -not $Source.url) { return $false }
    $timestamps = @($Source.checked_at, $Source.indexed_at) | Where-Object { $_ }
    if (-not $timestamps) { return $true }
    $latest = $timestamps | ForEach-Object { [datetimeoffset]$_ } |
        Sort-Object -Descending | Select-Object -First 1
    return ($Now - $latest) -ge $MaximumAge
}

Export-ModuleMember -Function Test-SourceRefreshDue
