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

$sharedAssets = Join-Path $PSScriptRoot '../tankmate-signal/assets/scaleform'
$settingsMovie = Join-Path $sharedAssets 'settings-window.swf'
$welcomeMovie = Join-Path $sharedAssets 'welcome-dialog.swf'
foreach ($movie in @($settingsMovie, $welcomeMovie)) {
    $metadataPath = [IO.Path]::ChangeExtension($movie, '.build.json')
    $metadata = Get-Content -Raw -LiteralPath $metadataPath | ConvertFrom-Json
    if ((Get-FileHash -LiteralPath $movie -Algorithm SHA256).Hash -ne $metadata.asset_sha256) {
        throw "The shared movie differs from its build metadata: $movie"
    }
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

$working = Join-Path ([IO.Path]::GetTempPath()) ('wwii-facts-' + [guid]::NewGuid().ToString('N'))
$dist = Join-Path $PSScriptRoot 'dist'
[IO.Directory]::CreateDirectory($dist) | Out-Null
$package = Join-Path $dist 'wwii-facts.wotmod'
$staged = "$package.$([guid]::NewGuid().ToString('N')).tmp"
$installStaging = $null
[IO.Directory]::CreateDirectory($working) | Out-Null
try {
    $assets = [ordered]@{}
    $compilation = foreach ($module in @('mod_wwii_facts', 'wwii_facts_hud', 'wwii_facts_store',
            'wwii_facts_settings', 'wwii_facts_mod_ui')) {
        $sourcePath = if ($module -eq 'wwii_facts_mod_ui') {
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
    $assets['res/gui/flash/wwiiFactsSettings.swf'] = $settingsMovie
    $assets['res/gui/flash/wwiiFactsWelcome.swf'] = $welcomeMovie
    $assets['res/gui/maps/icons/wwii-facts/wwii-facts.json'] = Join-Path $PSScriptRoot 'src/translations/wwii-facts.json'
    $assets['res/gui/maps/icons/wwii-facts/settings-labels.json'] = Join-Path $PSScriptRoot 'src/translations/settings-labels.json'
    $assets['res/system/fonts/wwii_facts.font'] = Join-Path $PSScriptRoot 'assets/fonts/wwii_facts.font'
    $assets['res/gui/maps/icons/wwii-facts/card-shade.png'] = Join-Path $PSScriptRoot 'assets/hud/card-shade.png'
    $manifest = @"
<root>
    <id>local.wwii-facts</id>
    <version>$version</version>
    <name>WWII Facts</name>
    <description>A historical fact when the Random Battle HUD appears</description>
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
        $destination = Join-Path $active.FullName 'wwii-facts.wotmod'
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
