// Ember Bell - full-gameplay sweep: autoplay bot must win ALL
// 12 levels with mission complete, 3 stars, exact bot score/finish
// from tools/gen_levels.py (via main/levels.lua).
// Usage: node verify/sweep_levels.js
const { chromium } = require('/home/hatch/workspace/tools/pw-shot/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const http = require('http');

const OUT = __dirname;
const PROJ = path.join(OUT, '..');
const W = 1136, H = 640;
const PORT = 8937;
const XY = {
  titleLevels: [255, 178], winNext: [568, 198], winMenu: [568, 38],
  hudMenu: [1062, 616],
};
const levelXY = (n) => [218 + ((n - 1) % 4) * 240,
                        460 - Math.floor((n - 1) / 4) * 150];

function parseLevels() {
  const defs = {};
  const lua = fs.readFileSync(path.join(PROJ, 'main', 'levels.lua'), 'utf8');
  const starts = [...lua.matchAll(/number\s*=\s*(\d+), name/g)];
  starts.forEach((m, idx) => {
    const n = parseInt(m[1]);
    const block = lua.slice(m.index,
      idx + 1 < starts.length ? starts[idx + 1].index : lua.length);
    const grab = (re) => { const g = block.match(re); return g ? g[1] : null; };
    defs[n] = {
      name: grab(/name\s*=\s*"([^"]+)"/),
      bot: parseInt(grab(/bot_score\s*=\s*(\d+)/) || '0'),
      botFinish: parseInt(grab(/bot_finish\s*=\s*(\d+)/) || '0'),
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
const MIME = { '.html': 'text/html', '.js': 'text/javascript',
  '.wasm': 'application/wasm', '.json': 'application/json' };
function serveBundle(dir) {
  const server = http.createServer((req, res) => {
    let rel = decodeURIComponent(req.url.split('?')[0]);
    if (rel === '/') rel = '/index.html';
    const full = path.join(dir, rel);
    if (!full.startsWith(dir) || !fs.existsSync(full) ||
        fs.statSync(full).isDirectory()) {
      res.writeHead(404); res.end('not found'); return;
    }
    res.writeHead(200, { 'Content-Type':
      MIME[path.extname(full)] || 'application/octet-stream' });
    fs.createReadStream(full).pipe(res);
  });
  return new Promise((resolve) => {
    server.listen(PORT, '127.0.0.1', () => resolve(server));
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function guiClick(page, xy) {
  await page.mouse.move(xy[0], H - xy[1]);
  await page.mouse.down();
  await sleep(1300);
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
async function waitState(page, pred, timeoutMs) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await state(page);
    if (pred(s)) return s;
    await sleep(120);
  }
  return await state(page);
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
async function tapKey(page, key) {
  await page.keyboard.down(key);
  await sleep(350);
  await page.keyboard.up(key);
  await sleep(300);
}
const num = (s, k) => parseInt(s[k] || '0');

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
    const s = await waitState(page, (x) => x.auto === (on ? '1' : '0'), 8000);
    if (s.auto === (on ? '1' : '0')) return s;
  }
  return await state(page);
}

(async () => {
  const bundle = findBundleDir();
  if (!bundle) { console.error('No bundle under dist/html5'); process.exit(2); }
  const server = await serveBundle(bundle);
  fs.writeFileSync(path.join(OUT, 'redirect.html'),
    '<!doctype html>\n<html><body><div>redirecting to the game...</div>\n' +
    '<script>location.href = \'http://localhost:' + PORT +
    '/index.html\';</script>\n</body></html>\n');
  const url = 'file://' + path.join(OUT, 'redirect.html');
  console.log('serving', bundle, 'on http://localhost:' + PORT);

  const browser = await chromium.launch({
    executablePath: '/opt/meta-chromium/chrome',
    args: ['--no-sandbox', '--disable-dev-shm-usage',
      '--allow-file-access-from-files',
      '--use-gl=angle', '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--hatch-webgl-allowed-domains-file=' + path.join(OUT, 'webgl-policy-all.txt'),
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
  page.on('pageerror', (e) => {
    if (!e.message.includes('browsingTopics')) {
      errors.push('PAGEERROR: ' + e.message);
    }
  });
  page.on('console', (m) => {
    const t = m.text();
    if (t.includes('HeaderLift') || t.includes('Headerlift') ||
        t.includes('Cross-Origin-Opener') ||
        t.includes('browsingTopics')) return;
    // GD ad-network noise (generic resource errors carry no URL;
    // localhost game failures would surface as page errors/state).
    if (t.includes('Failed to load resource')) return;
    if (t.includes('imasdk') || t.includes('CORS policy')) return;
    if (m.type() === 'error') errors.push('CONSOLE: ' + t.slice(0, 300));
  });

  await page.goto(url, { waitUntil: 'load', timeout: 120000 });
  await sleep(9000);
  let s = await waitState(page, (x) => x.screen === 'title', 30000);
  console.log('title:', s._title);
  // U unlock all, then pick L1 from level select.
  for (let i = 0; i < 3 && num(s, 'unlocked') !== 12; i++) {
    await tapKey(page, 'u');
    s = await waitState(page, (x) => num(x, 'unlocked') === 12, 8000);
  }
  console.log('unlocked:', s.unlocked);
  s = await clickExpect(page, XY.titleLevels, (x) => x.screen === 'levels');
  s = await clickExpect(page, levelXY(1),
    (x) => x.screen === 'play' && num(x, 'level') === 1);

  const rows = [];
  for (let n = 1; n <= 12; n++) {
    const def = DEFS[n];
    if (!(s.screen === 'play' && num(s, 'level') === n)) {
      // Recover via level select.
      if (s.screen === 'play') {
        s = await clickExpect(page, XY.hudMenu, (x) => x.screen === 'title');
      } else if (s.screen === 'win') {
        s = await clickExpect(page, XY.winMenu, (x) => x.screen === 'title');
      }
      s = await clickExpect(page, XY.titleLevels, (x) => x.screen === 'levels');
      s = await clickExpect(page, levelXY(n),
        (x) => x.screen === 'play' && num(x, 'level') === n);
    }
    s = await setBot(page, true);
    console.log('  bot on L' + n + ':', s._title);
    s = await waitState(page,
      (x) => x.screen === 'win' || x.screen === 'lose', 240000);
    const ok = s.screen === 'win' && num(s, 'score') === def.bot &&
      num(s, 'finish') === def.botFinish &&
      s.missionok === '1' && num(s, 'stars') === 3;
    rows.push({ level: n, name: def.name, ok,
      score: num(s, 'score'), expectedScore: def.bot,
      finish: num(s, 'finish'), expectedFinish: def.botFinish,
      stars: num(s, 'stars'), missionok: s.missionok,
      screen: s.screen });
    console.log((ok ? 'PASS' : 'FAIL') + ' L' + n + ' ' + def.name +
      ' score=' + s.score + '/' + def.bot + ' finish=' + s.finish +
      '/' + def.botFinish +
      ' stars=' + s.stars + ' mission=' + s.missionok);
    if (n < 12) {
      s = await clickExpect(page, XY.winNext,
        (x) => x.screen === 'play' && num(x, 'level') === n + 1);
    }
  }
  const passed = rows.filter((r) => r.ok).length;
  const realErrors = errors.filter((e) =>
    !/favicon|gamedistribution|doubleclick|googlesyndication|pubmatic|mixed content|Failed to fetch/i.test(e));
  console.log('\nSWEEP ' + passed + '/12 PASS, errors=' + realErrors.length);
  if (realErrors.length) console.log(realErrors.slice(0, 5).join('\n'));
  fs.writeFileSync(path.join(OUT, 'sweep_results.json'), JSON.stringify({
    passed, total: 12, rows, errors: realErrors,
  }, null, 2));
  await browser.close();
  server.close();
  process.exit(passed === 12 && realErrors.length === 0 ? 0 : 1);
})().catch((e) => {
  console.error('SWEEP CRASH', e);
  process.exit(1);
});
