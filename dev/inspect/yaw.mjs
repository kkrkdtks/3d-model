// How far each GLB is turned about the vertical axis (core/size footprintYaw) and whether the app offers 바로 세우기.
// usage: node dev/inspect/yaw.mjs a.glb b.glb ...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import { footprintYaw, yawWorthFixing } from '../../core/size.js';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
for (const f of process.argv.slice(2)) {
  const doc = await io.read(f); const P = [], v = [0, 0, 0];
  for (const n of doc.getRoot().listNodes()) { const m = n.getMesh(); if (!m) continue; const W = n.getWorldMatrix();
    for (const p of m.listPrimitives()) { const a = p.getAttribute('POSITION'); for (let i = 0; i < a.getCount(); i += 2) { a.getElement(i, v); P.push(W[0] * v[0] + W[4] * v[1] + W[8] * v[2] + W[12], W[1] * v[0] + W[5] * v[1] + W[9] * v[2] + W[13], W[2] * v[0] + W[6] * v[1] + W[10] * v[2] + W[14]); } } }
  const y = footprintYaw(P);
  console.log(`${y.deg}°`.padEnd(8), `${(y.gain * 100).toFixed(1)}%`.padEnd(7), yawWorthFixing(y) ? 'TURNED' : '-     ', f.split('/').slice(-1)[0]);
}
