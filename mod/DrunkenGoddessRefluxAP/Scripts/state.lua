-- Shared mutable state between hooks, grants and the main loop.
local S = {
    session = nil,          -- "<seed>_<slot>" from session.txt; nil until the bridge client connects
    options = {},           -- parsed session.txt
    gate_tricks = true,
    gate_drinks = true,
    shuffle_key_items = true,
    death_link = false,
    received = { trick = {}, drink = {}, key_item = {} },   -- id string -> true
    applied_index = 0,
    mod_unlocking = false,  -- true while the mod itself calls UnlockDrink / GrantKeyItem
    last_event = {},        -- key -> os.time() for de-duplication
    hooks_done = {},        -- hook name -> true
    hook_attempts = 0,
    pending_deaths = 0,
    stats = { checks = 0, items = 0 },
    retries = {},           -- item index -> failed apply attempts
    -- freeze protection
    grace = { drink = {}, trick = {} },        -- id -> os.time() until which its gate stays open (vanilla reveal running)
    vanilla_seen = { drink = {}, trick = {} }, -- ids the game itself reports unlocked, seeded once the save has loaded
    vanilla_seeded = false,
    pending_key_removal = {},                  -- key id -> true: vanilla key to take back once no battle is running
    deferred_logged = false,
}

function S.reset_for_session(session)
    S.session = session
    S.received = { trick = {}, drink = {}, key_item = {} }
    S.applied_index = 0
    S.last_event = {}
    S.retries = {}
    S.grace = { drink = {}, trick = {} }
    S.vanilla_seen = { drink = {}, trick = {} }
    S.vanilla_seeded = false
    S.pending_key_removal = {}
    S.deferred_logged = false
end

function S.mark_received(key)
    local kind, val = key:match("^([%w_]+):(.+)$")
    if kind and S.received[kind] then S.received[kind][val] = true end
end

return S
