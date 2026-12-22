// 3D view: shows the model, highlights parts under the mouse, picks parts on
// click (GPU id picking, fast even on 2M triangles) and shows re-skinned parts.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const CLICK_SLOP = 5;
const CUT_COLOR = 0x2f7ee0;

function shadowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(128, 128, 8, 128, 128, 128);
  grad.addColorStop(0, 'rgba(0,0,0,0.55)');
  grad.addColorStop(0.55, 'rgba(0,0,0,0.22)');
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/**
 * The model's own material in a new colour, for "original texture, new colour".
 * rec: { map | emissive: [r, g, b] } scales the texture's brightness (linear luminance) into the
 * colour, capped at 1, exactly like the export (worker recolorTexture); { flat: [r, g, b] } is a
 * plain colour for models without a texture.
 */
export function recolorMaterial(base, rec) {
  const m = base.clone();
  if (rec.flat) { m.map = null; m.color.setRGB(...rec.flat, THREE.LinearSRGBColorSpace); m.needsUpdate = true; return m; }
  const fm = rec.map || [1, 1, 1], fe = rec.emissive || [1, 1, 1];
  if (rec.map) m.color.setRGB(1, 1, 1);
  if (rec.emissive) m.emissive.setRGB(1, 1, 1);
  m.onBeforeCompile = (shader) => {
    shader.uniforms.recolorMap = { value: new THREE.Vector3(...fm) };
    shader.uniforms.recolorEmissive = { value: new THREE.Vector3(...fe) };
    const LUM = 'vec3( 0.2126, 0.7152, 0.0722 )';
    shader.fragmentShader = `uniform vec3 recolorMap;\nuniform vec3 recolorEmissive;\n${shader.fragmentShader}`
      .replace('#include <map_fragment>', `#ifdef USE_MAP
        vec4 sampledDiffuseColor = texture2D( map, vMapUv );
        diffuseColor *= vec4( min( recolorMap * dot( sampledDiffuseColor.rgb, ${LUM} ), vec3( 1.0 ) ), sampledDiffuseColor.a );
      #endif`)
      .replace('#include <emissivemap_fragment>', `#ifdef USE_EMISSIVEMAP
        vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
        totalEmissiveRadiance *= min( recolorEmissive * dot( emissiveColor.rgb, ${LUM} ), vec3( 1.0 ) );
      #endif`);
  };
  m.customProgramCacheKey = () => `recolor|${!!rec.map}|${!!rec.emissive}`;
  m.needsUpdate = true;
  return m;
}

/**
 * Several meshes as one geometry in scene units (their node transforms applied), triangles in the
 * given order: { geometry, materials (one per mesh), faceSource (which mesh each triangle is from) }.
 */
/**
 * Mesh space -> world for a piece. A skinned piece (a back that bends on joints) is placed by its
 * bones, not by its node: at the rest pose every bone agrees, so the first one gives the placement
 * (GLTFLoader binds in 'attached' mode: bone world x inverse bind x bind matrix).
 */
function placeOf(m) {
  if (!m.isSkinnedMesh || !m.skeleton?.bones.length) return m.matrixWorld;
  m.skeleton.bones[0].updateWorldMatrix(true, false);
  return new THREE.Matrix4().multiplyMatrices(m.skeleton.bones[0].matrixWorld, m.skeleton.boneInverses[0]).multiply(m.bindMatrix);
}

function mergeMeshes(meshes) {
  let nv = 0, ni = 0;
  for (const m of meshes) {
    const g = m.geometry;
    if (!g.attributes.normal) g.computeVertexNormals();
    nv += g.attributes.position.count;
    ni += g.index ? g.index.count : g.attributes.position.count;
  }
  const has = (name) => meshes.some((m) => m.geometry.attributes[name]);
  const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3);
  const U = has('uv') ? new Float32Array(nv * 2) : null, U1 = has('uv1') ? new Float32Array(nv * 2) : null;
  const C = has('color') ? new Float32Array(nv * 4).fill(1) : null;
  const index = new Uint32Array(ni), faceSource = new Uint16Array(ni / 3);
  const v = new THREE.Vector3(), nm = new THREE.Matrix3();
  let vo = 0, io = 0;
  meshes.forEach((m, s) => {
    const g = m.geometry, a = g.attributes, n = a.position.count, M = placeOf(m);
    nm.getNormalMatrix(M);
    for (let i = 0; i < n; i++) {
      const o = vo + i;
      v.fromBufferAttribute(a.position, i).applyMatrix4(M);
      P[o * 3] = v.x; P[o * 3 + 1] = v.y; P[o * 3 + 2] = v.z;
      v.fromBufferAttribute(a.normal, i).applyMatrix3(nm).normalize();
      N[o * 3] = v.x; N[o * 3 + 1] = v.y; N[o * 3 + 2] = v.z;
      if (U && a.uv) { U[o * 2] = a.uv.getX(i); U[o * 2 + 1] = a.uv.getY(i); }
      if (U1 && a.uv1) { U1[o * 2] = a.uv1.getX(i); U1[o * 2 + 1] = a.uv1.getY(i); }
      if (C && a.color) {
        C[o * 4] = a.color.getX(i); C[o * 4 + 1] = a.color.getY(i); C[o * 4 + 2] = a.color.getZ(i);
        C[o * 4 + 3] = a.color.itemSize === 4 ? a.color.getW(i) : 1;
      }
    }
    // a mirroring node turns the triangles inside out unless their corners swap
    const flip = M.determinant() < 0, src = g.index ? g.index.array : null, count = g.index ? g.index.count : n;
    for (let i = 0; i < count; i += 3) {
      const i0 = src ? src[i] : i, i1 = src ? src[i + 1] : i + 1, i2 = src ? src[i + 2] : i + 2;
      index[io + i] = vo + i0; index[io + i + 1] = vo + (flip ? i2 : i1); index[io + i + 2] = vo + (flip ? i1 : i2);
    }
    faceSource.fill(s, io / 3, (io + count) / 3);
    vo += n; io += count;
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(P, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(N, 3));
  if (U) geometry.setAttribute('uv', new THREE.BufferAttribute(U, 2));
  if (U1) geometry.setAttribute('uv1', new THREE.BufferAttribute(U1, 2));
  if (C) geometry.setAttribute('color', new THREE.BufferAttribute(C, 4));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  geometry.computeBoundingSphere();
  return { geometry, materials: meshes.map((m) => [m.material].flat()[0]), faceSource };
}

/** Triangle index reordered so each part's triangles are contiguous; returns index + draw groups. */
function sortByPart(index, faceLabels, partCount) {
  const count = new Uint32Array(partCount + 1);
  for (let f = 0; f < faceLabels.length; f++) count[faceLabels[f] + 1]++;
  for (let p = 0; p < partCount; p++) count[p + 1] += count[p];
  const start = count.slice(0, partCount);
  const fill = start.slice();
  const out = new Uint32Array(faceLabels.length * 3);
  for (let f = 0; f < faceLabels.length; f++) {
    const o = fill[faceLabels[f]]++ * 3;
    out[o] = index[f * 3]; out[o + 1] = index[f * 3 + 1]; out[o + 2] = index[f * 3 + 2];
  }
  const groups = [];
  for (let p = 0; p < partCount; p++) groups.push({ start: start[p] * 3, count: (count[p + 1] - start[p]) * 3, materialIndex: p });
  return { index: out, groups };
}

export class Viewer {
  constructor(host, { onHover = () => {}, onPick = () => {} } = {}) {
    this.host = host;
    this.onHover = onHover;
    this.onPick = onPick;
    const r = this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    r.toneMapping = THREE.NeutralToneMapping; // keeps hex colours close to what was chosen
    r.toneMappingExposure = 1;
    host.appendChild(r.domElement);
    r.domElement.classList.add('viewport-canvas');

    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(r);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.9;
    const key = new THREE.DirectionalLight(0xffffff, 1.1);
    key.position.set(2.5, 4, 3);
    this.scene.add(key);

    this.camera = new THREE.PerspectiveCamera(32, 1, 0.01, 100);
    this.camera.position.set(1.6, 0.8, 1.6);
    this.controls = new OrbitControls(this.camera, r.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.screenSpacePanning = true;

    this.shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: shadowTexture(), transparent: true, depthWrite: false, toneMapped: false }));
    this.shadow.rotation.x = -Math.PI / 2;
    this.shadow.visible = false;
    this.scene.add(this.shadow);

    this.pickScene = new THREE.Scene();
    this.pickTarget = new THREE.WebGLRenderTarget(1, 1);
    this.pickBuf = new Uint8Array(4);
    this.skins = new Map();
    // re-skinned and resized parts, already in the output frame (metres, on the floor)
    this.out = new THREE.Group();
    this.scene.add(this.out);
    // W / D / H dimension lines and their labels
    this.dimGroup = new THREE.Group();
    this.dimGroup.renderOrder = 10;
    this.scene.add(this.dimGroup);
    this.dimLabels = [];
    this.dimsOn = true;
    this.axes = { w: 2, d: 0, front: 1 };
    this.partCount = 0;
    this.dirty = true;

    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    this.bindPointer();
    const tick = () => {
      requestAnimationFrame(tick);
      const moved = this.controls.update();
      if (moved || this.dirty) {
        this.dirty = false;
        r.render(this.scene, this.camera);
        this.placeLabels();
        this.frames = (this.frames || 0) + 1;
      }
    };
    tick();
  }

  resize() {
    const w = Math.max(1, this.host.clientWidth), h = Math.max(1, this.host.clientHeight);
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = `${w}px`;
    this.renderer.domElement.style.height = `${h}px`;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.dirty = true;
  }

  bindPointer() {
    const el = this.renderer.domElement;
    let down = null, raf = 0, last = null;
    el.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY }; });
    el.addEventListener('pointerup', (e) => {
      if (!down) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      down = null;
      if (moved > CLICK_SLOP || e.button !== 0) return;
      this.onPick(this.pick(e.clientX, e.clientY), { add: e.shiftKey || e.ctrlKey || e.metaKey });
    });
    el.addEventListener('pointermove', (e) => {
      if (e.buttons) return;
      last = e;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        const id = this.pick(last.clientX, last.clientY);
        if (id !== this.hoverId) { this.hoverId = id; this.onHover(id, last); }
        else if (id >= 0) this.onHover(id, last, true);
      });
    });
    el.addEventListener('pointerleave', () => { if (this.hoverId !== -1) { this.hoverId = -1; this.onHover(-1, null); } });
  }

  clear() {
    if (this.model) {
      this.scene.remove(this.model);
      this.model.traverse((o) => {
        if (o.isMesh) {
          o.geometry.dispose();
          for (const m of [o.material].flat()) {
            if (!m) continue;
            for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap'])
              if (m[k] && !m[k].userData.shared) m[k].dispose();
            m.dispose();
          }
        }
      });
    }
    this.dropPartMaterials();
    this.setCutPreview(-1);
    for (const key of [...this.skins.keys()]) this.removeSkin(key);
    this.baseBox = null;
    this.baseBoxKey = '';
    this.clearDimensions();
    this.model = this.base = this.overlay = null;
    this.sourceMaterials = this.faceSource = null;
    for (const k of ['clayMaterial', 'hiddenMaterial']) { this[k]?.dispose(); this[k] = null; }
    this.partCount = 0;
    this.shadow.visible = false;
    this.dirty = true;
  }

  /**
   * Show the GLB. sources: { indexCount, vertexCount } of every triangle primitive in the order
   * the worker numbers faces (one for a 3DAISTUDIO file; a file made with this program has the
   * kept rest and each changed group). Several are shown as one mesh with those faces in that
   * order, each piece keeping its own material, so every piece can be picked as parts.
   */
  async loadModel(buffer, sources) {
    this.clear();
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const gltf = await loader.parseAsync(buffer, '');
    this.model = gltf.scene;
    const meshes = [];
    this.model.traverse((o) => { if (o.isMesh) meshes.push(o); });
    if (!meshes.length) throw new Error('이 파일에는 보여줄 메시가 없어요.');
    const count = (o) => (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count);
    // the same pieces in the same order (GLTFLoader keeps the file's order)
    const used = new Set();
    const picked = sources.map((s) => {
      const m = meshes.find((o) => !used.has(o) && count(o) === s.indexCount && o.geometry.attributes.position.count === s.vertexCount);
      if (m) used.add(m);
      return m;
    });
    if (picked.some((m) => !m)) throw new Error('파일의 모양을 화면에 맞추지 못했어요.');
    // a skinned piece goes through the merge too, which places it by its bones as a plain mesh
    if (picked.length === 1 && !picked[0].isSkinnedMesh) {
      this.base = picked[0];
      this.faceSource = null;
    } else {
      this.model.updateMatrixWorld(true);
      const merged = mergeMeshes(picked);
      for (const m of picked) { m.removeFromParent(); m.geometry.dispose(); }
      this.base = new THREE.Mesh(merged.geometry, merged.materials[0]);
      this.model.add(this.base);
      this.faceSource = merged.faceSource;
    }
    this.sourceMaterials = picked.map((m) => [m.material].flat()[0]);
    this.baseMaterial = this.sourceMaterials[0];
    // triangle order as loaded: every re-split sorts from this, never from an already sorted index
    const g = this.base.geometry;
    this.baseIndex = g.index ? g.index.array.slice() : Uint32Array.from({ length: g.attributes.position.count }, (_, i) => i);
    this.framed = false;
    this.clayMaterial = new THREE.MeshStandardMaterial({ color: 0xc9c4bc, roughness: 0.75 });
    this.hiddenMaterial = new THREE.MeshBasicMaterial({ visible: false });
    this.scene.add(this.model);
    this.model.updateMatrixWorld(true);
    this.frame();
    this.dirty = true;
  }

  /** Which horizontal axis is W and D, and the front side (from core/size furnitureAxes). */
  setAxes(axes) {
    this.axes = axes;
    this.updateDimensions();
  }

  /** Model units -> metres on the floor (core/size outputTransform). Everything shown is then real size. */
  setOutputTransform(xf) {
    if (!this.model) return;
    this.model.scale.fromArray(xf.scale);
    this.model.position.fromArray(xf.offset);
    this.model.updateMatrixWorld(true);
    this.updateDimensions();
    this.dirty = true;
  }

  /**
   * Box (metres) of the original parts still shown; the screen knows which parts are replaced.
   * 'none': every part is replaced (only the re-skinned and resized pieces count); null: not known (all of it).
   */
  setBaseBox(b) {
    const key = b === 'none' ? 'none' : b ? [...b.min, ...b.max].map((v) => v.toFixed(5)).join(',') : '';
    if (key === this.baseBoxKey) return;
    this.baseBoxKey = key;
    this.baseBox = b === 'none' ? new THREE.Box3() : b ? new THREE.Box3(new THREE.Vector3(...b.min), new THREE.Vector3(...b.max)) : null;
    this.updateDimensions();
  }

  /** Box around everything visible (model + re-skinned parts), in metres. */
  bounds() {
    const box = new THREE.Box3();
    if (this.baseBox) box.union(this.baseBox);
    else if (this.base) box.expandByObject(this.base);
    for (const m of this.out.children) if (m.visible) box.expandByObject(m);
    return box;
  }

  frame() {
    if (!this.model) return;
    const box = this.bounds();
    const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
    const radius = size.length() / 2;
    const dist = radius / Math.sin(THREE.MathUtils.degToRad(this.camera.fov / 2)) * 1.05;
    const f = new THREE.Vector3().setComponent(this.axes.d, this.axes.front);
    const side = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), f).normalize();
    const dir = f.multiplyScalar(Math.cos(0.6)).add(side.multiplyScalar(Math.sin(0.6))).normalize();
    dir.y = 0.42;
    dir.normalize();
    this.controls.target.copy(center);
    this.camera.position.copy(center).addScaledVector(dir, dist);
    this.camera.near = dist / 100;
    this.camera.far = dist * 20;
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.placeShadow(box);
    this.framed = true;
    this.dirty = true;
  }

  placeShadow(box = this.bounds()) {
    const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
    const radius = size.length() / 2;
    const foot = Math.max(size.x, size.z) * 1.35;
    this.shadow.scale.set(size.x * 1.25 + foot * 0.1, size.z * 1.25 + foot * 0.1, 1);
    this.shadow.position.set(center.x, box.min.y + 0.0005 * radius, center.z);
    this.shadow.visible = true;
  }

  /** Part data from the worker: welded positions + triangles and a part id per original triangle. */
  setParts(weldedPos, weldedIndex, faceLabels, partCount) {
    const base = this.base, S = this.sourceMaterials.length;
    this.partCount = partCount;
    // original mesh: triangles grouped by part (and by piece of the file, for its material) so
    // parts can be hidden or shown in clay; draw group part * S + piece
    const g = base.geometry;
    let keys = faceLabels;
    if (S > 1) {
      keys = new Int32Array(faceLabels.length);
      for (let f = 0; f < keys.length; f++) keys[f] = faceLabels[f] * S + this.faceSource[f];
    }
    const sortedBase = sortByPart(this.baseIndex, keys, partCount * S);
    g.setIndex(new THREE.BufferAttribute(sortedBase.index, 1));
    g.clearGroups();
    for (const gr of sortedBase.groups) if (S === 1 || gr.count) g.addGroup(gr.start, gr.count, gr.materialIndex);
    this.baseMaterials = Array.from({ length: partCount * S }, (_, i) => this.sourceMaterials[i % S]);
    base.material = this.baseMaterials;

    // overlay + picking share one welded geometry
    if (this.overlay) { this.overlay.removeFromParent(); this.overlay.geometry.dispose(); }
    this.dropPartMaterials();
    const sorted = sortByPart(weldedIndex, faceLabels, partCount);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(weldedPos, 3));
    geo.setIndex(new THREE.BufferAttribute(sorted.index, 1));
    for (const gr of sorted.groups) geo.addGroup(gr.start, gr.count, gr.materialIndex);
    geo.computeBoundingSphere();
    this.overlayMaterials = Array.from({ length: partCount }, () => new THREE.MeshBasicMaterial({
      color: 0xffffff, transparent: true, opacity: 0.3, depthWrite: false, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4, visible: false,
    }));
    this.overlay = new THREE.Mesh(geo, this.overlayMaterials);
    this.overlay.renderOrder = 2;
    this.model.add(this.overlay); // welded positions are in scene units, like the model root's children

    const pickMaterials = Array.from({ length: partCount }, (_, i) => {
      const id = i + 1;
      return new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB((id & 255) / 255, ((id >> 8) & 255) / 255, ((id >> 16) & 255) / 255, THREE.LinearSRGBColorSpace), toneMapped: false });
    });
    this.pickMesh = new THREE.Mesh(geo, pickMaterials);
    this.pickMesh.matrixAutoUpdate = false;
    this.pickScene.add(this.pickMesh);
    this.dirty = true;
  }

  /** The per-part overlay and picking materials of the previous split (their geometry is shared and disposed by the caller). */
  dropPartMaterials() {
    for (const m of this.overlayMaterials || []) m.dispose();
    this.overlayMaterials = null;
    if (this.pickMesh) {
      this.pickScene.remove(this.pickMesh);
      for (const m of [this.pickMesh.material].flat()) m.dispose();
      this.pickMesh = null;
    }
  }

  /** Id of the part under a screen point, or -1. */
  pick(clientX, clientY) {
    if (!this.pickMesh) return -1;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const dpr = this.renderer.getPixelRatio();
    const x = Math.floor((clientX - rect.left) * dpr), y = Math.floor((clientY - rect.top) * dpr);
    const W = Math.floor(rect.width * dpr), H = Math.floor(rect.height * dpr);
    if (x < 0 || y < 0 || x >= W || y >= H) return -1;
    this.model.updateMatrixWorld();
    this.pickMesh.matrix.copy(this.model.matrixWorld);
    this.pickMesh.matrixWorld.copy(this.model.matrixWorld);
    this.camera.setViewOffset(W, H, x, y, 1, 1);
    const r = this.renderer;
    const prevTone = r.toneMapping;
    r.toneMapping = THREE.NoToneMapping;
    r.setRenderTarget(this.pickTarget);
    r.setClearColor(0x000000, 0);
    r.clear();
    r.render(this.pickScene, this.camera);
    r.setRenderTarget(null);
    r.toneMapping = prevTone;
    this.camera.clearViewOffset();
    r.readRenderTargetPixels(this.pickTarget, 0, 0, 1, 1, this.pickBuf);
    const id = this.pickBuf[0] | (this.pickBuf[1] << 8) | (this.pickBuf[2] << 16);
    return id > 0 && id <= this.partCount ? id - 1 : -1;
  }

  /**
   * How each part looks. styles[i] = { base: 'original'|'clay'|'hidden', overlay: null | { color, opacity } }
   */
  setPartStyles(styles) {
    if (!this.base || !this.overlayMaterials) return;
    const S = this.sourceMaterials.length;
    styles.forEach((s, i) => {
      for (let k = 0; k < S; k++)
        this.baseMaterials[i * S + k] = s.base === 'hidden' ? this.hiddenMaterial : s.base === 'clay' ? this.clayMaterial : this.sourceMaterials[k];
      const m = this.overlayMaterials[i];
      m.visible = !!s.overlay;
      if (s.overlay) { m.color.set(s.overlay.color); m.opacity = s.overlay.opacity; }
    });
    this.dirty = true;
  }

  /**
   * Preview of cutting a part at a height: the piece below y (metres) is tinted, and a sheet marks
   * the cut across the part's box (metres). part < 0 hides it.
   */
  setCutPreview(part, y, box) {
    if (!this.cut) {
      // the overlay is cut away above the plane: only what is below y stays tinted
      this.renderer.localClippingEnabled = true;
      const plane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 0);
      const tint = new THREE.MeshBasicMaterial({
        color: CUT_COLOR, transparent: true, opacity: 0.82, depthWrite: false, toneMapped: false, clippingPlanes: [plane],
        polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8,
      });
      const sheet = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({
        color: CUT_COLOR, transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false, toneMapped: false,
      }));
      sheet.rotation.x = -Math.PI / 2;
      sheet.renderOrder = 4;
      sheet.add(new THREE.LineSegments(new THREE.EdgesGeometry(sheet.geometry), new THREE.LineBasicMaterial({ color: CUT_COLOR, toneMapped: false })));
      this.cut = { plane, tint, hidden: new THREE.MeshBasicMaterial({ visible: false }), sheet, mesh: null, key: '' };
    }
    const c = this.cut;
    if (!(Number.isInteger(part) && part >= 0) || !this.overlay) {
      c.mesh?.removeFromParent();
      c.sheet.removeFromParent();
      c.mesh = null;
      this.dirty = true;
      return;
    }
    // shares the overlay's geometry, so it follows the current split
    if (!c.mesh || c.mesh.geometry !== this.overlay.geometry || c.part !== part) {
      c.mesh?.removeFromParent();
      c.mesh = new THREE.Mesh(this.overlay.geometry, Array.from({ length: this.partCount }, (_, i) => (i === part ? c.tint : c.hidden)));
      c.mesh.renderOrder = 3;
      c.part = part;
      this.model.add(c.mesh);
    }
    c.plane.constant = y;
    const sx = box.max[0] - box.min[0], sz = box.max[2] - box.min[2];
    c.sheet.scale.set(sx * 1.1 + 0.02, sz * 1.1 + 0.02, 1);
    c.sheet.position.set((box.min[0] + box.max[0]) / 2, y, (box.min[2] + box.max[2]) / 2);
    if (!c.sheet.parent) this.scene.add(c.sheet);
    this.dirty = true;
  }

  pickMaterial(id) {
    return new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB((id & 255) / 255, ((id >> 8) & 255) / 255, ((id >> 16) & 255) / 255, THREE.LinearSRGBColorSpace), toneMapped: false });
  }

  removeSkin(key) {
    const old = this.skins.get(key);
    if (!old) return;
    this.out.remove(old);
    old.geometry.dispose();
    if (old.userData.ownMaterial) for (const m of [old.material].flat()) m.dispose();
    if (old.userData.pick) { this.pickScene.remove(old.userData.pick); old.userData.pick.material.dispose(); }
    this.skins.delete(key);
    this.updateDimensions();
    this.dirty = true;
  }

  addSkinMesh(key, mesh, pickPart) {
    this.out.add(mesh);
    this.skins.set(key, mesh);
    this.updateDimensions();
    if (pickPart >= 0) {
      // clicks on the re-skinned surface (which may be bigger than the original part) pick its group
      const pick = new THREE.Mesh(mesh.geometry, this.pickMaterial(pickPart + 1));
      this.pickScene.add(pick);
      mesh.userData.pick = pick;
    }
  }

  /**
   * Show (or remove with geo = null) a re-skinned group. geo is in metres in the output frame.
   * pickPart: a part of the group, so clicking the new surface selects the group.
   */
  setSkin(key, geo, material, pickPart = -1) {
    const old = this.skins.get(key);
    if (old && (!geo || old.userData.geo !== geo)) this.removeSkin(key);
    if (!geo) { this.dirty = true; return; }
    let mesh = this.skins.get(key);
    if (!mesh) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(geo.position, 3));
      g.setAttribute('normal', new THREE.BufferAttribute(geo.normal, 3));
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(geo.uv.length), 2));
      g.setIndex(new THREE.BufferAttribute(geo.index, 1));
      mesh = new THREE.Mesh(g, material);
      mesh.userData.geo = geo;
      mesh.userData.ownMaterial = true;
      this.addSkinMesh(key, mesh, pickPart);
    }
    if (material && mesh.material !== material) {
      const prev = mesh.material;
      mesh.material = material;
      if (prev && prev !== material) prev.dispose();
    }
    this.dirty = true;
    return mesh;
  }

  /**
   * Original look of some parts, resized: the parts' own triangles and texture, in the output
   * frame, stretched with st (core/size stretchFor). sig identifies the shape so it is rebuilt only when it changes.
   */
  setResizedOriginal(key, parts, stretch, sig, pickPart = -1) {
    const old = this.skins.get(key);
    if (old && old.userData.sig === sig) return old;
    this.removeSkin(key);
    const S = this.sourceMaterials.length;
    const g = this.base.geometry, idx = g.index.array;
    // the parts' draw groups, piece by piece of the file (each piece has its own material)
    const ranges = g.groups.filter((gr) => parts.includes(Math.floor(gr.materialIndex / S)))
      .sort((a, b) => (a.materialIndex % S) - (b.materialIndex % S) || a.start - b.start);
    const count = ranges.reduce((a, r) => a + r.count, 0);
    const remap = new Int32Array(g.attributes.position.count).fill(-1);
    const index = new Uint32Array(count), pieces = [];
    let n = 0, o = 0;
    for (const r of ranges) {
      const k = r.materialIndex % S;
      if (pieces.at(-1)?.materialIndex !== k) pieces.push({ start: o, count: 0, materialIndex: k });
      pieces.at(-1).count += r.count;
      for (let i = r.start; i < r.start + r.count; i++) {
        const v = idx[i];
        if (remap[v] < 0) remap[v] = n++;
        index[o++] = remap[v];
      }
    }
    this.model.updateMatrixWorld(true);
    const m = this.base.matrixWorld, nm = new THREE.Matrix3().getNormalMatrix(m);
    const P = new Float32Array(n * 3), N = new Float32Array(n * 3);
    const src = g.attributes, uvSrc = src.uv, U = uvSrc ? new Float32Array(n * 2) : null;
    const uv1Src = src.uv1, U1 = uv1Src ? new Float32Array(n * 2) : null;
    const colSrc = src.color, C = colSrc ? new Float32Array(n * colSrc.itemSize) : null;
    const v3 = new THREE.Vector3();
    for (let v = 0; v < remap.length; v++) {
      const k = remap[v];
      if (k < 0) continue;
      v3.fromBufferAttribute(src.position, v).applyMatrix4(m);
      P[k * 3] = v3.x; P[k * 3 + 1] = v3.y; P[k * 3 + 2] = v3.z;
      if (src.normal) {
        v3.fromBufferAttribute(src.normal, v).applyMatrix3(nm).normalize();
        N[k * 3] = v3.x; N[k * 3 + 1] = v3.y; N[k * 3 + 2] = v3.z;
      }
      if (U) { U[k * 2] = uvSrc.getX(v); U[k * 2 + 1] = uvSrc.getY(v); }
      if (U1) { U1[k * 2] = uv1Src.getX(v); U1[k * 2 + 1] = uv1Src.getY(v); }
      if (C) for (let c = 0; c < colSrc.itemSize; c++) C[k * colSrc.itemSize + c] = colSrc.getComponent(v, c);
    }
    stretch(P, src.normal ? N : null);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(P, 3));
    if (src.normal) geo.setAttribute('normal', new THREE.BufferAttribute(N, 3));
    else geo.computeVertexNormals();
    if (U) geo.setAttribute('uv', new THREE.BufferAttribute(U, 2));
    if (U1) geo.setAttribute('uv1', new THREE.BufferAttribute(U1, 2));
    if (C) geo.setAttribute('color', new THREE.BufferAttribute(C, colSrc.itemSize));
    geo.setIndex(new THREE.BufferAttribute(index, 1));
    // own copies so the hover glow and a new colour stay on this part
    const mats = this.sourceMaterials.map((x) => x.clone());
    if (S > 1) for (const p of pieces) geo.addGroup(p.start, p.count, p.materialIndex);
    const mesh = new THREE.Mesh(geo, S > 1 ? mats : mats[0]);
    mesh.userData.sig = sig;
    mesh.userData.ownMaterial = true;
    this.addSkinMesh(key, mesh, pickPart);
    this.dirty = true;
    return mesh;
  }

  /**
   * Give a shown group its own texture in a new colour, or back its own look (null).
   * rec: see recolorMaterial; with several pieces in the file, one per piece (null keeps that piece).
   */
  setRecolor(key, rec) {
    const mesh = this.skins.get(key);
    if (!mesh) return;
    const sig = rec ? JSON.stringify(rec) : '';
    if ((mesh.userData.recolor || '') === sig) return;
    const list = Array.isArray(rec) ? rec : [rec];
    const next = this.sourceMaterials.map((base, k) => (list[k] ? recolorMaterial(base, list[k]) : base.clone()));
    const prev = mesh.material;
    mesh.material = Array.isArray(prev) ? next : next[0];
    mesh.userData.recolor = sig;
    for (const m of [prev].flat()) m.dispose();
    this.dirty = true;
  }

  setSkinUV(key, uv) {
    const mesh = this.skins.get(key);
    if (!mesh) return;
    mesh.geometry.attributes.uv.array.set(uv);
    mesh.geometry.attributes.uv.needsUpdate = true;
    this.dirty = true;
  }

  /** Soft glow on a re-skinned group while the mouse is over it. */
  setSkinHighlight(key, on) {
    const mesh = this.skins.get(key);
    if (!mesh) return;
    const want = on ? 0.07 : 0;
    for (const m of [mesh.material].flat()) {
      // a glow texture carries the look of "shaded" exports: leave it alone
      if (!m?.emissive || m.emissiveMap) continue;
      if (m.emissive.r !== want) {
        m.emissive.setRGB(want, want * 0.8, want * 0.6);
        this.dirty = true;
      }
    }
  }

  setSkinVisible(key, visible) {
    const mesh = this.skins.get(key);
    if (mesh && mesh.visible !== visible) {
      mesh.visible = visible;
      if (mesh.userData.pick) mesh.userData.pick.visible = visible;
      this.updateDimensions();
      this.dirty = true;
    }
  }

  // ---------- dimensions ----------

  clearDimensions() {
    for (const c of [...this.dimGroup.children]) { this.dimGroup.remove(c); c.geometry.dispose(); c.material.dispose(); }
    for (const l of this.dimLabels) l.el.remove();
    this.dimLabels = [];
  }

  setDimensionsVisible(on) {
    this.dimsOn = on;
    this.updateDimensions();
  }

  /** W along the front floor edge, D along the right floor edge, H up the back corner, in mm. */
  updateDimensions() {
    this.clearDimensions();
    if (!this.dimsOn || !this.model || !this.base) { this.dirty = true; return; }
    const box = this.bounds();
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3());
    const { w, d, front } = this.axes;
    const pad = Math.max(size.x, size.z) * 0.06, tick = pad * 0.35;
    const y0 = box.min.y + 0.002;
    const dFront = front > 0 ? box.max.getComponent(d) + pad : box.min.getComponent(d) - pad;
    const dBack = front > 0 ? box.min.getComponent(d) : box.max.getComponent(d);
    const wSide = box.max.getComponent(w) + pad;
    const pt = (wv, y, dv) => new THREE.Vector3().setComponent(w, wv).setComponent(d, dv).setY(y);
    const lines = [
      { a: pt(box.min.getComponent(w), y0, dFront), b: pt(box.max.getComponent(w), y0, dFront), tickDir: pt(0, 0, 1), text: `W ${Math.round(size.getComponent(w) * 1000)}` },
      { a: pt(wSide, y0, box.min.getComponent(d)), b: pt(wSide, y0, box.max.getComponent(d)), tickDir: pt(1, 0, 0), text: `D ${Math.round(size.getComponent(d) * 1000)}` },
      { a: pt(wSide, box.min.y, dBack), b: pt(wSide, box.max.y, dBack), tickDir: pt(1, 0, 0), text: `H ${Math.round(size.y * 1000)}` },
    ];
    const verts = [];
    for (const l of lines) {
      verts.push(...l.a.toArray(), ...l.b.toArray());
      for (const p of [l.a, l.b]) {
        const t = l.tickDir.clone().multiplyScalar(tick);
        verts.push(...p.clone().sub(t).toArray(), ...p.clone().add(t).toArray());
      }
      const el = document.createElement('div');
      el.className = 'dim-label';
      el.textContent = l.text;
      this.host.appendChild(el);
      this.dimLabels.push({ el, at: l.a.clone().add(l.b).multiplyScalar(0.5) });
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    const color = getComputedStyle(this.host).getPropertyValue('--dim-line').trim() || '#6f665c';
    const lineMat = new THREE.LineBasicMaterial({ color, depthTest: false, transparent: true, opacity: 0.9, toneMapped: false });
    const seg = new THREE.LineSegments(geo, lineMat);
    seg.renderOrder = 10;
    this.dimGroup.add(seg);
    this.dirty = true;
  }

  placeLabels() {
    if (!this.dimLabels.length) return;
    const w = this.host.clientWidth, h = this.host.clientHeight;
    const v = new THREE.Vector3();
    for (const l of this.dimLabels) {
      v.copy(l.at).project(this.camera);
      const hide = v.z > 1;
      l.el.style.display = hide ? 'none' : '';
      l.el.style.transform = `translate(${((v.x + 1) / 2) * w}px, ${((1 - v.y) / 2) * h}px) translate(-50%, -50%)`;
    }
  }

  maxAnisotropy() {
    return Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
  }

  /**
   * Where a product photo is taken from: 'current' (as the view is now), 'front', 'quarter'
   * (45° from the front, a little above) or 'side', as a unit vector from the furniture.
   */
  viewDirection(angle = 'current') {
    if (angle === 'current' || !this.model) return new THREE.Vector3().subVectors(this.camera.position, this.controls.target).normalize();
    const f = new THREE.Vector3().setComponent(this.axes.d, this.axes.front);
    const side = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), f).normalize();
    const dir = angle === 'front' ? f : angle === 'side' ? side : f.multiplyScalar(Math.SQRT1_2).add(side.multiplyScalar(Math.SQRT1_2));
    dir.y = angle === 'quarter' ? 0.42 : 0.2;
    return dir.normalize();
  }

  /**
   * Product photo of what is shown: no selection colours or dimension lines, seen from the
   * current direction (or angle, see viewDirection) and framed around the furniture and its
   * floor shadow. background null = transparent PNG; a CSS colour fills it (a JPEG when
   * format says so). Resolves a Blob of width × height pixels.
   */
  async snapshot({ width = 1600, height = 1200, margin = 0.05, angle = 'current', background = null, format = 'image/png', quality = 0.92 } = {}) {
    if (!this.model) return null;
    const box = this.bounds();
    if (box.isEmpty()) return null;
    this.placeShadow(box);
    this.shadow.updateMatrixWorld();
    const center = box.getCenter(new THREE.Vector3());
    const radius = box.getSize(new THREE.Vector3()).length() / 2;
    const cam = this.camera.clone();
    cam.aspect = width / height;
    cam.clearViewOffset();
    const half = THREE.MathUtils.degToRad(cam.fov / 2);
    const dist = (radius / Math.sin(Math.min(half, Math.atan(Math.tan(half) * cam.aspect)))) * 1.05;
    const dir = this.viewDirection(angle);
    cam.position.copy(center).addScaledVector(dir, dist);
    cam.near = dist / 100;
    cam.far = dist * 20;
    cam.lookAt(center);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    // where the box corners and the visible part of the shadow land in that camera's picture
    const pts = [];
    for (let i = 0; i < 8; i++) pts.push(new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z));
    for (let a = 0; a < 32; a++) {
      const t = (a / 32) * Math.PI * 2; // the shadow fades out at 0.5; past 0.47 it is under 3%
      pts.push(new THREE.Vector3(Math.cos(t) * 0.47, Math.sin(t) * 0.47, 0).applyMatrix4(this.shadow.matrixWorld));
    }
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const p of pts) {
      p.project(cam);
      x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
    }
    // crop the picture to that rectangle plus the margin, at full resolution (no resampling)
    const fill = 1 - 2 * margin;
    const fullW = Math.min((2 * width * fill) / (x1 - x0), (2 * height * fill * cam.aspect) / (y1 - y0));
    const fullH = fullW / cam.aspect;
    const cx = (((x0 + x1) / 2 + 1) / 2) * fullW, cy = ((1 - (y0 + y1) / 2) / 2) * fullH;
    cam.setViewOffset(fullW, fullH, cx - width / 2, cy - height / 2, width, height);

    const r = this.renderer;
    const prevSize = r.getSize(new THREE.Vector2()), prevRatio = r.getPixelRatio();
    const helpers = [this.dimGroup, this.overlay, this.cut?.mesh, this.cut?.sheet].filter((o) => o?.visible && o.parent);
    const out = document.createElement('canvas');
    out.width = width;
    out.height = height;
    try {
      for (const o of helpers) o.visible = false;
      r.setPixelRatio(1);
      r.setSize(width, height, false);
      r.render(this.scene, cam);
      // copy before the browser shows the frame (the drawing buffer is not kept)
      const g = out.getContext('2d');
      if (background) { g.fillStyle = background; g.fillRect(0, 0, width, height); }
      g.drawImage(r.domElement, 0, 0);
    } finally {
      for (const o of helpers) o.visible = true;
      r.setPixelRatio(prevRatio);
      r.setSize(prevSize.x, prevSize.y, false);
      this.dirty = true;
    }
    return new Promise((res, rej) => out.toBlob((b) => (b ? res(b) : rej(new Error('사진을 만들지 못했어요.'))), format, quality));
  }
}
