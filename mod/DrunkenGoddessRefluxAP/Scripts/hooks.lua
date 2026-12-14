-- Registers every game hook. Native functions are located by short name; Blueprint
-- functions by full path. Registration is retried from main.lua because Blueprint
-- classes only exist once their level is loaded.
local U = require("util")
local B = require("bridge")
local S = require("state")
local C = require("config")
local IDS = require("ids")
local H = {}

-- dedupe_key defaults to key; battle wins pass the level as dedupe_key and a unique key,
-- because the bridge counts every distinct battle_win line towards the cumulative total.
local function send(key, dedupe_seconds, dedupe_key)
    if not S.session then
        U.log("event %s ignored: bridge client not connected (no session.txt)", key)
        return
    end
    dedupe_seconds = dedupe_seconds or 0
    dedupe_key = dedupe_key or key
    local now = U.now()
    if dedupe_seconds > 0 and S.last_event[dedupe_key] and now - S.last_event[dedupe_key] < dedupe_seconds then return end
    S.last_event[dedupe_key] = now
    S.stats.checks = S.stats.checks + 1
    if C.DEBUG then U.log("check -> %s", key) end
    B.append_check(S.session, key)
end
H.send = send

local function hook(label, path, pre, post)
    if S.hooks_done[label] or not path then return end
    local ok, err
    if post then
        ok, err = pcall(RegisterHook, path, pre or function() end, post)
    else
        ok, err = pcall(RegisterHook, path, pre or function() end)
    end
    if ok then
        S.hooks_done[label] = true
        U.log("hooked %s (%s)", label, path)
    elseif C.DEBUG and S.hook_attempts <= 1 then
        U.log("hook %s not ready: %s", label, tostring(err))
    end
end

local function native(label, fname, pre, post)
    hook(label, U.FunctionPath(fname, C.FUNCTION_PATHS), pre, post)
end

-- Leave the gate for one id open for a while: the vanilla game just unlocked it and its reveal
-- animation needs to see it as unlocked.
function H.grace(kind, id)
    S.grace[kind][id] = U.now() + (C.UNLOCK_GRACE_SECONDS or 45)
    S.vanilla_seen[kind][id] = true
end

-- Vanilla keys picked up during a battle are taken back here, once the battle is over.
function H.process_pending_keys()
    if U.InBattle() then return end
    for id in pairs(S.pending_key_removal) do
        S.pending_key_removal[id] = nil
        if S.shuffle_key_items and not S.received.key_item[id] then
            local arg = U.TypedArg("RemoveKeyItem", C.FUNCTION_PATHS, id)
            if arg == nil then arg = id end
            local ok = U.Call("RemoveKeyItem", C.FUNCTION_PATHS, arg)
            U.log("took back vanilla key %s after the battle (%s)", id, ok and "ok" or "call did not succeed")
        end
    end
end

function H.register_all()
    S.hook_attempts = S.hook_attempts + 1

    -- ---------------------------------------------------------------- checks
    native("ending", "AchieveEnding", function(ctx, endingId)
        local id = U.tostr(U.pget(endingId))
        send("ending:" .. id, 5)
    end)

    native("trick_used", "NotifyTrickUsed", function(ctx, item)
        local id = U.tostr(U.pget(item))
        send("trick_used:" .. id, 2)
    end)

    native("drink_unlocked", "UnlockDrink", function(ctx, drinkId)
        if S.mod_unlocking then return end
        local id = U.tostr(U.pget(drinkId))
        H.grace("drink", id)
        send("drink_unlocked:" .. id, 2)
    end)

    native("key_item", "GrantKeyItem", nil, function(ctx, keyItemId)
        local id = U.tostr(U.pget(keyItemId))
        if S.mod_unlocking then return end
        send("key_item:" .. id, 2)
        if S.shuffle_key_items and not S.received.key_item[id] then
            -- the vanilla pickup only sends the check; the key itself comes from the multiworld
            if U.InBattle() then
                S.pending_key_removal[id] = true
                U.log("vanilla key %s will be taken back once the battle is over", id)
            else
                local obj = U.pget(ctx)
                local ok, err = pcall(function() obj:RemoveKeyItem(U.pget(keyItemId)) end)
                if not ok then U.log("could not take back key %s: %s", id, tostring(err)) end
            end
        end
    end)

    native("soul", "HandleSoulAcquired", function(ctx, soulId)
        send("soul:" .. U.tostr(U.pget(soulId)), 3)
    end)
    native("soul2", "OnSoulAcquired", function(ctx, soulId)
        send("soul:" .. U.tostr(U.pget(soulId)), 3)
    end)

    native("rabbit", "MarkRabbitMemoAcquired", function() send("rabbit:1", 5) end)

    native("coins", "HandleCoinChanged", function()
        local ok, coins = U.Call("GetCoin", C.FUNCTION_PATHS)
        local n = ok and U.digits(coins) or nil
        if n and n >= 50 then send("coins:" .. n, 0) end
    end)

    native("victory_coins", "CalcVictoryCoinReward", function()
        local ok, lvl = U.Call("GetCurrentGameLevel", C.FUNCTION_PATHS)
        local level = ok and (U.digits(lvl) or 0) or 0
        send("battle_win:" .. level .. "@" .. U.now(), 20, "battle_win")
    end)

    -- informational; the bridge logs these so unknown ids can be mapped later
    for _, fname in ipairs({ "UnlockAchievement", "TryUnlockAchievement", "ReportAchievement", "WriteAchievement" }) do
        native("ach_" .. fname, fname, function(ctx, id)
            send("achievement:" .. U.tostr(U.pget(id)), 2)
        end)
    end

    -- Blueprint game-state abilities (full paths from the .utoc)
    hook("bp_battle_win", C.BP_HOOKS.battle_win, function()
        local ok, lvl = U.Call("GetCurrentGameLevel", C.FUNCTION_PATHS)
        local level = ok and (U.digits(lvl) or 0) or 0
        send("battle_win:" .. level .. "@" .. U.now(), 20, "battle_win")
    end)
    hook("bp_battle_lose", C.BP_HOOKS.battle_lose, function()
        send("battle_lose", 20)
        if S.death_link then send("death", 20) end
    end)
    hook("bp_battle_draw", C.BP_HOOKS.battle_draw, function() send("info:draw", 20) end)

    -- ---------------------------------------------------------------- gating (return-value overrides)
    -- UE4SS hands post-hooks every parameter plus the return value; find the boolean by type.
    local function gate_args(...)
        local idp, ret
        for i = 1, select("#", ...) do
            local p = select(i, ...)
            local v = U.pget(p)
            if type(v) == "boolean" then ret = p elseif idp == nil then idp = p end
        end
        return idp, ret
    end

    -- One gate for both getters. Received ids pass. An id the game itself just started reporting as
    -- unlocked gets a grace window (its reveal animation is running). Everything else reads false.
    local function gate(kind, received, ...)
        local idp, ret = gate_args(...)
        if not ret then return end
        local id = U.tostr(U.pget(idp))
        if kind == "drink" and id == tostring(IDS.WATER_ID) then return end  -- Water is never gated
        local okv, vanilla = pcall(function() return ret:get() end)
        if okv and vanilla == true and S.vanilla_seeded and not S.vanilla_seen[kind][id] then
            S.vanilla_seen[kind][id] = true
            if not received[id] then
                H.grace(kind, id)
                U.log("game unlocked %s %s itself; gate left open for %d s so the reveal can finish",
                    kind, id, C.UNLOCK_GRACE_SECONDS or 45)
            end
        end
        if received[id] then return end
        local open_until = S.grace[kind][id]
        if open_until and U.now() < open_until then return end
        U.trace("gate %s %s -> false", kind, id)
        pcall(function() ret:set(false) end)
    end

    native("gate_tricks", "IsSkillItemUnlocked", function() end, function(ctx, ...)
        if not S.session or not S.gate_tricks then return end
        gate("trick", S.received.trick, ...)
    end)

    native("gate_drinks", "IsDrinkUnlocked", function() end, function(ctx, ...)
        if not S.session or not S.gate_drinks then return end
        gate("drink", S.received.drink, ...)
    end)
end

function H.all_registered()
    for _, k in ipairs({ "ending", "trick_used", "drink_unlocked", "key_item", "soul", "gate_tricks", "gate_drinks", "bp_battle_win", "bp_battle_lose" }) do
        if not S.hooks_done[k] then return false end
    end
    return true
end

return H
