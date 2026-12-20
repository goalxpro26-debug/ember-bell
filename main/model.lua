-- Ember Bell: pure game model (no GUI, no SDK). Mirrors
-- tools/gen_levels.py exactly: same actions, same solver objective,
-- same score formula, so the autoplay bot finishes every level at
-- the generator's bot_score / bot_finish.
--
-- You carry one ember across a tidal lagoon to the bell islet, the
-- one place the signal fire can burn. Tap an adjacent sand cell to
-- step, an adjacent gap to build a bamboo plank bridge, WAIT for
-- the tide bell to flip which low sands are open. Every action
-- burns 1 ember; braziers refill it, resin pots add 6. Ember out
-- away from a brazier, or dusk (turn > deadline), loses.
local M = {}

M.RESIN_FUEL = 6
local DIRS = { { 1, 0 }, { 0, -1 }, { 0, 1 }, { -1, 0 } } -- E N S W

local function bit(mask, i)
  return math.floor(mask / (2 ^ i)) % 2 == 1
end

local function bit_count(mask)
  local n = 0
  while mask > 0 do
    if mask % 2 == 1 then n = n + 1 end
    mask = math.floor(mask / 2)
  end
  return n
end

function M.tide_at(def, turn)
  return math.floor(turn / def.tide_every) % 2
end

function M.new(def)
  local m = {
    def = def, phase = "play", turn = 0, fuel = def.fuel,
    planks_left = def.planks, planks_used = 0, resin_n = 0,
    resin_mask = 0, plank_mask = 0, waits = 0, undos = 0,
    refusals = 0, over = false, won = false, stars = 0,
    result = nil, events = {}, bot_timer = 0, bot_plan = nil,
    bot_failed = false, last_action = nil, _history = {},
    cols = #def.rows[1], rows_n = #def.rows,
    resin_at = {}, gap_at = {}, resin_total = 0,
  }
  for y, row in ipairs(def.rows) do
    for x = 1, #row do
      local ch = row:sub(x, x)
      if ch == "S" then m.x, m.y = x - 1, y - 1
      elseif ch == "G" then m.goal_x, m.goal_y = x - 1, y - 1
      elseif ch == "r" then
        m.resin_at[(x - 1) .. "," .. (y - 1)] = m.resin_total
        m.resin_total = m.resin_total + 1
      elseif ch == "=" then
        local n = 0
        for _ in pairs(m.gap_at) do n = n + 1 end
        m.gap_at[(x - 1) .. "," .. (y - 1)] = n
      end
    end
  end
  return m
end

function M.cell(m, x, y)
  if x < 0 or y < 0 or x >= m.cols or y >= m.rows_n then return nil end
  return m.def.rows[y + 1]:sub(x + 1, x + 1)
end

-- Walkable destination at arrival turn, given a plank mask.
local function open_at(m, x, y, turn, plank_mask)
  local ch = M.cell(m, x, y)
  if not ch or ch == "#" or ch == "~" then return false end
  if ch == "=" then
    return bit(plank_mask, m.gap_at[x .. "," .. y])
  end
  if ch == "a" then return M.tide_at(m.def, turn) == 0 end
  if ch == "b" then return M.tide_at(m.def, turn) == 1 end
  return true
end

function M.is_open_next(m, x, y)
  return open_at(m, x, y, m.turn + 1, m.plank_mask)
end

local function emit(m, ev)
  m.events[#m.events + 1] = ev
end

local function mission_ok(m, turns, resin_n, fuel, used, waits)
  local kind, value = m.def.mission.kind, m.def.mission.value
  if kind == "spare" then return m.def.deadline - turns >= value
  elseif kind == "resin" then return resin_n >= value
  elseif kind == "fuel" then return fuel >= value
  elseif kind == "nowait" then return waits == 0
  elseif kind == "noundo" then return m.undos == 0
  elseif kind == "planks" then return used <= value end
  return true
end

local function compute_score(m)
  local s = 1000 + (m.def.deadline - m.turn) * 30 + m.resin_n * 120
    + m.fuel * 15 - m.planks_used * 20 - m.waits * 5
    - m.refusals * 25 - m.undos * 15
  return math.max(100, s)
end

local function finish(m, won, reason)
  m.over = true
  m.won = won
  m.phase = won and "won" or "lost"
  local score = won and compute_score(m) or 0
  local mok = won and mission_ok(m, m.turn, m.resin_n, m.fuel,
    m.planks_used, m.waits)
  m.result = {
    score = score, mission_ok = mok, finish = m.turn,
    reason = reason,
  }
  if won then
    local bot = m.def.bot_score
    if bot > 0 and score >= bot then m.stars = 3
    elseif bot > 0 and score >= bot - 180 then m.stars = 2
    elseif bot <= 0 then m.stars = mok and 3 or 2
    else m.stars = 1 end
    emit(m, "win")
  else
    m.stars = 0
    emit(m, "lose")
  end
end

local function snapshot(m)
  return {
    x = m.x, y = m.y, turn = m.turn, fuel = m.fuel,
    planks_left = m.planks_left, planks_used = m.planks_used,
    resin_n = m.resin_n, resin_mask = m.resin_mask,
    plank_mask = m.plank_mask, waits = m.waits,
  }
end

-- Apply one action: kind move/build/wait, target cell for move/build.
-- Caller has already validated legality. Returns true.
local function apply(m, kind, tx, ty)
  m._history[#m._history + 1] = snapshot(m)
  local tide_before = M.tide_at(m.def, m.turn)
  m.turn = m.turn + 1
  m.fuel = m.fuel - 1
  m.last_action = { kind = kind, x = tx, y = ty }
  if kind == "wait" then
    m.waits = m.waits + 1
    local ch = M.cell(m, m.x, m.y)
    if ch == "S" or ch == "B" then m.fuel = m.def.fuel end
    emit(m, "wait")
  elseif kind == "build" then
    local gi = m.gap_at[tx .. "," .. ty]
    m.plank_mask = m.plank_mask + 2 ^ gi
    m.planks_left = m.planks_left - 1
    m.planks_used = m.planks_used + 1
    local ch = M.cell(m, m.x, m.y)
    if ch == "S" or ch == "B" then m.fuel = m.def.fuel end
    emit(m, "build")
  else -- move
    m.x, m.y = tx, ty
    local ch = M.cell(m, tx, ty)
    if ch == "S" or ch == "B" then
      if m.fuel < m.def.fuel then emit(m, "refuel") end
      m.fuel = m.def.fuel
    elseif ch == "r" then
      local ri = m.resin_at[tx .. "," .. ty]
      if not bit(m.resin_mask, ri) then
        m.resin_mask = m.resin_mask + 2 ^ ri
        m.resin_n = m.resin_n + 1
        m.fuel = m.fuel + M.RESIN_FUEL
        emit(m, "resin")
      end
      emit(m, "move")
    else
      emit(m, "move")
    end
  end
  if M.tide_at(m.def, m.turn) ~= tide_before then emit(m, "tide") end
  m.bot_plan = nil
  m.bot_failed = false
  if m.x == m.goal_x and m.y == m.goal_y and kind == "move" then
    if m.fuel >= 0 and m.turn <= m.def.deadline then
      finish(m, true, "bell")
    elseif m.turn > m.def.deadline then
      finish(m, false, "dusk")
    else
      finish(m, false, "ember")
    end
  elseif m.turn > m.def.deadline then
    finish(m, false, "dusk")
  else
    local ch = M.cell(m, m.x, m.y)
    if ch ~= "S" and ch ~= "B" and m.fuel <= 0 then
      finish(m, false, "ember")
    end
  end
  return true
end

local function refuse(m, reason)
  m.refusals = m.refusals + 1
  emit(m, "refuse_" .. reason)
  return false, reason
end

-- Tap a cell: step onto it, or build a plank on an adjacent gap.
function M.tap(m, tx, ty)
  if m.over then return false, "over" end
  local dist = math.abs(tx - m.x) + math.abs(ty - m.y)
  if dist == 0 then return refuse(m, "own") end
  if dist > 1 then return refuse(m, "far") end
  local ch = M.cell(m, tx, ty)
  if not ch then return refuse(m, "far") end
  if ch == "#" then return refuse(m, "reef") end
  if ch == "~" then return refuse(m, "deep") end
  if ch == "=" and not bit(m.plank_mask, m.gap_at[tx .. "," .. ty]) then
    if m.planks_left <= 0 then return refuse(m, "noplank") end
    return apply(m, "build", tx, ty)
  end
  if (ch == "a" or ch == "b")
      and not open_at(m, tx, ty, m.turn + 1, m.plank_mask) then
    return refuse(m, "flooded")
  end
  return apply(m, "move", tx, ty)
end

function M.wait_turn(m)
  if m.over then return false end
  return apply(m, "wait", m.x, m.y)
end

function M.undo(m)
  if m.over or #m._history == 0 then return false end
  local s = m._history[#m._history]
  m._history[#m._history] = nil
  m.x, m.y, m.turn, m.fuel = s.x, s.y, s.turn, s.fuel
  m.planks_left, m.planks_used = s.planks_left, s.planks_used
  m.resin_n, m.resin_mask = s.resin_n, s.resin_mask
  m.plank_mask, m.waits = s.plank_mask, s.waits
  m.undos = m.undos + 1
  m.bot_plan = nil
  m.bot_failed = false
  emit(m, "undo")
  return true
end

-- BFS solver from the live state. Objective identical to
-- tools/gen_levels.py. Returns a plan (list of actions) or nil.
function M.solve(m)
  local def = m.def
  local kind, value = def.mission.kind, def.mission.value
  -- If the mission is already irreversibly missed, solve for the win.
  if (kind == "nowait" and m.waits > 0)
      or (kind == "noundo" and m.undos > 0)
      or (kind == "spare" and def.deadline - m.turn < value)
      or (kind == "planks" and m.planks_used > value) then
    kind = "none"
  end
  local has_tide = false
  for _, row in ipairs(def.rows) do
    if row:find("[ab]") then has_tide = true break end
  end
  local period = has_tide and (2 * def.tide_every) or 1
  local function goal_ok(turn, resin_n, fuel, used, waits)
    if kind == "spare" then return def.deadline - turn >= value
    elseif kind == "resin" then return resin_n >= value
    elseif kind == "fuel" then return fuel >= value
    elseif kind == "nowait" then return waits == 0
    elseif kind == "planks" then return used <= value end
    return true
  end
  local init = {
    x = m.x, y = m.y, fuel = m.fuel, rmask = m.resin_mask,
    pmask = m.plank_mask, waits = m.waits, parent = nil, action = nil,
  }
  local function key(st, turn)
    return st.x .. "," .. st.y .. "," .. st.fuel .. "," .. st.rmask
      .. "," .. st.pmask .. "," .. (st.waits > 0 and 1 or 0)
      .. "," .. (turn % period)
  end
  local seen = { [key(init, m.turn)] = true }
  local frontier = { init }
  for turn = m.turn, def.deadline do
    local goals = {}
    if turn > m.turn or (m.x == m.goal_x and m.y == m.goal_y) then
      for _, st in ipairs(frontier) do
        if st.x == m.goal_x and st.y == m.goal_y then
          local rn, used = bit_count(st.rmask), bit_count(st.pmask)
          if goal_ok(turn, rn, st.fuel, used, st.waits) then
            goals[#goals + 1] = st
          end
        end
      end
    end
    if #goals > 0 then
      local best = goals[1]
      for i = 2, #goals do
        local a, b = goals[i], best
        local ra, rb = bit_count(a.rmask), bit_count(b.rmask)
        local ua, ub = bit_count(a.pmask), bit_count(b.pmask)
        if ra > rb or (ra == rb and (a.fuel > b.fuel
            or (a.fuel == b.fuel and (ua < ub
            or (ua == ub and a.waits < b.waits))))) then
          best = a
        end
      end
      local plan, st = {}, best
      while st.action do
        table.insert(plan, 1, st.action)
        st = st.parent
      end
      return plan
    end
    if turn == def.deadline then break end
    local nxt, nxt_by_key = {}, {}
    local function offer(st)
      local k = key(st, turn + 1)
      if seen[k] then return end
      local prev = nxt_by_key[k]
      -- Same state key in this layer: keep fewest waits. The key
      -- already encodes waited-or-not, matching the generator.
      local skey = st.x .. "," .. st.y .. "," .. st.fuel .. ","
        .. st.rmask .. "," .. st.pmask .. ","
        .. (st.waits > 0 and 1 or 0)
      prev = nxt_by_key[skey]
      if prev then
        if prev.waits <= st.waits then return end
        prev.dead = true
      end
      nxt_by_key[skey] = st
      nxt[#nxt + 1] = st
    end
    for _, st in ipairs(frontier) do
      local actions = {}
      for _, d in ipairs(DIRS) do
        actions[#actions + 1] = { "move", st.x + d[1], st.y + d[2] }
      end
      for _, d in ipairs(DIRS) do
        actions[#actions + 1] = { "build", st.x + d[1], st.y + d[2] }
      end
      actions[#actions + 1] = { "wait", st.x, st.y }
      for _, a in ipairs(actions) do
        local akind, nx, ny = a[1], a[2], a[3]
        local nturn = turn + 1
        local nfuel, nrmask, npmask, nwaits =
          st.fuel - 1, st.rmask, st.pmask, st.waits
        local ok = true
        if akind == "wait" then
          nwaits = st.waits + 1
          local ch = M.cell(m, st.x, st.y)
          if ch == "S" or ch == "B" then nfuel = def.fuel end
        elseif akind == "build" then
          local ch = M.cell(m, nx, ny)
          if ch ~= "=" then ok = false
          else
            local gi = m.gap_at[nx .. "," .. ny]
            if bit(st.pmask, gi)
                or bit_count(st.pmask) >= def.planks then
              ok = false
            else
              npmask = st.pmask + 2 ^ gi
              nx, ny = st.x, st.y
              local ch2 = M.cell(m, st.x, st.y)
              if ch2 == "S" or ch2 == "B" then nfuel = def.fuel end
            end
          end
        else
          if not open_at(m, nx, ny, nturn, st.pmask) then
            ok = false
          else
            local ch = M.cell(m, nx, ny)
            if ch == "S" or ch == "B" then
              nfuel = def.fuel
            elseif ch == "r" then
              local ri = m.resin_at[nx .. "," .. ny]
              if not bit(st.rmask, ri) then
                nrmask = st.rmask + 2 ^ ri
                nfuel = nfuel + M.RESIN_FUEL
              end
            end
          end
        end
        if ok then
          if nx == m.goal_x and ny == m.goal_y then
            if nfuel < 0 then ok = false end
          else
            local ch = M.cell(m, nx, ny)
            if ch ~= "S" and ch ~= "B" and nfuel <= 0 then ok = false end
          end
        end
        if ok then
          offer({
            x = nx, y = ny, fuel = nfuel, rmask = nrmask,
            pmask = npmask, waits = nwaits, parent = st,
            action = { kind = akind, x = a[2], y = a[3] },
          })
        end
      end
    end
    local live = {}
    for _, st in ipairs(nxt) do
      if not st.dead then
        live[#live + 1] = st
        seen[key(st, turn + 1)] = true
      end
    end
    frontier = live
    if #frontier == 0 then break end
  end
  return nil
end

-- Autoplay bot: execute the solver plan one action at a time. If the
-- player made the level impossible, undo until a plan exists again.
function M.update(m, dt, autoplay)
  if not autoplay or m.over then
    m.bot_timer = 0
    return
  end
  m.bot_timer = m.bot_timer + (dt or 0)
  while m.bot_timer >= 0.38 and not m.over do
    m.bot_timer = m.bot_timer - 0.38
    if not m.bot_plan then
      if m.bot_failed then break end
      m.bot_plan = M.solve(m)
      if not m.bot_plan then
        if #m._history > 0 then
          M.undo(m)
          m.bot_plan = M.solve(m)
        end
        if not m.bot_plan then
          m.bot_failed = true
          break
        end
      end
    end
    local a = m.bot_plan[1]
    if not a then
      m.bot_plan = nil
      break
    end
    -- apply() clears bot_plan; keep the rest of the plan.
    local rest = {}
    for i = 2, #m.bot_plan do rest[#rest + 1] = m.bot_plan[i] end
    if a.kind == "wait" then
      apply(m, "wait", m.x, m.y)
    elseif a.kind == "build" then
      apply(m, "build", a.x, a.y)
    else
      apply(m, "move", a.x, a.y)
    end
    m.bot_plan = (#rest > 0) and rest or nil
    if m.over then break end
  end
end

return M
