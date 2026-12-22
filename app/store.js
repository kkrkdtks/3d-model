// Saved things that belong to this PC: materials made from photos (IndexedDB,
// because they hold image files), saved colours / settings and the work on
// each model (small JSON). Everything can be exported to one .zip and imported
// on another PC.
import { zipSync, unzipSync, strToU8, strFromU8 } from 'fflate';

const DB_NAME = 'furniture-skin-studio';
let dbPromise = null;
const memory = { materials: new Map(), kv: new Map() };

function openDb() {
  if (!dbPromise) {
    dbPromise = new Promise((resolve) => {
      try {
        const req = indexedDB.open(DB_NAME, 1);
        req.onupgradeneeded = () => {
          req.result.createObjectStore('materials', { keyPath: 'id' });
          req.result.createObjectStore('kv');
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => resolve(null);
      } catch {
        resolve(null);
      }
    });
  }
  return dbPromise;
}

async function tx(store, mode, fn) {
  const db = await openDb();
  if (!db) return fn(null);
  return new Promise((resolve, reject) => {
    const t = db.transaction(store, mode);
    const s = t.objectStore(store);
    let result;
    Promise.resolve(fn(s)).then((r) => { result = r; });
    t.oncomplete = () => resolve(result);
    t.onerror = () => reject(t.error);
  });
}

const req = (r) => new Promise((resolve, reject) => { r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); });

/** User materials: { id, def, files: { 'albedo.webp': Blob, ..., 'source.jpg': the photo, kept for editing }, thumb: Blob, created } */
export async function listMaterials() {
  return tx('materials', 'readonly', (s) => (s ? req(s.getAll()) : [...memory.materials.values()]));
}

export async function getMaterial(id) {
  return tx('materials', 'readonly', (s) => (s ? req(s.get(id)) : memory.materials.get(id)));
}

export async function saveMaterial(m) {
  return tx('materials', 'readwrite', (s) => (s ? req(s.put(m)) : memory.materials.set(m.id, m)));
}

export async function deleteMaterial(id) {
  return tx('materials', 'readwrite', (s) => (s ? req(s.delete(id)) : memory.materials.delete(id)));
}

export async function getKV(key, fallback) {
  const v = await tx('kv', 'readonly', (s) => (s ? req(s.get(key)) : memory.kv.get(key)));
  return v === undefined ? fallback : v;
}

export async function setKV(key, value) {
  return tx('kv', 'readwrite', (s) => (s ? req(s.put(value, key)) : memory.kv.set(key, value)));
}

/** Every saved value whose key starts with prefix, as { key: value } (e.g. 'work:' = the work on each model). */
export async function entriesKV(prefix) {
  return tx('kv', 'readonly', async (s) => {
    if (!s) return Object.fromEntries([...memory.kv].filter(([k]) => k.startsWith(prefix)));
    const range = IDBKeyRange.bound(prefix, `${prefix}\uffff`);
    const [keys, values] = await Promise.all([req(s.getAllKeys(range)), req(s.getAll(range))]);
    return Object.fromEntries(keys.map((k, i) => [k, values[i]]));
  });
}

/**
 * One .zip with the user's materials (same layout as the repo's materials/ folder), saved colours
 * and the work saved for each model (so a model continues the same way on another PC).
 */
export async function exportLibrary() {
  const mats = await listMaterials();
  const colors = await getKV('colors', []);
  const works = await entriesKV('work:');
  const tabs = await getKV('tabs', []);
  const files = {};
  const library = { version: 1, materials: [], colors, works, tabs };
  for (const m of mats) {
    library.materials.push(m.def);
    for (const [name, blob] of Object.entries(m.files)) files[`${m.id}/${name}`] = new Uint8Array(await blob.arrayBuffer());
    if (m.thumb) files[`${m.id}/thumb.png`] = new Uint8Array(await m.thumb.arrayBuffer());
  }
  files['library.json'] = strToU8(JSON.stringify(library, null, 2));
  return new Blob([zipSync(files, { level: 0 })], { type: 'application/zip' });
}

const mimeOf = (path) => (path.endsWith('.png') ? 'image/png' : /\.jpe?g$/.test(path) ? 'image/jpeg' : 'image/webp');

/** Merge a library .zip into this PC. Returns counts and the ids of the materials it brought (new or replaced). */
export async function importLibrary(bytes, { keepExisting = false, updateOnly = false } = {}) {
  const notOurs = '‘재질·색 관리 → 내보내기’로 만든 .zip 파일을 골라 주세요.';
  let files, lib;
  try {
    files = unzipSync(new Uint8Array(bytes));
    lib = files['library.json'] ? JSON.parse(strFromU8(files['library.json'])) : null;
  } catch {
    throw new Error(`ZIP 파일을 읽지 못했어요. ${notOurs}`);
  }
  if (!lib || typeof lib !== 'object') throw new Error(`재질과 색이 든 .zip이 아니에요. ${notOurs}`);
  let added = 0;
  const ids = [];
  for (const def of Array.isArray(lib.materials) ? lib.materials : []) {
    if (!def?.id || typeof def.id !== 'string') continue;
    // the built-in starting set never replaces a material that is already here (it may have been edited since),
    // except a newer starting version of it (def.defaultsVersion) over one that was never edited on this PC
    if (keepExisting) {
      const have = await getMaterial(def.id);
      if (have) {
        const newer = def.defaultsVersion && (have.def?.defaultsVersion || 1) < def.defaultsVersion && (have.def?.rev || 0) < (def.rev || 0);
        if (!newer) continue;
      } else if (updateOnly) continue; // not here: deleted on this PC since the earlier set, so it stays away
    }
    const own = {};
    for (const [path, data] of Object.entries(files))
      if (path.startsWith(`${def.id}/`) && path !== `${def.id}/thumb.png`) own[path.slice(def.id.length + 1)] = new Blob([data], { type: mimeOf(path) });
    const thumbData = files[`${def.id}/thumb.png`];
    await saveMaterial({ id: def.id, def, files: own, thumb: thumbData ? new Blob([thumbData], { type: 'image/png' }) : null, created: Date.now() });
    ids.push(def.id);
    added++;
  }
  const have = await getKV('colors', []);
  const known = new Set(have.map((c) => c.hex));
  const newColors = updateOnly ? [] : (Array.isArray(lib.colors) ? lib.colors : []).filter((c) => c?.hex && !known.has(c.hex));
  await setKV('colors', [...have, ...newColors]);
  // tabs made with ＋ 질감 추가
  const myTabs = await getKV('tabs', []);
  const moreTabs = (Array.isArray(lib.tabs) ? lib.tabs : []).filter((t) => typeof t === 'string' && t.trim() && !myTabs.includes(t));
  if (moreTabs.length) await setKV('tabs', [...myTabs, ...moreTabs]);
  // the work on each model: the newer one wins
  let works = 0;
  for (const [key, work] of Object.entries(lib.works || {})) {
    if (!key.startsWith('work:') || !work) continue;
    const mine = await getKV(key, null);
    if (mine && (mine.saved || 0) >= (work.saved || 0)) continue;
    await setKV(key, work);
    works++;
  }
  return { materials: added, colors: newColors.length, works, ids };
}

/**
 * The materials, colours and model work that come inside the program itself (sunny's notebook library, so every
 * PC starts with them). Brought in once per set: whatever is already here is kept and nothing shows twice,
 * and a material deleted afterwards does not come back.
 */
export async function seedDefaults(getBytes, tag) {
  const key = `seeded:${tag}`;
  if (!tag || (await getKV(key, false))) return null;
  // a PC that already took an earlier set only takes the materials this set updates (deleted ones stay away)
  const earlier = Object.values(await entriesKV('seeded:')).some(Boolean);
  const r = await importLibrary(getBytes(), { keepExisting: true, updateOnly: earlier });
  await setKV(key, true);
  return r;
}
