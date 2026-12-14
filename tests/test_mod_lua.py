"""Runs the UE4SS Lua mod under a fake UE4SS API (lupa) and exercises the bridge protocol.

    python tests/test_mod_lua.py

Uses a temporary LOCALAPPDATA so the real bridge folder is untouched.
"""
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="dgr_test_")
os.environ["LOCALAPPDATA"] = TMP
from lupa import LuaRuntime  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "mod", "DrunkenGoddessRefluxAP", "Scripts")
BRIDGE = os.path.join(TMP, "DrunkenGoddessRefluxAP")

L = LuaRuntime(unpack_returned_tuples=True)
L.execute(f'package.path = "{SCRIPTS.replace(os.sep, "/")}/?.lua;" .. package.path')
L.execute('os.getenv = function(k) if k == "LOCALAPPDATA" then return python.eval("TMP") end return nil end')

# ---------------------------------------------------------------- fake UE4SS API
FAKE_UE4SS = r"""
HOOKS = {}            -- path -> {pre=, post=}
CALLS = {}            -- function name -> list of arg tables
LOOPS = {}
KEYBINDS = {}
LOGS = {}
IN_GAME = true
IN_BATTLE = false

local realprint = print
print = function(...) LOGS[#LOGS+1] = table.concat({...}, " ") end

local function fname(s) return { ToString = function() return s end, __name = s } end
FName = fname

-- UObjects: every known function lives on class "BCS_Fake"; the instance records calls.
KNOWN_FUNCS = { AchieveEnding=1, NotifyTrickUsed=1, UnlockDrink=1, GrantKeyItem=1, RemoveKeyItem=1, HasKeyItem=1,
  HandleSoulAcquired=1, OnSoulAcquired=1, MarkRabbitMemoAcquired=1, HandleCoinChanged=1, GetCoin=1,
  CalcVictoryCoinReward=1, GetCurrentGameLevel=1, IsSkillItemUnlocked=1, IsDrinkUnlocked=1,
  AddAlcoholMax=1, AddCurrentAlcohol=1, AddCoin=1, GetInitialActiveTrickCountBonus=1 }
KEYS_HELD = {}
INSTANCE = setmetatable({ InitialActiveTrickCountBonus = 0, __name = "BCS_Fake_0" }, { __index = function(t, k)
  if KNOWN_FUNCS[k] then
    return function(self, ...)
      CALLS[k] = CALLS[k] or {}
      CALLS[k][#CALLS[k]+1] = { ... }
      if k == "GetCoin" then return 77 end
      if k == "GetCurrentGameLevel" then return 3 end
      if k == "HasKeyItem" then return KEYS_HELD[tostring((...))] == true end
      if k == "GrantKeyItem" then KEYS_HELD[tostring((...))] = true end
      if k == "RemoveKeyItem" then KEYS_HELD[tostring((...))] = nil end
      return true
    end
  end
end })
function INSTANCE.IsValid() return true end
function INSTANCE.GetFullName() return "BCS_Fake /Game/Fake.Fake:BCS_Fake_0" end
function INSTANCE.GetOuter() return { IsValid = function() return true end, GetFullName = function() return "BP_Drinker_Player_C /Game/x" end } end

CLASS = { IsValid = function() return true end, GetFName = function() return fname("BCS_Fake") end, GetCDO = function() return INSTANCE end }
function FindObject(cls, name)
  if cls == "Function" and KNOWN_FUNCS[name] then
    return { IsValid = function() return true end, GetFullName = function() return "Function /Script/Bacchus.BCS_Fake:" .. name end, GetOuter = function() return CLASS end }
  end
  return nil
end
function StaticFindObject(path) return nil end
function FindFirstOf(short)
  if short == "BCS_Fake" then return INSTANCE end
  if (short == "BCS_Drinker_Player") and IN_GAME then return INSTANCE end
  if short == "BCS_MainGameSubsystem" and IN_BATTLE then return INSTANCE end
  return nil
end
function FindAllOf(short) if short == "BCS_Fake" then return { INSTANCE } end return nil end
function RegisterHook(path, pre, post) HOOKS[path] = { pre = pre, post = post } return 1, 2 end
function LoopAsync(ms, fn) LOOPS[#LOOPS+1] = fn end
function ExecuteInGameThread(fn) fn() end
function RegisterInitGameStatePostHook(fn) INIT_HOOK = fn end
Key = setmetatable({}, { __index = function(t, k) return k end })
function RegisterKeyBind(key, fn) KEYBINDS[key] = fn end

-- helpers for the Python side
function Param(v) return { get = function() return v end, set = function(self, nv) SET_VALUE = nv end } end
function Ctx() return { get = function() return INSTANCE end } end
"""
L.execute(FAKE_UE4SS)

failures = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def write(name, text):
    os.makedirs(BRIDGE, exist_ok=True)
    with open(os.path.join(BRIDGE, name), "w", encoding="utf-8") as f:
        f.write(text)


def read(name):
    try:
        with open(os.path.join(BRIDGE, name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


# ---------------------------------------------------------------- load the mod
L.execute('require("config").AUTO_DISCOVERY_TICKS = 0; require("config").APPLY_START_TICK = 0')  # the harness drives ticks by hand; no startup grace period
L.execute(open(os.path.join(SCRIPTS, "main.lua"), encoding="utf-8").read())
tick = L.eval("LOOPS[1]")
hooks = L.eval("HOOKS")
logs = L.eval("LOGS")
check(tick is not None, "main.lua registered its poll loop")
check(os.path.exists(os.path.join(BRIDGE, "mod_alive.txt")), "bridge folder created")

# no session yet -> tick must not crash, hooks must be registered
tick()
hook_paths = list(hooks.keys())
check("/Script/Bacchus.BCS_Fake:AchieveEnding" in hook_paths, "native hook registered via FindObject lookup")
check("/Script/Bacchus.BCS_Fake:IsSkillItemUnlocked" in hook_paths, "gate hook registered")
check(any("BustBartender" in p for p in hook_paths), "blueprint hook registered by full path")

# session + items
write("session.txt", "session=SEED1_1\nslot_name=Drinker\ngate_tricks=1\ngate_drinks=1\nshuffle_key_items=1\ndeath_link=1\nstarting=trick:2,drink:40\n")
write("items.txt", "SEED1_1\n1|trick:5|Trick: Doping|Other\n2|drink:70|Drink: Satavodka|Other\n3|key_item:KEY_GOLD|Golden Key|Other\n4|alcohol_max:1|Tolerance Up|Other\n5|coins:30|Coins (30)|Other\n6|trick_slot:1|Extra Trick Slot|Other\n7|trap:chaser|Chaser Trap|Other\n")
tick()
S = L.eval('require("state")')
check(S.session == "SEED1_1", "session picked up")
check(S.received.trick["2"] is True and S.received.trick["5"] is True, "starting + received tricks marked")
check(S.received.drink["40"] is True and S.received.drink["70"] is True, "starting + received drinks marked")
check(read("applied_SEED1_1.txt").strip() == "7", f"all 7 items applied (applied file = {read('applied_SEED1_1.txt').strip()!r})")
calls = L.eval("CALLS")
check("UnlockDrink" in calls and calls["UnlockDrink"][1][1] == 70, "UnlockDrink(70) called for received drink")
check("GrantKeyItem" in calls, "GrantKeyItem called for Golden Key")
check("AddAlcoholMax" in calls and calls["AddAlcoholMax"][1][1] == 1, "AddAlcoholMax(1) called")
check("AddCoin" in calls and calls["AddCoin"][1][1] == 30, "AddCoin(30) called")
check("AddCurrentAlcohol" in calls and calls["AddCurrentAlcohol"][1][1] == 2, "Chaser trap -> AddCurrentAlcohol(2)")
check(L.eval("INSTANCE.InitialActiveTrickCountBonus") == 1, "Extra Trick Slot bumped InitialActiveTrickCountBonus")

# re-tick: nothing re-applied
n_unlock = len(calls["UnlockDrink"])
tick()
check(len(calls["UnlockDrink"]) == n_unlock, "already-applied items are not re-applied")

# hooks -> checks.log
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:AchieveEnding"].pre(Ctx(), Param(FName("END07")))')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:NotifyTrickUsed"].pre(Ctx(), Param(5))')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:HandleSoulAcquired"].pre(Ctx(), Param(FName("SOULS_UNIQUE_PRIDE03")))')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:MarkRabbitMemoAcquired"].pre(Ctx())')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:HandleCoinChanged"].pre(Ctx())')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:CalcVictoryCoinReward"].pre(Ctx())')
L.execute('HOOKS["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:K2_ActivateAbility"].pre(Ctx())')
# vanilla drink unlock (mod not unlocking) and vanilla key pickup of a key we do not own
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:UnlockDrink"].pre(Ctx(), Param(90))')
L.execute('HOOKS["/Script/Bacchus.BCS_Fake:GrantKeyItem"].post(Ctx(), Param(FName("KEY_SILVER")))')
log = read("checks.log")
for expected in ("SEED1_1|ending:END07", "SEED1_1|trick_used:5", "SEED1_1|soul:SOULS_UNIQUE_PRIDE03", "SEED1_1|rabbit:1",
                 "SEED1_1|coins:77", "SEED1_1|battle_win:3", "SEED1_1|battle_lose", "SEED1_1|death",
                 "SEED1_1|drink_unlocked:90", "SEED1_1|key_item:KEY_SILVER"):
    check(expected in log, f"checks.log has {expected}")
check(L.eval('KEYS_HELD["KEY_SILVER"]') is None, "unowned vanilla key was taken back with RemoveKeyItem")
check(L.eval('KEYS_HELD["KEY_GOLD"]') is True, "AP-granted Golden Key kept")

# gating (ids 7 and 120 are "known vanilla unlocks": no grace window for them)
L.execute('local S = require("state"); S.vanilla_seen.trick["7"] = true; S.vanilla_seen.drink["120"] = true')
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsSkillItemUnlocked"].post(Ctx(), Param(7), Param(true))')
check(L.eval("SET_VALUE") is False, "IsSkillItemUnlocked(7) forced false (not received)")
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsSkillItemUnlocked"].post(Ctx(), Param(5), Param(true))')
check(L.eval("SET_VALUE") == "untouched", "IsSkillItemUnlocked(5) left alone (received)")
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsDrinkUnlocked"].post(Ctx(), Param(30), Param(true))')
check(L.eval("SET_VALUE") == "untouched", "Water (30) never gated")
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsDrinkUnlocked"].post(Ctx(), Param(120), Param(true))')
check(L.eval("SET_VALUE") is False, "IsDrinkUnlocked(120) forced false")

# death link in
write("deathlink.txt", "123|Someone\n")
tick()
check(calls["AddCurrentAlcohol"][len(calls["AddCurrentAlcohol"])][1] == 99, "incoming death link -> AddCurrentAlcohol(99)")
check(read("deathlink.txt") == "", "deathlink.txt consumed")

# status + discovery dump + resync keybinds
check("session=" in read("status.txt"), "status.txt heartbeat written (refreshed every 5 s)")
L.execute('KEYBINDS["F7"]()')
check(os.path.exists(os.path.join(BRIDGE, "discovery.txt")), "F7 wrote discovery.txt")
L.execute('KEYBINDS["F9"]()')
check(read("applied_SEED1_1.txt").strip() == "0", "F9 reset applied index")

# items needing a live battle (traps) wait while out of a run; menu-safe items (keys, tricks) still apply
L.execute("IN_GAME = false")
write("items.txt", "SEED1_1\n1|trick:5|Trick: Bell of Confusion|Other\n2|key_item:KEY_SILVER|Silver Key|Other\n3|trap:chaser|Chaser Trap|Other\n4|trick:9|Trick: Pukey Kiss|Other\n")
tick()
check(read("applied_SEED1_1.txt").strip() == "2", "out of a run: key applied from the menu, stops at the trap")
check(S.received.key_item["KEY_SILVER"] is True, "key marked received")
L.execute("IN_GAME = true")
tick()
check(read("applied_SEED1_1.txt").strip() == "4", "back in a run: trap applied and queue drained")

# ---- freeze protection
# 1) a card the game itself starts reporting as unlocked gets a grace window, then is gated again
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsSkillItemUnlocked"].post(Ctx(), Param(4), Param(true))')
check(L.eval("SET_VALUE") == "untouched", "fresh vanilla unlock of card 4 leaves the gate open (reveal running)")
check(L.eval('require("state").grace.trick["4"]') is not None, "grace window recorded for card 4")
L.execute('require("state").grace.trick["4"] = 0')
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsSkillItemUnlocked"].post(Ctx(), Param(4), Param(true))')
check(L.eval("SET_VALUE") is False, "after the grace window card 4 is gated again")
L.execute('require("state").mod_unlocking = false; HOOKS["/Script/Bacchus.BCS_Fake:UnlockDrink"].pre(Ctx(), Param(100))')
check(L.eval('require("state").grace.drink["100"]') is not None, "vanilla UnlockDrink(100) opens a grace window")
L.execute('SET_VALUE = "untouched"; HOOKS["/Script/Bacchus.BCS_Fake:IsDrinkUnlocked"].post(Ctx(), Param(100), Param(true))')
check(L.eval("SET_VALUE") == "untouched", "drink 100 reads unlocked while its reveal runs")

# 2) during a battle, items that call into the game wait; flags still count
L.execute("IN_BATTLE = true")
unlock_calls = L.eval("#(CALLS.UnlockDrink or {})")
write("items.txt", "SEED1_1\n1|trick:5|Trick: Bell of Confusion|Other\n2|key_item:KEY_SILVER|Silver Key|Other\n3|trap:chaser|Chaser Trap|Other\n4|trick:9|Trick: Pukey Kiss|Other\n5|drink:110|Drink: Beelzebourbon|Other\n")
tick()
check(read("applied_SEED1_1.txt").strip() == "4", "in battle: the received drink waits in the queue")
check(L.eval("#(CALLS.UnlockDrink or {})") == unlock_calls, "no UnlockDrink call while a battle runs")
check(S.received.drink["110"] is True, "the waiting drink already counts as received")
L.execute("IN_BATTLE = false")
tick()
check(read("applied_SEED1_1.txt").strip() == "5", "after the battle the drink is applied")
check(L.eval("#(CALLS.UnlockDrink or {})") == unlock_calls + 1, "UnlockDrink called once the battle is over")

# 3) a vanilla key picked up mid-battle is taken back only after the battle
L.execute("IN_BATTLE = true")
L.execute('KEYS_HELD["KEY_GODDESS_FRAGMENT"] = true; HOOKS["/Script/Bacchus.BCS_Fake:GrantKeyItem"].post(Ctx(), Param(FName("KEY_GODDESS_FRAGMENT")))')
check(L.eval('KEYS_HELD["KEY_GODDESS_FRAGMENT"]') is True, "in battle: the vanilla key is left in place")
check("SEED1_1|key_item:KEY_GODDESS_FRAGMENT" in read("checks.log"), "the key check is still sent at once")
L.execute("IN_BATTLE = false")
tick()
check(L.eval('KEYS_HELD["KEY_GODDESS_FRAGMENT"]') is None, "after the battle: the unreceived vanilla key is taken back")

# session change resets
write("session.txt", "session=SEED2_1\nslot_name=Drinker\nstarting=\n")
write("items.txt", "SEED2_1\n")
tick()
check(S.session == "SEED2_1" and not any(S.received.trick.values()), "new session resets received state")

errors = [m for m in logs.values() if "error" in m.lower() or "failed" in m.lower()]
check(not errors, "no error/failed lines in mod log" + (": " + " | ".join(errors[:5]) if errors else ""))

print()
print(f"{len(failures)} failures")
if failures:
    print("\n".join(logs.values()))
sys.exit(1 if failures else 0)
