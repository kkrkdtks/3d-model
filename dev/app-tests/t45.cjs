// v1.16:
// 1. the starting 자코모_오플천연면피 has sunny's settings (25cm, contrast 1.5, overlap 40%, bump 1.35, gloss 0.35, 1K);
//    a PC that took the earlier set gets it (when unedited there), keeps materials it deleted away, keeps its edits;
// 2. ＋ 질감 추가 makes a tab (after 기타), which takes textures, stays after reopening, and can be removed while empty;
// 3. a photo-colour texture (젠위브 앰버옐로우) takes hex colours too: variants with the hex, grey-twin swatches, export
//    with the hex as base colour and no validator errors, next to its photo-colour variant.
// usage: node t45.cjs OLD_DEFAULTS.zip SOFA.glb H PHOTO
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { unzipSync, strFromU8 } = require('fflate');
const [OLDZIP, GLB, H, PHOTO] = process.argv.slice(2);
const OUT = path.join(__dirname, 'out', 't45');
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
const log = (...a) => console.log(...a);
let failures = 0;
const check = (ok, what) => { log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };
const OPLE = 'photo-mx5tarihguw8', AMBER = 'photo-mx5tjn4on41i', GONE = 'photo-mvrvjx3sm2h5', EDITED = 'photo-mx5tmn8j4jan';
const URL = 'file://' + path.resolve(__dirname, '../../dist/skin-studio.html');
const glbJson = (buf) => JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString());

(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => log('pageerror:', e.message));
  const S = (f, a) => p.evaluate(f, a);
  const open = async () => { await p.goto(URL); await p.waitForFunction(() => window.__studio); await p.waitForTimeout(1500); };
  const def = (id) => S((x) => window.__studio.store.listMaterials().then((l) => l.find((m) => m.id === x)?.def || null), id);

  // 1a. a PC that took the 2026-12-02 set: seed it by hand, delete one, edit another, then open v1.16
  await open();
  await S(async (b64) => {
    const st = window.__studio.store;
    for (const m of await st.listMaterials()) await st.deleteMaterial(m.id);
    for (const k of Object.keys(await st.entriesKV('seeded:'))) await st.setKV(k, false);
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    await st.importLibrary(bytes.buffer);
    await st.setKV('seeded:notebook-2026-12-02.zip', true);
  }, fs.readFileSync(OLDZIP).toString('base64'));
  // entriesKV('seeded:') counts false too, so clear the new tag key for real
  await S(async () => { const st = window.__studio.store; const all = await st.entriesKV('seeded:'); for (const k of Object.keys(all)) if (!k.includes('12-02')) await st.setKV(k, undefined); });
  await S(async ([gone, edited]) => {
    const st = window.__studio.store;
    await st.deleteMaterial(gone);
    const m = (await st.listMaterials()).find((x) => x.id === edited);
    m.def = { ...m.def, name: `${m.def.name}_수정`, rev: (m.def.rev || 0) + 1 };
    await st.saveMaterial(m);
  }, [GONE, EDITED]);
  check((await def(OPLE)).tileCm === 15, 'old PC before: OPLE at the old 15cm');
  await open();
  const o = await def(OPLE);
  check(o.tileCm === 25 && o.photo.contrast === 1.5 && o.photo.overlap === 0.4 && o.photo.bump === 1.35 && o.photo.gloss === 0.35 && o.photo.res === 1024 && o.photo.flatten === true && !o.rotate,
    `old PC after: OPLE has sunny's settings (${JSON.stringify({ w: o.tileCm, ...o.photo })})`);
  check(!(await def(GONE)), 'old PC: a material deleted there stays deleted');
  check((await def(EDITED))?.name.endsWith('_수정'), 'old PC: a material edited there keeps the edit');

  // 1b. a new PC gets the new OPLE and everything else
  await S(async () => { const st = window.__studio.store; for (const m of await st.listMaterials()) await st.deleteMaterial(m.id); for (const k of Object.keys(await st.entriesKV('seeded:'))) await st.setKV(k, undefined); });
  await open();
  check((await def(OPLE))?.tileCm === 25 && !!(await def(GONE)), 'new PC: new OPLE and the full set');

  // open the sofa
  await p.setInputFiles('#fileInput', GLB);
  await p.waitForFunction(() => window.__studio?.S.parts.length > 0 && window.__studio.S.workKey, null, { timeout: 300000 });
  await p.fill('#sizeH', String(H)); await p.press('#sizeH', 'Enter');
  await p.waitForTimeout(300);
  await S(() => { const st = window.__studio; st.S.selection = new Set(st.S.parts.map((q) => q.id)); st.refreshAll(); });
  await p.click('[data-action="group-new"]');
  await p.waitForTimeout(300);

  // 2. ＋ 질감 추가
  const tabs = () => S(() => [...document.querySelectorAll('#secMaterial [data-action="tab"]')].map((t) => t.dataset.tab));
  check(await p.locator('#secMaterial .tab-add').count() === 1, 'a ＋ 질감 추가 button in the tab row');
  await p.click('#secMaterial .tab-add');
  await p.fill('#newTabName', '스웨이드');
  await p.locator('#secMaterial').screenshot({ path: `${OUT}/tab-add.png` });
  await p.press('#newTabName', 'Enter');
  await p.waitForTimeout(300);
  let t = await tabs();
  check(t[t.length - 1] === '스웨이드' && t.indexOf('기타') === t.length - 2, `new tab 스웨이드 after 기타 (${t.join(' ')})`);
  check((await S(() => window.__studio.S.tab)) === '스웨이드', 'and it is open');
  check(await p.locator('#secMaterial .mat.add[data-brand="스웨이드"]').count() === 1, 'with a ＋ card for it');
  check(await p.locator('[data-action="tab-remove"]').count() === 1, 'an empty tab of mine can be removed');
  await p.click('#secMaterial .tab-add');
  await p.fill('#newTabName', '임시');
  await p.click('[data-action="tab-create"]');
  await p.waitForTimeout(200);
  await p.click('[data-action="tab-remove"]');
  await p.waitForTimeout(200);
  check(!(await tabs()).includes('임시'), 'removed');
  await p.click('[data-action="tab"][data-tab="스웨이드"]');
  await p.click('#secMaterial .mat.add');
  await p.waitForSelector('#photoDialog[open]');
  check((await S(() => document.querySelector('[data-action="photo-brand"].on')?.dataset.brand)) === '스웨이드', 'the photo dialog starts in 스웨이드');
  await p.setInputFiles('#photoInput', PHOTO);
  await p.waitForTimeout(800);
  await p.fill('#pName', '스웨이드 A');
  await p.click('#photoSave');
  await p.waitForFunction(() => !document.querySelector('#photoDialog[open]'), null, { timeout: 60000 });
  await p.waitForTimeout(300);
  check((await S(() => [...document.querySelectorAll('#secMaterial .mats .mat[data-id] .cap b')].map((x) => x.textContent))).join() === 'A', 'the texture is in 스웨이드 (shown as A)');
  check(await p.locator('[data-action="tab-remove"]').count() === 0, 'a tab with textures cannot be removed');
  check(JSON.stringify(await S(() => window.__studio.store.getKV('tabs', []))) === '["스웨이드"]', 'the tab is kept on this PC');
  const libZip = await S(async () => { const blob = await window.__studio.store.exportLibrary(); const u = new Uint8Array(await blob.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); });
  check(JSON.parse(strFromU8(unzipSync(Buffer.from(libZip, 'base64'))['library.json'])).tabs?.includes('스웨이드'), 'and in the 재질·색 zip');

  // 3. hex colours on a photo-colour texture
  await p.click('[data-action="tab"][data-tab="자코모"]');
  await p.click(`#secMaterial .mat[data-id="${AMBER}"]`);
  await p.waitForTimeout(300);
  check(await p.locator('#secMaterial #hexInput').count() === 1, '앰버옐로우: the colour input is there');
  await p.fill('#hexInput', '#2E4A62, #8B4A22');
  await p.click('[data-action="hex-add"]');
  await p.waitForTimeout(300);
  const ch = await S(() => window.__studio.S.groups[0].choices.map((c) => `${c.materialId}|${c.color?.hex || ''}`));
  log('choices', ch.join(' '));
  check(ch.includes('photo-mx5tjn4on41i|') && ch.includes('photo-mx5tjn4on41i~tint|#2E4A62') && ch.includes('photo-mx5tjn4on41i~tint|#8B4A22'), 'photo colour + two hex variants');
  await p.waitForFunction(() => [...document.querySelectorAll('#secMaterial img[data-swatch]')].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 60000 }).catch(() => log('swatches slow'));
  const card = await S((id) => document.querySelector(`#secMaterial .mat[data-id="${id}"] .count`)?.textContent, AMBER);
  check(card === '3', `the card counts all three (${card})`);
  await S(() => { const st = window.__studio; const g = st.S.groups[0]; g.active = g.choices.find((c) => c.color?.hex === '#2E4A62').id; st.updatePreview(g); });
  await p.waitForFunction(() => window.__studio.S.groups[0]?.skinShown, null, { timeout: 120000 }).catch(() => {});
  await p.waitForTimeout(1500);
  await p.screenshot({ path: `${OUT}/amber-blue.png` });
  await p.locator('#secMaterial').screenshot({ path: `${OUT}/amber-colours.png` });

  // export the three
  const saved = {};
  await p.exposeFunction('saveOut', (fname, b64) => {
    const buf = Buffer.from(b64, 'base64');
    if (fname.endsWith('.zip')) for (const [n, data] of Object.entries(unzipSync(new Uint8Array(buf)))) saved[n] = Buffer.from(data);
    else saved[fname] = buf;
  });
  await S(() => { const st = window.__studio; st.S.photos = false; window.__testSave = async (n, data) => { const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data); let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000)); await window.saveOut(n, btoa(s)); }; });
  await S(() => window.__studio.runExport('folder'));
  await p.waitForTimeout(800);
  const glbs = Object.keys(saved).filter((n) => n.endsWith('.glb'));
  log('saved', glbs.join(', '));
  check(glbs.length === 3, 'three files');
  const factors = glbs.map((n) => glbJson(saved[n]).materials.map((m) => m.pbrMetallicRoughness?.baseColorFactor?.slice(0, 3).map((v) => v.toFixed(3)).join(',')).join(' '));
  log('base colours', factors.join(' | '));
  check(new Set(factors).size === 3, 'each file has its own colour');
  check(glbs.some((n) => n.includes('2E4A62')) && glbs.some((n) => n.includes('8B4A22')), 'file names carry the hex');
  const qc = await S(() => window.__studio.S.results.map((r) => r.qc?.check?.errors));
  check(qc.length === 3 && qc.every((e) => e === 0), `Khronos validator finds no errors (${qc.join()})`);
  for (const n of glbs) fs.writeFileSync(`${OUT}/${n}`, saved[n]);

  // reopen: tab and variants come back
  await open();
  check((await S(() => window.__studio.store.getKV('tabs', []))).includes('스웨이드'), 'after reopening the program, 스웨이드 is still there');
  await b.close();
  log(failures ? `${failures} FAILED` : 'ALL PASS');
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
