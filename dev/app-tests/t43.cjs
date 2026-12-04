// v1.14.0: a GLB that moves (animation clips turning nodes: headrests, arm pads) keeps its motion
// when it is re-skinned and saved: same clips, every moving piece back on its own node, hinges
// in the same place, no Khronos validator errors.
// usage: node t43.cjs MOTION.glb   (an ASCII path)
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const { unzipSync } = require('fflate');
const [GLB] = process.argv.slice(2);
const OUT = path.join(__dirname, 'out', 't43');
let failures = 0; const check = (ok, what) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });

async function facts(file) {
  const { NodeIO } = await import('@gltf-transform/core');
  const { ALL_EXTENSIONS } = await import('@gltf-transform/extensions');
  const { getBounds } = await import('@gltf-transform/functions');
  const { MeshoptDecoder } = await import('meshoptimizer');
  await MeshoptDecoder.ready;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
  const doc = await io.read(file), root = doc.getRoot();
  const b = getBounds(root.listScenes()[0]);
  const clips = root.listAnimations().map((a) => ({ name: a.getName(), targets: a.listChannels().map((c) => `${c.getTargetNode()?.getName()}.${c.getTargetPath()}`).sort() }));
  const hinges = {}, pieces = {};
  for (const a of root.listAnimations()) for (const c of a.listChannels()) {
    const n = c.getTargetNode(); if (!n) continue;
    const w = n.getWorldMatrix();
    hinges[n.getName()] = [w[12] - b.min[0], w[13] - b.min[1], w[14] - b.min[2]];
    let tris = 0; n.traverse((q) => { for (const p of q.getMesh()?.listPrimitives() || []) tris += p.getIndices().getCount() / 3; });
    pieces[n.getName()] = tris;
  }
  return { ext: [0, 1, 2].map((k) => b.max[k] - b.min[k]), clips, hinges, pieces, materials: root.listMaterials().map((m) => m.getName()) };
}

(async () => {
  const before = await facts(GLB);
  console.log('input', JSON.stringify(before.clips), before.ext.map((v) => v.toFixed(3)).join(' x '));
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('pageerror', (e) => console.log('pageerror:', e.message));
  await p.goto('file://' + path.resolve(__dirname, '../../dist/skin-studio.html'));
  await p.waitForFunction(() => window.__studio);
  const S = (f, a) => p.evaluate(f, a);
  await p.setInputFiles('#fileInput', GLB);
  await p.waitForFunction(() => window.__studio?.S.parts.length > 0 && window.__studio.S.workKey && document.getElementById('busy').hidden, null, { timeout: 300000 });
  await p.waitForTimeout(600);
  await p.fill('#sizeH', String(Math.round(before.ext[1] * 1000))); await p.press('#sizeH', 'Enter');
  await p.waitForTimeout(300);
  // every part but the smallest ones (the legs) gets a new leather
  await S(() => { const st = window.__studio; st.S.selection = new Set(st.S.parts.filter((q) => q.areaPct > 0.3).map((q) => q.id)); st.refreshAll(); });
  await p.click('[data-action="group-new"]');
  await p.click('#secMaterial .mat[data-id="leather-matte"]');
  await p.waitForTimeout(300);
  await S(() => document.querySelector('#secMaterial .chip[data-hex]')?.click());
  await p.waitForFunction(() => window.__studio.S.groups[0]?.choices.length === 1 && window.__studio.S.groups[0]?.skinShown, null, { timeout: 120000 });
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
  const qc = await S(() => window.__studio.S.results.map((r) => ({ errors: r.qc?.check?.errors, animations: r.qc?.animations })));
  console.log('checks', JSON.stringify(qc));
  check(qc.length === 1 && qc[0].errors === 0, 'Khronos validator finds no errors');
  check(qc[0]?.animations === before.clips.length, 'the result row counts the clips');
  fs.copyFileSync(`${OUT}/${glbs[0]}`, `${OUT}/saved.glb`);
  const after = await facts(`${OUT}/saved.glb`);
  console.log('saved', JSON.stringify(after.clips), after.ext.map((v) => v.toFixed(3)).join(' x '), JSON.stringify(after.pieces), after.materials.join(' | '));
  check(JSON.stringify(after.clips) === JSON.stringify(before.clips), 'same clips turning the same nodes');
  check(after.ext.every((v, k) => Math.abs(v - before.ext[k]) < 0.004), 'same outer size');
  const names = Object.keys(before.hinges);
  console.log('hinges', JSON.stringify(names.map((n) => [n, before.hinges[n].map((v) => +v.toFixed(3)), (after.hinges[n] || []).map((v) => +v.toFixed(3))])));
  check(names.length > 0 && names.every((n) => after.hinges[n] && after.hinges[n].every((v, k) => Math.abs(v - before.hinges[n][k]) < 0.004)), 'every hinge where it was');
  check(names.every((n) => after.pieces[n] > 0), 'every moving node carries its piece');
  check(after.materials.some((m) => /가죽/.test(m)), 'the new leather is in the file');
  // open it again: still a model that moves, and it saves again with its clips
  await p.setInputFiles('#fileInput', `${OUT}/saved.glb`);
  await p.waitForFunction(() => window.__studio?.S.file?.name === 'saved.glb' && window.__studio.S.parts.length > 0 && window.__studio.S.workKey && document.getElementById('busy').hidden, null, { timeout: 300000 });
  for (const k of Object.keys(saved)) delete saved[k];
  await S(() => window.__studio.runExport('compress')).catch((e) => console.log('export2 error', e.message));
  await p.waitForTimeout(800);
  const g2 = Object.keys(saved).find((n) => n.endsWith('.glb'));
  check(!!g2, `saved again (${g2})`);
  if (g2) {
    fs.copyFileSync(`${OUT}/${g2}`, `${OUT}/again.glb`);
    const again = await facts(`${OUT}/again.glb`);
    check(JSON.stringify(again.clips) === JSON.stringify(before.clips), 'saved again: same clips');
    check(names.every((n) => again.hinges[n] && again.hinges[n].every((v, k) => Math.abs(v - before.hinges[n][k]) < 0.004)), 'saved again: every hinge where it was');
    check(again.ext.every((v, k) => Math.abs(v - before.ext[k]) < 0.004), 'saved again: same outer size');
  }
  await b.close();
  console.log(failures ? `${failures} FAILED` : 'ALL PASS');
  process.exit(failures ? 1 : 0);
})();
