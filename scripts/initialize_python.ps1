$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.local-python\tools\python.exe'
$venvPython = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    $tempDir = Join-Path $root 'tmp'
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    $archive = Join-Path $tempDir 'python.3.12.10.zip'
    Write-Host 'Downloading project-local Python 3.12.10...'
    Invoke-WebRequest -Uri 'https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg' -OutFile $archive -UseBasicParsing
    Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $root '.local-python') -Force
}

& $python --version
if ($LASTEXITCODE -ne 0) { throw 'Project-local Python could not start.' }

$validVenv = $false
if (Test-Path -LiteralPath $venvPython) {
    try {
        $prefixes = & $venvPython -c 'import sys; print(sys.prefix); print(sys.base_prefix)' 2>$null
        $validVenv = $LASTEXITCODE -eq 0 -and @($prefixes).Count -eq 2 -and ([IO.Path]::GetFullPath($prefixes[0].Trim()) -eq [IO.Path]::GetFullPath((Join-Path $root '.venv'))) -and ([IO.Path]::GetFullPath($prefixes[1].Trim()) -eq [IO.Path]::GetFullPath((Join-Path $root '.local-python\tools')))
    } catch { $validVenv = $false }
}
if (-not $validVenv) {
    $venv = Join-Path $root '.venv'
    if (Test-Path -LiteralPath $venv) {
        $backup = Join-Path $root ('.venv-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
        Move-Item -LiteralPath $venv -Destination $backup
        Write-Host "Previous environment saved to $backup"
    }
    & $python -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the project virtual environment.' }
}

$stamp = Join-Path $root '.venv\expert-dependencies.sha256'
$hash = (Get-FileHash -LiteralPath (Join-Path $root 'pyproject.toml') -Algorithm SHA256).Hash
$installedHash = if (Test-Path -LiteralPath $stamp) { Get-Content -LiteralPath $stamp -Raw } else { '' }
if ($installedHash.Trim() -ne $hash) {
    Push-Location $root
    try {
        & $venvPython -m pip install -e '.[dev]'
        if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed. Check your internet connection and retry.' }
        Set-Content -LiteralPath $stamp -Value $hash
    } finally { Pop-Location }
}
