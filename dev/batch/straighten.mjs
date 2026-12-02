// Stand a finished GLB squarely (turn about the vertical axis that makes its footprint smallest, the
// same as the app's 바로 세우기) and optionally give it a real size, then write it compressed the way
// the app does. The floor gap the file has is kept (y is never moved or scaled unless --h is given).
// usage: node dev/batch/straighten.mjs in.glb out.glb [--deg=N] [--h=mm] [--w=mm] [--d=mm] [--wref=mm:part]
//   --w / --d: the whole piece's width / depth (W on the axis the app calls W).
//   --wframe=mm: the width measured on the primitive whose material name contains --part (e.g. a bed
//   frame under a duvet that hangs over the side), the rest follows with the same scale.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { transformMesh } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { encodeVariant, plainFloats, stampGlb, straightenDocument } from '../../core/skin.js';
import { bboxOf, footprintYaw, furnitureAxes } from '../../core/size.js';
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const args = process.argv.slice(2);
const opt = Object.fromEntries(args.filter((a) => a.startsWith('--')).map((a) => { const [k, ...v] = a.slice(2).split('='); return [k, v.join('=')]; }));
const [IN, OUT] = args.filter((a) => !a.startsWith('--'));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(IN);
await plainFloats(doc);
const positions = (filter = () => true) => {
  const out = [], v = [0, 0, 0];
  for (const n of doc.getRoot().listNodes()) { const m = n.getMesh(); if (!m) continue; const M = n.getWorldMatrix();
    for (const p of m.listPrimitives()) { if (!filter(p)) continue; const A = p.getAttribute('POSITION');
      for (let i = 0; i < A.getCount(); i++) { A.getElement(i, v); out.push(M[0] * v[0] + M[4] * v[1] + M[8] * v[2] + M[12], M[1] * v[0] + M[5] * v[1] + M[9] * v[2] + M[13], M[2] * v[0] + M[6] * v[1] + M[10] * v[2] + M[14]); } } }
  return Float32Array.from(out);
};
const yaw = footprintYaw(positions());
const deg = opt.deg !== undefined ? +opt.deg : yaw.deg;
straightenDocument(doc, deg);
let pos = positions();
const axes = furnitureAxes(pos);
let b = bboxOf(pos);
const ext = [0, 1, 2].map((k) => b.max[k] - b.min[k]);
const sc = [1, 1, 1];
if (opt.h) sc[1] = +opt.h / 1000 / ext[1];
if (opt.h && !opt.w && !opt.wframe) sc[0] = sc[2] = sc[1];
if (opt.w) sc[axes.w] = +opt.w / 1000 / ext[axes.w];
if (opt.wframe) {
  const [mm, part] = opt.wframe.split(':');
  const fb = bboxOf(positions((p) => (p.getMaterial()?.getName() || '').includes(part)));
  sc[axes.w] = +mm / 1000 / (fb.max[axes.w] - fb.min[axes.w]);
}
if (opt.d) sc[axes.d] = +opt.d / 1000 / ext[axes.d];
// scale about the floor centre (x/z centred, y from the floor 0: a floor gap scales with H only if H is given)
const cx = (b.min[0] + b.max[0]) / 2, cz = (b.min[2] + b.max[2]) / 2;
const M = [sc[0], 0, 0, 0, 0, sc[1], 0, 0, 0, 0, sc[2], 0, -cx * sc[0], 0, -cz * sc[2], 1];
for (const mesh of doc.getRoot().listMeshes()) transformMesh(mesh, M);
pos = positions(); b = bboxOf(pos);
const mm = (k) => Math.round((b.max[k] - b.min[k]) * 1000);
const bytes = await encodeVariant(io, doc, { meshopt: true });
const name = OUT.split('/').pop();
const src = (doc.getRoot().getAsset().extras || {});
const out = stampGlb(bytes, { ...src, app: `${src.app || ''} · 바로 세움`.trim(), straightenedDeg: deg, file: name, savedAt: new Date().toISOString() });
const fs = await import('node:fs');
fs.writeFileSync(OUT, out);
const fb = opt.wframe ? bboxOf(positions((p) => (p.getMaterial()?.getName() || '').includes(opt.wframe.split(':')[1]))) : null;
console.log(name, `turned ${deg}°`, `W ${mm(axes.w)} × D ${mm(axes.d)} × H ${Math.round(b.max[1] * 1000)} (floor gap ${Math.round(b.min[1] * 1000)} mm)`,
  fb ? `frame W ${Math.round((fb.max[axes.w] - fb.min[axes.w]) * 1000)} D ${Math.round((fb.max[axes.d] - fb.min[axes.d]) * 1000)}` : '', `${(out.length / 1e6).toFixed(2)} MB`, 'axes', JSON.stringify(axes));
