// Ember Bell (Game 33) - GamePix build headless verification.
// Usage (from project root): node verify/verify_gpx.js
// Loads dist/html5/Ember Bell/index.html over file:// and calls
// EngineLoader.load('canvas', 'EmberBell') manually (Chrome
// blocks loopback http). GamePix SDK checks: SDK load/API,
// soundOff/soundOn declaration + toggle both ways, loaded()/
// gameStart() flags, pre-roll + level-complete + endless NEXT
// NIGHT interstitials observed with sawPause, no GD residue,
// save/load across reload with IndexedDB key check.
// State is reported in document.title:
// EMBER|screen=|level=|phase=|turn=|deadline=|x=|y=|fuel=|planks=|
// resin=|score=|stars=|missionok=|finish=|reason=|refusals=|waits=|
// undos=|tide=|paused=|muted=|unlocked=|endless=|wave=|fails=|auto=|dbg=
// INPUT: mouse held clicks; keys are taps. GUI point (x, y) in
// 1136x640 (y up) is clicked at page (x, 640 - y).
const { chromium } = require('/home/hatch/workspace/tools/pw-shot/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const OUT = path.join(__dirname, 'gpx');
fs.mkdirSync(OUT, { recursive: true });
const PROJ = path.join(__dirname, '..');
const W = 1136, H = 640;
const PORT = 8936;

// Layout mirrors main/gui.gui_script constants.
const XY = {
  titlePlay: [400, 268], titleLevels: [255, 178],
  titleEndless: [545, 178], titleHowto: [400, 106],
  titleMute: [1030, 600], howtoClose: [568, 78],
  levelsBack: [568, 70],
  hudMute: [918, 616], hudPause: [982, 616], hudMenu: [1062, 616],
  wait: [924, 150], undo: [924, 84],
  pauseResume: [568, 400], pauseMenu: [568, 140],
  winNext: [568, 198], winReplay: [568, 116], winMenu: [568, 38],
  losePrimary: [568, 276], loseMenu: [568, 190],
  runoverNewRun: [568, 264], runoverMenu: [568, 178],
};
const levelXY = (n) => [218 + ((n - 1) % 4) * 240,
                        460 - Math.floor((n - 1) / 4) * 150];
// Board geometry mirrors main/gui.gui_script constants.
function cellXY(def, cx, cy) {
  const cols = def.rows[0].length, rows = def.rows.length;
  const cell = Math.floor(Math.min(700 / cols, 470 / rows));
  const boardX = 36 + (700 - cell * cols) / 2;
  return [boardX + (cx + 0.5) * cell, 560 - (cy + 0.5) * cell];
}
function findCell(def, ch) {
  for (let y = 0; y < def.rows.length; y++) {
    const x = def.rows[y].indexOf(ch);
    if (x >= 0) return [x, y];
  }
  return null;
}

// Parse main/levels.lua (generator output) for exact expectations.
function parseLevels() {
  const defs = {};
  const lua = fs.readFileSync(path.join(PROJ, 'main', 'levels.lua'), 'utf8');
  const starts = [...lua.matchAll(/number\s*=\s*(\d+),\s*name/g)];
  starts.forEach((m, idx) => {
    const n = parseInt(m[1]);
    const block = lua.slice(m.index,
      idx + 1 < starts.length ? starts[idx + 1].index : lua.length);
    const grab = (re) => { const g = block.match(re); return g ? g[1] : null; };
    const rowsBlock = block.match(/rows = \{([^}]*)\}/);
    const rows = rowsBlock
      ? [...rowsBlock[1].matchAll(/"([^"]+)"/g)].map((r) => r[1]) : [];
    defs[n] = {
      number: n,
      name: grab(/name\s*=\s*"([^"]+)"/),
      deadline: parseInt(grab(/deadline\s*=\s*(\d+)/) || '0'),
      par: parseInt(grab(/par\s*=\s*(\d+)/) || '0'),
      bot: parseInt(grab(/bot_score\s*=\s*(\d+)/) || '0'),
      botFinish: parseInt(grab(/bot_finish\s*=\s*(\d+)/) || '0'),
      fuel: parseInt(grab(/fuel\s*=\s*(\d+)/) || '0'),
      planks: parseInt(grab(/planks\s*=\s*(\d+)/) || '0'),
      rows,
    };
  });
  return defs;
}
const DEFS = parseLevels();

function findBundleDir() {
  const base = path.join(PROJ, 'dist', 'html5');
  const candidates = [path.join(base, 'Ember Bell'), base];
  try {
    fs.readdirSync(base).forEach((d) => candidates.push(path.join(base, d)));
  } catch (e) { /* not built */ }
  for (const c of candidates) {
    if (fs.existsSync(path.join(c, 'index.html'))) return c;
  }
  return null;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function shot(page, name, strict) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      return await page.screenshot({ path: path.join(OUT, name), timeout: 120000 });
    } catch (e) {
      console.log('SHOT RETRY ' + name + ': ' + e.message.split('\n')[0]);
      await sleep(3000);
    }
  }
  if (strict) throw new Error('screenshot failed: ' + name);
  console.log('SHOT FAILED (non-fatal): ' + name);
  return null;
}

const results = [];
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail: detail || '' });
  console.log((ok ? 'PASS' : 'FAIL') + '  ' + name +
    (detail ? '  [' + detail + ']' : ''));
}

async function guiClick(page, xy, holdMs) {
  await page.mouse.move(xy[0], H - xy[1]);
  await page.mouse.down();
  await sleep(holdMs || 1300);
  await page.mouse.up();
  await sleep(400);
}
async function state(page) {
  const title = await page.title();
  const m = {};
  title.split('|').forEach((part) => {
    const kv = part.split('=');
    if (kv.length === 2) m[kv[0]] = kv[1];
  });
  m._title = title;
  return m;
}
async function waitState(page, pred, timeoutMs, quiet) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await state(page);
    if (pred(s)) return s;
    await sleep(120);
  }
  const s = await state(page);
  if (!quiet) console.log('WAIT TIMEOUT last state: ' + s._title);
  return s;
}
// Hold the mouse down until the predicate holds (or timeout):
// Defold polls input per frame and headless fps can drop below 1
// under VM load, so a fixed hold can fall between frames.
async function clickHold(page, xy, pred, timeoutMs) {
  await page.mouse.move(xy[0], H - xy[1]);
  await page.mouse.down();
  const t0 = Date.now();
  let s = await state(page);
  while (Date.now() - t0 < (timeoutMs || 10000)) {
    s = await state(page);
    if (pred(s)) break;
    await sleep(200);
  }
  await page.mouse.up();
  await sleep(400);
  return await state(page);
}
async function clickExpect(page, xy, pred, timeoutMs) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const s = await clickHold(page, xy, pred, timeoutMs || 12000);
    if (pred(s)) return s;
  }
  return await state(page);
}
async function clickOnce(page, xy, pred, timeoutMs, guard) {
  let s = await clickHold(page, xy, pred, timeoutMs || 12000);
  if (!pred(s) && guard && guard(s)) {
    s = await clickHold(page, xy, pred, timeoutMs || 12000);
  }
  return s;
}
async function tapKey(page, key) {
  await page.keyboard.down(key);
  await sleep(350);
  await page.keyboard.up(key);
  await sleep(300);
}
async function tapKeyExpect(page, key, pred, timeoutMs) {
  // Refocus canvas first (safe HUD corner); key taps are lost
  // intermittently under VM load, so retry with state checks.
  await refocus(page);
  await sleep(300);
  for (let attempt = 0; attempt < 10; attempt++) {
    await tapKey(page, key);
    const s = await waitState(page, pred, timeoutMs || 10000, true);
    if (pred(s)) return s;
  }
  return await state(page);
}
const num = (s, k) => parseInt(s[k] || '0');

// GamePix glue flags (set by tools/inject_gamepix.py + main/gpx.lua).
async function gpxFlag(page, name) {
  try { return await page.evaluate((n) => (window[n] ? 1 : 0), name); }
  catch (e) { return 0; }
}
async function observeAd(page, timeoutMs, label) {
  const t0 = Date.now(); let sawPause = false; let unpaused = false;
  while (Date.now() - t0 < timeoutMs) {
    const p = await gpxFlag(page, '__gpx_paused');
    if (p === 1) sawPause = true;
    if (sawPause && p === 0) { unpaused = true; break; }
    if (!sawPause && Date.now() - t0 > 8000) { unpaused = true; break; }
    await sleep(200);
  }
  if (!unpaused) unpaused = (await gpxFlag(page, '__gpx_paused')) === 0;
  check(label, sawPause && unpaused,
    'sawPause=' + sawPause + ' unpaused=' + unpaused);
  return { sawPause, unpaused };
}


// Local CONNECT forwarder 127.0.0.1:3129 -> egress proxy from env
// (Chrome cannot auth to the egress proxy directly; creds stay in env).
function startProxyForwarder() {
  return new Promise((resolve) => {
    let u;
    try { u = new URL(process.env.https_proxy || process.env.HTTPS_PROXY || ''); }
    catch (e) { return resolve(null); }
    if (!u.hostname) return resolve(null);
    const net = require('net');
    const auth = 'Basic ' + Buffer.from(
      decodeURIComponent(u.username) + ':' +
      decodeURIComponent(u.password)).toString('base64');
    const srv = net.createServer((client) => {
      client.once('data', (buf) => {
        const head = buf.toString('latin1');
        const m = head.match(/^CONNECT ([^ ]+) HTTP/);
        const up = net.connect(parseInt(u.port || '3128'), u.hostname, () => {
          if (m) {
            up.write('CONNECT ' + m[1] + ' HTTP/1.1\r\nHost: ' + m[1] +
              '\r\nProxy-Authorization: ' + auth + '\r\n\r\n');
            let resp = Buffer.alloc(0);
            const onData = (d) => {
              resp = Buffer.concat([resp, d]);
              const idx = resp.indexOf('\r\n\r\n');
              if (idx < 0) return;
              up.removeListener('data', onData);
              if (/ 200 /.test(resp.slice(0, idx).toString())) {
                client.write('HTTP/1.1 200 Connection Established\r\n\r\n');
                const rest = resp.slice(idx + 4);
                if (rest.length) client.write(rest);
                up.pipe(client); client.pipe(up);
              } else { client.end('HTTP/1.1 502 Bad Gateway\r\n\r\n'); up.destroy(); }
            };
            up.on('data', onData);
          } else {
            const lines = head.split('\r\n');
            lines.splice(1, 0, 'Proxy-Authorization: ' + auth);
            up.write(Buffer.from(lines.join('\r\n'), 'latin1'));
            up.pipe(client); client.pipe(up);
          }
        });
        up.on('error', () => client.destroy());
      });
      client.on('error', () => {});
    });
    srv.on('error', () => resolve(null)); // port busy: reuse existing
    srv.listen(3129, '127.0.0.1', () => resolve(srv));
  });
}


async function refocus(page, click) {
  await page.evaluate(() => {
    const c = document.getElementById('canvas') ||
      document.querySelector('canvas');
    if (c) { c.setAttribute('tabindex', '0'); c.focus(); }
  }).catch(() => {});
  if (click === false) return;
  // Held click on a pick-free area (track/banner zone in play,
  // diorama on title) to restore engine input focus.
  await page.mouse.move(924, 400);
  await page.mouse.down();
  await sleep(600);
  await page.mouse.up();
  await sleep(300);
}
async function setBot(page, on) {
  for (let attempt = 0; attempt < 16; attempt++) {
    const cur = await state(page);
    if (cur.auto === (on ? '1' : '0')) return cur;
    await refocus(page, attempt % 2 === 0);
    await page.keyboard.down('a');
    await sleep(600);
    await page.keyboard.up('a');
    await sleep(300);
    const s = await waitState(page,
      (x) => x.auto === (on ? '1' : '0'), 8000, true);
    if (s.auto === (on ? '1' : '0')) return s;
  }
  return await state(page);
}

function pngDistinctColors(buf) {
  if (!buf || buf.slice(0, 8).toString('hex') !== '89504e470d0a1a0a') return -1;
  let off = 8, width = 0, height = 0, bitDepth = 0, colorType = 6;
  const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.slice(off + 4, off + 8).toString('ascii');
    const data = buf.slice(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0); height = data.readUInt32BE(4);
      bitDepth = data[8]; colorType = data[9];
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (bitDepth !== 8 || (colorType !== 2 && colorType !== 6)) return -1;
  const bpp = colorType === 6 ? 4 : 3;
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = width * bpp;
  const colors = new Set();
  const prev = Buffer.alloc(stride);
  for (let y = 0; y < height; y++) {
    const rowStart = y * (stride + 1);
    const filter = raw[rowStart];
    const row = Buffer.alloc(stride);
    for (let i = 0; i < stride; i++) {
      const v = raw[rowStart + 1 + i];
      const a = i >= bpp ? row[i - bpp] : 0;
      const b = prev[i];
      const c = i >= bpp ? prev[i - bpp] : 0;
      let pred = 0;
      if (filter === 1) pred = a;
      else if (filter === 2) pred = b;
      else if (filter === 3) pred = (a + b) >> 1;
      else if (filter === 4) {
        const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b),
          pc = Math.abs(p - c);
        pred = (pa <= pb && pa <= pc) ? a : (pb <= pc ? b : c);
      }
      row[i] = (v + pred) & 0xff;
    }
    row.copy(prev);
    if (y % 4 !== 0) continue;
    for (let x = 0; x < width; x += 4) {
      const i = x * bpp;
      colors.add((row[i] >> 4) + ',' + (row[i + 1] >> 4) + ',' + (row[i + 2] >> 4));
    }
  }
  return colors.size;
}

(async () => {
  console.log('levels parsed:', Object.keys(DEFS).length,
    DEFS[1] ? 'L1 ' + JSON.stringify(DEFS[1]) : '(no L1)');
  const bundle = findBundleDir();
  if (!bundle) {
    console.error('No bundle under dist/html5 (build first)');
    process.exit(2);
  }
  const url = process.argv[2] ||
    'file://' + encodeURI(path.join(bundle, 'index.html'));
  console.log('loading', url);
  await startProxyForwarder();
  const browser = await chromium.launch({
    executablePath: '/opt/meta-chromium/chrome',
    args: ['--no-sandbox', '--disable-dev-shm-usage',
      '--allow-file-access-from-files',
      '--use-gl=angle', '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--hatch-webgl-allowed-domains-file=' + path.join(__dirname, 'webgl-policy-all.txt'),
      '--hatch-webgl-allowed-domains-sha256=8097045f0459c96c4cdc76e3a1af4e0f43f640b4b59c43d6db35e3641c0264c6',
      '--autoplay-policy=no-user-gesture-required',
      '--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests,local-network-access-check',
      '--proxy-server=http://127.0.0.1:3129',
      '--proxy-bypass-list=localhost,127.0.0.1',
      '--single-process',
      '--js-flags=--max-old-space-size=1024',
      '--ignore-certificate-errors'],
  });
  const page = await browser.newPage({
    viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const errors = [];
  const logs = [];
  page.on('pageerror', (e) => {
    if (e.message.includes('browsingTopics')) { logs.push('IGNORED: ' + e.message); return; }
    errors.push('PAGEERROR: ' + e.message);
  });
  page.on('console', (m) => {
    const t = m.text();
    logs.push(m.type() + ': ' + t.slice(0, 300));
    if (t.includes('HeaderLift service response error')) return;
    if (t.includes('Cross-Origin-Opener-Policy header has been ignored')) return;
    if (t.includes('browsingTopics')) return;
    if (t.includes('Failed to load resource')) return;
    if (m.type() === 'error') errors.push('CONSOLE: ' + t.slice(0, 300));
  });
  page.on('requestfailed', (r) => {
    const u = r.url();
    let host = '';
    try { host = new URL(u).hostname; } catch (e) { host = u; }
    if (host !== 'localhost' && host !== '127.0.0.1') {
      logs.push('IGNORED-REQFAIL(ad): ' + u.slice(0, 160));
      return;
    }
    if (/favicon\.ico/.test(u)) { logs.push('IGNORED-REQFAIL(favicon)'); return; }
    errors.push('REQFAIL: ' + u.slice(0, 160) + ' ' +
      ((r.failure() || {}).errorText || ''));
  });

  await page.goto(url, { waitUntil: 'load', timeout: 120000 });
  if (url.startsWith('file://')) {
    await sleep(2000);
    await page.evaluate(() => {
      if (location.protocol !== 'file:') return;
      const w = document.getElementById('running-from-file-warning');
      if (w) w.style.display = 'none';
      if (window.EngineLoader) EngineLoader.load('canvas', 'EmberBell');
    }).catch(() => {});
  }
  await sleep(9000); // wasm engine boot

  const titleShot = await shot(page, '01-title.png', true);
  let s = await waitState(page, (x) => x.screen === 'title', 30000, true);
  check('page loads, title state reported', s.screen === 'title', s._title);
  const distinct = pngDistinctColors(titleShot);
  check('canvas non-blank (title distinct colors)', distinct > 50,
    'distinct=' + distinct);
  check('level defs parsed (12 levels with bot scores and grids)',
    Object.keys(DEFS).length === 12 && DEFS[1] && DEFS[1].bot > 0 &&
    DEFS[1].rows.length >= 5 && DEFS[12].rows.length >= 7,
    'defs=' + Object.keys(DEFS).length +
    (DEFS[1] ? ' L1 bot=' + DEFS[1].bot + ' grid=' +
      DEFS[1].rows[0].length + 'x' + DEFS[1].rows.length : ''));

  // GamePix SDK v3 checks (local simulation: no Player present).
  for (let i = 0; i < 30; i++) {
    if (await page.evaluate(() => typeof window.GamePix === 'object')
        .catch(() => false)) break;
    await sleep(1000);
  }
  const gpxApi = await page.evaluate(() => ({
    obj: typeof window.GamePix,
    lifecycle: (window.GamePix && window.GamePix.lifecycle) ? typeof window.GamePix.lifecycle.loaded : 'missing',
    ads: (window.GamePix && window.GamePix.ads) ? typeof window.GamePix.ads.interstitial : 'missing',
    events: (window.GamePix && window.GamePix.events) ? typeof window.GamePix.events.on : 'missing',
    soundOff: window.GamePix ? typeof window.GamePix.soundOff : 'missing',
    soundOn: window.GamePix ? typeof window.GamePix.soundOn : 'missing',
    onSoundOff: (window.GamePix && window.GamePix.on) ? typeof window.GamePix.on.soundOff : 'missing',
    onSoundOn: (window.GamePix && window.GamePix.on) ? typeof window.GamePix.on.soundOn : 'missing',
  })).catch(() => ({ obj: 'error' }));
  check('GamePix SDK loads (window.GamePix object)', gpxApi.obj === 'object', JSON.stringify(gpxApi));
  check('GamePix lifecycle/ads/events API present',
    gpxApi.lifecycle === 'function' && gpxApi.ads === 'function' && gpxApi.events === 'function',
    JSON.stringify(gpxApi));
  check('soundOff/soundOn handlers declared (GamePix.soundOff + GamePix.on.*)',
    gpxApi.soundOff === 'function' && gpxApi.soundOn === 'function' &&
    gpxApi.onSoundOff === 'function' && gpxApi.onSoundOn === 'function',
    JSON.stringify(gpxApi));
  check('GamePix loaded() reported from Lua at title',
    (await gpxFlag(page, '__gpx_loaded_called')) === 1,
    'flag=' + (await gpxFlag(page, '__gpx_loaded_called')));
  const gdResidue = await page.evaluate(() => ({
    gdOptions: typeof window.GD_OPTIONS, gdsdk: typeof window.gdsdk,
  })).catch(() => ({ gdOptions: 'error', gdsdk: 'error' }));
  check('no GameDistribution residue in page (GD_OPTIONS/gdsdk absent)',
    gdResidue.gdOptions === 'undefined' && gdResidue.gdsdk === 'undefined',
    JSON.stringify(gdResidue));

  // Howto open/close.
  s = await clickExpect(page, XY.titleHowto,
    (x) => x.screen === 'howto', 15000);
  await sleep(800);
  await shot(page, '02-howto.png');
  s = await state(page);
  check('HOW TO opens overlay', s.screen === 'howto', s._title);
  s = await clickExpect(page, XY.howtoClose, (x) => x.screen === 'title');
  check('GOT IT closes howto', s.screen === 'title', s._title);

  // PLAY starts L1 at turn 0 on the start jetty.
  const L1 = DEFS[1];
  const start = findCell(L1, 'S');
  const goal = findCell(L1, 'G');
  const prerollAd = observeAd(page, 30000,
    'pre-roll interstitial pauses then resumes');
  s = await clickExpect(page, XY.titlePlay,
    (x) => x.screen === 'play' && num(x, 'level') === 1 && x.endless === '0',
    30000);
  await prerollAd;
  check('GamePix gameStart() reported from Lua at first level',
    (await gpxFlag(page, '__gpx_started')) === 1,
    'flag=' + (await gpxFlag(page, '__gpx_started')));
  check('PLAY starts L1 (turn 0, start cell, fuel/deadline match generator)',
    s.screen === 'play' && s.phase === 'play' && num(s, 'turn') === 0 &&
    num(s, 'x') === start[0] && num(s, 'y') === start[1] &&
    num(s, 'fuel') === L1.fuel && num(s, 'deadline') === L1.deadline &&
    num(s, 'planks') === L1.planks, s._title);
  await sleep(600);
  await shot(page, '03-play.png');

  // Tapping a far cell refuses; tapping adjacent reef refuses.
  s = await clickOnce(page, cellXY(L1, goal[0], goal[1]),
    (x) => x.dbg === 'refuse_far', 15000,
    (x) => x.dbg !== 'refuse_far' && num(x, 'turn') === 0);
  check('tap far cell refused, no turn spent',
    s.dbg === 'refuse_far' && num(s, 'turn') === 0 &&
    num(s, 'refusals') === 1, s._title);
  let reef = null;
  for (const [dx, dy] of [[1, 0], [0, -1], [0, 1], [-1, 0]]) {
    const cx = start[0] + dx, cy = start[1] + dy;
    if (L1.rows[cy] && L1.rows[cy][cx] === '#') reef = [cx, cy];
  }
  s = await clickOnce(page, cellXY(L1, reef[0], reef[1]),
    (x) => x.dbg === 'refuse_reef', 15000,
    (x) => x.dbg !== 'refuse_reef' && num(x, 'turn') === 0);
  check('tap adjacent reef refused, no turn spent',
    s.dbg === 'refuse_reef' && num(s, 'turn') === 0 &&
    num(s, 'refusals') === 2, s._title);

  // Manual step east, arrow-key step east, undo, wait, undo.
  s = await clickOnce(page, cellXY(L1, start[0] + 1, start[1]),
    (x) => num(x, 'turn') === 1 && num(x, 'x') === start[0] + 1, 15000,
    (x) => num(x, 'turn') === 0);
  check('manual step east (turn 1, ember burned)',
    num(s, 'turn') === 1 && num(s, 'fuel') === L1.fuel - 1, s._title);
  await sleep(700);
  await shot(page, '04-move.png');
  s = await tapKeyExpect(page, 'ArrowRight',
    (x) => num(x, 'turn') === 2 && num(x, 'x') === start[0] + 2, 10000);
  check('arrow key steps east (turn 2)', num(s, 'turn') === 2, s._title);
  s = await clickOnce(page, XY.undo,
    (x) => num(x, 'turn') === 1, 15000,
    (x) => num(x, 'turn') === 2);
  check('UNDO rewinds the step', num(s, 'turn') === 1 &&
    num(s, 'undos') === 1, s._title);
  s = await clickOnce(page, XY.wait,
    (x) => num(x, 'turn') === 2, 15000,
    (x) => num(x, 'turn') === 1);
  check('WAIT advances one turn', num(s, 'turn') === 2 &&
    num(s, 'waits') === 1, s._title);
  s = await tapKeyExpect(page, 'z', (x) => num(x, 'turn') === 1, 10000);
  check('Z undoes the wait', num(s, 'turn') === 1, s._title);

  // Pause/resume + mute via keys and HUD.
  s = await tapKeyExpect(page, 'p', (x) => x.paused === '1');
  check('P pauses in play', s.paused === '1', s._title);
  s = await tapKeyExpect(page, 'p', (x) => x.paused === '0');
  check('P resumes in play', s.paused === '0', s._title);
  const muteBefore = (await state(page)).muted;
  s = await clickOnce(page, XY.hudMute, (x) => x.muted !== muteBefore,
    20000, (x) => x.muted === muteBefore);
  check('HUD sound button toggles mute', s.muted !== muteBefore,
    'muted ' + muteBefore + ' -> ' + s.muted);
  s = await clickOnce(page, XY.hudMute, (x) => x.muted === muteBefore,
    20000, (x) => x.muted !== muteBefore);
  check('HUD sound button toggles mute back', s.muted === muteBefore,
    s._title);
  await refocus(page);
  s = await tapKeyExpect(page, 'm', (x) => x.muted !== muteBefore, 10000);
  check('M key toggles mute', s.muted !== muteBefore,
    'muted ' + muteBefore + ' -> ' + s.muted + ' dbg=' + s.dbg);
  s = await tapKeyExpect(page, 'm', (x) => x.muted === muteBefore, 10000);
  check('M key toggles mute back', s.muted === muteBefore, s._title);

  // Space waits, Z undoes.
  const turnK = num(await state(page), 'turn');
  s = await tapKeyExpect(page, ' ', (x) => num(x, 'turn') === turnK + 1, 10000);
  check('Space waits one turn', num(s, 'turn') === turnK + 1, s._title);
  s = await tapKeyExpect(page, 'z', (x) => num(x, 'turn') === turnK, 10000);
  check('Z undoes the wait', num(s, 'turn') === turnK, s._title);

  // R restarts fresh; waiting past dusk loses (brazier keeps ember
  // full at the start jetty, so the deadline is what kills).
  s = await tapKeyExpect(page, 'r',
    (x) => x.screen === 'play' && num(x, 'turn') === 0 &&
      num(x, 'fuel') === L1.fuel && x.phase === 'play');
  check('R restarts level fresh (turn 0, ember full)',
    num(s, 'turn') === 0 && num(s, 'fuel') === L1.fuel, s._title);
  for (let i = 0; i < L1.deadline + 4; i++) {
    s = await state(page);
    if (s.screen === 'lose') break;
    const before = num(s, 'turn');
    s = await clickOnce(page, XY.wait,
      (x) => num(x, 'turn') > before || x.screen === 'lose', 12000,
      (x) => num(x, 'turn') === before && x.screen === 'play');
  }
  s = await waitState(page, (x) => x.screen === 'lose', 30000, true);
  check('waiting past dusk loses L1 (reason dusk)',
    s.screen === 'lose' && s.reason === 'dusk', s._title);
  await shot(page, '05-lose.png');

  // TRY AGAIN back to a fresh crossing.
  s = await clickExpect(page, XY.losePrimary,
    (x) => x.screen === 'play' && x.phase === 'play' &&
      num(x, 'turn') === 0 && num(x, 'fuel') === L1.fuel);
  check('TRY AGAIN returns to fresh crossing', s.screen === 'play', s._title);

  // Autoplay bot wins L1 at exact predicted score/finish, 3 stars.
  s = await setBot(page, true);
  check('A toggles autoplay bot on', s.auto === '1', s._title);
  s = await waitState(page, (x) => x.screen === 'win' || x.screen === 'lose',
    180000, true);
  check('autoplay wins L1 exact bot score/finish, mission, 3 stars',
    s.screen === 'win' && num(s, 'score') === L1.bot &&
    num(s, 'finish') === L1.botFinish && s.missionok === '1' &&
    num(s, 'stars') === 3, s._title);
  await sleep(600);
  await shot(page, '06-win.png');

  // NEXT LEVEL -> L2; HUD MENU -> title; unlock saved in-session.
  const nextAd = observeAd(page, 30000,
    'level-complete interstitial pauses then resumes');
  s = await clickExpect(page, XY.winNext,
    (x) => x.screen === 'play' && num(x, 'level') === 2);
  await nextAd;
  check('NEXT LEVEL starts L2', num(s, 'level') === 2 && s.phase === 'play',
    s._title);
  s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
  check('HUD MENU returns to title, L2 unlocked in save',
    s.screen === 'title' && num(s, 'unlocked') >= 2, s._title);

  // Level select: pick L2, back out.
  s = await clickExpect(page, XY.titleLevels, (x) => x.screen === 'levels');
  check('LEVELS opens level select', s.screen === 'levels', s._title);
  await shot(page, '07-levels.png');
  s = await clickExpect(page, levelXY(2),
    (x) => x.screen === 'play' && num(x, 'level') === 2);
  check('level select picks unlocked L2', num(s, 'level') === 2, s._title);
  s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
  check('MENU from L2 back to title', s.screen === 'title', s._title);

  // U unlocks all; L12 spot check; bot wins L12 exact too.
  s = await tapKeyExpect(page, 'u', (x) => num(x, 'unlocked') === 12);
  check('U unlocks all 12 levels (QA aid)', num(s, 'unlocked') === 12,
    s._title);
  s = await clickExpect(page, XY.titleLevels, (x) => x.screen === 'levels');
  s = await clickExpect(page, levelXY(12),
    (x) => x.screen === 'play' && num(x, 'level') === 12);
  check('L12 starts (deadline/fuel match generator)',
    num(s, 'level') === 12 && num(s, 'deadline') === DEFS[12].deadline &&
    num(s, 'fuel') === DEFS[12].fuel, s._title);
  await sleep(600);
  await shot(page, '08-l12.png');
  s = await setBot(page, true);
  s = await waitState(page, (x) => x.screen === 'win' || x.screen === 'lose',
    240000, true);
  check('autoplay wins L12 exact bot score/finish, mission, 3 stars',
    s.screen === 'win' && num(s, 'score') === DEFS[12].bot &&
    num(s, 'finish') === DEFS[12].botFinish && s.missionok === '1' &&
    num(s, 'stars') === 3, s._title);
  s = await clickExpect(page, [568, 116], (x) => x.screen === 'title');
  check('MENU from L12 win back to title', s.screen === 'title', s._title);

  // Endless wave 1: autoplay wins.
  s = await clickExpect(page, XY.titleEndless,
    (x) => x.screen === 'play' && x.endless === '1' && num(x, 'wave') === 1);
  check('ENDLESS starts wave 1', s.endless === '1' &&
    num(s, 'wave') === 1 && num(s, 'deadline') > 0, s._title);
  await sleep(600);
  await shot(page, '09-endless.png');
  s = await setBot(page, true);
  s = await waitState(page, (x) => x.screen === 'win' || x.screen === 'lose',
    240000, true);
  check('autoplay wins endless wave 1 (mission complete)',
    s.screen === 'win' && s.missionok === '1' && num(s, 'score') > 0,
    s._title);
  const waveAd = observeAd(page, 30000,
    'endless NEXT NIGHT interstitial pauses then resumes');
  s = await clickExpect(page, XY.winNext,
    (x) => x.screen === 'play' && num(x, 'wave') === 2);
  await waveAd;
  check('NEXT NIGHT starts endless wave 2', num(s, 'wave') === 2, s._title);
  s = await tapKeyExpect(page, 'p', (x) => x.paused === '1');
  check('P pauses in endless', s.paused === '1', s._title);
  s = await tapKeyExpect(page, 'p', (x) => x.paused === '0');
  check('P resumes in endless', s.paused === '0', s._title);
  const muteE = (await state(page)).muted;
  s = await tapKeyExpect(page, 'm', (x) => x.muted !== muteE, 10000);
  check('M toggles mute in endless', s.muted !== muteE, s._title);
  s = await tapKeyExpect(page, 'm', (x) => x.muted === muteE, 10000);
  check('M toggles mute back in endless', s.muted === muteE, s._title);
  s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
  check('MENU from endless back to title', s.screen === 'title', s._title);

  // Endless: 3 dusk-missed nights end the run, NEW RUN restarts.
  s = await clickExpect(page, XY.titleEndless,
    (x) => x.screen === 'play' && x.endless === '1' && num(x, 'wave') === 1);
  check('ENDLESS new run wave 1, fails reset',
    num(s, 'wave') === 1 && num(s, 'fails') === 0, s._title);
  for (let fail = 1; fail <= 3; fail++) {
    for (let i = 0; i < 30; i++) {
      s = await state(page);
      if (s.screen === 'lose') break;
      const before = num(s, 'turn');
      s = await clickOnce(page, XY.wait,
        (x) => num(x, 'turn') > before || x.screen === 'lose', 12000,
        (x) => num(x, 'turn') === before && x.screen === 'play');
    }
    s = await waitState(page, (x) => x.screen === 'lose', 30000, true);
    check('endless dusk-missed night loses ' + fail + ' (fails=' + fail + ')',
      s.screen === 'lose' && num(s, 'fails') === fail &&
      s.reason === 'dusk', s._title);
    if (fail < 3) {
      s = await clickExpect(page, XY.losePrimary,
        (x) => x.screen === 'play' && num(x, 'wave') === fail + 1);
      check('NEXT NIGHT after fail ' + fail + ' starts wave ' + (fail + 1),
        num(s, 'wave') === fail + 1, s._title);
    }
  }
  await shot(page, '10-runover.png');
  s = await clickExpect(page, XY.runoverNewRun,
    (x) => x.screen === 'play' && x.endless === '1' && num(x, 'wave') === 1);
  check('NEW RUN restarts endless at wave 1, fails reset',
    num(s, 'wave') === 1 && num(s, 'fails') === 0, s._title);
  s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
  check('MENU from new run back to title', s.screen === 'title', s._title);

  // Enter on title = PLAY (primary button).
  s = await tapKeyExpect(page, 'Enter',
    (x) => x.screen === 'play', 20000);
  check('Enter on title starts play', s.screen === 'play', s._title);
  s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
  check('final MENU back to title', s.screen === 'title', s._title);

  // Player sound toggle: invoke declared handlers both ways.
  {
    const ownMuted = (await state(page)).muted;
    await page.evaluate(() => { if (window.GamePix && window.GamePix.soundOff) window.GamePix.soundOff(); });
    s = await waitState(page, (x) => x.pmuted === '1', 15000, true);
    check('soundOff handler mutes (pmuted=1, own mute unchanged)',
      s.pmuted === '1' && s.muted === ownMuted, s._title);
    await page.evaluate(() => { if (window.GamePix && window.GamePix.on) window.GamePix.on.soundOn(); });
    s = await waitState(page, (x) => x.pmuted === '0', 15000, true);
    check('soundOn handler unmutes (pmuted=0, own mute unchanged)',
      s.pmuted === '0' && s.muted === ownMuted, s._title);
    check('no "soundOff function not declared" warning in logs',
      !logs.some((l) => /soundOff function not declared/i.test(l)),
      logs.filter((l) => /soundOff/i.test(l)).slice(0, 2).join(' | '));
  }

  // Save/load across reload: force muted=1, IDBFS wait, reload.
  {
    if ((await state(page)).muted !== '1') {
      await tapKeyExpect(page, 'm', (x) => x.muted === '1', 30000);
    }
    const mutedSaved = (await state(page)).muted;
    const unlockedSaved = (await state(page)).unlocked;
    await sleep(5000);
    const idbKeys = await page.evaluate(async () => {
      try {
        const dbs = await indexedDB.databases();
        let out = dbs.map((d) => d.name + ':' + d.version).join(',');
        for (const d of dbs) {
          out += await new Promise((res) => {
            const rq = indexedDB.open(d.name);
            rq.onsuccess = () => {
              const db = rq.result; const stores = [...db.objectStoreNames];
              let str = ' stores=' + stores.join('/');
              let pending = stores.length; if (!pending) return res(str);
              for (const st of stores) {
                const kr = db.transaction(st, 'readonly').objectStore(st).getAllKeys();
                kr.onsuccess = () => { str += ' ' + st + ' keys=' + JSON.stringify(kr.result).slice(0, 400); if (--pending === 0) res(str); };
                kr.onerror = () => { if (--pending === 0) res(str); };
              }
            };
            rq.onerror = () => res(' open-err');
          });
        }
        return out;
      } catch (e) { return 'err ' + e.message; }
    }).catch((e) => 'err ' + e.message);
    console.log('indexedDB before reload:', idbKeys);
    check('save file present in IndexedDB persistent mount (ember-bell)',
      /ember-bell/.test(idbKeys), idbKeys.slice(0, 300));
    await page.reload({ waitUntil: 'load' });
    await sleep(2000);
    await page.evaluate(() => {
      if (location.protocol !== 'file:') return;
      const w = document.getElementById('running-from-file-warning');
      if (w) w.style.display = 'none';
      EngineLoader.load('canvas', 'EmberBell');
    });
    await sleep(9000);
    s = await waitState(page, (x) => x.screen === 'title', 30000, true);
    check('save/load: muted + unlocked persist across reload',
      s.screen === 'title' && s.muted === mutedSaved && mutedSaved === '1' &&
      num(s, 'unlocked') >= parseInt(unlockedSaved || '1'),
      'screen=' + s.screen + ' muted ' + mutedSaved + ' -> ' + s.muted +
      ' unlocked ' + unlockedSaved + ' -> ' + s.unlocked);
    check('GamePix loaded() reported again after reload',
      (await gpxFlag(page, '__gpx_loaded_called')) === 1,
      'flag=' + (await gpxFlag(page, '__gpx_loaded_called')));
    check('soundOff/soundOn still declared after reload',
      await page.evaluate(() => !!(window.GamePix &&
        typeof window.GamePix.soundOff === 'function' && window.GamePix.on &&
        typeof window.GamePix.on.soundOn === 'function')).catch(() => false), '');
  }

  const realErrors = errors.filter((e) =>
    !/favicon/i.test(e) &&
    !/gamepix/i.test(e) &&
    !/frame-ancestors|Framing .* violates/i.test(e) &&
    !/ERR_TIMED_OUT/.test(e) &&
    !/^CONSOLE: Failed to load resource/.test(e) &&
    !/imasdk|IMA/i.test(e) &&
    !/\[object Object\]|object%20Object/i.test(e) &&
    !/pubmatic|googlesyndication|doubleclick|googleads|adsense/i.test(e) &&
    !/Failed to fetch/.test(e) &&
    !/headerlift/i.test(e) &&
    !/loudecho|X-Frame-Options/i.test(e));
  check('no page/console errors (excluding favicon 404 + GamePix SDK noise',
    realErrors.length === 0, realErrors.slice(0, 5).join(' | '));

  const passed = results.filter((r) => r.ok).length;
  console.log('\nVERIFY ' + passed + '/' + results.length + ' PASS');
  fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({
    passed, total: results.length, results,
    errors, logs: logs.slice(-40),
  }, null, 2));
  await browser.close();
  process.exit(passed === results.length ? 0 : 1);
})().catch(async (e) => {
  console.error('VERIFY CRASH', e);
  fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({
    passed: results.filter((r) => r.ok).length,
    total: results.length, results, crash: String(e && e.stack || e),
  }, null, 2));
  process.exit(1);
});
