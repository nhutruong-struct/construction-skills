# Run after building the requested targets. Never overwrite files or touch security settings.
[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)]
  [ValidateSet("Revit2024","AutoCAD2024","AutoCAD2025","Navisworks2026")]
  [string[]]$Product,
  [switch]$Apply
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$roaming = [Environment]::GetFolderPath("ApplicationData")
if (-not $roaming -or $roaming.StartsWith("\\")) { throw "Local Windows profile required." }
$base = Join-Path $roaming "Autodesk"
$plugins = Join-Path $base "ApplicationPlugins"
$ordered = [Collections.Generic.List[object]]::new()
function Add-BridgeFile([string]$RelativeSource, [string]$Destination) {
  $origin = Get-Item -LiteralPath (Join-Path $PSScriptRoot $RelativeSource)
  if (($origin.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $origin.PSIsContainer) {
    throw "Invalid release file."
  }
  $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $origin.FullName).Hash
  $path = [IO.Path]::GetFullPath($Destination)
  if (-not $path.StartsWith($base+"\",[StringComparison]::OrdinalIgnoreCase)) { throw "Invalid target." }
  $dir = [IO.DirectoryInfo]::new([IO.Path]::GetDirectoryName($path))
  while ($dir.FullName.Length -ge $base.Length) {
    if ($dir.Exists -and ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Linked destination." }
    $dir = $dir.Parent
  }
  $exists = Test-Path -LiteralPath $path
  if ($exists) {
    if (((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hash) {
      throw "Different file already present. No changes made: $path"
    }
  }
  $ordered.Add([pscustomobject]@{Source=$origin.FullName;Target=$path;SHA256=$hash;Existing=$exists})
}
foreach ($item in ($Product | Sort-Object -Unique)) {
  if ($item -eq "Revit2024") {
    $folder = Join-Path $base "Revit\Addins\2024"
    Add-BridgeFile "Revit\bin\Release\net48\ConstructionSkills.Revit.dll" (Join-Path $folder "ConstructionSkills.Revit.dll")
    Add-BridgeFile "Revit\ConstructionSkills.addin" (Join-Path $folder "ConstructionSkills.addin")
  } else {
    if ($item -eq "Navisworks2026") {
      $family = "Navisworks"
      $bundle = "ConstructionSkills.Navisworks.bundle"
      $module = "Contents\v23\ConstructionSkills.Navisworks.dll"
    } else {
      $family = "AutoCAD"
      $bundle = "ConstructionSkills.$item.bundle"
      $module = "Contents\ConstructionSkills.AutoCAD.dll"
    }
    $source = "$family\bin\Release\$bundle"
    $folder = Join-Path $plugins $bundle
    Add-BridgeFile "$source\$module" (Join-Path $folder $module)
    Add-BridgeFile "$source\PackageContents.xml" (Join-Path $folder "PackageContents.xml")
  }
}
foreach ($file in $ordered) {
  if ($Apply -and -not $file.Existing) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file.Target))
    [IO.File]::Copy($file.Source, $file.Target, $false)
  }
  if ($Apply -and (Get-FileHash -Algorithm SHA256 -LiteralPath $file.Target).Hash -ne $file.SHA256) {
    throw "Target hash mismatch. Do not load this add-in."
  }
  $state = if ($file.Existing) { "Verified" } elseif ($Apply) { "Installed" } else { "Planned" }
  Write-Output "$state $($file.Target) $($file.SHA256)"
}
