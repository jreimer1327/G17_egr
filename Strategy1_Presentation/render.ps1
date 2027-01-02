param(
    [string]$Python = '',
    [string]$Quarto = 'quarto'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Python) {
    $Python = Join-Path $projectRoot '.venv\Scripts\python.exe'
}

Push-Location $PSScriptRoot
try {
    & $Python (Join-Path $PSScriptRoot 'prepare_report.py')
    if ($LASTEXITCODE -ne 0) { throw 'Report preparation failed.' }
    & $Quarto render CPS_Proposed_Strategy_1.qmd --to typst
    if ($LASTEXITCODE -ne 0) { throw 'Quarto render failed.' }
    & $Python (Join-Path $PSScriptRoot 'package_report.py')
    if ($LASTEXITCODE -ne 0) { throw 'Review packaging failed.' }
}
finally {
    Pop-Location
}
