# Ember Bell - GameDistribution SDK wiring

## SDK

- Extension vendored into `gamedistribution/` (gd-defold),
  listed in `game.project` library include_dirs.
- `[gamedistribution] game_id = PLACEHOLDER` - no portal entry
  yet (portal session expired, owner sign-in pending). Replace
  with the HEX Game ID from the portal Upload tab, rebuild and
  re-verify before upload. Never use the numeric entry number.
- All calls go through `main/gd_ads.lua`, pcall-guarded, so the
  game runs with no SDK and no network.
- Pre-roll ad on the first Play tap only (immediate reaction to
  user input). Interstitial on Next (level complete / next night).
- SDK_GAME_PAUSE and CONTENT_PAUSE_REQUESTED: controller pauses
  and mutes audio, GUI freezes (bot and input). SDK_GAME_START
  and CONTENT_RESUME_REQUESTED resume. SDK_ERROR, AD_ERROR and
  AD_SDK_CANCELED resume if ad-paused, so a failed ad can never
  freeze the game. show_play resets user_paused and bot_hold, so
  no stale pause flag carries into a fresh level.

## QA aids (hidden)

- U on the title screen unlocks all 12 levels.
- A toggles the autoplay bot: it runs the BFS solver (same
  objective as tools/gen_levels.py) from the live state and
  executes the plan one action at a time; if the player made the
  crossing impossible it undoes until a plan exists again.
- X latches the bot off while toggled on, for deterministic
  lose paths.
- State channel: document.title is
  `EMBER|screen=|level=|phase=|turn=|deadline=|x=|y=|fuel=|planks=|resin=|score=|stars=|missionok=|finish=|reason=|refusals=|waits=|undos=|tide=|paused=|muted=|unlocked=|endless=|wave=|fails=|auto=|dbg=`
  (used by verify/verify.js and verify/sweep_levels.js).

## Verification notes

- Headless verify serves the bundle on http://localhost because
  the GD SDK redirects file:// pages; EngineLoader.load is not
  called manually over http.
- SDK presence checked 4/4: window.gdsdk, GD_OPTIONS gameId
  PLACEHOLDER, GD_DEFOLD.onEvent, SDK_READY in console logs.
- Owed: a real-browser click-through in the portal preview,
  including a full ad watch, once the owner signs in and the
  portal entry exists. Then upload GameDistribution first;
  GamePix after activation.
