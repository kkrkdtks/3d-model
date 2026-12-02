// v1.13: the starting library (materials/defaults/*.zip, sunny's notebook export) comes inside the program.
// - a new PC: every material and colour of the zip is there at first start, the textures byte for byte;
// - opening again: nothing is added twice, no second notice;
// - the notebook (the same things already saved, one of them edited since): nothing twice, the edit kept;
// - a material deleted afterwards does not come back;
// - two of them (a tinted leather and a photo-colour fabric) export with no validator errors.
// usage: node t41.cjs DEFAULTS.zip SOFA.glb H
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { unzipSync, strFromU8 } = require('fflate');
const [ZIP, GLB, H] = process.argv.slice(2);
const log = (...a) => console.log(...a);
let failures = 0;
const check = (ok, what) => { log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };
const zip = unzipSync(fs.readFileSync(ZIP));
const lib = JSON.parse(strFromU8(zip['library.json']));
const sha = (b) => crypto.createHash('sha1').update(b).digest('hex');
const URL = 'file://' + path.resolve(__dirname, '../../dist/skin-studio.html');

(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => log('pageerror:', e.message));
  const toasts = [];
  await p.exposeFunction('noteToast', (t) => toasts.push(t));
  await p.addInitScript(() => new MutationObserver(() => { const t = document.querySelector('.toast'); if (t?.textContent) window.noteToast?.(t.textContent); }).observe(document, { subtree: true, childList: true, characterData: true }));
  const S = (f, a) => p.evaluate(f, a);
  const state = () => S(async () => {
    const st = window.__studio;
    const mats = await st.store.listMaterials();
    const files = {};
    for (const m of mats) for (const [n, blob] of Object.entries(m.files)) files[`${m.id}/${n}`] = (await crypto.subtle.digest('SHA-1', await blob.arrayBuffer()).then((d) => [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, '0')).join('')));
    return { ids: mats.map((m) => m.id), names: Object.fromEntries(mats.map((m) => [m.id, m.def.name])), colors: st.S.colors.map((c) => `${c.name}|${c.hex}`), files, known: mats.map((m) => !!st.materialById(m.id)) };
  });
  const open = async () => { toasts.length = 0; await p.goto(URL); await p.waitForFunction(() => window.__studio); await p.waitForTimeout(1500); };

  // 1. a new PC
  await open();
  let s = await state();
  check(s.ids.length === lib.materials.length && lib.materials.every((m) => s.ids.includes(m.id)), `all ${lib.materials.length} materials are there`);
  check(s.known.every(Boolean), 'and the program knows each one (shown with the others)');
  check(s.colors.length === lib.colors.length && lib.colors.every((c) => s.colors.includes(`${c.name}|${c.hex}`)), `all ${lib.colors.length} colours with their names`);
  const want = Object.entries(zip).filter(([n]) => n !== 'library.json');
  check(want.every(([n, d]) => s.files[n] === sha(d)), `every texture and photo byte for byte (${want.length} files)`);
  check(toasts.some((t) => t.includes(`기본 재질 ${lib.materials.length}개`)), `a notice: ${toasts[0]}`);

  // 2. opened again
  await open();
  s = await state();
  check(s.ids.length === lib.materials.length && s.colors.length === lib.colors.length, 'opened again: nothing twice');
  check(!toasts.some((t) => t.includes('기본 재질')), 'no second notice');

  // 3. deleted stays deleted
  const gone = lib.materials[0].id;
  await S((id) => window.__studio.store.deleteMaterial(id), gone);
  await open();
  s = await state();
  check(!s.ids.includes(gone), 'a material deleted afterwards does not come back');

  // 4. the notebook: same things already saved before this version, one edited since, one colour of its own
  await S(async () => { const db = await new Promise((r) => { const q = indexedDB.open('furniture-skin-studio', 1); q.onsuccess = () => r(q.result); }); await new Promise((r) => { const t = db.transaction(['materials', 'kv'], 'readwrite'); t.objectStore('materials').clear(); t.objectStore('kv').clear(); t.oncomplete = r; }); db.close(); });
  await open(); // fresh again: seeds
  await S(async (id) => {
    const st = window.__studio.store;
    const all = await st.listMaterials();
    const m = all.find((x) => x.id === id);
    m.def = { ...m.def, name: `${m.def.name} (고침)` };
    await st.saveMaterial(m);
    await st.setKV('colors', [...(await st.getKV('colors', [])), { name: '노트북 색', hex: '#123456' }]);
    // as if this version had never run here: only the 'already brought in' mark is taken away
    const db = await new Promise((r) => { const q = indexedDB.open('furniture-skin-studio', 1); q.onsuccess = () => r(q.result); });
    await new Promise((r) => { const t = db.transaction('kv', 'readwrite'); const kv = t.objectStore('kv'); kv.getAllKeys().onsuccess = (e) => e.target.result.filter((k) => String(k).startsWith('seeded:')).forEach((k) => kv.delete(k)); t.oncomplete = r; });
    db.close();
  }, lib.materials[1].id);
  await open();
  s = await state();
  check(s.ids.length === lib.materials.length && s.colors.length === lib.colors.length + 1, 'notebook: nothing shows twice');
  check(s.names[lib.materials[1].id].endsWith('(고침)'), 'notebook: a material edited since the export keeps the edit');
  check(!toasts.some((t) => t.includes('기본 재질')), 'notebook: no notice (nothing new)');

  // 5. two of them on a sofa, exported
  if (GLB) {
    const leather = lib.materials.find((m) => m.colorMode === 'tint' && m.name.includes('자코모')) || lib.materials.find((m) => m.colorMode === 'tint');
    const fabric = lib.materials.find((m) => m.colorMode === 'photo' && m.category === '패브릭');
    await p.setInputFiles('#fileInput', GLB);
    await p.waitForFunction(() => window.__studio?.S.parts.length > 0 && window.__studio.S.workKey, null, { timeout: 300000 });
    await p.fill('#sizeH', String(H)); await p.press('#sizeH', 'Enter');
    await p.waitForTimeout(300);
    await S(({ a, f }) => { const st = window.__studio; st.S.selection = new Set(st.S.parts.map((q) => q.id)); st.refreshAll(); }, {});
    await p.click('[data-action="group-new"]');
    await S(({ a, f }) => { const st = window.__studio; const g = st.S.groups[0]; st.addChoice(g, a, { name: '그레이', hex: '#696866' }); st.addChoice(g, f, null); st.updatePreview(g); st.refreshAll(); }, { a: leather.id, f: fabric.id });
    await p.waitForFunction(() => window.__studio.S.groups[0]?.skinShown, null, { timeout: 120000 });
    const OUT = path.join(__dirname, 'out', 't41'); fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
    await p.locator('#stage').screenshot({ path: `${OUT}/view.png` });
    const saved = {};
    await p.exposeFunction('saveOut', (n, b64) => { const buf = Buffer.from(b64, 'base64'); if (n.endsWith('.zip')) for (const [m, d] of Object.entries(unzipSync(new Uint8Array(buf)))) { fs.writeFileSync(`${OUT}/${m}`, d); saved[m] = Buffer.from(d); } else { fs.writeFileSync(`${OUT}/${n}`, buf); saved[n] = buf; } });
    await S(() => { const st = window.__studio; st.S.photos = false; window.__testSave = async (n, data) => { const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data); let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000)); await window.saveOut(n, btoa(s)); }; });
    await S(() => window.__studio.runExport('folder'));
    await p.waitForTimeout(800);
    const glbs = Object.keys(saved).filter((n) => n.endsWith('.glb'));
    log('saved', glbs.map((n) => `${n} ${(saved[n].length / 1048576).toFixed(2)}MB`).join(', '));
    check(glbs.length === 2, `${leather.name} and ${fabric.name}: two files`);
    const qc = await S(() => window.__studio.S.results.map((r) => r.qc?.check?.errors));
    check(qc.length === 2 && qc.every((e) => e === 0), 'Khronos validator finds no errors');
  }
  await b.close();
  log(failures ? `${failures} FAILURES` : 'ALL PASS');
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
