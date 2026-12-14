# Installs the apworld into Archipelago and the UE4SS mod into the game.
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1
param(
    [string]$GamePath = "C:\Program Files (x86)\Steam\steamapps\common\PUKEY_GODDESS_SHOT_TRICK",
    [string]$ArchipelagoPath = "C:\ProgramData\Archipelago"
)
$root = Split-Path -Parent $PSScriptRoot
$apworld = Join-Path $root "dist\drunken_goddess_reflux.apworld"
if (-not (Test-Path $apworld)) { python (Join-Path $root "tools\build_apworld.py") }

$customWorlds = Join-Path $ArchipelagoPath "custom_worlds"
if (Test-Path $customWorlds) {
    Copy-Item $apworld $customWorlds -Force
    Write-Host "apworld -> $customWorlds"
} else {
    Write-Warning "Archipelago not found at $ArchipelagoPath (no custom_worlds folder)."
}

$win64 = Join-Path $GamePath "PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
$ue4ss = Join-Path $win64 "ue4ss"
if (-not (Test-Path (Join-Path $ue4ss "UE4SS.dll")) -and -not (Test-Path (Join-Path $win64 "UE4SS.dll"))) {
    Write-Warning "UE4SS is not installed in $win64. Download the *experimental* UE4SS release (UE 5.8 support) from https://github.com/UE4SS-RE/RE-UE4SS/releases and unzip it there first."
}
$modsDir = if (Test-Path $ue4ss) { Join-Path $ue4ss "Mods" } else { Join-Path $win64 "Mods" }
New-Item -ItemType Directory -Force (Join-Path $modsDir "DrunkenGoddessRefluxAP") | Out-Null
Copy-Item (Join-Path $root "mod\DrunkenGoddessRefluxAP\*") (Join-Path $modsDir "DrunkenGoddessRefluxAP") -Recurse -Force
Write-Host "mod -> $modsDir\DrunkenGoddessRefluxAP"
