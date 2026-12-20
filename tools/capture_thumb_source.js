// Ember Bell: capture a clean mid-game L12 screenshot for GD
// thumbnails (mission banner expired, bot has built/moved, no
// overlay). Usage: node tools/capture_thumb_source.js
// Writes verify/11-thumb-source.png (1136x640, real gameplay).
const { chromium } = require('/home/hatch/workspace/tools/pw-shot/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const http = require('http');

const PROJ = path.join(__dirname, '..');
const OUT = path.join(PROJ, 'verify');
const PORT = 8938;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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
  '.wasm': 'application/wasm', '.css': 'text/css', '.png': 'image/png',
  '.json': 'application/json' };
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
async function state(page) {
  const title = await page.title();
  const m = { _title: title };
  title.split('|').forEach((part) => {
    const kv = part.split('=');
    if (kv.length === 2) m[kv[0]] = kv[1];
  });
  return m;
}
async function waitState(page, pred, timeoutMs) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await state(page);
    if (pred(s)) return s;
    await sleep(150);
  }
  return await state(page);
}
async function clickHold(page, xy, pred, timeoutMs) {
  await page.mouse.move(xy[0], 640 - xy[1]);
  await page.mouse.down();
  const t0 = Date.now();
  let s = await state(page);
  while (Date.now() - t0 < (timeoutMs || 12000)) {
    s = await state(page);
    if (pred(s)) break;
    await sleep(200);
  }
  await page.mouse.up();
  await sleep(400);
  return await state(page);
}
async function tapKey(page, key) {
  await page.evaluate(() => {
    const c = document.getElementById('canvas') ||
      document.querySelector('canvas');
    if (c) { c.setAttribute('tabindex', '0'); c.focus(); }
  }).catch(() => {});
  await page.keyboard.down(key);
  await sleep(500);
  await page.keyboard.up(key);
  await sleep(400);
}

(async () => {
  const bundle = findBundleDir();
  if (!bundle) { console.error('No bundle under dist/html5'); process.exit(2); }
  const server = await serveBundle(bundle);
  fs.writeFileSync(path.join(OUT, 'redirect.html'),
    '<!doctype html>\n<html><body><div>redirecting to the game...</div>\n' +
    '<script>location.href = \'http://localhost:' + PORT +
    '/index.html\';</script>\n</body></html>\n');
  const browser = await chromium.launch({
    executablePath: '/opt/meta-chromium/chrome',
    args: ['--no-sandbox', '--disable-dev-shm-usage',
      '--allow-file-access-from-files',
      '--use-gl=angle', '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--hatch-webgl-allowed-domains-file=' + path.join(OUT, 'webgl-policy-all.txt'),
      '--hatch-webgl-allowed-domains-sha256=8097045f0459c96c4cdc76e3a1af4e0f43f640b4b59c43d6db35e3641c0264c6',
      '--autoplay-policy=no-user-gesture-required',
      '--proxy-server=http://127.0.0.1:3129',
      '--proxy-bypass-list=localhost,127.0.0.1',
      '--single-process', '--ignore-certificate-errors'],
  });
  const page = await browser.newPage({
    viewport: { width: 1136, height: 640 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(OUT, 'redirect.html'),
    { waitUntil: 'load', timeout: 120000 });
  await sleep(9000);
  let s = await waitState(page, (x) => x.screen === 'title', 30000);
  for (let i = 0; i < 5 && s.unlocked !== '12'; i++) {
    await tapKey(page, 'u');
    s = await waitState(page, (x) => x.unlocked === '12', 8000);
  }
  s = await clickHold(page, [255, 178], (x) => x.screen === 'levels');
  // L12 button: col 3, row 2.
  s = await clickHold(page, [938, 160],
    (x) => x.screen === 'play' && x.level === '12');
  console.log('L12:', s._title);
  // Bot on, let it cross partway (banner expires meanwhile).
  for (let i = 0; i < 8 && s.auto !== '1'; i++) {
    await tapKey(page, 'a');
    s = await waitState(page, (x) => x.auto === '1', 6000);
  }
  s = await waitState(page,
    (x) => parseInt(x.turn || '0') >= 10 || x.screen === 'win', 120000);
  console.log('mid-game:', s._title);
  // Bot off so the frame is stable, settle animations.
  for (let i = 0; i < 8 && s.auto !== '0'; i++) {
    await tapKey(page, 'a');
    s = await waitState(page, (x) => x.auto === '0', 6000);
  }
  await sleep(1500);
  const out = path.join(OUT, '11-thumb-source.png');
  await page.screenshot({ path: out, timeout: 120000 });
  console.log('wrote', out, (await state(page))._title);
  await browser.close();
  server.close();
})().catch((e) => { console.error('CAPTURE CRASH', e); process.exit(1); });
