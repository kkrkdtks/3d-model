// One-off (v1.16): re-make the starting library's 자코모_오플천연면피 with sunny's settings (2026-12-22 screenshot)
// through the app's own photo dialog, and write a new starting zip with it (defaultsVersion 2, rev 1).
// usage: node make-ople-default.cjs OLD.zip NEW.zip
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { unzipSync, zipSync, strFromU8, strToU8 } = require('fflate');
const [OLD, NEW] = process.argv.slice(2);
const ID = 'photo-mx5tarihguw8';
(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('pageerror', (e) => console.log('pageerror:', e.message));
  await p.goto('file://' + path.resolve(__dirname, '../../dist/skin-studio.html'));
  await p.waitForFunction(() => window.__studio);
  await p.waitForFunction((id) => window.__studio.materialById(id), ID, { timeout: 60000 });
  await p.evaluate((id) => window.__studio.openEditDialog(id), ID);
  await p.waitForSelector('#photoDialog[open]');
  const set = async (sel, v) => { await p.fill(sel, String(v)); await p.dispatchEvent(sel, 'change'); };
  await set('#pWidth', 25);
  await set('#pRotate', 0);
  await set('#pContrast', 1.5);
  await set('#pOverlap', 0.4);
  if (!(await p.isChecked('#pFlatten'))) await p.check('#pFlatten');
  await set('#pBump', 1.35);
  await set('#pGloss', 0.35);
  await p.click('[data-action="photo-res"][data-res="1024"]');
  await p.waitForTimeout(500);
  await p.click('#photoSave');
  await p.waitForFunction(() => !document.querySelector('#photoDialog[open]'), null, { timeout: 120000 });
  const rec = await p.evaluate(async (id) => {
    const m = (await window.__studio.store.listMaterials()).find((x) => x.id === id);
    const files = {};
    for (const [n, blob] of Object.entries(m.files)) {
      const u = new Uint8Array(await blob.arrayBuffer());
      let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000));
      files[n] = btoa(s);
    }
    return { def: m.def, files };
  }, ID);
  console.log(JSON.stringify(rec.def));
  const zip = unzipSync(fs.readFileSync(OLD));
  const lib = JSON.parse(strFromU8(zip['library.json']));
  const def = { ...rec.def, rev: 1, defaultsVersion: 2 };
  lib.materials = lib.materials.map((m) => (m.id === ID ? def : m));
  for (const k of Object.keys(zip)) if (k.startsWith(`${ID}/`)) delete zip[k];
  for (const [n, b64] of Object.entries(rec.files)) zip[`${ID}/${n}`] = new Uint8Array(Buffer.from(b64, 'base64'));
  zip['library.json'] = strToU8(JSON.stringify(lib, null, 2));
  fs.writeFileSync(NEW, zipSync(zip, { level: 0 }));
  await b.close();
})();
