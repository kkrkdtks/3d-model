// v1.13.1: a GLB this program saved reopens at the real size it was saved at (W / D / H boxes filled
// from the file, driven by the size that was typed), not at a guess from H 800; saving it again keeps it.
// usage: node t42.cjs MODEL.glb VALUE [sizeW|sizeD|sizeH]   (an ASCII path)
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const [GLB, W = 3110, BOX = 'sizeW'] = process.argv.slice(2);
const OUT = path.join(__dirname, 'out', 't42');
let failures = 0; const check = (ok, what) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; }; fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('pageerror', (e) => console.log('pageerror:', e.message));
  await p.goto('file://' + path.resolve(__dirname, '../../dist/skin-studio.html'));
  await p.waitForFunction(() => window.__studio);
  const S = (f, a) => p.evaluate(f, a);
  const open = async (file) => { const name = path.basename(file), size = fs.statSync(file).size;
    await p.setInputFiles('#fileInput', file);
    await p.waitForFunction(({ name, size }) => { const st = window.__studio?.S; return st?.file?.name === name && st.file.size === size && st.parts.length > 0 && st.workKey && document.getElementById('busy').hidden; }, { name, size }, { timeout: 300000 });
    await p.waitForTimeout(600); };
  const state = () => S(() => { const st = window.__studio, s = st.S, bb = s.info.bbox; return { size: { ...s.size }, anchor: s.anchor, axes: s.axes, ext: [0,1,2].map(k => +(bb.max[k]-bb.min[k]).toFixed(4)), real: st.realSize ? st.realSize() : null, legend: [...document.querySelectorAll('.dim-label, .dims span')].map(e=>e.textContent).join('|') }; });
  await open(GLB);
  console.log('opened', JSON.stringify(await state()));
  await p.fill('#'+BOX, String(W)); await p.press('#'+BOX, 'Enter'); await p.waitForTimeout(600);
  console.log('typed', JSON.stringify(await state()));
  const saved = [];
  await p.exposeFunction('saveOut', (fname, b64) => { fs.writeFileSync(`${OUT}/${fname}`, Buffer.from(b64, 'base64')); saved.push(fname); });
  await S(() => { window.__testSave = async (n, data) => { const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data); let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000)); await window.saveOut(n, btoa(s)); }; });
  await S(() => window.__studio.runExport('compress')).catch((e) => console.log('export error', e.message));
  await p.waitForTimeout(800);
  console.log('saved', saved);
  const g = saved.find(n => n.endsWith('.glb'));
  fs.copyFileSync(`${OUT}/${g}`, `${OUT}/re.glb`);
  await open(`${OUT}/re.glb`);
  const r = await state(); console.log('reopened', JSON.stringify(r));
  const k = BOX.slice(-1).toLowerCase();
  check(r.size[k] === +W, `reopened file shows the typed ${k.toUpperCase()} ${W}`);
  check(r.legend.includes(`${k.toUpperCase()} ${(+W).toLocaleString('en-US')}`) || r.legend.includes(`${k.toUpperCase()} ${W}`), 'size labels in 3D show it');
  await p.locator('#secInfo').screenshot({ path: `${OUT}/info_reopened.png` });
  saved.length = 0;
  await S(() => window.__studio.runExport('compress')).catch((e) => console.log('export2 error', e.message));
  await p.waitForTimeout(800);
  const g2 = saved.find(n => n.endsWith('.glb')); fs.copyFileSync(`${OUT}/${g2}`, `${OUT}/re2.glb`);
  await b.close();
  const { NodeIO, getBounds } = require('@gltf-transform/core'); const { ALL_EXTENSIONS } = require('@gltf-transform/extensions'); const { MeshoptDecoder } = require('meshoptimizer');
  await MeshoptDecoder.ready;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
  for (const f of ['re.glb', 're2.glb']) {
    const bb = getBounds((await io.read(`${OUT}/${f}`)).getRoot().listScenes()[0]);
    const mm = { w: (bb.max[r.axes.w] - bb.min[r.axes.w]) * 1000, d: (bb.max[r.axes.d] - bb.min[r.axes.d]) * 1000, h: (bb.max[1] - bb.min[1] - 0.01) * 1000 };
    check(Math.abs(mm[k] - W) < 1, `${f}: ${k.toUpperCase()} ${mm[k].toFixed(1)} mm`);
  }
  console.log(failures ? `${failures} FAIL` : 'ALL PASS'); process.exit(failures ? 1 : 0);
})();
