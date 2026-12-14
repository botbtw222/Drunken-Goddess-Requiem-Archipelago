# Drunken Goddess Reflux for Archipelago: install guide

This adds *Drunken Goddess Reflux* (Steam) to an Archipelago multiworld. Your trick cards, demon
drinks and key items get shuffled into the item pool, and unlocking drinks, using tricks, finding
souls and keys, winning battles and reaching endings send checks to the other players.

The Archipelago connection lives inside the game: when the game starts, a window with
**Server / Slot name / Password / Connect / No Archipelago** opens. There is no separate client
program to run, and you do not need Archipelago installed to play (only to host or generate).

It is an early build (0.2.0). It has been run in the game, but not through a full playthrough
yet, so expect rough edges and keep a backup of your save (see the end of this guide).

## What is in the zip

| File / folder                      | What it is                                                      |
| ---------------------------------- | --------------------------------------------------------------- |
| `Game\`                            | UE4SS plus the mod, ready to drop into the game folder          |
| `drunken_goddess_reflux.apworld`   | The Archipelago world. Only the person generating needs it      |
| `Drunken Goddess Reflux.yaml`      | An example settings file to edit and give to the host           |
| `INSTALL.md`                       | This guide                                                      |

Requirements: the game on Steam, Windows 10 or 11, and the Visual C++ 2022 runtime (almost every
PC already has it; if the game complains about `MSVCP140.dll`, install it from
https://aka.ms/vs/17/release/vc_redist.x64.exe).

## Step 1: install into the game

1. In Steam, right-click the game, **Manage > Browse local files**. You land in a folder called
   `PUKEY_GODDESS_SHOT_TRICK`. Go into `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\`. You should see
   `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` there.
2. Copy everything inside the zip's `Game` folder (`dwmapi.dll` and the `ue4ss` folder) into that
   `Win64` folder, next to the exe. If you already had UE4SS installed, let it overwrite.

The result must contain:

```
...\Binaries\Win64\dwmapi.dll
...\Binaries\Win64\ue4ss\UE4SS.dll
...\Binaries\Win64\ue4ss\UE4SS-settings.ini
...\Binaries\Win64\ue4ss\Mods\DrunkenGoddessRefluxAP\enabled.txt
...\Binaries\Win64\ue4ss\Mods\DrunkenGoddessRefluxAP\dlls\main.dll
...\Binaries\Win64\ue4ss\Mods\DrunkenGoddessRefluxAP\Scripts\main.lua
```

Use the UE4SS that comes in the zip. The mod is built against this exact UE4SS build
(v4.0.0 experimental, December 2026); a different build may refuse to load it.

## Step 2: make your settings file

Open `Drunken Goddess Reflux.yaml` in a text editor. Change `name:` to the name you want to play
as (letters, digits, spaces; at most 16 characters). The other options are explained inside the
file; the defaults are fine for a first run. Send the YAML to whoever is hosting the multiworld.

If you host yourself: install Archipelago 0.6.8 or newer from
https://github.com/ArchipelagoMW/Archipelago/releases, double-click
`drunken_goddess_reflux.apworld` to install the world, put every player's YAML in
`C:\ProgramData\Archipelago\Players\`, run **Generate** from the Archipelago Launcher, and upload
the zip from `C:\ProgramData\Archipelago\output\` at https://archipelago.gg/uploads to get a
room address.

## Step 3: start the game and connect

1. Start the game through Steam. A second window titled **UE4SS Debugging Tools** opens next to
   it, on its **Archipelago** tab.
2. Type the room address (for example `archipelago.gg:38281`), your slot name, and the password
   if the room has one. Tick **Connect automatically when the game starts** if you want to skip
   this next time.
3. Press **Connect**. The status line turns green once you are in. Press **Hide this window** to
   get it out of the way; it stays in the taskbar, and the game picks up the connection within a
   few seconds.
4. Play. Items you receive are applied straight away, even on the main menu. Cards and drinks you
   have not received yet read as locked in the game. Items that arrive during a run are applied
   when the run ends.

To play the normal game instead, press **No Archipelago (play normally)**. The window minimizes
and the mod does nothing for the rest of that session.

The window also shows a log of what happened and a chat box: anything you type goes to the
server, so `!hint Golden Key` or `!release` work there like in any Archipelago client.

The window's **Console** tab is UE4SS's own debug console; you can ignore it. The key `O`
toggles the window if you close it by accident (this is UE4SS's default; change `ToggleGuiKey`
in `ue4ss\UE4SS-settings.ini` if it clashes with anything).

## Something is wrong

- **No UE4SS window appears**: UE4SS did not load. Check that `dwmapi.dll` sits next to the game
  exe and that `ue4ss\UE4SS.log` exists after a launch. If the game crashes on start, delete
  `dwmapi.dll` to turn UE4SS off and send the newest folder from
  `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Crashes\`.
- **The window has no Archipelago tab**: the C++ part of the mod failed to load. Look in
  `ue4ss\UE4SS.log` for `Failed to load C++ mod`; that almost always means a different UE4SS
  build than the one in the zip.
- **Could not connect**: check the address and that the room is still open. Public rooms use
  encryption automatically; a room hosted on a PC in your house usually does not, and the mod
  tries both.
- **Refused: no slot with that name**: the slot name must match the `name` in the YAML the host
  generated with, exactly.
- **Connected, but nothing happens in the game**: the window shows `Game mod: waiting` until the
  game has finished loading. If it stays that way, open `ue4ss\UE4SS.log` and search for
  `[DGR-AP]`; you should see `session ...` a few seconds after connecting.
- **The game freezes in an animation**: the mod holds received items back while a run is in
  progress and keeps a drink or card readable for 45 seconds after the game itself unlocks it,
  which covers the known freeze. If it still happens, note which animation it was and send
  `ue4ss\UE4SS.log` plus `%LOCALAPPDATA%\DrunkenGoddessRefluxAP\client.log`.
- **Checks are not being sent**: `hook ... not ready` lines for the battle hooks are normal until
  your first battle loads. Anything else, send the two log files above with a description.

## Uninstalling and your save

The mod unlocks drinks and grants key items through the game's own save system, so after a
multiworld your normal save will contain whatever you received. If you care about your vanilla
progress, back up the game's save before you start: it lives under
`%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\` and is also synced by Steam Cloud, so turn
off cloud sync for the game in its Steam properties while you play randomized and restore the
folder afterwards.

To remove everything: delete `dwmapi.dll` and the `ue4ss` folder from `Win64\`, and delete the
`%LOCALAPPDATA%\DrunkenGoddessRefluxAP` folder (it holds your saved connection settings and the
mod's logs).
