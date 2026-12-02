// v1.12: a model turned about the vertical axis (photo-to-3D files often are) gets a notice in 1번
// with the angle; 바로 세우기 reopens it squarely (footprint smallest, sides along X / Z), the turn
// is remembered for the file (reopening it stands it up again), 원래 방향으로 undoes it, a manual turn
// adds to it, and a saved GLB stands squarely at the size typed (W / D now the furniture's own).
// usage: node t39.cjs TURNED.glb H [W D] [OUT_NAME]   (an ASCII path; see dev/README)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { unzipSync } = require('fflate');
const [GLB, H, W, D, NAME = 't39'] = process.argv.slice(2);
const OUT = path.join(__dirname, 'out', NAME);
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
const log = (...a) => console.log(...a);
let failures = 0;
const check = (ok, what) => { log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };

(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => log('pageerror:', e.message));
  p.on('console', (m) => { if (/error|오류/i.test(m.text())) log('console:', m.text().slice(0, 300)); });
  await p.goto('file://' + path.resolve(__dirname, '../../dist/skin-studio.html'));
  await p.waitForFunction(() => window.__studio);
  const S = (f, a) => p.evaluate(f, a);
  const settle = async (turned) => {
    await p.waitForFunction((turned) => { const st = window.__studio?.S; return st?.workKey && st.parts.length > 0 && !!st.turned === turned && document.getElementById('busy').hidden; }, turned, { timeout: 300000 });
    await p.waitForTimeout(500);
  };
  const state = () => S(() => {
    const s = window.__studio.S, bb = s.info.bbox;
    return { yaw: s.info.yaw, turned: s.turned ? { deg: s.turned.deg } : null, ext: [0, 1, 2].map((k) => bb.max[k] - bb.min[k]), axes: s.axes,
      box: document.querySelector('.turn-box')?.className || '', boxText: document.querySelector('.turn-box')?.textContent.replace(/\s+/g, ' ').trim() || '', size: { ...s.size } };
  });

  await p.setInputFiles('#fileInput', GLB);
  await settle(false);
  let st = await state();
  log('opened: yaw', JSON.stringify(st.yaw), '| box:', st.boxText);
  check(Math.abs(st.yaw.deg) >= 0.5 && st.yaw.gain >= 0.02, `turn found (${st.yaw.deg}°, footprint -${(st.yaw.gain * 100).toFixed(1)}%)`);
  check(/warn/.test(st.box) && st.boxText.includes('바로 세우기'), 'notice with 바로 세우기 shown');
  await p.locator('#secInfo').screenshot({ path: `${OUT}/1_notice.png` });
  const turn0 = st.yaw.deg;

  await p.click('[data-action="turn-fix"]');
  await settle(true);
  st = await state();
  log('straightened: turned', JSON.stringify(st.turned), 'yaw now', JSON.stringify(st.yaw), 'ext', st.ext.map((v) => v.toFixed(3)).join(' x '), 'axes', JSON.stringify(st.axes));
  check(Math.abs(st.turned.deg - turn0) < 0.01, 'turned by the angle found');
  check(Math.abs(st.yaw.deg) < 0.5 || st.yaw.gain < 0.002, 'no turn left');
  check(/ok/.test(st.box), 'notice says it was straightened');
  await p.locator('#secInfo').screenshot({ path: `${OUT}/2_straight.png` });
  await p.screenshot({ path: `${OUT}/2_screen.png` });

  // reopening the same file stands it up again by itself
  await p.setInputFiles('#fileInput', GLB);
  await settle(true);
  st = await state();
  check(Math.abs(st.turned.deg - turn0) < 0.01, 'reopening the file straightens it again (remembered)');

  // manual turn adds to it, undo goes back
  await p.click('.turn-manual summary');
  await p.fill('#turnDeg', '5');
  await p.click('[data-action="turn-manual"]');
  await p.waitForFunction((d) => Math.abs((window.__studio.S.turned?.deg || 0) - d) < 0.01 && document.getElementById('busy').hidden, turn0 + 5, { timeout: 300000 });
  await p.waitForTimeout(500);
  st = await state();
  check(Math.abs(st.yaw.deg + 5) < 0.6, `manual +5° leaves a -5° turn to fix (${st.yaw.deg}°)`);
  await p.click('[data-action="turn-fix"]');
  await p.waitForFunction((d) => Math.abs((window.__studio.S.turned?.deg || 0) - d) < 0.3 && document.getElementById('busy').hidden, turn0, { timeout: 300000 });
  await p.waitForTimeout(500);
  st = await state();
  check(Math.abs(st.turned.deg - turn0) < 0.3, `바로 세우기 again comes back to ${turn0}° (${st.turned.deg}°)`);

  // size and save
  await p.fill('#sizeH', String(H)); await p.press('#sizeH', 'Enter'); await p.waitForTimeout(300);
  if (W && D) {
    await p.click('#sizeLock'); await p.waitForTimeout(300);
    await p.fill('#sizeW', String(W)); await p.press('#sizeW', 'Enter');
    await p.fill('#sizeD', String(D)); await p.press('#sizeD', 'Enter'); await p.waitForTimeout(300);
  }
  st = await state();
  log('size', JSON.stringify(st.size));
  const saved = [];
  await p.exposeFunction('saveOut', (fname, b64) => { fs.writeFileSync(`${OUT}/${fname}`, Buffer.from(b64, 'base64')); saved.push(fname); });
  await S(() => { window.__testSave = async (n, data) => { const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data); let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000)); await window.saveOut(n, btoa(s)); }; });
  await S(() => window.__studio.runExport('compress')).catch((e) => log('export error', e.message));
  await p.waitForTimeout(800);
  log('saved', saved.join(', '));
  for (const f of saved.filter((f) => f.endsWith('.zip'))) for (const [n, d] of Object.entries(unzipSync(fs.readFileSync(`${OUT}/${f}`)))) { fs.writeFileSync(`${OUT}/${path.basename(n)}`, d); saved.push(path.basename(n)); }
  const glb = saved.find((f) => f.endsWith('.glb'));
  check(!!glb, 'a GLB was saved');
  fs.writeFileSync(`${OUT}/result.json`, JSON.stringify({ glb, H: +H, W: W ? +W : null, D: D ? +D : null, turn0 }));
  await b.close();
  log(failures ? `${failures} FAIL` : 'ALL PASS');
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error('TEST FAILED', e); process.exit(1); });
