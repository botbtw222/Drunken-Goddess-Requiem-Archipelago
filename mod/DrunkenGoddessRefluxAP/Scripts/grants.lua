-- Applies received Archipelago items to the game.
local U = require("util")
local S = require("state")
local C = require("config")
local IDS = require("ids")
local G = {}

local function call(name, ...) return U.Call(name, C.FUNCTION_PATHS, ...) end
local function callp(name, ...) return U.CallOnPlayer(name, C.FUNCTION_PATHS, ...) end

-- Call `name` with `val` encoded for the function's reflected first parameter.
-- Falls back to number / string / FName attempts when the signature cannot be read.
local function call_typed(fn, name, val, assetClass, idField)
    local arg, desc = U.TypedArg(name, C.FUNCTION_PATHS, val, assetClass, idField)
    if arg ~= nil then
        U.trace("call_typed %s(%s as %s)", name, U.tostr(val), tostring(desc))
        local ok = fn(name, arg)
        if ok then return true end
        U.log("%s(%s as %s) failed", name, U.tostr(val), tostring(desc))
        return false
    end
    if desc and desc:find("Property") then
        U.log("%s: cannot encode %s for parameter type %s; skipping", name, U.tostr(val), tostring(desc))
        return false
    end
    U.trace("call_typed %s(%s): %s, trying variants", name, U.tostr(val), tostring(desc))
    local variants = {}
    local n = tonumber(val)
    if n then variants[#variants + 1] = n end
    variants[#variants + 1] = val
    local okF, fname = pcall(FName, val)
    if okF and fname then variants[#variants + 1] = fname end
    for _, v in ipairs(variants) do
        if fn(name, v) then return true end
    end
    return false
end

-- Items that call into the game wait while a battle runs (unless APPLY_IN_BATTLE is set).
local function battle_busy() return (not C.APPLY_IN_BATTLE) and U.InBattle() end

-- returns true when the item is applied (or needs no in-game action), false to retry later,
-- nil when it must wait for the current battle to end (no retry is counted)
function G.apply(key, name, sender)
    local kind, val = key:match("^([%w_]+):(.+)$")
    if not kind then U.log("bad item key %s", key) return true end
    local label = name ~= "" and name or key
    U.trace("apply %s (%s)", key, label)
    if C.DEBUG then U.log("item <- %s (%s) from %s", label, key, sender or "?") end

    if kind == "trick" then
        S.received.trick[val] = true     -- IsSkillItemUnlocked gate now lets it through
        return true
    elseif kind == "drink" then
        S.received.drink[val] = true
        if battle_busy() then return nil, "battle" end
        S.mod_unlocking = true
        call_typed(call, "UnlockDrink", val, "BCS_DrinkDataAsset", "DrinkID")
        S.mod_unlocking = false
        return true
    elseif kind == "key_item" then
        S.received.key_item[val] = true  -- BCS_SoulSubsystem lives on the GameInstance, so this works from the menu too
        if battle_busy() then return nil, "battle" end
        S.mod_unlocking = true
        local ok = call_typed(call, "GrantKeyItem", val, "BCS_KeyItemDataAsset", "KeyItemID")
        S.mod_unlocking = false
        return ok
    elseif kind == "alcohol_max" then
        if battle_busy() then return nil, "battle" end
        -- PersistentAlcoholMaxBonus is the save-backed stat the game adds to the drinker's limit
        local inst = U.Owner("GetAlcoholMax", C.FUNCTION_PATHS)
        if inst then
            local ok, err = pcall(function()
                inst.PersistentAlcoholMaxBonus = (inst.PersistentAlcoholMaxBonus or 0) + (tonumber(val) or 1)
            end)
            if ok then return true end
            U.log("PersistentAlcoholMaxBonus failed (%s); falling back to AddAlcoholMax", tostring(err))
        end
        if not U.InGame() then return false end
        return (callp("AddAlcoholMax", tonumber(val) or 1))
    elseif kind == "trick_slot" then
        if battle_busy() then return nil, "battle" end
        local inst = U.Owner("GetInitialActiveTrickCountBonus", C.FUNCTION_PATHS)
        if not inst then return false end
        local ok, err = pcall(function()
            inst.InitialActiveTrickCountBonus = (inst.InitialActiveTrickCountBonus or 0) + (tonumber(val) or 1)
        end)
        if not ok then U.log("trick_slot failed: %s", tostring(err)) end
        return ok
    elseif kind == "coins" then
        if battle_busy() then return nil, "battle" end
        return (call("AddCoin", tonumber(val) or 0))
    elseif kind == "trap" then
        if not U.InGame() then return false end
        if val == "chaser" then
            return (callp("AddCurrentAlcohol", 2))
        elseif val == "hangover" then
            return (callp("AddAlcoholMax", -1))
        elseif val == "tax" then
            return (call("AddCoin", -10))
        end
        return true
    end
    U.log("unknown item kind %s", kind)
    return true
end

-- Re-grant key items the multiworld has given us (keys are lost on some level starts).
function G.resync_keys()
    if not U.InGame() or battle_busy() then return end
    for id in pairs(S.received.key_item) do
        local has = nil
        for _, v in ipairs({ tonumber(id), id }) do
            if v ~= nil and has == nil then
                local ok, r = call("HasKeyItem", v)
                if ok and type(r) == "boolean" then has = r end
            end
        end
        if has ~= true then
            S.mod_unlocking = true
            call_typed(call, "GrantKeyItem", id, "BCS_KeyItemDataAsset", "KeyItemID")
            S.mod_unlocking = false
        end
    end
end

-- The save finishes loading a few seconds after boot and can clobber early unlocks, so re-unlock
-- any received drink the game does not list (UnlockDrink is idempotent).
function G.resync_drinks()
    if not S.session or battle_busy() then return end
    local ok, arr = call("GetUnlockedDrinks")
    if not ok or arr == nil then return end
    local have = {}
    for id in (G.list_ids("GetUnlockedDrinks", "DrinkID")):gmatch("[^,]+") do have[id] = true end
    local fixed = false
    for id in pairs(S.received.drink) do
        if not have[id] then
            local asset = U.FindAsset("BCS_DrinkDataAsset", "DrinkID", id)
            if asset then
                U.log("resync: re-unlocking drink %s", id)
                S.mod_unlocking = true
                call("UnlockDrink", asset)
                S.mod_unlocking = false
                fixed = true
            end
        end
    end
    if fixed then U.log("resync: GetUnlockedDrinks now = %s", G.list_ids("GetUnlockedDrinks", "DrinkID")) end
end

-- Incoming death link: push the player to their alcohol limit during a battle.
function G.apply_death(source)
    if not U.InGame() then return false end
    U.log("death link from %s", tostring(source))
    local ok = callp("AddCurrentAlcohol", 99)
    if not ok then ok = callp("MultiplyAlcohol", 99) end
    return ok
end

local SAFE_PROPERTY_TYPES = { IntProperty = true, Int64Property = true, ByteProperty = true, FloatProperty = true,
    DoubleProperty = true, BoolProperty = true, StrProperty = true, NameProperty = true, TextProperty = true,
    EnumProperty = true, UInt32Property = true, Int16Property = true, Int8Property = true }

-- SELF_TEST: read-only gate check (IsDrinkUnlocked / IsSkillItemUnlocked for every asset) plus one
-- idempotent round trip: re-unlock an already received drink so the vanilla hook sends a check.
function G.self_test()
    U.log("self-test: gates")
    for _, spec in ipairs({ { "BCS_DrinkDataAsset", "DrinkID", "IsDrinkUnlocked", S.received.drink },
                            { "BCS_SkillItemDataAsset", "SkillItemID", "IsSkillItemUnlocked", S.received.trick } }) do
        local cls, field, fn, received = spec[1], spec[2], spec[3], spec[4]
        local ok, objs = pcall(FindAllOf, cls)
        if ok and objs then
            local seen = {}
            for _, o in ipairs(objs) do
                local okid, id = pcall(function() return o[field] end)
                id = okid and U.tostr(id) or "?"
                if not seen[id] and not o:GetFullName():find("Transient") then
                    seen[id] = true
                    local okc, res = call(fn, o)
                    U.log("self-test %s(%s) = %s (received=%s)", fn, id, tostring(res), tostring(received[id] == true))
                end
            end
        end
    end
    U.log("self-test GetUnlockedDrinks = %s", G.list_ids("GetUnlockedDrinks", "DrinkID"))
    U.log("self-test GetUnlockedSkillItems = %s", G.list_ids("GetUnlockedSkillItems", "SkillItemID"))
    local first
    for id in pairs(S.received.drink) do first = id break end
    if first then
        U.log("self-test: round trip via UnlockDrink(%s) with the mod flag off", first)
        local asset = U.FindAsset("BCS_DrinkDataAsset", "DrinkID", first)
        if asset then call("UnlockDrink", asset) end
        U.log("self-test GetUnlockedDrinks after = %s", G.list_ids("GetUnlockedDrinks", "DrinkID"))
    end
end

-- Remember what the game itself reports unlocked, so the gates can tell a fresh vanilla unlock
-- (reveal running: leave the gate open) from one that was there all along (gate it).
function G.seed_vanilla()
    for _, spec in ipairs({ { "drink", "GetUnlockedDrinks", "DrinkID" }, { "trick", "GetUnlockedSkillItems", "SkillItemID" } }) do
        for _, id in ipairs(G.unlocked_ids(spec[2], spec[3]) or {}) do S.vanilla_seen[spec[1]][id] = true end
    end
    S.vanilla_seeded = true
end

-- Ids of the objects in an array-returning getter as a table (nil when the call fails).
function G.unlocked_ids(fn, field)
    local ok, arr = call(fn)
    if not ok or arr == nil then return nil end
    local ids = {}
    local function add(o)
        if o == nil then return end
        local okf, v = pcall(function() return o[field] end)
        ids[#ids + 1] = okf and U.tostr(v) or U.tostr(o)
    end
    pcall(function() arr:ForEach(function(_, el) add(U.pget(el)) end) end)
    if #ids == 0 then
        pcall(function() for i = 1, #arr do add(U.pget(arr[i])) end end)
    end
    return ids
end

-- Ids of the objects in an array-returning getter, as "a,b,c" (best effort over UE4SS TArray APIs).
function G.list_ids(fn, field)
    local ok, arr = call(fn)
    if not ok or arr == nil then return "(call failed)" end
    local ids = {}
    local function add(o)
        if o == nil then return end
        local okf, v = pcall(function() return o[field] end)
        ids[#ids + 1] = okf and U.tostr(v) or U.tostr(o)
    end
    pcall(function() arr:ForEach(function(_, el) add(U.pget(el)) end) end)
    if #ids == 0 then
        pcall(function() for i = 1, #arr do add(U.pget(arr[i])) end end)
    end
    if #ids == 0 then return "(empty or unreadable: " .. tostring(arr) .. ")" end
    return table.concat(ids, ",")
end

-- F7: dump reflected functions and data assets so guessed ids can be corrected.
function G.dump_discovery(B)
    local lines = { "# DrunkenGoddessRefluxAP discovery dump " .. os.date() }
    lines[#lines + 1] = "## Functions resolved by name (FindObject)"
    for _, fname in ipairs(C.DISCOVERY_FUNCTIONS or {}) do
        U.trace("discovery function %s", fname)
        local path = U.FunctionPath(fname, C.FUNCTION_PATHS)
        lines[#lines + 1] = string.format("%-40s %s %s", fname, path or "(not found)",
            path and U.SignatureString(fname, C.FUNCTION_PATHS) or "")
    end
    local assetClasses = { "BCS_DrinkDataAsset", "DrinkDataAsset", "BCS_SkillItemDataAsset", "SkillItemDataAsset",
                           "BCS_SoulDataAsset", "SoulDataAsset", "BCS_KeyItemDataAsset", "KeyItemDataAsset",
                           "BCS_GameLevelDataAsset", "BCS_DrinkerDataAsset" }
    local fields = { "DrinkID", "DrinkName", "SkillItemID", "ItemName", "SoulID", "SoulName", "KeyItemID", "KeyItemName" }
    for _, cls in ipairs(assetClasses) do
        U.trace("discovery class %s", cls)
        local ok2, objs = pcall(FindAllOf, cls)
        if ok2 and objs then
            lines[#lines + 1] = "## " .. cls
            local first = objs[1]
            if first and first:IsValid() then
                lines[#lines + 1] = "# properties of " .. first:GetFullName()
                U.trace("discovery %s: ForEachProperty", cls)
                pcall(function()
                    first:GetClass():ForEachProperty(function(prop)
                        local pname = prop:GetFName():ToString()
                        local ptype = prop:GetClass():GetFName():ToString()
                        U.trace("discovery %s: prop %s (%s)", cls, pname, ptype)
                        local shown = "(not read)"
                        if SAFE_PROPERTY_TYPES[ptype] then
                            local okv, v = pcall(function() return first[pname] end)
                            shown = okv and U.tostr(v) or "?"
                        end
                        lines[#lines + 1] = string.format("#   %s (%s) = %s", pname, ptype, shown)
                    end)
                end)
            end
            for _, o in ipairs(objs) do
                if o:IsValid() then
                    local parts = { o:GetFullName() }
                    for _, f in ipairs(fields) do
                        local ok3, v = pcall(function() return o[f] end)
                        if ok3 and v ~= nil then parts[#parts + 1] = f .. "=" .. U.tostr(v) end
                    end
                    lines[#lines + 1] = table.concat(parts, "  ")
                end
            end
        end
    end
    -- live subsystem instances: property names/values (safe types only)
    for _, cls in ipairs({ "BCS_PlayerProgressSubsystem", "BCS_SoulSubsystem", "BCS_MainGameSubsystem",
                           "BCS_SearchModeSubsystem", "BCS_DrinkerStatusComponent" }) do
        U.trace("discovery instance %s", cls)
        local oki, inst = pcall(FindFirstOf, cls)
        if oki and inst and inst:IsValid() then
            lines[#lines + 1] = "## instance " .. inst:GetFullName()
            pcall(function()
                inst:GetClass():ForEachProperty(function(prop)
                    local pname = prop:GetFName():ToString()
                    local ptype = prop:GetClass():GetFName():ToString()
                    local shown = "(not read)"
                    if SAFE_PROPERTY_TYPES[ptype] then
                        local okv, v = pcall(function() return inst[pname] end)
                        shown = okv and U.tostr(v) or "?"
                    end
                    lines[#lines + 1] = string.format("#   %s (%s) = %s", pname, ptype, shown)
                end)
            end)
        else
            lines[#lines + 1] = "## instance " .. cls .. ": none"
        end
    end
    B.write_file("discovery.txt", table.concat(lines, "\n") .. "\n")
    U.log("wrote %s", B.path("discovery.txt"))
end

return G
