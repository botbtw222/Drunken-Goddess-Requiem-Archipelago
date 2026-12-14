# Drunken Goddess Reflux for Archipelago

An [Archipelago](https://archipelago.gg) multiworld randomizer for *Drunken Goddess Reflux* (Steam).
Your trick cards, demon drinks and key items are shuffled into the shared item pool with everyone
else's games. Unlocking drinks, using tricks, finding souls and keys, winning battles and reaching
endings send checks to the other players, and their finds come back to you as unlocks in the game.

The Archipelago connection lives inside the game. When the game starts, a window opens with
**Server / Slot name / Password / Connect / No Archipelago**. There is no separate client program
to run, and players do not need Archipelago installed (only the host does).

**Status: early (0.2.0).** Connecting, receiving items and sending checks have been verified in
the game against a local server. Nobody has finished a full randomized playthrough yet, so expect
rough edges and back up your save first (see [Your save](#your-save)).

Download: [`dist/DrunkenGoddessReflux-Archipelago-0.2.0.zip`](dist/DrunkenGoddessReflux-Archipelago-0.2.0.zip)

---

## 1. Installing the mod (every player)

You need the game on Steam and Windows 10 or 11.

1. Download and unzip `DrunkenGoddessReflux-Archipelago-0.2.0.zip`.
2. In Steam, right-click the game and choose **Manage > Browse local files**. Go into
   `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\`. You should see
   `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` there.
3. Copy everything inside the zip's `Game` folder (`dwmapi.dll` and the `ue4ss` folder) into that
   `Win64` folder, next to the exe.

That is the whole install. The `ue4ss` folder is [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS),
the Unreal Engine mod loader, with this mod already inside it
(`ue4ss\Mods\DrunkenGoddessRefluxAP\`). Use the UE4SS that comes in the zip: the mod is built
against that exact build and another one may refuse to load it.

If the game complains about a missing `MSVCP140.dll`, install the
[Visual C++ 2022 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).

To uninstall, delete `dwmapi.dll` and the `ue4ss` folder again.

## 2. Setting up the multiworld (the host)

Archipelago needs two things from this project: the **apworld** (so the generator knows the
game's items, locations and logic) and one **YAML** per player (their options).

1. Install [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8 or newer.
2. Double-click `drunken_goddess_reflux.apworld` from the zip (or copy it into
   `C:\ProgramData\Archipelago\custom_worlds\`). Restart the Archipelago Launcher if it was open.
3. Have each player open `Drunken Goddess Reflux.yaml` in a text editor, change `name:` to the
   name they want to play as (at most 16 characters) and send it to you. The other options are
   explained inside the file; the defaults are fine for a first run.
4. Put every YAML in `C:\ProgramData\Archipelago\Players\` and run **Generate** from the Launcher.
5. Upload the zip from `C:\ProgramData\Archipelago\output\` at
   https://archipelago.gg/uploads and create a room, or host it yourself with **Host** in the
   Launcher. Either way you get an address like `archipelago.gg:38281`.

Players who have Archipelago installed can also use the optional text client, **Drunken Goddess
Reflux Client** in the Launcher, instead of the in-game window. Most people will not need it.

## 3. Playing

1. Start the game through Steam. A second window titled **UE4SS Debugging Tools** opens next to
   it, on its **Archipelago** tab.
2. Type the room address, your slot name (the `name` from your YAML) and the password if the room
   has one. Press **Connect**. The status line turns green once you are in.
3. Press **Hide this window** to get it out of the way; it stays in the taskbar. Tick
   **Connect automatically when the game starts** and next time it connects and hides itself.
4. Play. Items you receive are applied straight away, even on the title screen. Cards and drinks you
   have not received yet show as locked. Items that arrive during a run are held until the run ends.

**No Archipelago (play normally)** turns the mod off for that session so the game behaves as
usual.

The window also has a log of what happened and a chat box: anything typed there goes to the server,
so `!hint Golden Key` or `!release` work like in any Archipelago client.

The key `O` toggles the window if you close it by accident (UE4SS's default; change `ToggleGuiKey`
in `ue4ss\UE4SS-settings.ini` if it clashes with anything). The window's other tabs (Console, Live
View and so on) are UE4SS's own debugging tools and can be ignored.

### What is randomized

| In the pool (items)                    | Sends a check (locations)                                   |
| -------------------------------------- | ----------------------------------------------------------- |
| 10 trick cards                         | First use of each trick card                                |
| 11 demon drinks                        | Each moment the vanilla game would have unlocked a drink    |
| Silver Key, Golden Key, Goddess Fragment | Finding each key item                                     |
| Coin bundles, alcohol tolerance, trick slots | First win on each of the five levels, plus win milestones |
| Traps (optional)                       | Each ending, souls (how many is an option), secrets         |

The goal is reaching a number of endings set in the YAML (`required_endings`, default 1).
Death link is supported: a death in your game sends one out, and one coming in ends your run.

## 4. How it connects (for the curious)

The mod has two halves that live in the same `ue4ss\Mods\DrunkenGoddessRefluxAP` folder:

- **`dlls\main.dll`** (C++) is the Archipelago client. It opens a WebSocket to the room using
  Windows' own networking (WinHTTP, so TLS works without extra libraries), speaks the Archipelago
  protocol (Connect, ReceivedItems, LocationChecks, Bounce for death link, PrintJSON for chat) and
  draws the connect window as a tab in UE4SS's GUI. Settings are saved in
  `%LOCALAPPDATA%\DrunkenGoddessRefluxAP\connect.ini`.
- **`Scripts\*.lua`** (Lua) is the game side. It hooks the game's progress functions so that
  drinks and tricks read as locked until received, grants received items through the game's own
  save system, and notices events (battle won, drink unlocked, soul found, ending reached) as they
  happen.

The two halves talk through small text files in `%LOCALAPPDATA%\DrunkenGoddessRefluxAP\`:

| File           | Direction      | Contents                                                      |
| -------------- | -------------- | ------------------------------------------------------------- |
| `session.txt`  | client to game | seed and slot id, the YAML options, starting items             |
| `items.txt`    | client to game | every received item, one per line                              |
| `checks.log`   | game to client | one line per in-game event; the client maps it to locations    |
| `deathlink.txt`| client to game | pending death links                                            |
| `status.txt`   | game to client | heartbeat so the window can show "Game mod: running"           |
| `client.log`   |                | what the client did, for bug reports                           |

The apworld (`apworld/drunken_goddess_reflux/`) and both halves of the mod are generated from one
data file, `apworld/drunken_goddess_reflux/data/world_data.json`, so item and location ids always
agree. The ids of the game's own data assets (drink and trick asset names) were found by dumping
them in-game and may still contain mistakes; `F7` in-game writes `discovery.txt` with what the
game actually has.

Received items are never applied while a battle is running, and a drink or card stays readable for
45 seconds after the game itself unlocks it. This works around a freeze one tester hit in a battle
animation when an unlock changed under the game's feet.

## 5. Something is wrong

- **No UE4SS window appears.** UE4SS did not load. Check `dwmapi.dll` sits next to the game exe and
  that `ue4ss\UE4SS.log` exists after a launch. If the game crashes on start, remove `dwmapi.dll`
  to turn UE4SS off.
- **The window has no Archipelago tab.** The C++ half failed to load; `ue4ss\UE4SS.log` will say
  `Failed to load C++ mod`. That almost always means a different UE4SS build than the one in the zip.
- **Could not connect.** Check the address and that the room is still open. Public rooms use TLS,
  home-hosted ones usually do not; the client tries both.
- **Refused: no slot with that name.** The slot name must match the YAML `name` exactly.
- **Connected, but nothing happens in the game.** The window shows `Game mod: waiting` until the
  game has finished loading. If it stays like that, search `ue4ss\UE4SS.log` for `[DGR-AP]`.
- **Checks are not being sent.** `hook ... not ready` lines for the battle hooks are normal until
  the first battle loads. Anything else: send `ue4ss\UE4SS.log` and
  `%LOCALAPPDATA%\DrunkenGoddessRefluxAP\client.log` with a description.

### Your save

The mod unlocks drinks and grants key items through the game's own save, so after a multiworld
your normal save contains whatever you received. Back up
`%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\` before you start, and turn off Steam Cloud for
the game while you play randomized so the backup is not overwritten.

---

## Repository layout

```
apworld/drunken_goddess_reflux/   the Archipelago world (Python) and its docs
mod/DrunkenGoddessRefluxAP/       the UE4SS mod as installed: Lua scripts + dlls/main.dll
cppmod/                           C++ source of the in-game client, build.bat, vendored ImGui/json
tools/                            build_world_data.py (ids and logic), build_apworld.py,
                                  gen_cpp_world_data.py, install.ps1, package.ps1
tests/                            Lua mod harness (needs `pip install lupa`), server simulator
dist/                             the release zip, apworld and example YAML
INSTALL.md                        the player guide that ships in the zip
```

## Building from source

**Apworld and Lua mod** need only Python 3:

```powershell
python tools\build_world_data.py     # regenerates data/world_data.json from the tables in the script
python tools\build_apworld.py        # packs dist\drunken_goddess_reflux.apworld
python tests\test_mod_lua.py         # runs the Lua mod against a mocked UE4SS
powershell -ExecutionPolicy Bypass -File tools\install.ps1   # copies mod\ into the game folder
```

**The C++ client** needs Visual Studio 2022 with the C++ workload. UE4SS does not ship an SDK and
its Unreal headers live in a private repository, so the mod is compiled against UE4SS's public
headers plus an import library generated from the shipped `UE4SS.dll`:

```powershell
git clone --depth 1 https://github.com/UE4SS-RE/RE-UE4SS cppmod\RE-UE4SS
git -C cppmod\RE-UE4SS checkout e88ee20ee12c5072d902578555126e8270bfcd50   # the build in the zip
cppmod\gen_ue4ss_lib.bat <path>\ue4ss\UE4SS.dll   # only for a new UE4SS build; lib\UE4SS.lib is included
python tools\gen_cpp_world_data.py                # after changing world_data.json
cppmod\build.bat                                  # -> mod\DrunkenGoddessRefluxAP\dlls\main.dll
```

The only UE4SS symbols used are the C++ mod base class and the two ImGui context accessors, so the
DLL has to be rebuilt whenever a new UE4SS build changes those. ImGui is pinned to the version UE4SS
uses (1.92.1).

**Release zip:** `tools\package.ps1 -Ue4ssZip <UE4SS release zip>` unpacks UE4SS, turns on its GUI
window in `UE4SS-settings.ini`, drops the mod in and packs `dist\DrunkenGoddessReflux-Archipelago-<version>.zip`.

## Credits

Built on [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS), [Dear ImGui](https://github.com/ocornut/imgui)
and [nlohmann/json](https://github.com/nlohmann/json). Not affiliated with the game's developer.
