#Requires -Version 5.1

[CmdletBinding()]
param(
    [string] $GameRoot = 'D:\Games\Wargaming.net\World_of_Tanks_EU',
    [switch] $PackageOnly
)

$ErrorActionPreference = 'Stop'

function ConvertTo-PythonPathLiteral([string] $Path) {
    $json = ConvertTo-Json -InputObject $Path -Compress
    # PyRun_SimpleString receives an ANSI string, so keep the Python source ASCII.
    [regex]::Replace($json, '[^\x00-\x7f]', {
        param($Match)
        '\u{0:x4}' -f [int][char]$Match.Value
    })
}

function Publish-Package([string] $Staging, [string] $Destination) {
    if ([IO.File]::Exists($Destination)) {
        [IO.File]::Replace($Staging, $Destination, [NullString]::Value)
    } else {
        [IO.File]::Move($Staging, $Destination)
    }
}

function Test-BattleMessengerCompatibility([string] $GameRoot, [string] $MetadataPath) {
    $packageDirectory = Join-Path $GameRoot 'res/packages'
    if (-not (Test-Path -LiteralPath $packageDirectory -PathType Container)) {
        return  # The release builder has only the Python runtime.
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $metadata = Get-Content -LiteralPath $MetadataPath -Raw | ConvertFrom-Json
    $expected = @{
        'gui/flash/battleMessenger.swf' = $metadata.base_swf_sha256
        'gui/flash/battle.swf' = $metadata.battle_swf_sha256
    }
    foreach ($packageFile in (Get-ChildItem -LiteralPath $packageDirectory -Filter 'gui*.pkg' -File | Sort-Object Name)) {
        $archive = [IO.Compression.ZipFile]::OpenRead($packageFile.FullName)
        try {
            foreach ($name in @($expected.Keys)) {
                $entry = $archive.GetEntry($name)
                if ($null -eq $entry) { continue }
                $stream = $entry.Open()
                try {
                    $hash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
                } finally {
                    $stream.Dispose()
                }
                if ($hash -ne $expected[$name]) {
                    throw "The installed $name changed. Rebuild it with mods/tankmate-signal/tools/build_battle_messenger_ui.py before packaging."
                }
                $expected.Remove($name)
            }
        } finally {
            $archive.Dispose()
        }
    }
    if ($expected.Count) {
        throw 'Could not locate the native battle messenger in the installed client packages.'
    }
}

function Write-StatusTexture([string] $Text, [Drawing.Color] $Color, [string] $Path) {
    $bitmap = [Drawing.Bitmap]::new(320, 44)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $font = [Drawing.Font]::new('Segoe UI', 15, [Drawing.GraphicsUnit]::Pixel)
    $brush = [Drawing.SolidBrush]::new($Color)
    try {
        $graphics.ScaleTransform(2, 2)
        $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $format = [Drawing.StringFormat]::GenericTypographic
        try {
            $graphics.DrawString($Text, $font, $brush, 0, 2, $format)
        } finally { $format.Dispose() }
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $brush.Dispose()
        $font.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

function Write-WhisperTexture([string] $Text, [string] $State, [string] $Path) {
    $bitmap = [Drawing.Bitmap]::new(312, 168)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $outline = [Drawing.Drawing2D.GraphicsPath]::new()
    $format = [Drawing.StringFormat]::new()
    $font = [Drawing.Font]::new('Segoe UI', 18, [Drawing.GraphicsUnit]::Pixel)
    $background = '#806032'
    $foreground = '#F1EADB'
    $border = '#C1AA79'
    if ($State.EndsWith('-hover')) { $background = '#99763D'; $border = '#E0C58D' }
    if ($State -eq 'sent') { $background = '#26372C'; $foreground = '#B4D6AE'; $border = '#54754E' }
    if ($State -in @('pending', 'unavailable')) {
        $background = '#282829'; $foreground = '#AAA9A6'; $border = '#545250'
    }
    $fillBrush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($background))
    $textBrush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($foreground))
    $borderPen = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml($border), 1)
    try {
        $graphics.ScaleTransform(2, 2)
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $points = [Drawing.PointF[]]@(
            [Drawing.PointF]::new(24.5, 0.5), [Drawing.PointF]::new(145.5, 0.5),
            [Drawing.PointF]::new(155.5, 10.5), [Drawing.PointF]::new(155.5, 73.5),
            [Drawing.PointF]::new(145.5, 83.5), [Drawing.PointF]::new(0.5, 83.5)
        )
        $outline.AddPolygon($points)
        $outline.CloseFigure()
        $graphics.FillPath($fillBrush, $outline)
        $graphics.DrawPath($borderPen, $outline)
        while ($graphics.MeasureString($Text, $font).Width -gt 122 -and $font.Size -gt 10) {
            $nextSize = $font.Size - 0.5
            $font.Dispose()
            $font = [Drawing.Font]::new('Segoe UI', $nextSize, [Drawing.GraphicsUnit]::Pixel)
        }
        if ($graphics.MeasureString($Text, $font).Width -gt 122) { throw "Button label is too wide: '$Text'." }
        $format.Alignment = [Drawing.StringAlignment]::Center
        $format.LineAlignment = [Drawing.StringAlignment]::Center
        $graphics.DrawString($Text, $font, $textBrush, [Drawing.RectangleF]::new(27, 8, 124, 30), $format)
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $font.Dispose()
        $format.Dispose()
        $outline.Dispose()
        $fillBrush.Dispose()
        $textBrush.Dispose()
        $borderPen.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

function Write-NotificationTexture([string] $Path) {
    $bitmap = [Drawing.Bitmap]::new(824, 168)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $outline = [Drawing.Drawing2D.GraphicsPath]::new()
    $background = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(246, 34, 36, 37))
    $border = [Drawing.Pen]::new([Drawing.Color]::FromArgb(255, 119, 120, 111), 1)
    try {
        $graphics.ScaleTransform(2, 2)
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $points = [Drawing.PointF[]]@(
            [Drawing.PointF]::new(0.5, 12.5), [Drawing.PointF]::new(12.5, 0.5),
            [Drawing.PointF]::new(399.5, 0.5), [Drawing.PointF]::new(411.5, 12.5),
            [Drawing.PointF]::new(411.5, 71.5), [Drawing.PointF]::new(399.5, 83.5),
            [Drawing.PointF]::new(12.5, 83.5), [Drawing.PointF]::new(0.5, 71.5)
        )
        $outline.AddPolygon($points)
        $outline.CloseFigure()
        $graphics.FillPath($background, $outline)
        $graphics.DrawPath($border, $outline)
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $border.Dispose()
        $background.Dispose()
        $outline.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

function Write-ProfileTexture([bool] $Online, [string] $Path) {
    $bitmap = [Drawing.Bitmap]::new(128, 128)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $person = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(223, 218, 204))
    $dotColor = if ($Online) { [Drawing.Color]::FromArgb(156, 194, 128) } else { [Drawing.Color]::FromArgb(225, 109, 93) }
    $dot = [Drawing.SolidBrush]::new($dotColor)
    $dotBorder = [Drawing.Pen]::new([Drawing.Color]::FromArgb(34, 36, 37), 4)
    try {
        $graphics.ScaleTransform(2, 2)
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.SetClip([Drawing.RectangleF]::new(0, 0, 64, 54))
        $graphics.FillEllipse($person, 18, 3, 26, 26)
        $graphics.FillEllipse($person, 7, 31, 48, 43)
        $graphics.ResetClip()
        $graphics.FillEllipse($dot, 45, 44, 16, 16)
        $graphics.DrawEllipse($dotBorder, 45, 44, 16, 16)
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $dotBorder.Dispose(); $dot.Dispose(); $person.Dispose()
        $graphics.Dispose(); $bitmap.Dispose()
    }
}

function Write-KeycapTexture([string] $Path) {
    $bitmap = [Drawing.Bitmap]::new(156, 44)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $outline = [Drawing.Drawing2D.GraphicsPath]::new()
    $border = [Drawing.Pen]::new([Drawing.Color]::FromArgb(225, 241, 234, 219), 1)
    try {
        $graphics.ScaleTransform(2, 2)
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $outline.AddArc(0.5, 0.5, 6, 6, 180, 90)
        $outline.AddArc(71.5, 0.5, 6, 6, 270, 90)
        $outline.AddArc(71.5, 15.5, 6, 6, 0, 90)
        $outline.AddArc(0.5, 15.5, 6, 6, 90, 90)
        $outline.CloseFigure()
        $graphics.DrawPath($border, $outline)
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $border.Dispose(); $outline.Dispose(); $graphics.Dispose(); $bitmap.Dispose()
    }
}

$pythonDll = Join-Path $GameRoot 'win64/python27.dll'
if (-not (Test-Path -LiteralPath $pythonDll -PathType Leaf)) {
    throw "World of Tanks Python runtime not found at '$pythonDll'. Pass the game installation folder with -GameRoot."
}
$pythonDll = (Get-Item -LiteralPath $pythonDll).FullName
$pythonSources = Join-Path $PSScriptRoot 'src/python'
$translations = Join-Path $PSScriptRoot 'src/translations'
$scaleformAssets = Join-Path $PSScriptRoot 'assets/scaleform'
Test-BattleMessengerCompatibility $GameRoot (Join-Path $scaleformAssets 'battle-messenger.build.json')
$version = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'VERSION')).Trim()
if ($version -cnotmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    throw "VERSION must contain a major.minor.patch version."
}
$moduleName = 'mod_tankmate_signal'
$source = Join-Path $pythonSources "$moduleName.py"
$packageName = 'tankmate-signal.wotmod'
$outputDirectory = Join-Path $PSScriptRoot 'dist'
[IO.Directory]::CreateDirectory($outputDirectory) | Out-Null
$package = Join-Path $outputDirectory $packageName
$installStaging = $null
if (-not $PackageOnly) {
    $modsRoot = Join-Path $GameRoot 'mods'
    $latestFolder = Get-ChildItem -LiteralPath $modsRoot -Directory |
        Where-Object { [version]::TryParse($_.Name, [ref] $null) } |
        Sort-Object -Property { [version] $_.Name } -Descending |
        Select-Object -First 1
    if ($null -eq $latestFolder) {
        throw "No numbered World of Tanks mod folders were found in '$modsRoot'."
    }
    $destination = Join-Path $latestFolder.FullName $packageName
    $installStaging = "$destination.$([guid]::NewGuid().ToString('N')).tmp"
}

if (-not ('TankmatePackageBuilder' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public static class TankmatePackageBuilder
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr LoadLibrary(string path);

    [DllImport("kernel32.dll", ExactSpelling = true)]
    private static extern IntPtr GetProcAddress(IntPtr library, string name);

    [DllImport("kernel32.dll")]
    private static extern bool FreeLibrary(IntPtr library);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void Initialize(int installSignals);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate int RunScript([MarshalAs(UnmanagedType.LPStr)] string script);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void FinalizePython();

    private static IntPtr Export(IntPtr library, string name)
    {
        IntPtr address = GetProcAddress(library, name);
        if (address == IntPtr.Zero)
            throw new EntryPointNotFoundException(name);
        return address;
    }

    public static void Run(string dll, string script)
    {
        IntPtr library = LoadLibrary(dll);
        if (library == IntPtr.Zero)
            throw new Win32Exception(Marshal.GetLastWin32Error());

        try
        {
            var initialize = Marshal.GetDelegateForFunctionPointer<Initialize>(Export(library, "Py_InitializeEx"));
            var run = Marshal.GetDelegateForFunctionPointer<RunScript>(Export(library, "PyRun_SimpleString"));
            var finalize = Marshal.GetDelegateForFunctionPointer<FinalizePython>(Export(library, "Py_Finalize"));
            Marshal.WriteInt32(Export(library, "Py_NoSiteFlag"), 1);
            Marshal.WriteInt32(Export(library, "Py_IgnoreEnvironmentFlag"), 1);
            initialize(0);

            try
            {
                if (run(script) != 0)
                    throw new InvalidOperationException("Python 2.7 could not compile the mod.");
            }
            finally
            {
                finalize();
            }
        }
        finally
        {
            FreeLibrary(library);
        }
    }

    // The WoT mod loader requires ZIP method 0. .NET Framework emits method 8
    // even when ZipArchive is given CompressionLevel.NoCompression.
    public static void WritePackage(string path, string manifest, string[] assetNames, string[] assetPaths)
    {
        byte[][] names = new byte[assetNames.Length + 1][];
        byte[][] contents = new byte[names.Length][];
        names[0] = Encoding.ASCII.GetBytes("meta.xml");
        contents[0] = Encoding.UTF8.GetBytes(manifest);
        for (int i = 0; i < assetNames.Length; ++i)
        {
            names[i + 1] = Encoding.ASCII.GetBytes(assetNames[i]);
            contents[i + 1] = File.ReadAllBytes(assetPaths[i]);
        }
        uint[] offsets = new uint[names.Length];
        uint[] checksums = new uint[names.Length];
        using (var writer = new BinaryWriter(File.Open(path, FileMode.CreateNew)))
        {
            for (int i = 0; i < names.Length; ++i)
            {
                offsets[i] = (uint)writer.BaseStream.Position;
                checksums[i] = Crc32(contents[i]);
                writer.Write(0x04034b50u);
                WriteZipEntryHeader(writer, names[i], contents[i], checksums[i]);
                writer.Write(names[i]);
                writer.Write(contents[i]);
            }

            uint directoryOffset = (uint)writer.BaseStream.Position;
            for (int i = 0; i < names.Length; ++i)
            {
                writer.Write(0x02014b50u);
                writer.Write((ushort)20); // version made by
                WriteZipEntryHeader(writer, names[i], contents[i], checksums[i]);
                writer.Write((ushort)0); // comment length
                writer.Write((ushort)0); // starting disk
                writer.Write((ushort)0); // internal attributes
                writer.Write(0u); // external attributes
                writer.Write(offsets[i]);
                writer.Write(names[i]);
            }

            uint directorySize = (uint)writer.BaseStream.Position - directoryOffset;
            writer.Write(0x06054b50u);
            writer.Write(0u); // both disk numbers
            writer.Write((ushort)names.Length);
            writer.Write((ushort)names.Length);
            writer.Write(directorySize);
            writer.Write(directoryOffset);
            writer.Write((ushort)0); // archive comment length
        }
    }

    private static void WriteZipEntryHeader(BinaryWriter writer, byte[] name, byte[] contents, uint checksum)
    {
        writer.Write((ushort)20); // version needed
        writer.Write((ushort)0); // flags
        writer.Write((ushort)0); // stored compression method
        writer.Write((ushort)0); // DOS time
        writer.Write((ushort)33); // DOS date, January 1, 1980
        writer.Write(checksum);
        writer.Write((uint)contents.Length); // compressed size
        writer.Write((uint)contents.Length); // uncompressed size
        writer.Write((ushort)name.Length);
        writer.Write((ushort)0); // extra field length
    }

    private static uint Crc32(byte[] contents)
    {
        uint crc = uint.MaxValue;
        foreach (byte value in contents)
        {
            crc ^= value;
            for (int bit = 0; bit < 8; ++bit)
            {
                crc = (crc >> 1) ^ ((crc & 1u) != 0 ? 0xedb88320u : 0u);
            }
        }
        return ~crc;
    }
}
'@
}

$bytecode = [IO.Path]::GetTempFileName()
$battlePmBytecode = [IO.Path]::GetTempFileName()
$statusImages = [ordered]@{}
$textureRoot = 'res/gui/maps/icons/tankmate_signal'
$buildStaging = "$package.$([guid]::NewGuid().ToString('N')).tmp"
try {
    if ($PSVersionTable.PSEdition -eq 'Desktop') {
        Add-Type -AssemblyName System.Drawing
    } else {
        Add-Type -AssemblyName System.Drawing.Common
    }
    $labels = Get-Content -LiteralPath (Join-Path $translations 'status-labels.json') -Raw -Encoding UTF8 |
        ConvertFrom-Json
    if (-not $labels.en) { throw 'The status label catalog must contain an English fallback.' }
    $onlineColor = [Drawing.Color]::FromArgb(156, 194, 128)
    $offlineColor = [Drawing.Color]::FromArgb(225, 109, 93)
    foreach ($language in ($labels.PSObject.Properties | Sort-Object Name)) {
        $locale = $language.Name
        $pair = $language.Value
        if ($locale -cnotmatch '^[a-z]{2}(-[a-z]{2})?$' -or $pair.Count -ne 2 -or
            [string]::IsNullOrWhiteSpace($pair[0]) -or [string]::IsNullOrWhiteSpace($pair[1])) {
            throw "Invalid status labels for '$locale'."
        }
        $onlinePath = "$textureRoot/status-$locale-online.png"
        $offlinePath = "$textureRoot/status-$locale-offline.png"
        $statusImages[$onlinePath] = [IO.Path]::GetTempFileName()
        $statusImages[$offlinePath] = [IO.Path]::GetTempFileName()
        Write-StatusTexture $pair[0] $onlineColor $statusImages[$onlinePath]
        Write-StatusTexture $pair[1] $offlineColor $statusImages[$offlinePath]
    }
    $whisperLabelsPath = Join-Path $translations 'whisper-labels.json'
    $whisperLabels = Get-Content -LiteralPath $whisperLabelsPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($language in $labels.PSObject.Properties) {
        $locale = $language.Name
        $translation = $whisperLabels.$locale
        foreach ($key in @('ready', 'sent', 'retry', 'pending', 'unavailable', 'message', 'message_hangar')) {
            if ([string]::IsNullOrWhiteSpace($translation.$key)) { throw "Missing whisper translation '$locale.$key'." }
        }
        foreach ($state in @('ready', 'ready-hover', 'sent', 'retry', 'retry-hover', 'pending', 'unavailable')) {
            $asset = "$textureRoot/whisper-$locale-$state.png"
            $statusImages[$asset] = [IO.Path]::GetTempFileName()
            $labelKey = $state.Replace('-hover', '')
            Write-WhisperTexture $translation.$labelKey $state $statusImages[$asset]
        }
    }
    foreach ($state in @('online', 'offline')) {
        $asset = "$textureRoot/profile-$state.png"
        $statusImages[$asset] = [IO.Path]::GetTempFileName()
        Write-ProfileTexture ($state -eq 'online') $statusImages[$asset]
    }
    $statusImages["$textureRoot/plate.png"] = [IO.Path]::GetTempFileName()
    Write-NotificationTexture $statusImages["$textureRoot/plate.png"]
    $statusImages["$textureRoot/shortcut-keycap.png"] = [IO.Path]::GetTempFileName()
    Write-KeycapTexture $statusImages["$textureRoot/shortcut-keycap.png"]
    $statusImages["$textureRoot/status-rule.png"] = [IO.Path]::GetTempFileName()
    $ruleBitmap = [Drawing.Bitmap]::new(2, 2)
    try {
        foreach ($x in 0..1) { foreach ($y in 0..1) { $ruleBitmap.SetPixel($x, $y, [Drawing.Color]::White) } }
        $ruleBitmap.Save($statusImages["$textureRoot/status-rule.png"], [Drawing.Imaging.ImageFormat]::Png)
    } finally { $ruleBitmap.Dispose() }

    $sourceLiteral = ConvertTo-PythonPathLiteral $source
    $bytecodeLiteral = ConvertTo-PythonPathLiteral $bytecode
    $battlePmSourceLiteral = ConvertTo-PythonPathLiteral (Join-Path $pythonSources 'tankmate_battle_pm.py')
    $battlePmBytecodeLiteral = ConvertTo-PythonPathLiteral $battlePmBytecode
    [TankmatePackageBuilder]::Run($pythonDll, @"
import imp
import marshal

for source_path, bytecode_path, module in (
        (u$sourceLiteral, u$bytecodeLiteral, '$moduleName.py'),
        (u$battlePmSourceLiteral, u$battlePmBytecodeLiteral, 'tankmate_battle_pm.py')):
    with open(source_path, 'rb') as source:
        code = compile(source.read().replace('\r\n', '\n'), module, 'exec')
    with open(bytecode_path, 'wb') as bytecode:
        bytecode.write(imp.get_magic() + '\x00' * 4)
        marshal.dump(code, bytecode)
"@)

    $manifest = @"
<root>
    <id>local.friendpresence.probe</id>
    <version>$version</version>
    <name>Tankmate Signal</name>
    <description>World of Tanks friend presence notifications</description>
</root>
"@
    $assets = [ordered]@{
        "res/scripts/client/gui/mods/$moduleName.pyc" = $bytecode
        "res/scripts/client/gui/mods/tankmate_battle_pm.pyc" = $battlePmBytecode
        "$textureRoot/whisper-labels.json" = $whisperLabelsPath
        "res/gui/flash/tankmateSettings.swf" = (Join-Path $scaleformAssets 'settings-window.swf')
        "res/gui/flash/tankmateWelcome.swf" = (Join-Path $scaleformAssets 'welcome-dialog.swf')
        "res/gui/flash/battleMessenger.swf" = (Join-Path $scaleformAssets 'battle-messenger.swf')
        "$textureRoot/welcome-labels.json" = (Join-Path $translations 'welcome-labels.json')
    }
    foreach ($name in $statusImages.Keys) { $assets[$name] = $statusImages[$name] }
    [TankmatePackageBuilder]::WritePackage($buildStaging, $manifest, $assets.Keys, $assets.Values)

    Publish-Package $buildStaging $package
    Write-Output "Packaged $package"
    if ($PackageOnly) {
        return
    }
    [IO.File]::Copy($package, $installStaging)
    try {
        Publish-Package $installStaging $destination
    } catch {
        if ($_.Exception.InnerException -is [IO.IOException] -and
            ($_.Exception.InnerException.HResult -band 65535) -in 32, 33) {
            throw "World of Tanks is using '$destination'. Close the game and rerun this script."
        }
        throw
    }
    Write-Output "Installed $destination"
    $configDirectory = Join-Path $GameRoot 'mods/configs'
    $configPath = Join-Path $configDirectory 'tankmate_signal.json'
    if (-not (Test-Path -LiteralPath $configPath)) {
        [IO.Directory]::CreateDirectory($configDirectory) | Out-Null
        [IO.File]::WriteAllText($configPath, '{ "whisper_hotkey": "CTRL+T", "dev_mode": false }' + [Environment]::NewLine,
            [Text.UTF8Encoding]::new($false))
    }
} finally {
    foreach ($temporaryFile in (@($bytecode, $battlePmBytecode, $buildStaging, $installStaging) + @($statusImages.Values))) {
        if ($temporaryFile -and (Test-Path -LiteralPath $temporaryFile)) {
            Remove-Item -LiteralPath $temporaryFile
        }
    }
}
