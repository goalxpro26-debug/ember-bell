# Ember Bell - spec

Game 33, Adventure category, DIY theme (owner direction Dec 11).
Antialgorithm: idea seed burn / it only works in one place / a
whole town / a rule that changes / the water nearest the town /
Sri Lanka / bell; visual seed gray with one warm spot. Default
rejected: treasure-hunt island adventure (and fix-the-bridge/raft
and workshop tool-picking repeats). Move: the seed constraint is
the game. The signal fire only burns in one place (the bell
islet), a whole town of boats waits for it, the tide rule changes
which low sands are open, and you DIY-build bamboo plank bridges
to get the one ember across.

## Core rules (mirrored Python generator <-> Lua model)

- Grid lagoon: sand, reef, deep water, buildable gaps, start jetty,
  bell islet goal, braziers, resin pots, low A/B tide sands.
- Tap adjacent cell to step; tap adjacent gap to build a plank
  bridge (limited planks); WAIT for the tide; UNDO one action.
- Every action burns 1 ember. Braziers (and the start jetty)
  refill to full; resin pots add 6. Ember 0 away from a brazier
  loses; turn past the dusk deadline loses; reaching the bell
  with ember >= 0 wins.
- Tide flips every tide_every turns: A sands open on tide 0,
  B sands open on tide 1. Flooded cells refuse entry.
- Score: 1000 + (deadline-turns)*30 + resin*120 + ember*15
  - planks_used*20 - waits*5 - refusals*25 - undos*15, min 100.
  Stars: 3 at solver bot score, 2 within 180, else 1.
- Solver objective (both implementations): mission-satisfying
  goal, fewest turns, most resin, most ember left, fewest planks,
  fewest waits. The autoplay bot (A) runs the same BFS in Lua.
- Generator proofs: 12/12 bot-winnable with mission met; the
  trivial cheapest strategy (shortest path ignoring ember, tide
  and mission, executed for real) fails to win all 12; endless
  waves 1..36 winnable with mission met (maps cycle, odd cycles
  mirror left-right, dusk slack shrinks 3/2/1).
- Missions rotate: resin collection, turns to spare, ember left,
  no undo. Level select with locks and stars, saved progress via
  sys.get_save_file, pause (P/Esc + HUD), mute (M + HUD), how-to
  overlay, U QA unlock, X bot hold, arrows/Space/Z/R keys.
- Art: PIL code-drawn original (gray-blue dusk, one warm spot).
  Audio: numpy synthesized (2 music loops, 13 SFX). No AI images,
  text or audio; no external links; English only.
- gd-defold SDK, `game_id = PLACEHOLDER` until portal entry.
  Pre-roll on first Play tap, interstitial on Next,
  SDK_GAME_PAUSE pause+mute, resume on SDK_GAME_START /
  CONTENT_RESUME_REQUESTED / SDK_ERROR / AD_ERROR /
  AD_SDK_CANCELED, all pcall-guarded.
