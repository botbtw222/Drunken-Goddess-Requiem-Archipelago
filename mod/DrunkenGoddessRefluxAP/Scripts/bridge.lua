-- File based IPC with the Archipelago bridge client (see apworld client.py for the protocol).
local U = require("util")
local B = {}

B.dir = (os.getenv("LOCALAPPDATA") or ".") .. "\\DrunkenGoddessRefluxAP"
function B.path(name) return B.dir .. "\\" .. name end
B.debug_reads = true

function B.ensure_dir()
    local f = io.open(B.path("mod_alive.txt"), "w")
    if f then f:write(tostring(os.time())) f:close() return true end
    os.execute('mkdir "' .. B.dir .. '" >nul 2>&1')
    f = io.open(B.path("mod_alive.txt"), "w")
    if f then f:write(tostring(os.time())) f:close() return true end
    U.log("cannot create bridge folder %s", B.dir)
    return false
end

local read_errors = {}
local function read_all(name)
    local f, err = io.open(B.path(name), "rb")
    if not f then
        if not read_errors[name] then
            read_errors[name] = true
            U.log("cannot open %s: %s", name, tostring(err))
        end
        return nil
    end
    read_errors[name] = nil
    local s = f:read("a")
    if s == nil then s = f:read("*a") end
    f:close()
    if B.debug_reads and name ~= "mod_alive.txt" then
        U.log("read %s: %d bytes", name, s and #s or -1)
        B.debug_reads = false
    end
    return s
end

-- session.txt -> table of key=value (nil when absent)
function B.read_session()
    local s = read_all("session.txt")
    if not s then return nil end
    local t = {}
    for line in s:gmatch("[^\r\n]+") do
        local k, v = line:match("^([%w_]+)=(.*)$")
        if k then t[k] = v end
    end
    return t.session and t or nil
end

-- items.txt -> session, { {index=, key=, name=, sender=}, ... }
function B.read_items()
    local s = read_all("items.txt")
    if not s then return nil, {} end
    local session
    local items = {}
    for line in s:gmatch("[^\r\n]+") do
        if not session then
            session = line
        else
            local idx, key, name, sender = line:match("^(%d+)|([^|]+)|([^|]*)|?(.*)$")
            if idx then items[#items + 1] = { index = tonumber(idx), key = key, name = name, sender = sender } end
        end
    end
    return session, items
end

function B.append_check(session, key)
    local f = io.open(B.path("checks.log"), "a")
    if not f then U.log("cannot write checks.log") return false end
    f:write(session .. "|" .. key .. "\n")
    f:close()
    return true
end

function B.read_applied(session)
    local s = read_all("applied_" .. session .. ".txt")
    return s and tonumber(s:match("%d+")) or 0
end

function B.write_applied(session, index)
    local f = io.open(B.path("applied_" .. session .. ".txt"), "w")
    if f then f:write(tostring(index)) f:close() end
end

-- returns a list of sources for pending death links and truncates the file
function B.consume_deathlinks()
    local s = read_all("deathlink.txt")
    if not s or s == "" then return {} end
    local out = {}
    for line in s:gmatch("[^\r\n]+") do
        local _, src = line:match("^([^|]*)|?(.*)$")
        out[#out + 1] = src ~= "" and src or "someone"
    end
    local f = io.open(B.path("deathlink.txt"), "w")
    if f then f:close() end
    return out
end

function B.write_status(text)
    local f = io.open(B.path("status.txt"), "w")
    if f then f:write(text) f:close() end
end

function B.write_file(name, text)
    local f = io.open(B.path(name), "w")
    if not f then return false end
    f:write(text)
    f:close()
    return true
end

return B
