// Load delivered GLBs in Google model-viewer 3.5.0 (the version of the placement site) with the meshopt decoder,
// in headless Chromium, and report: loaded?, animation clips, on-screen size, console errors + one screenshot each.
//
//   node tools/viewer_check.cjs <out.json> <shots_dir> a.glb [b.glb ...]
// For files with clips: plays the first clip, jumps to its END pose, takes a second screenshot and reports
// after_play.moved = the picture really changed (so "has a clip" is not mistaken for "moves in the viewer").
// Needs playwright (global or local; see SKILL.md setup) and this package's node_modules (model-viewer, meshoptimizer,
// sharp). No CDN is used.  Exit code: 0 all loaded, 3 some failed to load, anything else = the test itself did not run.
const http = require('http');
const fs = require('fs');
const path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  console.error('viewer_check: cannot load playwright (' + e.code + '). Install it once: npm run viewer-setup  (skip where it is preinstalled; set NODE_PATH to the global node_modules)');
  process.exit(4);
}
const sharp = require('sharp');
async function pictureDiff(a, b) {            // mean absolute difference of two screenshots, 0..255
  const [x, y] = await Promise.all([a, b].map((p) => sharp(p).removeAlpha().resize(300, 233, { fit: 'fill' }).raw().toBuffer()));
  let s = 0;
  for (let i = 0; i < x.length; i++) s += Math.abs(x[i] - y[i]);
  return s / x.length;
}

const [outJson, shotsDir, ...files] = process.argv.slice(2);
const PKG = path.join(__dirname, '..');
const MV = path.join(PKG, 'node_modules/@google/model-viewer/dist/model-viewer-umd.min.js');
const DEC = path.join(PKG, 'node_modules/meshoptimizer/meshopt_decoder.js');
const PAGE = `<!doctype html><meta charset="utf-8"><body style="margin:0;background:#f6f3ee">
<script src="/mv.js"></script>
<script>customElements.get('model-viewer').meshoptDecoderLocation = '/dec.js';</script>
<model-viewer id="v" camera-orbit="30deg 78deg auto" field-of-view="20deg" interaction-prompt="none" shadow-intensity="1"
 style="width:900px;height:700px;background:#f6f3ee"></model-viewer></body>`;

(async () => {
  const server = http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split('?')[0]);
    if (u === '/') { res.setHeader('content-type', 'text/html'); return res.end(PAGE); }
    const f = u === '/mv.js' ? MV : u === '/dec.js' ? DEC : u.startsWith('/glb/') ? files[Number(u.slice(5))] : null;
    if (!f || !fs.existsSync(f)) { res.statusCode = 404; return res.end(); }
    res.setHeader('content-type', f.endsWith('.js') ? 'text/javascript' : 'model/gltf-binary');
    fs.createReadStream(f).pipe(res);
  }).listen(0, '127.0.0.1');
  await new Promise((r) => server.once('listening', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  fs.mkdirSync(shotsDir, { recursive: true });
  const results = [];
  for (let i = 0; i < files.length; i++) {
    const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
    const errors = [];
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    page.on('pageerror', (e) => errors.push('PAGEERROR ' + e.message));
    await page.goto(base + '/');
    const r = { file: path.basename(files[i]), loaded: false };
    try {
      r.info = await page.evaluate(async (src) => {
        const v = document.getElementById('v');
        const done = new Promise((res, rej) => { v.addEventListener('load', res, { once: true }); v.addEventListener('error', (e) => rej(new Error(JSON.stringify(e.detail))), { once: true }); });
        v.src = src;
        await Promise.race([done, new Promise((_, rej) => setTimeout(() => rej(new Error('load timeout 60 s')), 60000))]);
        const d = v.getDimensions();
        return { animations: v.availableAnimations, dims_mm: [d.x, d.y, d.z].map((x) => Math.round(x * 10000) / 10), version: customElements.get('model-viewer').version || null };
      }, `/glb/${i}`);
      r.loaded = true;
      await page.waitForTimeout(1200);
      const shot = path.join(shotsDir, path.basename(files[i]).replace(/\.glb$/i, '') + '.png');
      await page.locator('#v').screenshot({ path: shot });
      r.screenshot = shot;
      if (r.info.animations.length) {         // play the first clip to its end and report the size again
        r.after_play = await page.evaluate(async () => {
          const v = document.getElementById('v');
          v.animationName = v.availableAnimations[0];
          v.play({ repetitions: 1 });
          await new Promise((res) => { v.addEventListener('finished', res, { once: true }); setTimeout(res, (v.duration || 3) * 1000 + 1500); });
          v.pause();
          const reached = v.currentTime;
          v.currentTime = Math.max(0, (v.duration || 0) - 0.001);      // the END pose, whatever the playback reached (clips may loop)
          await new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(res)));
          return { clip: v.animationName, duration: v.duration, time_reached_by_play: reached, time_shown: v.currentTime };
        });
        await page.waitForTimeout(600);
        const shot2 = shot.replace(/\.png$/, '_played.png');
        await page.locator('#v').screenshot({ path: shot2 });
        r.screenshot_played = shot2;
        r.after_play.picture_diff = Math.round((await pictureDiff(shot, shot2)) * 100) / 100;
        r.after_play.moved = r.after_play.picture_diff > 0.4;
      }
    } catch (e) { r.error = String(e.message || e).slice(0, 300); }
    r.console_errors = errors.slice(0, 5);
    results.push(r);
    await page.close();
  }
  await browser.close();
  server.close();
  fs.writeFileSync(outJson, JSON.stringify(results, null, 1));
  for (const r of results) console.log(r.loaded ? 'LOADED' : 'FAILED', r.file, JSON.stringify(r.info || r.error), r.console_errors.length ? 'console errors: ' + r.console_errors.length : '');
  process.exit(results.every((r) => r.loaded) ? 0 : 3);
})();
