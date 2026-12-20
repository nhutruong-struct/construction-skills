#Requires -Version 5.1
# Optional companion for an existing dwg-mcp 2.1.2 development install.
# Use only trusted local builds. No gateway, client, registry or trust changes.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][string]$Gateway,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ExpectedSHA256
)
$ErrorActionPreference = 'Stop'
function Get-BridgeFileDigest([string]$Path) {
    # PowerShell 5.1 Get-FileHash can suppress its own path lookup under -WhatIf.
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try {
            return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '')
        } finally { $stream.Dispose() }
    } finally { $sha.Dispose() }
}
function Assert-LocalBridgePath([string]$Path) {
    $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    if ($full -notmatch '^[a-zA-Z]:\\' -or $full.Substring(2).Contains(':') -or
        [IO.DriveInfo]::new($full.Substring(0, 3)).DriveType -ne [IO.DriveType]::Fixed) {
        throw 'Local files on a fixed drive are required.'
    }
    $current = $full.Substring(0, 3)
    foreach ($part in $full.Substring(3).Split('\')) {
        if (!$part) { continue }
        $current = [IO.Path]::Combine($current, $part)
        if ((Test-Path -LiteralPath $current) -and
            ((Get-Item -Force -LiteralPath $current).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Linked files and directories are not allowed.'
        }
    }
}
$name = 'Bimwright.Dwg.Plugin.Acad25'
$bundleName = 'ConstructionSkills.DwgMcp2025.bundle'
$root = Join-Path $env:APPDATA 'Autodesk\ApplicationPlugins'
$dest = Join-Path $root $bundleName
Assert-LocalBridgePath $Payload
Assert-LocalBridgePath $Gateway
Assert-LocalBridgePath $dest
$source = (Get-Item -LiteralPath $Payload).FullName
$server = Get-Item -LiteralPath $Gateway
if ($server.PSIsContainer -or $server.Name -ne 'dwg-mcp.exe') { throw 'Expected dwg-mcp.exe.' }
$files = @("$name.dll", "$name.deps.json", "$name.runtimeconfig.json",
    'Bimwright.Dwg.Scripting.dll', 'Microsoft.CodeAnalysis.dll', 'Microsoft.CodeAnalysis.CSharp.dll',
    'Microsoft.CodeAnalysis.Scripting.dll', 'Microsoft.CodeAnalysis.CSharp.Scripting.dll',
    'Newtonsoft.Json.dll', 'Fonts\OpenSans-CondensedLight.ttf')
$hashes = @{}
$gatewayHash = Get-BridgeFileDigest $server.FullName
$inventory = $gatewayHash.ToLowerInvariant() + "  dwg-mcp.exe`n"
foreach ($file in $files) {
    $inputFile = Join-Path $source $file
    Assert-LocalBridgePath $inputFile
    $hashes[$file] = Get-BridgeFileDigest $inputFile
    $inventory += $hashes[$file].ToLowerInvariant() + '  ' + $file.Replace('\', '/') + "`n"
}
# Pin the gateway and all ten files, including dependencies and configuration.
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $digest = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($inventory))).Replace('-', '')
} finally { $sha.Dispose() }
if ($digest -ne $ExpectedSHA256) { throw 'Package SHA256 mismatch. No files copied.' }
$build = (Get-Item -LiteralPath (Join-Path $source "$name.dll")).VersionInfo.ProductVersion
if ($build -notmatch '^2\.1\.2\+[a-fA-F0-9]{40}$' -or $server.VersionInfo.ProductVersion -cne $build) {
    throw 'Expected matching dwg-mcp and Acad25 local builds (2.1.2 and identical source revision).'
}
$deps = Get-Content -LiteralPath (Join-Path $source "$name.deps.json") -Raw | ConvertFrom-Json
if ($deps.runtimeTarget.name -notlike '.NETCoreApp,Version=v8.0*') { throw 'Expected the .NET 8 payload.' }
if (Test-Path -LiteralPath $dest) { throw "Already exists. No files replaced: $dest" }
foreach ($base in @($env:APPDATA, $env:ProgramData, $env:ProgramFiles)) {
    $plugins = Join-Path $base 'Autodesk\ApplicationPlugins'
    Assert-LocalBridgePath $plugins
    if (!(Test-Path -LiteralPath $plugins)) { continue }
    foreach ($bundle in Get-ChildItem -LiteralPath $plugins -Directory -Filter '*.bundle') {
        $xmlFile = Join-Path $bundle.FullName 'PackageContents.xml'
        Assert-LocalBridgePath $xmlFile
        if ((Test-Path -LiteralPath $xmlFile) -and
            (Select-String -LiteralPath $xmlFile -SimpleMatch $name -Quiet)) {
            throw "AutoCAD 2025 module already registered: $xmlFile"
        }
    }
}
$manifest = @"
<?xml version="1.0" encoding="utf-8"?>
<ApplicationPackage SchemaVersion="1.0" AppVersion="2.1.2" AutodeskProduct="AutoCAD"
 Name="ConstructionSkills.DwgMcp2025" Description="Local dwg-mcp component for AutoCAD 2025"
 ProductCode="{4D444000-4755-48AE-BCA9-F9863CBC328D}">
  <CompanyDetails Name="Construction Skills" />
  <Components>
    <RuntimeRequirements OS="Win64" Platform="AutoCAD" SeriesMin="R25.0" SeriesMax="R25.0" />
    <ComponentEntry AppName="$name" ModuleName="./Contents/2025/$name.dll" />
  </Components>
</ApplicationPackage>
"@
if (!$PSCmdlet.ShouldProcess($dest, "Add per-user Acad25 component $build")) { return }
# Publish the manifest only after checking every copied file. Never overwrite a live plugin.
Assert-LocalBridgePath $dest
New-Item -Path $dest -ItemType Directory | Out-Null
$target = Join-Path $dest 'Contents\2025'
[void][IO.Directory]::CreateDirectory((Join-Path $target 'Fonts'))
foreach ($file in $files) {
    $path = Join-Path $target $file
    Assert-LocalBridgePath (Join-Path $source $file)
    Assert-LocalBridgePath $path
    [IO.File]::Copy((Join-Path $source $file), $path, $false)
    if ((Get-BridgeFileDigest $path) -ne $hashes[$file]) {
        throw "Copy verification failed: $file"
    }
}
Assert-LocalBridgePath $server.FullName
if ((Get-BridgeFileDigest $server.FullName) -ne $gatewayHash) {
    throw 'Gateway changed during verification.'
}
Assert-LocalBridgePath (Join-Path $dest 'PackageContents.xml')
$stream = [IO.File]::Open((Join-Path $dest 'PackageContents.xml'), [IO.FileMode]::CreateNew)
try {
    $bytes = [Text.Encoding]::UTF8.GetBytes($manifest)
    $stream.Write($bytes, 0, $bytes.Length)
} finally { $stream.Dispose() }
[pscustomobject]@{Bundle=$dest; Version=$build; Verified=$files.Count; PluginSHA256=$hashes["$name.dll"]}
