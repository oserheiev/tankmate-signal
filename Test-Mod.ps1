#Requires -Version 5.1

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $Mod
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools/Resolve-ModDirectory.ps1')
$modDirectory = Resolve-ModDirectory $Mod
Push-Location -LiteralPath $modDirectory
try {
    if (-not (Test-Path -LiteralPath 'tests' -PathType Container)) {
        throw "No regression tests found for '$Mod'. Expected a tests directory."
    }
    python -B -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) {
        throw "Regression tests failed for '$Mod' (exit code $LASTEXITCODE)."
    }
} finally {
    Pop-Location
}
