function Resolve-ModDirectory([string] $Mod) {
    if ($Mod -cnotmatch '\A[a-z0-9]+(?:-[a-z0-9]+)*\z') {
        throw "Invalid mod ID '$Mod'. Use lowercase letters, digits, and hyphens."
    }

    $modsRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'mods'
    $directory = Get-Item -LiteralPath (Join-Path $modsRoot $Mod) -ErrorAction SilentlyContinue
    if ($null -eq $directory -or -not $directory.PSIsContainer -or $directory.Name -cne $Mod -or
        ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        -not (Test-Path -LiteralPath (Join-Path $directory.FullName 'VERSION') -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Join-Path $directory.FullName 'Build-AndInstall.ps1') -PathType Leaf)) {
        throw "Unknown mod '$Mod'. Expected VERSION and Build-AndInstall.ps1 under mods/$Mod."
    }
    return $directory.FullName
}
