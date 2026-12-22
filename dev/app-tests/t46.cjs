// v1.17.0: a GLB whose moving part is SKINNED (누아모: the whole back slides on a "Swing" joint and
// its headrest bends on a "Headrest" joint) opens in its real shape, and keeps its motion when it
// is re-skinned and saved: three.js draws the saved file at the same size as the original at rest
// and at the end of every clip, Khronos validator finds no errors, and it opens and saves again.
// usage: node t46.cjs MOTION.glb [H mm]   (an ASCII path)
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path'); const http = require('http');
const { unzipSync } = require('fflate');
const [GLB] = process.argv.slice(2);
const ROOT = path.resolve(__dirname, '../..');
const OUT = path.join(__dirname, 'out', 't46');
let failures = 0; const check = (ok, what) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });

// tiny server: the pose page imports three.js from node_modules; /f/<name> serves files from OUT
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  const file = u.startsWith('/f/') ? path.join(OUT, u.slice(3)) : path.join(ROOT, u);
  if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  const type = file.endsWith('.js') ? 'text/javascript' : file.endsWith('.html') ? 'text/html' : 'application/octet-stream';
  res.writeHead(200, { 'content-type': type }); fs.createReadStream(file).pipe(res);
});
const size = (b) => [b[3] - b[0], b[4] - b[1], b[5] - b[2]];
const same = (a, b, tol = 0.006) => size(a).every((v, k) => Math.abs(v - size(b)[k]) < tol);
const fmt = (b) => size(b).map((v) => Math.round(v * 1000)).join('x');

(async () => {
  await new Promise((r) => server.listen(0, r));
  const base = `http://127.0.0.1:${server.address().port}`;
  fs.copyFileSync(GLB, `${OUT}/input.glb`);
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const poseP = await ctx.newPage();
  poseP.on('pageerror', (e) => console.log('pose pageerror:', e.message));
  await poseP.goto(`${base}/dev/app-tests/pose.html`);
  await poseP.waitForFunction(() => window.ready);
  const poses = (name) => poseP.evaluate((u) => window.poses(u), `${base}/f/${name}`);
  const before = await poses('input.glb');
  console.log('input poses', JSON.stringify(Object.fromEntries(Object.entries(before).map(([k, v]) => [k, fmt(v)]))));

  const p = await ctx.newPage();
  p.on('pageerror', (e) => console.log('pageerror:', e.message));
  await p.goto('file://' + path.join(ROOT, 'dist/skin-studio.html'));
  await p.waitForFunction(() => window.__studio);
  const S = (f, a) => p.evaluate(f, a);
  await p.setInputFiles('#fileInput', GLB);
  await p.waitForFunction(() => window.__studio?.S.parts.length > 0 && window.__studio.S.workKey && document.getElementById('busy').hidden, null, { timeout: 300000 });
  await p.waitForTimeout(600);
  await p.locator('#stage').screenshot({ path: `${OUT}/opened.png` });
  // the worker's box (model units) has the proportions three.js draws at rest
  const info = await S(() => window.__studio.S.info?.bbox || null);
  if (info) {
    const w = [info.max[0] - info.min[0], info.max[1] - info.min[1], info.max[2] - info.min[2]];
    const r = size(before.rest), k = r[1] / w[1];
    console.log('opened box (scaled to the drawn height)', w.map((v) => Math.round(v * k * 1000)).join('x'), 'drawn', fmt(before.rest));
    check(w.every((v, i) => Math.abs(v * k - r[i]) < 0.01), 'opened in its real shape (same proportions as three.js draws it)');
  } else check(false, 'box of the opened model');
  const H = Math.round(size(before.rest)[1] * 1000);
  await p.fill('#sizeH', String(H)); await p.press('#sizeH', 'Enter');
  await p.waitForTimeout(300);
  await S(() => { const st = window.__studio; st.S.selection = new Set(st.S.parts.filter((q) => q.areaPct > 0.3).map((q) => q.id)); st.refreshAll(); });
  await p.click('[data-action="group-new"]');
  await p.click('#secMaterial .mat[data-id="leather-matte"]');
  await p.waitForTimeout(300);
  await S(() => document.querySelector('#secMaterial .chip[data-hex]')?.click());
  await p.waitForFunction(() => window.__studio.S.groups[0]?.choices.length === 1 && window.__studio.S.groups[0]?.skinShown, null, { timeout: 180000 });
  await p.locator('#stage').screenshot({ path: `${OUT}/view.png` });
  const saved = {};
  await p.exposeFunction('saveOut', (fname, b64) => {
    const buf = Buffer.from(b64, 'base64');
    if (fname.endsWith('.zip')) for (const [n, data] of Object.entries(unzipSync(new Uint8Array(buf)))) { fs.writeFileSync(`${OUT}/${n}`, data); saved[n] = 1; }
    else { fs.writeFileSync(`${OUT}/${fname}`, buf); saved[fname] = 1; }
  });
  await S(() => { const st = window.__studio; st.S.photos = false; window.__testSave = async (n, data) => { const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data); let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000)); await window.saveOut(n, btoa(s)); }; });
  await S(() => window.__studio.runExport('folder'));
  await p.waitForTimeout(800);
  const glbs = Object.keys(saved).filter((n) => n.endsWith('.glb'));
  check(glbs.length === 1, `one file saved (${glbs.join(', ')})`);
  const qc = await S(() => window.__studio.S.results.map((r) => ({ errors: r.qc?.check?.errors, warnings: r.qc?.check?.warnings, animations: r.qc?.animations })));
  console.log('checks', JSON.stringify(qc));
  check(qc.length === 1 && qc[0].errors === 0, 'Khronos validator finds no errors');
  check(qc[0]?.animations === Object.keys(before).length - 1, 'the result row counts the clips');
  fs.copyFileSync(`${OUT}/${glbs[0]}`, `${OUT}/saved.glb`);
  const after = await poses('saved.glb');
  // the saved file stands 10 mm off the floor: compare sizes, and the lift only as a shift
  for (const k of Object.keys(before)) {
    console.log(`  ${k}: before ${fmt(before[k])}  saved ${after[k] ? fmt(after[k]) : '-'}`);
    check(after[k] && same(before[k], after[k]), `${k}: same size as the original`);
    if (after[k] && k !== 'rest') {
      const mv = (q) => [q[3] - before.rest[3], q[4] - before.rest[4], q[5] - before.rest[5]];
      const ma = (q) => [q[3] - after.rest[3], q[4] - after.rest[4], q[5] - after.rest[5]];
      check(mv(before[k]).every((v, i) => Math.abs(v - ma(after[k])[i]) < 0.006), `${k}: moves the same way`);
    }
  }
  // open it again: right shape, and it saves again with its clips
  await p.setInputFiles('#fileInput', `${OUT}/saved.glb`);
  await p.waitForFunction(() => window.__studio?.S.file?.name === 'saved.glb' && window.__studio.S.parts.length > 0 && window.__studio.S.workKey && document.getElementById('busy').hidden, null, { timeout: 300000 });
  await p.waitForTimeout(600);
  await p.locator('#stage').screenshot({ path: `${OUT}/reopened.png` });
  for (const k of Object.keys(saved)) delete saved[k];
  await S(() => window.__studio.runExport('compress')).catch((e) => console.log('export2 error', e.message));
  await p.waitForTimeout(800);
  const g2 = Object.keys(saved).find((n) => n.endsWith('.glb'));
  check(!!g2, `saved again (${g2})`);
  if (g2) {
    fs.copyFileSync(`${OUT}/${g2}`, `${OUT}/again.glb`);
    const again = await poses('again.glb');
    for (const k of Object.keys(before)) check(again[k] && same(before[k], again[k]), `saved again, ${k}: same size`);
  }
  await b.close(); server.close();
  console.log(failures ? `${failures} FAILED` : 'ALL PASS');
  process.exit(failures ? 1 : 0);
})();
