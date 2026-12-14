-- DrunkenGoddessRefluxAP: Archipelago support for Drunken Goddess Reflux (UE4SS Lua mod).
-- Talks to the Archipelago bridge client through %LOCALAPPDATA%\DrunkenGoddessRefluxAP\.
local U = require("util")
local C = require("config")
local B = require("bridge")
local S = require("state")
local H = require("hooks")
local G = require("grants")

U.log("loading; bridge folder %s", B.dir)
B.ensure_dir()
if C.TRACE then U.trace_path = B.path("trace.txt") end
-- Startup probe: can this process see the files the bridge client writes?
for _, name in ipairs({ "session.txt", "items.txt", "status.txt", "mod_alive.txt" }) do
    local f, err = io.open(B.path(name), "rb")
    if f then
        local n = #(f:read("a") or "")
        f:close()
        U.log("probe %s: readable, %d bytes", name, n)
    else
        U.log("probe %s: %s", name, tostring(err))
    end
end

local tick_count = 0
local last_status = 0

local function load_session()
    local sess = B.read_session()
    if not sess then
        if S.session then U.log("session.txt gone; pausing") end
        S.session = nil
        return
    end
    if sess.session ~= S.session then
        S.reset_for_session(sess.session)
        U.log("session %s (slot %s)", sess.session, tostring(sess.slot_name))
        S.applied_index = B.read_applied(sess.session)
    end
    S.options = sess
    S.gate_tricks = (sess.gate_tricks or (C.GATE_TRICKS and "1" or "0")) == "1"
    S.gate_drinks = (sess.gate_drinks or (C.GATE_DRINKS and "1" or "0")) == "1"
    S.shuffle_key_items = (sess.shuffle_key_items or "1") == "1"
    S.death_link = (sess.death_link or "0") == "1"
    for key in (sess.starting or ""):gmatch("[^,]+") do S.mark_received(key) end
end

local function apply_items()
    if not S.session then return end
    local session, items = B.read_items()
    if session ~= S.session then return end
    -- everything already applied still counts as received (gates are in-memory)
    for _, it in ipairs(items) do
        if it.index <= S.applied_index then S.mark_received(it.key) end
    end
    for _, it in ipairs(items) do
        if it.index > S.applied_index then
            local ok = G.apply(it.key, it.name, it.sender)
            if ok == nil then
                -- a battle is running: leave the item at the head of the queue, no retry counted
                if not S.deferred_logged then
                    S.deferred_logged = true
                    U.log("item %s waits until the battle is over", it.name)
                end
                break
            end
            S.deferred_logged = false
            if not ok then
                -- needs the game to be in a run (or the call failed); retry, then give up
                S.retries[it.index] = (S.retries[it.index] or 0) + 1
                if not U.InGame() or S.retries[it.index] < C.APPLY_RETRIES then break end
                U.log("giving up on item %s (%s) after %d attempts", it.name, it.key, S.retries[it.index])
            end
            S.applied_index = it.index
            S.stats.items = S.stats.items + 1
            B.write_applied(S.session, S.applied_index)
        end
    end
end

local self_test_done = false
local function tick()
    tick_count = tick_count + 1
    load_session()
    if not H.all_registered() and (S.hook_attempts < C.HOOK_RETRY_TICKS or tick_count % 5 == 0) then H.register_all() end
    if C.AUTO_DISCOVERY_TICKS and C.AUTO_DISCOVERY_TICKS > 0 then
        if tick_count == C.AUTO_DISCOVERY_TICKS then
            U.trace("discovery dump")
            local okd, errd = pcall(G.dump_discovery, B)
            if not okd then U.log("discovery failed: %s", tostring(errd)) end
        end
    end
    if tick_count < (C.APPLY_START_TICK or 10) then return end  -- the save finishes loading a few seconds after boot
    if not S.vanilla_seeded and S.session then pcall(G.seed_vanilla) end
    U.trace("tick %d apply", tick_count)
    apply_items()
    pcall(H.process_pending_keys)
    if tick_count % (C.RESYNC_TICKS or 15) == 0 then
        pcall(G.resync_drinks)
        pcall(G.resync_keys)
    end
    if C.SELF_TEST and S.session and not self_test_done and tick_count == (C.AUTO_DISCOVERY_TICKS or 0) + 8 then
        self_test_done = true
        local oks, errs = pcall(G.self_test)
        if not oks then U.log("self-test failed: %s", tostring(errs)) end
    end
    if S.death_link then
        for _, src in ipairs(B.consume_deathlinks()) do G.apply_death(src) end
    end
    if os.time() - last_status >= 5 then
        last_status = os.time()
        B.write_status(string.format("session=%s in_game=%s battle=%s hooks=%s checks=%d items=%d applied=%d time=%s",
            tostring(S.session), tostring(U.InGame()), tostring(U.InBattle()), H.all_registered() and "ok" or "partial",
            S.stats.checks, S.stats.items, S.applied_index, os.date()))
    end
end

LoopAsync(C.POLL_MS, function()
    ExecuteInGameThread(function()
        local ok, err = pcall(tick)
        if not ok then U.log("tick error: %s", tostring(err)) end
    end)
    return false
end)

RegisterInitGameStatePostHook(function()
    local ok, err = pcall(function()
        H.register_all()
        G.resync_keys()
    end)
    if not ok then U.log("InitGameState error: %s", tostring(err)) end
end)

pcall(RegisterKeyBind, Key[C.KEY_DUMP], function() pcall(G.dump_discovery, B) end)
pcall(RegisterKeyBind, Key[C.KEY_RESYNC], function()
    pcall(function()
        S.applied_index = 0
        B.write_applied(S.session or "none", 0)
        G.resync_keys()
        U.log("resync requested; items will be re-applied")
    end)
end)

U.log("ready (version 0.2.0)")
