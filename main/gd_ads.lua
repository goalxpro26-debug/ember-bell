-- Ember Bell: GameDistribution SDK wrapper.
--
-- The gd-defold native extension only registers the `gdsdk` Lua
-- module on HTML5 builds. Every call here is pcall-guarded so the
-- game runs unchanged with no SDK and no network: ads are no-ops.
--
-- GD rules honoured here:
--   * ads fire ONLY as an immediate reaction to user input (first
--     Play tap pre-roll, Next tap interstitial), never on load or
--     on a timer;
--   * SDK_GAME_PAUSE pauses the game and mutes audio (the
--     controller owns both, via the callbacks);
--   * SDK_GAME_START and CONTENT_RESUME_REQUESTED resume;
--   * SDK_ERROR, AD_ERROR and AD_SDK_CANCELED resume if ad-paused,
--     so a failed or canceled ad can never freeze the game.
local M = {}

local ok, gdsdk = pcall(require, "gdsdk")
if not ok then gdsdk = nil end

local on_pause_cb = nil
local on_resume_cb = nil
local paused = false

function M.available()
  return gdsdk ~= nil
end

function M.is_paused()
  return paused
end

function M.init(pause_cb, resume_cb)
  on_pause_cb = pause_cb
  on_resume_cb = resume_cb
  if not gdsdk then return end
  pcall(gdsdk.set_listener, function(_self, event, _message)
    if event == gdsdk.SDK_GAME_PAUSE
        or event == gdsdk.CONTENT_PAUSE_REQUESTED then
      paused = true
      if on_pause_cb then pcall(on_pause_cb) end
    elseif event == gdsdk.SDK_GAME_START
        or event == gdsdk.CONTENT_RESUME_REQUESTED then
      paused = false
      if on_resume_cb then pcall(on_resume_cb) end
    elseif event == gdsdk.SDK_ERROR or event == gdsdk.AD_ERROR
        or event == gdsdk.AD_SDK_CANCELED then
      if paused then
        paused = false
        if on_resume_cb then pcall(on_resume_cb) end
      end
    end
  end)
end

-- Pre-roll: called once, from the first Play tap (ui_play).
function M.show_preroll()
  if gdsdk then pcall(gdsdk.show_interstitial_ad) end
end

-- Interstitial at a natural break (Next after a level / wave).
function M.show_interstitial()
  if gdsdk then pcall(gdsdk.show_interstitial_ad) end
end

return M
