#!/usr/bin/env python3
"""Ember Bell (Game 33) level generator + exact solver.

Deterministic core mirrored by main/model.lua (same actions, same
objective, same score formula), so the Lua autoplay bot (BFS in
model.lua) finishes every level at exactly bot_score / bot_finish.

Grid legend (rows top to bottom):
  # reef (impassable)   . sand (walkable)    ~ deep (impassable)
  = gap (build a bamboo plank here, then walk on it)
  S start jetty (brazier: refills ember)    G bell islet (goal)
  B brazier (refills ember)                 r resin pot (+6 fuel)
  a low sand, open when tide == 0           b low sand, open tide == 1
Tide flips every tide_every turns: tide(turn) = (turn // every) % 2.
Every action (move / build / wait) burns 1 fuel. Arriving at S or B
refills to fuel_max (fuel 0 there is fine). Fuel 0 anywhere else, or
turn > deadline, loses. Arriving at G with fuel >= 0 wins: the one
signal fire that can burn is on the bell islet, and the whole town
of boats comes home by it.

Solver objective (Python and Lua identical): among goal states that
satisfy the mission, fewest turns, then most resin, then most fuel
left, then fewest planks used, then fewest waits. Action order
E, N, S, W, build E/N/S/W, wait.
Score: 1000 + (deadline-turns)*30 + resin*120 + fuel*15
       - planks_used*20 - waits*5 - refusals*25 - undos*15, min 100.
Stars: 3 at bot_score, 2 at bot_score-180, else 1 for a win.

Proofs asserted here: all 12 levels bot-winnable with mission met;
the trivial cheapest strategy (shortest path ignoring fuel, tide and
mission, then executed for real) fails to win every level; endless
waves 1..36 winnable with mission met.
"""
import os
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESIN_FUEL = 6

# name, fuel, planks, tide_every, slack, mission(kind, value, text), rows
LEVELS = [
    ("First Ember", 8, 1, 4, 3, ("resin", 1, "Collect the resin pot"), [
        "....#....",
        "S...=...G",
        "#r..#....",
        "....#....",
        "....#....",
        "....#....",
    ]),
    ("Brazier Bay", 9, 1, 4, 3, ("spare", 2, "Finish with 2+ turns to spare"), [
        "....#.....",
        "S...=....G",
        "....#..#..",
        "....#B.#..",
        "....#.....",
        "....#.....",
    ]),
    ("Bell Tide", 12, 0, 3, 3, ("noundo", 0, "Finish with no undo"), [
        ".....#....",
        ".....#....",
        "S....a...G",
        ".....#....",
        ".....b....",
        ".....#....",
    ]),
    ("Two Gaps", 18, 1, 5, 3, ("spare", 2, "Finish with 2+ turns to spare"), [
        "...a...#...",
        "...#...#...",
        "...#...#...",
        "S..=...=..G",
        "...#...#...",
        "...#...#...",
        "...#...b...",
    ]),
    ("Resin Run", 10, 1, 4, 3, ("resin", 2, "Collect both resin pots"), [
        "..r..#.....",
        ".....#..#..",
        ".....#.....",
        "S....=....G",
        ".....#.....",
        "..#..#..r..",
        ".....#.....",
    ]),
    ("Turning Tide", 16, 0, 4, 3, ("spare", 2, "Finish with 2+ turns to spare"), [
        "...#...#...",
        "...a...b...",
        "...#...#...",
        "S..#...#..G",
        "...#...#...",
        "...b...a...",
        "...#...#...",
    ]),
    ("Warm Hands", 9, 2, 4, 3, ("fuel", 4, "Finish with 4+ ember left"), [
        "...#...#...",
        "...#...#...",
        "...#.B.#.r.",
        "S..=...=..G",
        "...#...#...",
        "...#...#...",
        "...#...#...",
    ]),
    ("Reef Maze", 12, 1, 4, 2, ("noundo", 0, "Finish with no undo"), [
        "....#..#...",
        ".r..#..#...",
        "....#......",
        "S...=...#.G",
        "....#...#..",
        "....#..r#..",
        "....#......",
    ]),
    ("South Water", 15, 1, 3, 3, ("spare", 2, "Finish with 2+ turns to spare"), [
        "...#...#...",
        "...#...a...",
        "...#...#...",
        "S..=...#..G",
        "...#...#...",
        "...#...b...",
        "...#...#...",
    ]),
    ("Twin Braziers", 7, 2, 4, 3, ("fuel", 2, "Finish with 2+ ember left"), [
        "...#...#...",
        "...#...#...",
        "...#.B.#...",
        "S..=...=..G",
        "...#...#...",
        "...#...#.B.",
        "...#...#...",
    ]),
    ("Resin Tide", 13, 1, 3, 3, ("resin", 2, "Collect both resin pots"), [
        "..r#...#...",
        "...#...a...",
        "...#...#...",
        "S..=...#..G",
        "...#...#...",
        "...#r..b...",
        "...#...#...",
    ]),
    ("Whole Town", 10, 1, 4, 2, ("resin", 2, "Collect both resin pots"), [
        "..r#...#...",
        "...#.B.a...",
        "...#...#...",
        "S..=...#..G",
        "...#...#...",
        "...#...b.r.",
        "...#...#...",
    ]),
]

DIRS = [(1, 0), (0, -1), (0, 1), (-1, 0)]  # E N S W (y down in rows)


def parse(rows):
    h, w = len(rows), len(rows[0])
    assert all(len(r) == w for r in rows), rows
    start = goal = None
    resin, gaps = [], []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "S":
                start = (x, y)
            elif ch == "G":
                goal = (x, y)
            elif ch == "r":
                resin.append((x, y))
            elif ch == "=":
                gaps.append((x, y))
    assert start and goal
    return w, h, start, goal, resin, gaps


def tide_at(turn, every):
    return (turn // every) % 2


def cell_open(rows, gaps, x, y, turn, every, plank_mask):
    """Walkable destination at arrival turn (plank_mask over gaps)."""
    if y < 0 or y >= len(rows) or x < 0 or x >= len(rows[0]):
        return False
    ch = rows[y][x]
    if ch in "#~":
        return False
    if ch == "=":
        return bool(plank_mask >> gaps.index((x, y)) & 1)
    if ch == "a":
        return tide_at(turn, every) == 0
    if ch == "b":
        return tide_at(turn, every) == 1
    return True


def mission_ok(mission, turns, deadline, resin_n, resin_total,
               fuel, planks_used, waits):
    kind, value = mission[0], mission[1]
    if kind == "spare":
        return deadline - turns >= value
    if kind == "resin":
        return resin_n >= value
    if kind == "fuel":
        return fuel >= value
    if kind == "nowait":
        return waits == 0
    if kind == "noundo":
        return True  # bot never undoes
    if kind == "planks":
        return planks_used <= value
    raise ValueError(kind)


def score(deadline, turns, resin_n, fuel, planks_used, waits,
          refusals=0, undos=0):
    return max(100, 1000 + (deadline - turns) * 30 + resin_n * 120
               + fuel * 15 - planks_used * 20 - waits * 5
               - refusals * 25 - undos * 15)


def solve(rows, fuel_max, planks, every, deadline, mission):
    """BFS optimum. Returns dict or None."""
    w, h, start, goal, resin, gaps = parse(rows)
    resin_idx = {p: i for i, p in enumerate(resin)}
    gap_idx = {p: i for i, p in enumerate(gaps)}
    has_tide = any(ch in "ab" for row in rows for ch in row)
    period = 2 * every if has_tide else 1
    # state: x, y, fuel, resin_mask, plank_mask, waited_flag
    init = (start[0], start[1], fuel_max, 0, 0, 0)
    # frontier: state -> (waits, plan tuple)
    frontier = {init: (0, ())}
    seen = {(init, 0)}
    for turn in range(0, deadline + 1):
        goals = []
        for st, (waits, plan) in frontier.items():
            if (st[0], st[1]) == goal and turn > 0:
                resin_n = bin(st[3]).count("1")
                used = bin(st[4]).count("1")
                if mission_ok(mission, turn, deadline, resin_n,
                              len(resin), st[2], used, waits):
                    goals.append((st, waits, plan))
        if goals:
            def rank(g):
                st, waits, _ = g
                return (-bin(st[3]).count("1"), -st[2],
                        bin(st[4]).count("1"), waits)
            st, waits, plan = min(goals, key=rank)
            resin_n = bin(st[3]).count("1")
            used = bin(st[4]).count("1")
            return {
                "turns": turn, "fuel": st[2], "resin": resin_n,
                "planks_used": used, "waits": waits, "plan": plan,
                "score": score(deadline, turn, resin_n, st[2], used, waits),
            }
        if turn == deadline:
            break
        nxt = {}
        for st, (waits, plan) in frontier.items():
            x, y, fuel, rmask, pmask, wflag = st
            actions = []
            for dx, dy in DIRS:
                actions.append(("move", x + dx, y + dy))
            for dx, dy in DIRS:
                actions.append(("build", x + dx, y + dy))
            actions.append(("wait", x, y))
            for kind, nx, ny in actions:
                nturn = turn + 1
                nfuel, nrmask, npmask, nwaits = fuel - 1, rmask, pmask, waits
                if kind == "wait":
                    nwaits = waits + 1
                    if rows[y][x] in "SB":
                        nfuel = fuel_max
                elif kind == "build":
                    if not (0 <= nx < w and 0 <= ny < h):
                        continue
                    if rows[ny][nx] != "=":
                        continue
                    gi = gap_idx[(nx, ny)]
                    if pmask >> gi & 1:
                        continue
                    if bin(pmask).count("1") >= planks:
                        continue
                    npmask = pmask | (1 << gi)
                    nx, ny = x, y
                    if rows[y][x] in "SB":
                        nfuel = fuel_max
                else:
                    if not cell_open(rows, gaps, nx, ny, nturn, every, pmask):
                        continue
                    ch = rows[ny][nx]
                    if ch in "SB":
                        nfuel = fuel_max
                    elif ch == "r" and not (rmask >> resin_idx[(nx, ny)] & 1):
                        nrmask = rmask | (1 << resin_idx[(nx, ny)])
                        nfuel = nfuel + RESIN_FUEL
                if (nx, ny) == goal:
                    if nfuel < 0:
                        continue
                elif rows[ny][nx] in "SB":
                    pass  # refilled above
                elif nfuel <= 0:
                    continue
                nst = (nx, ny, nfuel, nrmask, npmask, 1 if nwaits else 0)
                key = (nst, nturn % period)
                if key in seen:
                    continue
                if nst in nxt and nxt[nst][0] <= nwaits:
                    continue
                nxt[nst] = (nwaits, plan + ((kind, nx, ny),))
        for st in nxt:
            seen.add((st, (turn + 1) % period))
        frontier = nxt
        if not frontier:
            break
    return None


def cheapest(rows, fuel_max, planks, every, deadline, mission):
    """Trivial strategy: shortest path ignoring fuel/tide/mission
    (tide cells always open, gaps buildable), executed for real.
    Returns (won, reason)."""
    w, h, start, goal, resin, gaps = parse(rows)
    gap_idx = {p: i for i, p in enumerate(gaps)}
    # BFS over (x, y, plank_mask), actions move/build, E N S W order.
    init = (start[0], start[1], 0)
    q = deque([init])
    parent = {init: None}
    act = {}
    found = None
    while q:
        x, y, pmask = q.popleft()
        if (x, y) == goal:
            found = (x, y, pmask)
            break
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            ch = rows[ny][nx]
            if ch in "#~":
                continue
            if ch == "=" and not (pmask >> gap_idx[(nx, ny)] & 1):
                if bin(pmask).count("1") >= planks:
                    continue
                nst = (x, y, pmask | (1 << gap_idx[(nx, ny)]))
                if nst not in parent:
                    parent[nst] = (x, y, pmask)
                    act[nst] = ("build", nx, ny)
                    q.append(nst)
                continue
            nst = (nx, ny, pmask)
            if nst not in parent:
                parent[nst] = (x, y, pmask)
                act[nst] = ("move", nx, ny)
                q.append(nst)
    if not found:
        return False, "no path at all"
    plan = []
    st = found
    while parent[st] is not None:
        plan.append(act[st])
        st = parent[st]
    plan.reverse()
    # Execute for real.
    x, y = start
    fuel, pmask, rmask, waits = fuel_max, 0, 0, 0
    resin_idx = {p: i for i, p in enumerate(resin)}
    for turn, (kind, nx, ny) in enumerate(plan, start=1):
        fuel -= 1
        if kind == "build":
            pmask |= 1 << gap_idx[(nx, ny)]
            nx, ny = x, y
            if rows[y][x] in "SB":
                fuel = fuel_max
        else:
            if not cell_open(rows, gaps, nx, ny, turn, every, pmask):
                return False, "refused at (%d,%d) turn %d" % (nx, ny, turn)
            ch = rows[ny][nx]
            if ch in "SB":
                fuel = fuel_max
            elif ch == "r" and not (rmask >> resin_idx[(nx, ny)] & 1):
                rmask |= 1 << resin_idx[(nx, ny)]
                fuel += RESIN_FUEL
            x, y = nx, ny
        if turn > deadline:
            return False, "dusk at turn %d" % turn
        if (x, y) == goal:
            if fuel < 0:
                return False, "ember out at the bell"
            resin_n = bin(rmask).count("1")
            used = bin(pmask).count("1")
            if mission_ok(mission, turn, deadline, resin_n, len(resin),
                          fuel, used, waits):
                return True, "cheapest wins (turn %d)" % turn
            return False, "reached bell but mission missed"
        if rows[y][x] not in "SB" and fuel <= 0:
            return False, "ember out at (%d,%d) turn %d" % (x, y, turn)
    return False, "plan ended away from bell"


def endless_def(wave):
    """Mirror of levels.lua endless_def. Returns level dict."""
    idx = (wave - 1) % 12
    cycle = (wave - 1) // 12
    name, fuel, planks, every, slack0, mission, rows = LEVELS[idx]
    if cycle % 2 == 1:
        rows = [r[::-1] for r in rows]
    slack = max(1, 3 - cycle)
    kind, value, text = mission
    if kind == "spare":
        value = min(value, slack)
        text = "Finish with %d+ turns to spare" % value
    return {
        "name": "Lagoon Night %d" % wave, "fuel": fuel,
        "planks": planks, "every": every, "slack": slack,
        "mission": (kind, value, text), "rows": rows, "base": idx + 1,
    }


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    out = []
    out.append("-- Ember Bell: level definitions. GENERATED by")
    out.append("-- tools/gen_levels.py - do not hand-edit; edit the")
    out.append("-- generator and re-run it. par is the exact solver")
    out.append("-- optimum (mission-satisfying, fewest turns);")
    out.append("-- deadline = par + slack. Score and solver")
    out.append("-- objective are documented in the generator and")
    out.append("-- mirrored by main/model.lua.")
    out.append("local M = {}")
    out.append("")
    out.append("M.LEVELS = {")
    pars = []
    for i, (name, fuel, planks, every, slack, mission, rows) in enumerate(LEVELS, 1):
        # First pass with a generous deadline to find par, then set
        # deadline = par + slack and re-solve (spare missions need it).
        probe = solve(rows, fuel, planks, every, 200,
                      (mission[0], mission[1], mission[2])
                      if mission[0] != "spare" else ("noundo", 0, ""))
        assert probe, "level %d unsolvable" % i
        par = probe["turns"]
        deadline = par + slack
        bot = solve(rows, fuel, planks, every, deadline, mission)
        assert bot and bot["turns"] == par, \
            "level %d bot/par mismatch %s vs %s" % (i, bot, par)
        won, why = cheapest(rows, fuel, planks, every, deadline, mission)
        assert not won, "level %d cheapest strategy wins: %s" % (i, why)
        pars.append(par)
        w, h, start, goal, resin, gaps = parse(rows)
        print("L%-2d %-15s %dx%d fuel=%d planks=%d par=%d deadline=%d "
              "bot=%d fuel_left=%d resin=%d/%d used=%d waits=%d | "
              "cheapest loses: %s"
              % (i, name, w, h, fuel, planks, par, deadline, bot["score"],
                 bot["fuel"], bot["resin"], len(resin),
                 bot["planks_used"], bot["waits"], why))
        out.append("  {")
        out.append("    number = %d, name = %s," % (i, lua_str(name)))
        out.append("    fuel = %d, planks = %d, tide_every = %d,"
                   % (fuel, planks, every))
        out.append("    deadline = %d, par = %d," % (deadline, par))
        out.append("    mission = { kind = %s, value = %d, text = %s },"
                   % (lua_str(mission[0]), mission[1], lua_str(mission[2])))
        out.append("    rows = {")
        for r in rows:
            out.append("      %s," % lua_str(r))
        out.append("    },")
        out.append("    bot_score = %d, bot_finish = %d, bot_waits = %d,"
                   % (bot["score"], bot["turns"], bot["waits"]))
        out.append("  },")
    out.append("}")
    out.append("")
    # Endless proof (waves 1..36) + Lua endless_def mirror.
    for wave in range(1, 37):
        d = endless_def(wave)
        base_par = pars[d["base"] - 1]
        deadline = base_par + d["slack"]
        bot = solve(d["rows"], d["fuel"], d["planks"], d["every"],
                    deadline, d["mission"])
        assert bot, "endless wave %d unsolvable" % wave
        if wave <= 3 or wave % 12 == 0:
            print("endless wave %-2d base L%-2d deadline=%d bot turns=%d "
                  "score=%d" % (wave, d["base"], deadline, bot["turns"],
                                bot["score"]))
    print("endless waves 1..36 all winnable with mission met")
    out.append("-- Endless: cycle the 12 lagoon maps; odd cycles mirror")
    out.append("-- the map left-right (start and bell swap sides);")
    out.append("-- slack shrinks 3, 2, 1, 1... Mirrored exactly by")
    out.append("-- endless_def() in tools/gen_levels.py, which proves")
    out.append("-- waves 1..36 winnable with the mission met.")
    out.append("function M.endless_def(wave)")
    out.append("  wave = math.max(1, wave or 1)")
    out.append("  local idx = (wave - 1) % 12 + 1")
    out.append("  local cycle = math.floor((wave - 1) / 12)")
    out.append("  local base = M.LEVELS[idx]")
    out.append("  local rows = {}")
    out.append("  for i, r in ipairs(base.rows) do")
    out.append("    if cycle % 2 == 1 then rows[i] = r:reverse()")
    out.append("    else rows[i] = r end")
    out.append("  end")
    out.append("  local slack = math.max(1, 3 - cycle)")
    out.append("  local kind = base.mission.kind")
    out.append("  local value = base.mission.value")
    out.append("  local text = base.mission.text")
    out.append("  if kind == \"spare\" then")
    out.append("    value = math.min(value, slack)")
    out.append("    text = \"Finish with \" .. value .. \"+ turns to spare\"")
    out.append("  end")
    out.append("  return {")
    out.append("    number = wave, name = \"Lagoon Night \" .. wave,")
    out.append("    fuel = base.fuel, planks = base.planks,")
    out.append("    tide_every = base.tide_every,")
    out.append("    deadline = base.par + slack, par = base.par,")
    out.append("    mission = { kind = kind, value = value, text = text },")
    out.append("    rows = rows,")
    out.append("    bot_score = 0, bot_finish = base.par, bot_waits = 0,")
    out.append("  }")
    out.append("end")
    out.append("")
    out.append("return M")
    path = os.path.join(ROOT, "main", "levels.lua")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
