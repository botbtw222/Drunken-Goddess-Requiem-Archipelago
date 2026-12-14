local U = {}

function U.log(fmt, ...)
    local ok, msg = pcall(string.format, fmt, ...)
    print("[DGR-AP] " .. (ok and msg or tostring(fmt)) .. "\n")
end

-- Crash tracing: each line is written and closed at once, so the last line survives a game crash.
U.trace_path = nil
function U.trace(fmt, ...)
    if not U.trace_path then return end
    local ok, msg = pcall(string.format, fmt, ...)
    local f = io.open(U.trace_path, "a")
    if f then f:write(os.date("%H:%M:%S "), ok and msg or tostring(fmt), "\n") f:close() end
end

-- Best-effort conversion of any hook/return value (number, string, FName, struct, UObject) to a string.
local ID_FIELDS = { "SkillItemID", "DrinkID", "SoulID", "KeyItemID", "EndingID", "ID", "Id", "Value", "Name" }
function U.tostr(v, depth)
    depth = depth or 0
    local t = type(v)
    if t == "number" then
        if v == math.floor(v) then return string.format("%d", v) end
        return tostring(v)
    elseif t == "string" or t == "boolean" or t == "nil" then
        return tostring(v)
    elseif (t == "userdata" or t == "table") and depth < 3 then
        U.trace("tostr userdata depth %d", depth)
        -- UObject? (GetClass is a UE4SS built-in, so it never touches reflected properties)
        local isObj, cls = pcall(function() return v:GetClass() end)
        if isObj and cls then
            local names = {}
            pcall(function()
                cls:ForEachProperty(function(prop) names[prop:GetFName():ToString()] = true end)
            end)
            for _, f in ipairs(ID_FIELDS) do
                if names[f] then
                    U.trace("tostr field %s", f)
                    local ok2, x = pcall(function() return v[f] end)
                    if ok2 and x ~= nil and x ~= v then
                        local s2 = U.tostr(x, depth + 1)
                        if s2 ~= "" and s2 ~= "nil" then return s2 end
                    end
                end
            end
            local ok3, s3 = pcall(function() return v:GetFullName() end)
            if ok3 and type(s3) == "string" then return s3 end
            return tostring(v)
        end
        -- FName / FText / FString wrappers
        local ok, s = pcall(function() return v:ToString() end)
        if ok and type(s) == "string" and s ~= "" then return s end
    end
    return tostring(v)
end

-- Unwrap a RemoteUnrealParam (hook argument) into a plain value.
function U.pget(p)
    local ok, v = pcall(function() return p:get() end)
    if ok then return v end
    return p
end

function U.digits(s)
    s = U.tostr(s)
    local d = s:match("(%d+)%D*$")
    return d and tonumber(d) or nil
end

-- ---------------------------------------------------------------- reflection helpers
local fnCache = {}
function U.FindFunction(name, cfgPaths)
    if fnCache[name] ~= nil then return fnCache[name] or nil end
    local fn
    if cfgPaths and cfgPaths[name] then
        local ok, obj = pcall(StaticFindObject, cfgPaths[name])
        if ok and obj and obj:IsValid() then fn = obj end
    end
    if not fn then
        local ok, obj = pcall(FindObject, "Function", name)
        if ok and obj and obj:IsValid() then fn = obj end
    end
    fnCache[name] = fn or false
    return fn
end

-- Reflected parameter list of a function: { {name=, type=, ret=bool}, ... } (nil when unknown)
local sigCache = {}
local CPF_ReturnParm = 0x400
function U.Signature(name, cfgPaths)
    if sigCache[name] ~= nil then return sigCache[name] or nil end
    local fn = U.FindFunction(name, cfgPaths)
    if not fn then return nil end
    local params = {}
    U.trace("Signature %s: ForEachProperty", name)
    local ok = pcall(function()
        fn:ForEachProperty(function(prop)
            U.trace("Signature %s: prop", name)
            local pname = prop:GetFName():ToString()
            U.trace("Signature %s: prop %s GetClass", name, pname)
            local ptype = prop:GetClass():GetFName():ToString()
            U.trace("Signature %s: prop %s type %s flags", name, pname, ptype)
            local isRet = false
            pcall(function() isRet = prop:HasAnyPropertyFlags(CPF_ReturnParm) end)
            if not isRet and pname == "ReturnValue" then isRet = true end
            params[#params + 1] = { name = pname, type = ptype, ret = isRet }
        end)
    end)
    sigCache[name] = ok and params or false
    return ok and params or nil
end

function U.SignatureString(name, cfgPaths)
    local sig = U.Signature(name, cfgPaths)
    if not sig then return "(signature unknown)" end
    local ins, ret = {}, "void"
    for _, p in ipairs(sig) do
        if p.ret then ret = p.type else ins[#ins + 1] = p.name .. ":" .. p.type end
    end
    return "(" .. table.concat(ins, ", ") .. ") -> " .. ret
end

-- First data asset of `cls` whose `field` stringifies to `val`.
function U.FindAsset(cls, field, val)
    local ok, objs = pcall(FindAllOf, cls)
    if not ok or not objs then return nil end
    for _, o in ipairs(objs) do
        local okv, v = pcall(function() return o[field] end)
        if okv and v ~= nil and U.tostr(v) == U.tostr(val) then return o end
    end
    return nil
end

-- Encode `val` for the first input parameter of `name`, using its reflected type.
-- Returns the encoded value and a short description, or nil when the type is unknown.
function U.TypedArg(name, cfgPaths, val, assetClass, idField)
    local sig = U.Signature(name, cfgPaths)
    if not sig then return nil, "no signature" end
    local p
    for _, q in ipairs(sig) do if not q.ret then p = q break end end
    if not p then return nil, "no input params" end
    local t = p.type
    if t == "IntProperty" or t == "Int64Property" or t == "ByteProperty" or t == "UInt32Property"
        or t == "Int16Property" or t == "Int8Property" or t == "FloatProperty" or t == "DoubleProperty" then
        return tonumber(val), t
    elseif t == "NameProperty" then
        local ok, fn = pcall(FName, tostring(val))
        return ok and fn or nil, t
    elseif t == "StrProperty" then
        return tostring(val), t
    elseif t == "TextProperty" then
        local ok, tx = pcall(FText, tostring(val))
        return ok and tx or nil, t
    elseif t == "ObjectProperty" or t == "ObjectPtrProperty" or t == "SoftObjectProperty" then
        if assetClass and idField then
            local o = U.FindAsset(assetClass, idField, val)
            return o, t .. (o and "" or " (asset not found)")
        end
        return nil, t
    elseif t == "EnumProperty" then
        return tonumber(val), t
    end
    return nil, t
end

-- "/Script/Bacchus.BCS_Foo:Bar" for a function found by short name
function U.FunctionPath(name, cfgPaths)
    if cfgPaths and cfgPaths[name] then return cfgPaths[name] end
    local fn = U.FindFunction(name, cfgPaths)
    if not fn then return nil end
    local full = fn:GetFullName()
    return (full:gsub("^Function ", ""))
end

function U.OwnerClassName(name, cfgPaths)
    local fn = U.FindFunction(name, cfgPaths)
    if not fn then return nil end
    U.trace("OwnerClassName %s: GetOuter", name)
    local ok, cls = pcall(function() return fn:GetOuter() end)
    if not ok or not cls or not cls:IsValid() then return nil end
    return cls:GetFName():ToString(), cls
end

-- First live instance of the class that declares `name` (falls back to the class default object).
function U.Owner(name, cfgPaths)
    local clsName, cls = U.OwnerClassName(name, cfgPaths)
    if not clsName then return nil end
    U.trace("Owner %s: FindFirstOf %s", name, tostring(clsName))
    local ok, inst = pcall(FindFirstOf, clsName)
    U.trace("Owner %s: FindFirstOf ok=%s", name, tostring(ok))
    if ok and inst and inst:IsValid() then return inst, clsName end
    U.trace("Owner %s: no instance, trying CDO", name)
    local ok2, cdo = pcall(function() return cls:GetCDO() end)
    if ok2 and cdo and cdo:IsValid() then return cdo, clsName end
    return nil, clsName
end

-- Call a reflected function by short name on whatever object declares it.
-- Returns ok, result|error.
function U.Call(name, cfgPaths, ...)
    local inst, clsName = U.Owner(name, cfgPaths)
    if not inst then
        U.log("Call %s: no instance (class %s)", name, tostring(clsName))
        return false, "no instance"
    end
    local args = table.pack(...)
    U.trace("Call %s%s on %s arg1=%s", name, U.SignatureString(name, cfgPaths), tostring(clsName), U.tostr(args[1]))
    local ok, res = pcall(function() return inst[name](inst, table.unpack(args, 1, args.n)) end)
    U.trace("Call %s returned ok=%s", name, tostring(ok))
    if not ok then
        U.log("Call %s on %s failed: %s", name, tostring(clsName), tostring(res))
        return false, res
    end
    return true, res
end

-- The component/object declaring `name` that belongs to the player (outer name contains "Player").
function U.PlayerOwner(name, cfgPaths)
    local clsName = U.OwnerClassName(name, cfgPaths)
    if not clsName then return nil end
    local ok, all = pcall(FindAllOf, clsName)
    if not ok or not all then return nil end
    local fallback
    for _, o in ipairs(all) do
        if o:IsValid() then
            fallback = fallback or o
            local ok2, outer = pcall(function() return o:GetOuter() end)
            local oname = (ok2 and outer and outer:IsValid()) and outer:GetFullName() or ""
            if oname:find("Player") then return o end
        end
    end
    return fallback
end

function U.CallOnPlayer(name, cfgPaths, ...)
    local inst = U.PlayerOwner(name, cfgPaths)
    if not inst then
        U.log("CallOnPlayer %s: no instance", name)
        return false, "no instance"
    end
    local args = table.pack(...)
    U.trace("CallOnPlayer %s%s arg1=%s", name, U.SignatureString(name, cfgPaths), U.tostr(args[1]))
    local ok, res = pcall(function() return inst[name](inst, table.unpack(args, 1, args.n)) end)
    U.trace("CallOnPlayer %s returned ok=%s", name, tostring(ok))
    if not ok then U.log("CallOnPlayer %s failed: %s", name, tostring(res)) end
    return ok, res
end

function U.InGame()
    local ok, p = pcall(FindFirstOf, "BCS_Drinker_Player")
    if ok and p and p:IsValid() then return true end
    local ok2, p2 = pcall(FindFirstOf, "BP_Drinker_Player_C")
    return ok2 and p2 ~= nil and p2:IsValid()
end

-- A battle (main game) is running: the main-game subsystem only exists inside one.
function U.InBattle()
    local ok, p = pcall(FindFirstOf, "BCS_MainGameSubsystem")
    return ok and p ~= nil and p:IsValid()
end

function U.now() return os.time() end

return U
