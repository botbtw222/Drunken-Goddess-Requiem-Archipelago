# Drunken Goddess Reflux Setup Guide

## Required software

- Drunken Goddess Reflux (Steam, Windows).
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS/releases) **experimental** build. The game runs on Unreal Engine 5.8, which only the experimental builds support.
- [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8 or newer.
- `drunken_goddess_reflux.apworld` and the `DrunkenGoddessRefluxAP` mod folder from this project.

## Installing UE4SS

1. Download the experimental UE4SS zip from the `experimental-latest` release (`UE4SS_v4.0.0-*.zip`; tested with git 02d1208f, 2026-12-08). Do not use the stable 3.x release, it predates UE 5.8.
2. Unzip it into `<Steam>\steamapps\common\PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\`. You should end up with `dwmapi.dll` next to `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` and a `ue4ss\` folder.
3. Start the game once. A `ue4ss\UE4SS.log` file confirms it loaded. If the game crashes on launch, UE4SS does not yet support this game build: check the UE4SS issue tracker.

## Installing the mod

Copy the `DrunkenGoddessRefluxAP` folder into `Binaries\Win64\ue4ss\Mods\` (or `Binaries\Win64\Mods\` on older UE4SS layouts). The folder contains `enabled.txt`, so no edit to `mods.txt` is needed. `tools\install.ps1` in the project does this for you.

## Installing the apworld

Double-click `drunken_goddess_reflux.apworld` or copy it into Archipelago's `custom_worlds` folder, then restart the Archipelago Launcher.

## Playing

1. Generate a multiworld with your Drunken Goddess Reflux YAML and host it as usual.
2. Start the game. A window titled **UE4SS Debugging Tools** opens on its **Archipelago** tab: enter the room address, your slot name and the password (if any), then press **Connect**. Tick **Connect automatically when the game starts** to skip this next time, or press **No Archipelago (play normally)** for a vanilla session. (The older bridge client, **Drunken Goddess Reflux Client** in the Archipelago Launcher, still works as an alternative.)
3. Start the game. Within a few seconds the client's `/bridge` command should report a mod status line; the mod and client exchange files in `%LOCALAPPDATA%\DrunkenGoddessRefluxAP\`.
4. Play. Checks are sent as they happen; received items are applied as soon as the game is in a run.

Useful client commands: `/bridge` (status), `/resync` (rewrite the item file), `/checks` (events the mod reported that map to no location: these are the ids to fix).

In-game keys: **F7** writes `discovery.txt` (every Bacchus function and data asset the mod can see) to the bridge folder; **F9** re-applies all received items.

## Troubleshooting

- *Quick health check*: set `SELF_TEST = true` in `Scripts\config.lua` and start the game. About ten seconds in, `UE4SS.log` lists `IsDrinkUnlocked` / `IsSkillItemUnlocked` for every card and drink next to whether you have received it, then re-sends one drink unlock through the bridge. Turn it off again afterwards.

- *Nothing is sent*: open `ue4ss\UE4SS.log` and look for `[DGR-AP]` lines. `hook ... not ready` for every hook means the function lookup failed; press F7 and copy the full function paths into `Scripts\config.lua` (`FUNCTION_PATHS`).
- *Wrong trick or drink unlocked*: the id-to-name mapping is a guess. Compare `discovery.txt` with `tools\build_world_data.py`, fix the tables and rebuild the apworld.
- *Game crashes on start*: remove `dwmapi.dll` to disable UE4SS and wait for a UE4SS build that supports this game version.
