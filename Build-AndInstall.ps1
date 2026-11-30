#Requires -Version 5.1

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $Mod,
    [string] $GameRoot,
    [switch] $PackageOnly
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools/Resolve-ModDirectory.ps1')
$modDirectory = Resolve-ModDirectory $Mod
$null = $PSBoundParameters.Remove('Mod')
& (Join-Path $modDirectory 'Build-AndInstall.ps1') @PSBoundParameters
