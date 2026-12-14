-- keyboard-rgb: publishes wanted level and health for rgb_helper.py.
-- Install: copy into the runner's scripts/ folder (next to vodka.exe).
-- VISE scripts cannot reach iCUE, so the state goes out through vise.storage
-- (scripts/.data/keyboard-rgb.json) and the helper reads it from there.

local SAMPLE_SECONDS = 0.1
local HEARTBEAT_SECONDS = 1.0 -- rewrite even if unchanged, so the helper knows we're alive

local seq = 0
local last_sample = 0
local last_write = 0
local last_body = ""
local announced = false

local function call_number(name: string, signature: string, ...: any): number
    local ok, value = pcall(vise.native.call, name, signature, ...)
    if ok and type(value) == "number" then
        return value
    end
    return -1 -- unknown
end

vise.on_tick(function(_dt: number)
    local now = vise.time.clock()
    if now - last_sample < SAMPLE_SECONDS then
        return
    end
    last_sample = now

    if not vise.native.available() then
        return
    end

    local wanted, health, max_health = -1, -1, -1
    local ok, ped = pcall(vise.native.call, "PLAYER::PLAYER_PED_ID", "->h")
    if ok and vise.native.handle_valid(ped) then
        wanted = call_number("PLAYER::GET_PLAYER_WANTED_LEVEL", "h->i32", ped)
        health = call_number("ENTITY::GET_ENTITY_HEALTH", "h->i32", ped)
        max_health = call_number("ENTITY::GET_ENTITY_MAX_HEALTH", "h,b->i32", ped, false)
    end

    local body = string.format("%d|%d|%d", wanted, health, max_health)
    if body == last_body and now - last_write < HEARTBEAT_SECONDS then
        return
    end

    seq += 1
    local saved, err = pcall(vise.storage.set, "state", string.format("RGB1|%d|%s|END", seq, body))
    last_body = body
    last_write = now

    if not announced then
        announced = true
        if saved then
            vise.log("keyboard-rgb: publishing, first sample wanted|health|max = " .. body)
        else
            vise.log("keyboard-rgb: storage write failed: " .. tostring(err))
        end
    end
end)

vise.log("keyboard-rgb: loaded")
