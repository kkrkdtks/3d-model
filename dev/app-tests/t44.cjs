// v1.15: brand textures together in brand tabs, and brand tabs take new textures.
// - tabs: 가죽 패브릭 | 클리오네 자코모 뮤무 헨지 | 대리석 나무 ...;
// - 가죽/패브릭/나무 hold no brand-named textures; each brand tab holds its built-in cards and the starting
//   library's ones with that brand's name, under 가죽 / 패브릭 / 나무 headings, names without the brand;
// - a brand tab has a ＋ card; a texture made there lands in that brand (and stays after reopening);
// - a new brand typed in the dialog becomes its own tab; editing a texture's brand moves it.
// usage: node t44.cjs SOFA.glb H PHOTO
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const [GLB, H, PHOTO] = process.argv.slice(2);
const OUT = path.join(__dirname, 'out', 't44');
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
const log = (...a) => console.log(...a);
let failures = 0;
const check = (ok, what) => { log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };

(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => log('pageerror:', e.message));
  const S = (f, a) => p.evaluate(f, a);
  const openModel = async () => {
    await p.goto('file://' + path.resolve(__dirname, '../../dist/skin-studio.html'));
    await p.waitForFunction(() => window.__studio);
    await p.waitForTimeout(1500);
    await p.setInputFiles('#fileInput', GLB);
    await p.waitForFunction(() => window.__studio?.S.parts.length > 0 && window.__studio.S.workKey, null, { timeout: 300000 });
    await p.fill('#sizeH', String(H)); await p.press('#sizeH', 'Enter');
    await p.waitForTimeout(300);
    if (!(await S(() => window.__studio.S.groups.length))) {
      await S(() => { const st = window.__studio; st.S.selection = new Set(st.S.parts.map((q) => q.id)); st.refreshAll(); });
      await p.click('[data-action="group-new"]');
    }
    await p.waitForTimeout(300);
  };
  const tabs = () => S(() => [...document.querySelectorAll('#secMaterial [data-action="tab"]')].map((t) => t.dataset.tab));
  const tab = async (t) => { await p.click(`[data-action="tab"][data-tab="${t}"]`); await p.waitForTimeout(250); };
  const cards = () => S(() => [...document.querySelectorAll('#secMaterial .mats .mat[data-id]')].map((c) => ({ id: c.dataset.id, name: c.querySelector('.cap b').textContent, title: c.title })));
  const heads = () => S(() => [...document.querySelectorAll('#secMaterial .mats-kind')].map((h) => h.textContent));
  const shot = async (n) => {
    await p.waitForFunction(() => [...document.querySelectorAll('#secMaterial .mats img[data-swatch]')].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 60000 }).catch(() => log('swatches slow'));
    await p.locator('#secMaterial').screenshot({ path: `${OUT}/${n}.png` });
  };

  await openModel();
  let t = await tabs();
  log('tabs', t.join(' '));
  check(t.slice(0, 6).join() === '가죽,패브릭,클리오네,자코모,뮤무,헨지', 'brand tabs right after 가죽 패브릭, 헨지 included');
  const brandRe = /^(헨지|뮤무|자코모|클리오네)/;
  for (const k of ['가죽', '패브릭', '나무', '대리석']) {
    await tab(k);
    const c = await cards();
    check(!c.some((x) => brandRe.test(x.title)), `${k}: no brand textures left (${c.length} cards)`);
  }
  await tab('자코모');
  let c = await cards();
  log('자코모', c.map((x) => x.name).join(' / '));
  check(c.some((x) => x.id === 'jakomo-lecce') && c.some((x) => x.id === 'jakomo-ople'), '자코모: built-in 오플, 레체');
  check(c.filter((x) => x.title.startsWith('자코모_젠위브')).length === 11, '자코모: the 11 젠위브 fabrics of the starting library');
  check(c.some((x) => x.title === '자코모_오플천연면피' && x.name === '오플천연면피'), '자코모: notebook OPLE leather, name shown without the brand');
  check((await heads()).join() === '가죽,패브릭,새 질감', `자코모 headings: ${(await heads()).join()}`);
  await shot('jakomo');
  await tab('헨지');
  c = await cards();
  log('헨지', c.map((x) => x.name).join(' / '));
  check(c.length === 2 && c.some((x) => x.title === '헨지 천연소가죽') && c.some((x) => x.title === '헨지 블랙 오크'), '헨지: its leather and its black oak');
  await shot('henge');
  await tab('뮤무');
  c = await cards();
  log('뮤무', c.map((x) => x.name).join(' / '));
  check(c.some((x) => x.title === '뮤무 카오스 러스크') && c.some((x) => x.id === 'muumu-chaos'), '뮤무: built-in hides + 카오스 러스크 photo');

  // add in a brand tab
  await tab('클리오네');
  const add = p.locator('#secMaterial .mat.add');
  check(await add.count() === 1 && (await add.getAttribute('data-brand')) === '클리오네', '클리오네 has a ＋ card for its brand');
  await add.click();
  await p.waitForSelector('#photoDialog[open]');
  const onBrand = await S(() => document.querySelector('[data-action="photo-brand"].on')?.dataset.brand);
  check(onBrand === '클리오네', 'the dialog starts with 클리오네 picked');
  await p.setInputFiles('#photoInput', PHOTO);
  await p.waitForTimeout(800);
  await p.fill('#pName', '테스트 가죽');
  await S(() => document.querySelector('[data-action="photo-brand"]').scrollIntoView({ block: 'start' }));
  await p.locator('#photoDialog').screenshot({ path: `${OUT}/dialog.png` });
  await p.click('#photoSave');
  await p.waitForFunction(() => !document.querySelector('#photoDialog[open]'), null, { timeout: 60000 });
  await p.waitForTimeout(400);
  check((await S(() => window.__studio.S.tab)) === '클리오네', 'after saving, the 클리오네 tab is shown');
  c = await cards();
  check(c.some((x) => x.name === '테스트 가죽'), 'the new texture is in 클리오네');
  const newId = c.find((x) => x.name === '테스트 가죽')?.id;
  check((await S((id) => window.__studio.materialById(id).brand, newId)) === '클리오네', 'saved with brand 클리오네');

  // a new brand
  await tab('가죽');
  await p.click('#secMaterial .mat.add');
  await p.waitForSelector('#photoDialog[open]');
  await p.click('[data-action="photo-brand-new"]');
  await p.fill('#pBrand', '소팍');
  await p.setInputFiles('#photoInput', PHOTO);
  await p.waitForTimeout(800);
  await p.fill('#pName', '소팍 패브릭A');
  await p.click('[data-action="photo-kind"][data-kind="fabric"]');
  await p.fill('#pName', '소팍 패브릭A');
  await p.click('#photoSave');
  await p.waitForFunction(() => !document.querySelector('#photoDialog[open]'), null, { timeout: 60000 });
  await p.waitForTimeout(400);
  t = await tabs();
  check(t.includes('소팍') && t.indexOf('소팍') === t.indexOf('기타') + 1, `new brand 소팍 has its own tab after 기타 (v1.16: tabs sunny adds come last) (${t.join(' ')})`);
  check((await S(() => window.__studio.S.tab)) === '소팍', 'and it is shown');
  c = await cards();
  check(c.length === 1 && c[0].name === '패브릭A', 'name shown without the brand');
  await shot('sofak');

  // move by editing: 테스트 가죽 to no brand
  await S((id) => window.__studio.openEditDialog(id), newId);
  await p.waitForSelector('#photoDialog[open]');
  check((await S(() => document.querySelector('[data-action="photo-brand"].on')?.dataset.brand)) === '클리오네', 'edit dialog shows its brand');
  await p.click('[data-action="photo-brand"][data-brand=""]');
  await p.click('#photoSave');
  await p.waitForFunction(() => !document.querySelector('#photoDialog[open]'), null, { timeout: 60000 });
  await p.waitForTimeout(400);
  await tab('클리오네');
  check(!(await cards()).some((x) => x.id === newId), 'moved out of 클리오네');
  await tab('가죽');
  check((await cards()).some((x) => x.id === newId), 'now in 가죽');
  // edit 헨지 천연소가죽 (an inferred brand) to keep 헨지 and survive a reopen
  await openModel();
  t = await tabs();
  check(t.includes('소팍'), 'after reopening: 소팍 tab still there');
  await tab('가죽');
  check((await cards()).some((x) => x.id === newId), 'after reopening: moved texture still in 가죽');
  await tab('헨지');
  check((await cards()).length === 2, 'after reopening: 헨지 still holds 2');
  // library dialog shows brand
  const libText = await S(async () => { document.querySelector('[data-action="open-library"]')?.click(); await new Promise((r) => setTimeout(r, 300)); return document.querySelector('#libraryBody')?.textContent || ''; });
  check(libText.includes('자코모 · 패브릭') && libText.includes('소팍 · 패브릭'), 'library list shows each brand');
  log(failures ? `${failures} FAILED` : 'ALL PASS');
  await b.close();
  process.exit(failures ? 1 : 0);
})();
