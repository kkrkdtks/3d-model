// Compress + validate + measure one GLB the same way the 가구스킨스튜디오 pipeline does (core/skin.js encodeVariant):
// WebP textures (quality 85) -> prune -> reorder -> quantize -> EXT_meshopt_compression. Nothing joins or flattens
// nodes, so part names, hierarchy and animation clips survive.
//
//   node tools/finish.mjs in.glb out.glb [maxTextureSize=1024]
// Prints ONE JSON line: { bytes, triangles, bbox_mm:{min,max,size}, animations:[{name,channels,duration}],
//                         validator:{errors,warnings,infos,codes}, textures:[{name,size,bytes}], extensions }
import { NodeIO, getBounds } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { PropertyType } from '@gltf-transform/core';
import { dedup, prune, reorder, quantize, textureCompress } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const validator = createRequire(import.meta.url)('gltf-validator');

const [input, output, maxTexArg] = process.argv.slice(2);
if (!input || !output) { console.error('usage: node finish.mjs in.glb out.glb [maxTextureSize]'); process.exit(1); }
const maxTex = Number(maxTexArg ?? 1024) || 0;
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });

const doc = await io.read(input);
const root = doc.getRoot();
const clips = () => root.listAnimations().map((a) => `${a.getName()}:${a.listChannels().length}`).join();
const before = clips();
// Flat maps (a plain-colour base colour, a flat normal or ORM map) carry no information but cost GPU memory in every
// <model-viewer> instance: store them as 4 x 4 px.  Identical textures are then merged.
for (const t of root.listTextures()) {
  const img = t.getImage();
  if (!img) continue;
  try {
    const st = await sharp(img).stats();
    if (st.channels.every((c) => c.stdev < 0.75 && c.max - c.min <= 3)) {
      t.setImage(new Uint8Array(await sharp(img).resize(4, 4, { fit: 'fill' }).png().toBuffer())).setMimeType('image/png');
    }
  } catch (e) { /* unreadable image: leave it to textureCompress */ }
}
await doc.transform(
  dedup({ propertyTypes: [PropertyType.TEXTURE] }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 85, ...(maxTex ? { resize: [maxTex, maxTex] } : {}) }),
  prune({ keepExtras: true }),
  reorder({ encoder: MeshoptEncoder }),
  quantize(),
);
doc.createExtension(EXTMeshoptCompression).setRequired(true)
  .setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
doc.createExtension(KHRMeshQuantization).setRequired(true);
if (clips() !== before) { console.error('animation clips changed by compression:', before, '->', clips()); process.exit(2); }
fs.mkdirSync(path.dirname(path.resolve(output)), { recursive: true });
await io.write(output, doc);

// ---- measure the file that was written (not the document in memory)
const bytes = fs.readFileSync(output);
const check = await io.readBinary(new Uint8Array(bytes));
const r2 = check.getRoot();
const scene = r2.getDefaultScene() || r2.listScenes()[0];
const b = getBounds(scene);
let tris = 0;
for (const m of r2.listMeshes()) for (const p of m.listPrimitives()) {
  const idx = p.getIndices();
  tris += (idx ? idx.getCount() : p.getAttribute('POSITION').getCount()) / 3;
}
const v = await validator.validateBytes(new Uint8Array(bytes));
const codes = {};
for (const m of v.issues.messages) if (m.severity <= 1) codes[m.code] = (codes[m.code] || 0) + 1;
const mm = (a) => a.map((x) => Math.round(x * 100000) / 100);
console.log(JSON.stringify({
  bytes: bytes.length,
  triangles: tris,
  nodes: r2.listNodes().map((n) => n.getName()),
  materials: r2.listMaterials().map((m) => ({ name: m.getName(), extras: m.getExtras() })),
  bbox_mm: { min: mm(b.min), max: mm(b.max), size: mm(b.max.map((x, i) => x - b.min[i])) },
  animations: r2.listAnimations().map((a) => ({ name: a.getName(), channels: a.listChannels().length,
    duration: Math.max(0, ...a.listSamplers().map((s) => { const t = s.getInput(); return t ? t.getMax([])[0] : 0; })) })),
  textures: r2.listTextures().map((t) => ({ name: t.getName() || t.getURI(), size: t.getSize(), bytes: t.getImage()?.byteLength })),
  extensions: r2.listExtensionsUsed().map((e) => e.extensionName),
  validator: { errors: v.issues.numErrors, warnings: v.issues.numWarnings, infos: v.issues.numInfos, codes },
}));
