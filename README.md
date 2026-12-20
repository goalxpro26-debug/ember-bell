# Ember Bell

Adventure / DIY GameDistribution game (Game 33 of the factory queue).
Defold 1.14.0, HTML5 (`wasm-web`), 1136x640 stretch scaling.

You are the bell keeper of a Sri Lankan lagoon town. The fishing
boats are still out, and they come home by the signal fire on the
bell islet, the one place that fire can burn. Carry one ember
across the tidal flats: tap neighbour cells to step, tap gaps to
build bamboo plank bridges, refill at braziers, gather resin pots,
and wait for the tide bell when the low A/B sands flood. Every
action burns 1 ember and dusk is coming. 12 crossings plus endless
nights, missions, star ratings, level select with locks, saved
progress, pause and mute.

## Layout

- `main/` - controller (`game.script`), view (`gui.gui_script`),
  pure model with BFS solver bot (`model.lua`), generated levels
  (`levels.lua`), GD ads wrapper (`gd_ads.lua`), sound wrapper
  (`sfx.lua`)
- `tools/gen_levels.py` - hand-authored lagoon maps + exact solver;
  writes `main/levels.lua` (par, bot score, cheapest-strategy trap
  proof, endless waves 1..36 proof)
- `tools/make_art.py` - all art, PIL code-drawn, no AI images
- `tools/synth_audio.py` - all music and SFX, numpy synthesized
- `tools/make_thumbnails.py`, `tools/pack_gd_upload.py` - GD pack
- `verify/verify.js`, `verify/sweep_levels.js` - headless Chrome
  full-gameplay verification (state via document.title)
- Vendored addons: `gamedistribution/` (gd-defold), `audio/`,
  `tweener/`, `ludobits/`

## Build

Infra (once per VM boot): the extender reverse proxy on
127.0.0.1:8080 and the egress forwarder on 127.0.0.1:3129 must be
running (GD native extension needs the extender).

```bash
setsid nohup python3 ~/workspace/tools/extender-reverse-proxy.py \
  >/tmp/extender-rproxy.log 2>&1 &
setsid nohup python3 ~/workspace/tools/egress-proxy-forward.py \
  >/tmp/egress-forward.log 2>&1 &
cd ~/workspace/defold/projects/ember-bell
export JAVA_TOOL_OPTIONS="-Djava.net.preferIPv4Stack=true \
  -Djavax.net.ssl.trustStore=$HOME/workspace/tools/egress-truststore.jks \
  -Djavax.net.ssl.trustStorePassword=changeit"
~/workspace/defold/run-bob.sh --build-server http://127.0.0.1:8080 \
  --platform wasm-web --variant release --archive \
  --bundle-output dist/html5 resolve build bundle
node verify/verify.js
node verify/sweep_levels.js
python3 tools/make_thumbnails.py
python3 tools/pack_gd_upload.py
```

`game_id` is PLACEHOLDER until the portal entry exists; see
`docs/gamedistribution.md`.
