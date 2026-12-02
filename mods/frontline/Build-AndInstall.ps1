#Requires -Version 5.1

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $GameRoot,
    [switch] $PackageOnly
)

$ErrorActionPreference = 'Stop'
$runtime = (Get-Item -LiteralPath (Join-Path $GameRoot 'win64/python27.dll')).FullName
$version = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'VERSION')).Trim()
if ($version -cnotmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    throw 'VERSION must contain a major.minor.patch version.'
}

$asset = Join-Path $PSScriptRoot 'assets/scaleform/minimap.swf'
$metadata = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'assets/scaleform/minimap.build.json') |
    ConvertFrom-Json
if ((Get-FileHash -LiteralPath $asset -Algorithm SHA256).Hash -ne $metadata.asset_sha256) {
    throw 'Rebuild the Frontline minimap movie. Its checksum differs from the build metadata.'
}
$packageDirectory = Join-Path $GameRoot 'res/packages'
if (Test-Path -LiteralPath $packageDirectory -PathType Container) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $pending = @{
        'gui/flash/minimap.swf' = $metadata.stock_minimap_sha256
        'gui/flash/battle.swf' = $metadata.battle_swf_sha256
    }
    foreach ($file in (Get-ChildItem -LiteralPath $packageDirectory -Filter 'gui*.pkg' -File | Sort-Object Name)) {
        $zip = [IO.Compression.ZipFile]::OpenRead($file.FullName)
        try {
            foreach ($name in @($pending.Keys)) {
                $entry = $zip.GetEntry($name)
                if ($null -eq $entry) { continue }
                $stream = $entry.Open()
                try {
                    if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $pending[$name]) {
                        throw "The installed client's $name has changed. Rebuild the Frontline UI for this client."
                    }
                } finally {
                    $stream.Dispose()
                }
                $pending.Remove($name)
            }
        } finally {
            $zip.Dispose()
        }
        if ($pending.Count -eq 0) { break }
    }
    if ($pending.Count -ne 0) { throw 'Could not verify the stock minimap dependencies.' }
}

if (-not ('WotmodBuilder' -as [type])) {
    Add-Type -Path (Join-Path $PSScriptRoot '../../tools/WotmodBuilder.cs')
}

function ConvertTo-PythonPathLiteral([string] $Path) {
    $escaped = [Text.RegularExpressions.Regex]::Replace($Path, '[^ -~]|[\\\x27]', {
        param($Match)
        '\u{0:x4}' -f [int][char]$Match.Value
    })
    "u'$escaped'"
}

function Publish-Package([string] $Staging, [string] $Destination) {
    if ([IO.File]::Exists($Destination)) {
        [IO.File]::Replace($Staging, $Destination, [NullString]::Value)
    } else {
        [IO.File]::Move($Staging, $Destination)
    }
}

$working = Join-Path ([IO.Path]::GetTempPath()) ('frontline-' + [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($working) | Out-Null
$dist = Join-Path $PSScriptRoot 'dist'
[IO.Directory]::CreateDirectory($dist) | Out-Null
$package = Join-Path $dist 'frontline.wotmod'
$staged = "$package.$([guid]::NewGuid().ToString('N')).tmp"
$installStaging = $null
try {
    $assets = [ordered]@{}
    $compilation = foreach ($module in @('mod_frontline', 'frontline_client', 'frontline_model',
            'frontline_style', 'frontline_settings', 'frontline_welcome', 'frontline_labels', 'frontline_mod_ui')) {
        $sourcePath = if ($module -eq 'frontline_mod_ui') {
            Join-Path $PSScriptRoot '../../shared/mod-ui/mod_ui.py'
        } else {
            Join-Path $PSScriptRoot "src/python/$module.py"
        }
        $source = ConvertTo-PythonPathLiteral $sourcePath
        $bytecode = Join-Path $working "$module.pyc"
        $target = ConvertTo-PythonPathLiteral $bytecode
        $assets["res/scripts/client/gui/mods/$module.pyc"] = $bytecode
        "    ($source, $target, '$module.py'),"
    }
    [WotmodBuilder]::Run($runtime, @"
import imp
import marshal

for source_path, bytecode_path, module in (
$($compilation -join [Environment]::NewLine)
):
    with open(source_path, 'rb') as source:
        code = compile(source.read().replace('\r\n', '\n'), module, 'exec')
    with open(bytecode_path, 'wb') as bytecode:
        bytecode.write(imp.get_magic() + '\x00' * 4)
        marshal.dump(code, bytecode)
"@)
    $assets['res/gui/flash/minimap.swf'] = $asset
    $sharedAssets = Join-Path $PSScriptRoot '../tankmate-signal/assets/scaleform'
    $assets['res/gui/flash/frontlineSettings.swf'] = Join-Path $sharedAssets 'settings-window.swf'
    $assets['res/gui/flash/frontlineWelcome.swf'] = Join-Path $sharedAssets 'welcome-dialog.swf'
    $assets['res/gui/maps/icons/frontline/frontline-labels.json'] = Join-Path $PSScriptRoot 'src/translations/frontline-labels.json'
    $assets['res/gui/maps/icons/frontline/prokhorovka-battle.png'] = Join-Path $PSScriptRoot 'assets/welcome/prokhorovka-battle.png'
    $manifest = @"
<root>
    <id>local.frontline</id>
    <version>$version</version>
    <name>Frontline</name>
    <description>Nearest-tank boundary on the battle minimap</description>
</root>
"@
    [WotmodBuilder]::WritePackage($staged, $manifest, $assets.Keys, $assets.Values)
    Publish-Package $staged $package
    Write-Output "Packaged $package"
    if (-not $PackageOnly) {
        $active = Get-ChildItem -LiteralPath (Join-Path $GameRoot 'mods') -Directory |
            Where-Object { [version]::TryParse($_.Name, [ref] $null) } |
            Sort-Object -Property { [version] $_.Name } -Descending | Select-Object -First 1
        if ($null -eq $active) { throw 'No numbered World of Tanks mod directory was found.' }
        $destination = Join-Path $active.FullName 'frontline.wotmod'
        $installStaging = "$destination.$([guid]::NewGuid().ToString('N')).tmp"
        [IO.File]::Copy($package, $installStaging)
        Publish-Package $installStaging $destination
        Write-Output "Installed $destination"
    }
} finally {
    foreach ($file in @($staged, $installStaging)) {
        if ($file -and (Test-Path -LiteralPath $file)) { Remove-Item -LiteralPath $file }
    }
    foreach ($file in (Get-ChildItem -LiteralPath $working -File)) {
        Remove-Item -LiteralPath $file.FullName
    }
    Remove-Item -LiteralPath $working
}
