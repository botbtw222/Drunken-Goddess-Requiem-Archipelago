# Builds the share-ready release zip:
#   powershell -ExecutionPolicy Bypass -File tools\package.ps1 [-Version 0.2.0] [-Ue4ssZip path\to\UE4SS_v4.0.0-xx.zip]
# Layout of the zip:
#   Game\dwmapi.dll, Game\ue4ss\...            UE4SS release with the GUI enabled and the mod installed
#   drunken_goddess_reflux.apworld             from dist\ (built if missing)
#   Drunken Goddess Reflux.yaml                example options file from dist\
#   INSTALL.md
param(
    [string]$Version = "0.2.0",
    [string]$Ue4ssZip = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$stage = Join-Path $dist "release_stage"
$ue4ssRelease = Join-Path $dist "ue4ss_release"

if ($Ue4ssZip -ne "") {
    if (Test-Path $ue4ssRelease) { Remove-Item -Recurse -Force $ue4ssRelease }
    New-Item -ItemType Directory -Force $ue4ssRelease | Out-Null
    Expand-Archive -Path $Ue4ssZip -DestinationPath $ue4ssRelease -Force
    $ini = Join-Path $ue4ssRelease "ue4ss\UE4SS-settings.ini"
    (Get-Content $ini) -replace '^GuiConsoleEnabled = .*', 'GuiConsoleEnabled = 1' -replace '^GuiConsoleVisible = .*', 'GuiConsoleVisible = 1' | Set-Content $ini
}
if (-not (Test-Path (Join-Path $ue4ssRelease "ue4ss\UE4SS.dll"))) {
    throw "dist\ue4ss_release is missing. Pass -Ue4ssZip with the UE4SS release zip the mod was built against."
}
$apworld = Join-Path $dist "drunken_goddess_reflux.apworld"
if (-not (Test-Path $apworld)) { python (Join-Path $root "tools\build_apworld.py") }
$dll = Join-Path $root "mod\DrunkenGoddessRefluxAP\dlls\main.dll"
if (-not (Test-Path $dll)) { throw "mod\DrunkenGoddessRefluxAP\dlls\main.dll is missing. Run cppmod\build.bat first." }

if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force (Join-Path $stage "Game") | Out-Null
Copy-Item (Join-Path $ue4ssRelease "dwmapi.dll") (Join-Path $stage "Game")
Copy-Item (Join-Path $ue4ssRelease "ue4ss") (Join-Path $stage "Game\ue4ss") -Recurse
$modDst = Join-Path $stage "Game\ue4ss\Mods\DrunkenGoddessRefluxAP"
Copy-Item (Join-Path $root "mod\DrunkenGoddessRefluxAP") $modDst -Recurse -Force
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $modDst "dlls\main.pdb")
Copy-Item $apworld $stage
Copy-Item (Join-Path $dist "Drunken Goddess Reflux.yaml") $stage
Copy-Item (Join-Path $root "INSTALL.md") $stage

$zip = Join-Path $dist "DrunkenGoddessReflux-Archipelago-$Version.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zip
Remove-Item -Recurse -Force $stage
Write-Host "wrote $zip ($([math]::Round((Get-Item $zip).Length / 1MB, 1)) MB)"
