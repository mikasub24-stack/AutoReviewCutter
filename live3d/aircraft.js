// Máy bay dựng bằng code: tiêm kích cánh quạt, ném bom 2-4 động cơ, trực thăng Huey, tiêm kích phản lực.
// Mũi hướng -Z, cánh theo X, lên +Y. userData: { update(t), guns:[Object3D], tails:[Object3D], bombs:Object3D }
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { put, box, cyl, ball, lathe, weather, markTex, DecalGeometry, fbm, ss } from './tank.js';

// ---------- dựng khối theo mặt cắt ----------
function ringsToGeo(rings, cap0 = true, cap1 = true) {
  const n = rings[0].length, pos = [], idx = [];
  for (const r of rings) for (const p of r) pos.push(p[0], p[1], p[2]);
  for (let i = 0; i < rings.length - 1; i++) for (let k = 0; k < n; k++) { const a = i * n + k, b = i * n + (k + 1) % n, c = a + n, d = b + n; idx.push(a, b, c, b, d, c); }
  for (const [on, ri, flip] of [[cap0, 0, false], [cap1, rings.length - 1, true]]) if (on) {
    const r = rings[ri], cx = r.reduce((s, p) => s + p[0], 0) / n, cy = r.reduce((s, p) => s + p[1], 0) / n, cz = r.reduce((s, p) => s + p[2], 0) / n, ci = pos.length / 3; pos.push(cx, cy, cz);
    for (let k = 0; k < n; k++) { const a = ri * n + k, b = ri * n + (k + 1) % n; flip ? idx.push(ci, a, b) : idx.push(ci, b, a); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(pos.length / 3 * 2), 2)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
// thân: mỗi mặt cắt {z, rx, ry, cx, cy, pw}
function loft(secs, seg = 28) {
  return ringsToGeo(secs.map(s => { const r = [], pw = s.pw || 2; for (let k = 0; k < seg; k++) { const a = k / seg * 6.2832, c = Math.cos(a), sn = Math.sin(a); r.push([(s.cx || 0) + s.rx * Math.sign(c) * Math.pow(Math.abs(c), 2 / pw), (s.cy || 0) + s.ry * Math.sign(sn) * Math.pow(Math.abs(sn), 2 / pw), s.z]); } return r; }));
}
const foilY = (x, t) => 5 * t * (.2969 * Math.sqrt(x) - .126 * x - .3516 * x * x + .2843 * x * x * x - .1015 * x * x * x * x);
// cánh: các trạm {x, y, zLE, chord, thick}; vertical=true cho vây đuôi (trạm {y, x0, zLE, chord, thick})
function wing(sts, vertical = false, n = 12) {
  const rings = sts.map(s => { const r = [], up = [], lo = []; for (let i = 0; i <= n; i++) { const xc = (1 - Math.cos(i / n * Math.PI)) / 2, yt = foilY(xc, s.thick); up.push([xc, yt]); lo.push([xc, -yt]); }
    const pts = [...up, ...lo.slice(1, -1).reverse()]; for (const [xc, yt] of pts) r.push(vertical ? [(s.x0 || 0) + yt * s.chord, s.y, s.zLE + xc * s.chord] : [s.x, s.y + yt * s.chord, s.zLE + xc * s.chord]); if (vertical) r.reverse(); return r; });
  return ringsToGeo(rings);
}
const mirror = (g) => { const m = g.clone(); m.scale(-1, 1, 1); const idx = m.index.array; for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; } m.index.needsUpdate = true; m.computeVertexNormals(); return m; };

// ---------- vật liệu ----------
function paintMesh(geos, upper, lower, camoB, { rough = .5, metal = .25, camo = 0, yoff = 4, dust = .8, ns = 1 } = {}) {
  const g = mergeGeometries(geos.map(x => { const q = x.index ? x.toNonIndexed() : x.clone(); for (const k of Object.keys(q.attributes)) if (!['position', 'normal', 'uv'].includes(k)) q.deleteAttribute(k); if (!q.attributes.uv) q.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(q.attributes.position.count * 2), 2)); return q; }), false);
  const p = g.attributes.position, nr = g.attributes.normal, col = new Float32Array(p.count * 3), U = new THREE.Color(upper), Lw = new THREE.Color(lower), C = new THREE.Color(camoB), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) { const ny = nr.getY(i), t = ss(ny, -.45, -.1); c.copy(Lw).lerp(U, t);
    if (camo && t > .5) { const n = fbm(p.getX(i) * .55 + 3, p.getY(i) * .8, p.getZ(i) * .55); if (n > .5) c.lerp(C, ss(n, .5, .55)); }
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3)); g.computeBoundingSphere();
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: rough, metalness: metal, side: THREE.DoubleSide }); weather(m, yoff, 0, dust, ns);
  const mesh = new THREE.Mesh(g, m); mesh.castShadow = mesh.receiveShadow = true; return mesh;
}
const solid = (geos, hex, rough = .5, metal = .5, extra = {}) => { const g = mergeGeometries(geos.map(x => { const q = x.index ? x.toNonIndexed() : x.clone(); for (const k of Object.keys(q.attributes)) if (!['position', 'normal', 'uv'].includes(k)) q.deleteAttribute(k); if (!q.attributes.uv) q.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(q.attributes.position.count * 2), 2)); return q; }), false);
  const m = new THREE.MeshStandardMaterial({ color: hex, roughness: rough, metalness: metal, side: THREE.DoubleSide, ...extra }); const mesh = new THREE.Mesh(g, m); mesh.castShadow = mesh.receiveShadow = true; return mesh; };
const glassMat = () => new THREE.MeshPhysicalMaterial({ color: 0x1b2a33, roughness: .06, metalness: .2, transparent: true, opacity: .55, side: THREE.DoubleSide });
let _blurTex = null;
function blurTex() { if (_blurTex) return _blurTex; const c = document.createElement('canvas'); c.width = c.height = 256; const x = c.getContext('2d'); const g = x.createRadialGradient(128, 128, 20, 128, 128, 126); g.addColorStop(0, 'rgba(60,60,55,.0)'); g.addColorStop(.45, 'rgba(70,70,64,.22)'); g.addColorStop(.92, 'rgba(70,70,64,.30)'); g.addColorStop(1, 'rgba(70,70,64,0)'); x.fillStyle = g; x.fillRect(0, 0, 256, 256); _blurTex = new THREE.CanvasTexture(c); return _blurTex; }

// cánh quạt: n lá, bán kính r; trả về nhóm quay quanh trục Z (mũi -Z)
function propeller(r = 1.6, blades = 3, hub = .2) {
  const g = new THREE.Group(), geos = [];
  for (let b = 0; b < blades; b++) { const bg = new THREE.BoxGeometry(.2, r, .035, 1, 8, 1), p = bg.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i) + r / 2, t = y / r; const w = .2 * (1 - .35 * t) * (t < .12 ? .55 + 4 * t : 1), tw = (.7 - .55 * t); p.setX(i, p.getX(i) / .2 * w); const x = p.getX(i), z = p.getZ(i); p.setX(i, x * Math.cos(tw) - z * Math.sin(tw)); p.setZ(i, x * Math.sin(tw) + z * Math.cos(tw)); p.setY(i, y + hub * .5); }
    bg.computeVertexNormals(); bg.rotateZ(b / blades * Math.PI * 2); geos.push(bg); }
  const bl = solid(geos, 0x1a1a18, .55, .35); g.add(bl);
  const disc = new THREE.Mesh(new THREE.CircleGeometry(r * 1.02, 40), new THREE.MeshBasicMaterial({ map: blurTex(), transparent: true, depthWrite: false, side: THREE.DoubleSide, opacity: .9 })); g.add(disc);
  return g;
}
// bia ngụy trang nhận diện + dán huy hiệu lên mặt thân/cánh
function mark(parent, mesh, kind, specs) {
  parent.updateMatrixWorld(true); const mat = new THREE.MeshStandardMaterial({ map: markTex(kind), transparent: true, roughness: .7, polygonOffset: true, polygonOffsetFactor: -4, depthWrite: false }), inv = parent.matrixWorld.clone().invert();
  for (const s of specs) { const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(...s.n).normalize()), e = new THREE.Euler().setFromQuaternion(q);
    const dg = new DecalGeometry(mesh, new THREE.Vector3(...s.p), e, new THREE.Vector3(s.s, s.s, s.d || 1.2)); dg.applyMatrix4(inv); parent.add(new THREE.Mesh(dg, mat)); }
}

const FSPEC = {
  us: { up: 0x5c6146, lo: 0xa9aca7, camo: 0, mk: 'us', span: 11.2, c0: 2.55, c1: 1.15, nose: 'inline', canopy: 'bubble', guns: 3, spin: 0x9a9a95, rough: .45, metal: .2, len: 9.6 },
  gb: { up: 0x4b5a3c, lo: 0x9bb1a9, camo: 1, camoB: 0x6a5a40, mk: 'gb', span: 11.2, c0: 2.5, c1: .95, nose: 'inline', canopy: 'bubble', guns: 2, spin: 0x202020, rough: .5, metal: .2, len: 9.1, ell: 1 },
  de: { up: 0x5d6448, lo: 0x9fb2bb, camo: 1, camoB: 0x434e38, mk: 'de', span: 9.9, c0: 1.95, c1: 1.0, nose: 'inline', canopy: 'frame', guns: 1, spin: 0x2a2a28, rough: .5, metal: .2, len: 8.9, nosecol: 0xd8b22c },
  su: { up: 0x44563a, lo: 0x8aaac2, camo: 1, camoB: 0x5b5a44, mk: 'su', span: 9.7, c0: 2.0, c1: 1.05, nose: 'inline', canopy: 'bubble', guns: 1, spin: 0xb02a20, rough: .5, metal: .2, len: 8.6 },
  jp: { up: 0xa5a98c, lo: 0xa5a98c, camo: 0, mk: 'jp', span: 12.0, c0: 2.4, c1: 1.0, nose: 'radial', canopy: 'bubble', guns: 2, spin: 0x2a2a25, rough: .55, metal: .15, len: 9.0, round: 1 },
};

export function makeFighter({ nation = 'us', scale = 1, insignia = null } = {}) {   /* insignia: phù hiệu nước thật khi mượn thân máy bay nước khác */
  const S = FSPEC[nation] ? { ...FSPEC[nation], own: 1 } : FSPEC.us, root = new THREE.Group(), L = S.len, half = S.span / 2, zn = -L / 2 + .2;
  const paint = [], dark = [], metal = [], glass = [];
  // thân
  const rad = S.nose === 'radial';
  const secs = rad ? [{ z: zn + .1, rx: .62, ry: .62 }, { z: zn + .5, rx: .7, ry: .7 }, { z: zn + 1.3, rx: .66, ry: .68 }, { z: -.6, rx: .5, ry: .6, cy: .06 }, { z: .8, rx: .44, ry: .56, cy: .1 }, { z: 2.4, rx: .3, ry: .4, cy: .16 }, { z: L / 2 - .5, rx: .13, ry: .2, cy: .2 }, { z: L / 2, rx: .05, ry: .1, cy: .22 }]
    : [{ z: zn + .1, rx: .22, ry: .24 }, { z: zn + .4, rx: .38, ry: .42 }, { z: zn + 1.4, rx: .52, ry: .56, cy: .02 }, { z: -.4, rx: .56, ry: .66, cy: .08 }, { z: 1.0, rx: .48, ry: .6, cy: .1 }, { z: 2.5, rx: .32, ry: .42, cy: .14 }, { z: L / 2 - .5, rx: .13, ry: .22, cy: .2 }, { z: L / 2, rx: .05, ry: .1, cy: .22 }];
  paint.push(loft(secs));
  // cánh
  const wst = []; for (let i = 0; i <= 8; i++) { const u = i / 8, x = .55 + u * (half - .55); let ch = S.ell ? S.c0 * Math.sqrt(Math.max(.02, 1 - u * u * .94)) : S.c0 + (S.c1 - S.c0) * u; if (S.round && u > .9) ch *= 1 - (u - .9) * 3.2;
    wst.push({ x, y: -.28 + u * .38, zLE: -.9 + u * (S.ell ? .25 : .55) - (S.ell ? 0 : 0) + (ch < S.c0 ? (S.c0 - ch) * .0 : 0) - .15 * (1 - u), chord: ch, thick: .13 - .025 * u }); }
  const wR = wing(wst); paint.push(wR, mirror(wR));
  // đuôi ngang + đứng
  const tail = []; for (let i = 0; i <= 4; i++) { const u = i / 4; tail.push({ x: .15 + u * 1.7, y: .24 + .02 * u, zLE: L / 2 - 1.35 + u * .5, chord: 1.05 - .45 * u, thick: .09 }); } const tR = wing(tail); paint.push(tR, mirror(tR));
  const fin = []; for (let i = 0; i <= 4; i++) { const u = i / 4; fin.push({ y: .28 + u * 1.45, x0: 0, zLE: L / 2 - 1.5 + u * .75, chord: 1.55 - .85 * u, thick: .08 }); } paint.push(wing(fin, true));
  // ca-bin
  const can = new THREE.SphereGeometry(1, 24, 14, 0, Math.PI * 2, 0, Math.PI / 2); put(glass, can, 0, .6, rad ? -.05 : -.15, 0, 0, 0, .42, S.canopy === 'bubble' ? .42 : .34, rad ? 1.25 : 1.3);
  put(dark, new THREE.TorusGeometry(1, .02, 6, 24, Math.PI), 0, .6, .15, 0, 0, 0, .42, .42, 1).rotateY?.(0);
  for (const z of [-.6, .3, 1.0]) put(metal, new THREE.TorusGeometry(.4, .018, 6, 18, Math.PI), 0, .62, z - .0, 0, 0, 0, 1, S.canopy === 'bubble' ? .9 : .75, 1);
  box(dark, .5, .28, .5, 0, .6, -.9, 0, 0, 0);
  // mũi: chụp quay + ống xả + ống hút
  const spinner = new THREE.ConeGeometry(.24, .62, 20); put(metal, spinner, 0, 0, zn - .1, -Math.PI / 2, 0, 0);
  if (rad) { for (let k = 0; k < 14; k++) { const a = k / 14 * 6.2832; put(dark, new THREE.CylinderGeometry(.06, .06, .5, 6), Math.cos(a) * .64, Math.sin(a) * .64, zn + .55, Math.PI / 2, 0, 0); } }
  else { for (const s of [-1, 1]) for (let k = 0; k < 6; k++) cyl(dark, .04, .05, .22, s * .46, .12, zn + 1.0 + k * .22, 0, 0, s * .45, 8); if (S.mk === 'us') { box(paint, .6, .42, 1.3, 0, -.58, .5, 0, 0, 0); } }
  // bánh đuôi, ăng-ten, ống pitot
  cyl(dark, .045, .045, .35, 0, -.05, L / 2 - .4, 0, 0, 0, 8); cyl(metal, .01, .01, 1.3, 0, 1.0, .5, .5, 0, 0, 5); cyl(dark, .012, .012, .45, half * .6, -.05, -.9 - .5, Math.PI / 2, 0, 0, 5);
  // súng cánh: nòng nhô ra mép trước
  const gunTips = [], gx = S.guns === 3 ? [1.9, 2.5, 3.1] : S.guns === 2 ? [1.7, 2.7] : [0];
  for (const s of [-1, 1]) for (const x of gx) { if (!x) continue; const z0 = -.95 - (x / half) * .55 - .12; cyl(dark, .032, .032, .7, s * x, -.12 + (x / half) * .1, z0 - .2, Math.PI / 2, 0, 0, 8); cyl(metal, .042, .042, .1, s * x, -.12 + (x / half) * .1, z0 - .52, Math.PI / 2, 0, 0, 8); const o = new THREE.Object3D(); o.position.set(s * x, -.12 + (x / half) * .1, z0 - .6); root.add(o); gunTips.push(o); }
  if (S.guns === 1) { const o = new THREE.Object3D(); o.position.set(0, .2, zn - .2); root.add(o); gunTips.push(o); cyl(dark, .035, .035, .5, .22, .38, zn + .5, Math.PI / 2, 0, 0, 8); cyl(dark, .035, .035, .5, -.22, .38, zn + .5, Math.PI / 2, 0, 0, 8); }
  const pm = paintMesh(paint, S.up, S.lo, S.camoB || S.up, { camo: S.camo, rough: S.rough, metal: S.metal }); root.add(pm);
  root.add(solid(dark, 0x1a1b19, .6, .5)); root.add(solid(metal, S.spin, .4, .7)); const gm = new THREE.Mesh(mergeGeometries(glass.map(g => g.index ? g.toNonIndexed() : g)), glassMat()); root.add(gm);
  if (S.nosecol) { const ring = new THREE.Mesh(new THREE.CylinderGeometry(.4, .42, .3, 22), new THREE.MeshStandardMaterial({ color: S.nosecol, roughness: .5 })); ring.rotation.x = Math.PI / 2; ring.position.set(0, .0, zn + .55); root.add(ring); }
  const prop = propeller(rad ? 1.55 : 1.5, rad ? 3 : 3, .25); prop.position.set(0, 0, zn - .25); root.add(prop);
  // huy hiệu
  mark(root, pm, insignia || (S.own ? S.mk : nation), [{ p: [half * .62, 0, .1], n: [0, 1, 0], s: 1.5, d: 1.2 }, { p: [-half * .62, 0, .1], n: [0, 1, 0], s: 1.5, d: 1.2 }, { p: [0, .15, L / 2 - 2.0], n: [1, 0, 0], s: 1.2, d: 1.8 }]);
  root.userData = { guns: gunTips, prop, nation, kind: 'fighter', slots: [{ p: [0, -.38, rad ? -.15 : -.2], r: Math.PI, pose: 'sit' }], update(t) { prop.rotation.z = t * 90; } };
  root.scale.setScalar(scale); return root;
}

// ---------- máy bay ném bom ----------
const BSPEC = {
  us: { n: 4, up: 0xb9bcb7, lo: 0xb9bcb7, camo: 0, mk: 'us', span: 31.6, len: 22.5, rx: 1.45, ry: 1.7, rough: .38, metal: .6 },
  gb: { n: 4, up: 0x4f5a3b, lo: 0x1f2326, camo: 1, camoB: 0x5d5037, mk: 'gb', span: 31, len: 21, rx: 1.4, ry: 1.6, rough: .6, metal: .1 },
  de: { n: 2, up: 0x55603f, lo: 0x8aa0ae, camo: 1, camoB: 0x3e4733, mk: 'de', span: 22.5, len: 16.4, rx: 1.15, ry: 1.3, rough: .55, metal: .15 },
  su: { n: 2, up: 0x46583b, lo: 0x8aaac2, camo: 1, camoB: 0x5b5a44, mk: 'su', span: 17.2, len: 12.6, rx: 1.0, ry: 1.1, rough: .55, metal: .15 },
};
export function makeBomber({ nation = 'us', scale = 1, insignia = null } = {}) {   /* insignia: phù hiệu nước thật khi mượn thân máy bay nước khác */
  const S = BSPEC[nation] ? { ...BSPEC[nation], own: 1 } : BSPEC.us, root = new THREE.Group(), L = S.len, half = S.span / 2, paint = [], dark = [], metal = [], glass = [], tips = [];
  const zn = -L * .46, rx = S.rx, ry = S.ry;
  const secs = [{ z: zn, rx: .15, ry: .2, cy: -.15 }, { z: zn + .9, rx: rx * .62, ry: ry * .6, cy: -.05 }, { z: zn + 2.4, rx: rx * .9, ry: ry * .88, cy: .05 }, { z: -L * .18, rx, ry, cy: .1 }, { z: L * .12, rx: rx * .96, ry: ry * .96, cy: .1 }, { z: L * .32, rx: rx * .62, ry: ry * .66, cy: .22 }, { z: L * .46, rx: rx * .22, ry: ry * .3, cy: .4 }, { z: L * .5, rx: .06, ry: .12, cy: .45 }];
  paint.push(loft(secs, 32));
  const wst = []; for (let i = 0; i <= 10; i++) { const u = i / 10; wst.push({ x: rx * .8 + u * (half - rx * .8), y: -.5 + u * .8, zLE: -1.5 + u * 1.6 - (1 - u) * 1.0, chord: 4.6 - (S.n === 4 ? 2.9 : 2.5) * u, thick: .15 - .05 * u }); } const wR = wing(wst); paint.push(wR, mirror(wR));
  const tl = []; for (let i = 0; i <= 4; i++) { const u = i / 4; tl.push({ x: .2 + u * (half * .22), y: .5 + .02 * u, zLE: L * .39 + u * .7, chord: 2.5 - 1.3 * u, thick: .1 }); } const tR = wing(tl); paint.push(tR, mirror(tR));
  const fh = S.n === 4 ? 5.0 : 3.6, fin = []; for (let i = 0; i <= 5; i++) { const u = i / 5; fin.push({ y: .5 + u * fh, x0: 0, zLE: L * .36 + u * 1.6, chord: 4.2 - 2.3 * u, thick: .09 }); } paint.push(wing(fin, true));
  // động cơ + cánh quạt
  const props = [], xs = S.n === 4 ? [-half * .55, -half * .27, half * .27, half * .55] : [-half * .32, half * .32];
  for (const x of xs) { const y = -.35 + (Math.abs(x) / half) * .55 - .1, z0 = -1.8 - (Math.abs(x) / half) * .8;
    paint.push(loft([{ z: z0 - .6, rx: .62, ry: .62, cx: x, cy: y }, { z: z0, rx: .7, ry: .7, cx: x, cy: y }, { z: z0 + 1.6, rx: .62, ry: .62, cx: x, cy: y - .05 }, { z: z0 + 3.4, rx: .3, ry: .3, cx: x, cy: y - .1 }, { z: z0 + 4.4, rx: .08, ry: .1, cx: x, cy: y - .12 }], 20));
    for (let k = 0; k < 12; k++) { const a = k / 12 * 6.2832; cyl(dark, .05, .05, .5, x + Math.cos(a) * .7, y + Math.sin(a) * .7, z0 - .15, Math.PI / 2, 0, 0, 6); }
    put(metal, new THREE.ConeGeometry(.3, .6, 18), x, y, z0 - .85, -Math.PI / 2, 0, 0);
    const p = propeller(2.0, 3, .3); p.position.set(x, y, z0 - 1.05); root.add(p); props.push(p); }
  // kính mũi, ca-bin, tháp súng
  put(glass, new THREE.SphereGeometry(1, 22, 14, 0, 6.2832, 0, Math.PI), 0, .15, zn + 1.0, 0, 0, 0, rx * .68, ry * .62, 1.5);
  put(glass, new THREE.SphereGeometry(1, 22, 12, 0, 6.2832, 0, Math.PI / 2), 0, ry * .86 + .1, -L * .2, 0, 0, 0, rx * .72, .6, 1.6);
  for (const z of [-L * .26, -L * .2, -L * .14]) put(metal, new THREE.TorusGeometry(.7, .02, 6, 18, Math.PI), 0, ry * .86 + .1, z, 0, Math.PI / 2, 0, 1, .85, 1).rotateX?.(0);
  const turret = (x, y, z, ang) => { put(dark, new THREE.SphereGeometry(.55, 16, 12), x, y, z); put(glass, new THREE.SphereGeometry(.5, 14, 10, 0, 6.2832, 0, Math.PI / 2), x, y + .05, z); for (const s of [-1, 1]) { cyl(dark, .035, .035, 1.1, x + s * .12, y + .05, z - .8, Math.PI / 2, 0, 0, 8); } const o = new THREE.Object3D(); o.position.set(x, y + .05, z - 1.35); root.add(o); tips.push(o); };
  turret(0, ry * 1.0 + .45, -L * .1, 0); turret(0, -ry * .95 - .1, -L * .02, 0); if (S.n === 4) { for (const s of [-1, 1]) { box(dark, .1, .55, .75, s * (rx - .05), .25, L * .12, 0, 0, 0); cyl(dark, .03, .03, .9, s * (rx + .25), .3, L * .12 - .6, Math.PI / 2, 0, 0, 8); } cyl(dark, .04, .04, 1.0, .1, .5, L * .5, Math.PI / 2, 0, 0, 8); cyl(dark, .04, .04, 1.0, -.1, .5, L * .5, Math.PI / 2, 0, 0, 8); const o = new THREE.Object3D(); o.position.set(0, .5, L * .5 + .55); root.add(o); tips.push(o); }
  const bomb = new THREE.Object3D(); bomb.position.set(0, -ry * .9, -.2); root.add(bomb);
  box(dark, rx * 1.1, .03, 4.2, 0, -ry * .93, -.4, 0, 0, 0);
  const pm = paintMesh(paint, S.up, S.lo, S.camoB || S.up, { camo: S.camo, rough: S.rough, metal: S.metal, ns: .5 }); root.add(pm); root.add(solid(dark, 0x1c1d1b, .6, .5)); root.add(solid(metal, 0x777873, .4, .7));
  root.add(new THREE.Mesh(mergeGeometries(glass.map(g => g.index ? g.toNonIndexed() : g)), glassMat()));
  mark(root, pm, insignia || (S.own ? S.mk : nation), [{ p: [half * .7, 0, -.4], n: [0, 1, 0], s: 3.0, d: 1.6 }, { p: [-half * .7, 0, -.4], n: [0, 1, 0], s: 3.0, d: 1.6 }, { p: [0, .5, L * .27], n: [1, 0, 0], s: 2.2, d: 2.6 }]);
  root.userData = { guns: tips, props, bomb, nation, kind: 'bomber', slots: [{ p: [-.5, .62, -L * .2], r: Math.PI, pose: 'sit' }, { p: [.5, .62, -L * .2], r: Math.PI, pose: 'sit' }], update(t) { props.forEach((p, i) => p.rotation.z = t * 80 + i); } };
  root.scale.setScalar(scale); return root;
}

// ---------- trực thăng Huey ----------
export function makeHelicopter({ nation = 'us', scale = 1 } = {}) {
  const root = new THREE.Group(), paint = [], dark = [], metal = [], glass = [], tips = [], gunners = [];
  const sv = nation === 'sv', col = 0x4a5136;
  paint.push(loft([{ z: -2.5, rx: .3, ry: .45, cy: 1.2 }, { z: -1.8, rx: .75, ry: .85, cy: 1.2 }, { z: -.6, rx: 1.0, ry: 1.1, cy: 1.35 }, { z: .9, rx: 1.0, ry: 1.1, cy: 1.4 }, { z: 2.0, rx: .8, ry: .9, cy: 1.5 }, { z: 2.9, rx: .45, ry: .5, cy: 1.6 }], 28));
  paint.push(loft([{ z: 2.7, rx: .38, ry: .42, cy: 1.65 }, { z: 4.5, rx: .26, ry: .3, cy: 1.8 }, { z: 6.3, rx: .17, ry: .22, cy: 1.95 }, { z: 7.7, rx: .1, ry: .14, cy: 2.1 }], 18));
  const fin = []; for (let i = 0; i <= 4; i++) { const u = i / 4; fin.push({ y: 2.0 + u * 1.4, x0: 0, zLE: 6.6 + u * 1.0, chord: 1.4 - .6 * u, thick: .08 }); } paint.push(wing(fin, true));
  const hs = []; for (let i = 0; i <= 3; i++) { const u = i / 3; hs.push({ x: .15 + u * 1.2, y: 2.05, zLE: 6.4, chord: .8 - .2 * u, thick: .07 }); } const hR = wing(hs); paint.push(hR, mirror(hR));
  // mui + kính chắn gió, cửa mở, ghế
  put(glass, new THREE.SphereGeometry(1, 20, 12, 0, 6.2832, 0, Math.PI / 2), 0, 1.62, -1.55, 0, 0, 0, .86, .62, 1.1); box(dark, .5, .3, .6, 0, 1.55, -1.7, 0, 0, 0);
  for (const s of [-1, 1]) { box(dark, .04, .95, 1.5, s * 1.005, 1.3, .6, 0, 0, 0); box(metal, .05, .06, 1.6, s * 1.02, 1.82, .6, 0, 0, 0); for (const z of [-.1, 1.3]) box(metal, .05, .95, .05, s * 1.02, 1.3, z, 0, 0, 0);
    // xạ thủ cửa: thân, đầu, mũ, súng M60
    const gz = .55;
    cyl(dark, .03, .03, 1.0, s * 1.15, 1.5, gz - .5, Math.PI / 2, 0, 0, 8); box(dark, .08, .14, .35, s * 1.15, 1.46, gz - .2, 0, 0, 0); const o = new THREE.Object3D(); o.position.set(s * 1.15, 1.5, gz - 1.05); root.add(o); tips.push(o); }
  // động cơ trên mái, cột rotor, đầu rotor
  put(paint[0] ? dark : dark, new THREE.CylinderGeometry(.5, .6, 1.5, 16), 0, 2.65, .7, Math.PI / 2, 0, 0); cyl(metal, .1, .1, .45, 0, 3.0, .35, 0, 0, 0, 12); cyl(metal, .22, .2, .15, 0, 3.35, .35, 0, 0, 0, 14); cyl(dark, .09, .12, .35, .3, 2.2, 1.7, Math.PI / 2 - .3, 0, 0, 10);
  // càng đáp
  for (const s of [-1, 1]) { cyl(metal, .06, .06, 4.4, s * 1.25, .18, .2, Math.PI / 2, 0, 0, 10); cyl(metal, .05, .05, .85, s * 1.2, .55, -.9, 0, 0, s * .12, 8); cyl(metal, .05, .05, .85, s * 1.2, .55, 1.5, 0, 0, s * .12, 8); put(metal, new THREE.TorusGeometry(.2, .05, 6, 10, Math.PI), s * 1.25, .18, -2.0, 0, Math.PI / 2, Math.PI / 2); }
  cyl(metal, .04, .04, 2.5, 0, .5, -.9, 0, 0, Math.PI / 2, 8); cyl(metal, .04, .04, 2.5, 0, .5, 1.5, 0, 0, Math.PI / 2, 8);
  // giá rocket 7 ống mỗi bên
  for (const s of [-1, 1]) { cyl(metal, .04, .04, .9, s * 1.55, 1.1, .1, 0, 0, Math.PI / 2, 8); const px = s * 1.95; put(dark, new THREE.CylinderGeometry(.34, .3, 2.0, 18), px, 1.08, -.2, Math.PI / 2, 0, 0); for (let k = 0; k < 7; k++) { const a = k / 6 * 6.2832, rr = k ? .19 : 0; put(metal, new THREE.CylinderGeometry(.05, .05, .02, 8), px + Math.cos(a) * rr, 1.08 + Math.sin(a) * rr, -1.21, Math.PI / 2, 0, 0); } const o = new THREE.Object3D(); o.position.set(px, 1.08, -1.3); root.add(o); tips.push(o); }
  // rotor chính + đuôi
  const rotor = new THREE.Group(); rotor.position.set(0, 3.5, .35); const rb = new THREE.BoxGeometry(.28, .035, 6.7); const rg = []; for (const s of [0, 1]) { const g = rb.clone(); g.translate(0, 0, (s ? 3.55 : -3.55)); rg.push(g); } rotor.add(solid(rg, 0x1b1c1a, .6, .3)); const rdisc = new THREE.Mesh(new THREE.CircleGeometry(7.0, 48), new THREE.MeshBasicMaterial({ map: blurTex(), transparent: true, depthWrite: false, side: THREE.DoubleSide, opacity: .75 })); rdisc.rotation.x = -Math.PI / 2; rotor.add(rdisc); root.add(rotor);
  const trot = new THREE.Group(); trot.position.set(.3, 2.5, 7.55); const tb = []; for (const s of [-1, 1]) { const g = new THREE.BoxGeometry(.02, 1.3, .12); g.translate(0, s * .7, 0); tb.push(g); } trot.add(solid(tb, 0x1b1c1a, .6, .3)); const tdisc = new THREE.Mesh(new THREE.CircleGeometry(1.4, 24), new THREE.MeshBasicMaterial({ map: blurTex(), transparent: true, depthWrite: false, side: THREE.DoubleSide, opacity: .7 })); tdisc.rotation.y = Math.PI / 2; trot.add(tdisc); root.add(trot);
  const pm = paintMesh(paint, col, col, col, { rough: .6, metal: .08, dust: .7 }); root.add(pm); root.add(solid(dark, 0x1c1d1a, .6, .4)); root.add(solid(metal, 0x4b4c48, .4, .6)); root.add(new THREE.Mesh(mergeGeometries(glass.map(g => g.index ? g.toNonIndexed() : g)), glassMat()));
  mark(root, pm, sv ? 'vn' : 'us', [{ p: [0, 1.9, 5.0], n: [1, 0, 0], s: .8, d: 1.0 }]);
  root.userData = { guns: tips, rotor, trot, nation, kind: 'helicopter', slots: [{ p: [1.12, .62, .55], r: Math.PI / 2, pose: 'aim' }, { p: [-1.12, .62, .55], r: -Math.PI / 2, pose: 'aim' }], update(t) { rotor.rotation.y = t * 40; trot.rotation.x = t * 60; } };
  root.scale.setScalar(scale); return root;
}

// ---------- tiêm kích phản lực ----------
const JSPEC = {
  us: { up: 0x72776b, lo: 0xc4c6c2, camo: 1, camoB: 0x4e5a3f, mk: 'us', delta: 0 },
  su: { up: 0xb4b7b6, lo: 0xb4b7b6, camo: 0, mk: 'su', delta: 1 },
  vn: { up: 0xb4b7b6, lo: 0xb4b7b6, camo: 0, mk: 'vn', delta: 1 },
};
export function makeJet({ nation = 'us', scale = 1, insignia = null } = {}) {   /* insignia: phù hiệu nước thật khi mượn thân máy bay nước khác */
  const S = JSPEC[nation] ? { ...JSPEC[nation], own: 1 } : JSPEC.us, root = new THREE.Group(), paint = [], dark = [], metal = [], glass = [], tips = [], L = 14;
  paint.push(loft([{ z: -L / 2, rx: .06, ry: .06 }, { z: -L / 2 + 1.2, rx: .34, ry: .36 }, { z: -L / 2 + 3.2, rx: .6, ry: .62 }, { z: -1.2, rx: .78, ry: .72, cy: .05 }, { z: 1.8, rx: .8, ry: .7 }, { z: 4.4, rx: .65, ry: .6 }, { z: L / 2 - .3, rx: .5, ry: .5 }, { z: L / 2, rx: .44, ry: .44 }], 28));
  const wst = []; for (let i = 0; i <= 6; i++) { const u = i / 6; const sweep = S.delta ? 3.8 : 2.8; wst.push({ x: .7 + u * 3.9, y: -.1 + (S.delta ? 0 : -u * .15) + (S.delta ? 0 : u * 0), zLE: -.5 + u * sweep, chord: (S.delta ? 4.8 : 4.4) - u * (S.delta ? 3.9 : 2.8), thick: .05 }); } const wR = wing(wst); paint.push(wR, mirror(wR));
  const th = []; for (let i = 0; i <= 3; i++) { const u = i / 3; th.push({ x: .5 + u * 1.8, y: .05 + (S.delta ? 0 : -.1 * u), zLE: 4.6 + u * 1.2, chord: 1.8 - .8 * u, thick: .06 }); } const tR = wing(th); paint.push(tR, mirror(tR));
  const fin = []; for (let i = 0; i <= 4; i++) { const u = i / 4; fin.push({ y: .4 + u * 2.1, x0: 0, zLE: 3.9 + u * 1.9, chord: 3.0 - 1.6 * u, thick: .045 }); } paint.push(wing(fin, true));
  put(glass, new THREE.SphereGeometry(1, 22, 12, 0, 6.2832, 0, Math.PI / 2), 0, .62, -3.2, 0, 0, 0, .46, .42, 2.0);
  // hút gió + ống xả
  for (const s of [-1, 1]) { put(dark, new THREE.CylinderGeometry(.42, .42, .15, 18), s * .95, -.05, -2.35, Math.PI / 2, 0, 0); box(paint, .5, .6, 3.2, s * .95, -.05, -.8, 0, 0, 0); }
  cyl(dark, .46, .5, .5, 0, 0, L / 2 + .2, Math.PI / 2, 0, 0, 20); cyl(metal, .36, .4, .3, 0, 0, L / 2 + .45, Math.PI / 2, 0, 0, 20);
  // tên lửa dưới cánh + pháo
  for (const s of [-1, 1]) for (const x of [1.9, 3.3]) { put(metal, new THREE.CylinderGeometry(.1, .1, 2.6, 10), s * x, -.35, 0, Math.PI / 2, 0, 0); put(metal, new THREE.ConeGeometry(.1, .35, 10), s * x, -.35, -1.45, -Math.PI / 2, 0, 0); for (const z of [.9, 1.2]) box(metal, .02, .4, .35, s * x, -.35, z, 0, 0, 0); const o = new THREE.Object3D(); o.position.set(s * x, -.35, -1.7); root.add(o); tips.push(o); }
  cyl(dark, .04, .04, .8, .45, -.25, -L / 2 + 2.4, Math.PI / 2, 0, 0, 8); { const o = new THREE.Object3D(); o.position.set(.45, -.25, -L / 2 + 1.9); root.add(o); tips.push(o); }
  const pm = paintMesh(paint, S.up, S.lo, S.camoB || S.up, { camo: S.camo, rough: .4, metal: .35 }); root.add(pm); root.add(solid(dark, 0x1a1b19, .6, .5)); root.add(solid(metal, 0x8a8b86, .3, .8)); root.add(new THREE.Mesh(mergeGeometries(glass.map(g => g.index ? g.toNonIndexed() : g)), glassMat()));
  mark(root, pm, insignia || (S.own ? S.mk : nation), [{ p: [3.4, 0, 1.2], n: [0, 1, 0], s: 1.4, d: 1.2 }, { p: [-3.4, 0, 1.2], n: [0, 1, 0], s: 1.4, d: 1.2 }, { p: [0, 1.5, 5.0], n: [1, 0, 0], s: 1.2, d: 1.2 }]);
  root.userData = { guns: tips, nation, kind: 'jet', slots: [{ p: [0, -.26, -3.2], r: Math.PI, pose: 'sit' }], update() { } }; root.scale.setScalar(scale); return root;
}

// ---------- máy bay vận tải thả dù (dựng bằng code, kích thước thật theo mét) ----------
// cv2 = DHC-4/CV-2 Caribou (Lục quân Mỹ, sơn ô liu), cv7 = DHC-5/CV-7 Buffalo (đuôi chữ T, động cơ tuabin),
// c123 = C-123 Provider (Không quân Mỹ, năm 1965 còn để kim loại trần), c130 = C-130 Hercules (4 động cơ),
// c47 = C-47 Dakota (cánh thấp, không có cửa sau, thả qua cửa hông).
export const TRANSPORTS = {
  cv2: { len: 22.1, span: 29.2, R: 1.32, wing: 'high', eng: 2, radial: 1, prop: 2.05, blades: 3, tail: 'conv', fin: 4.6, ramp: 1, up: 0x4c4f37, lo: 0x4c4f37, metal: .08, rough: .62 },
  cv7: { len: 24.1, span: 29.3, R: 1.4, wing: 'high', eng: 2, radial: 0, prop: 2.2, blades: 3, tail: 'T', fin: 5.2, ramp: 1, up: 0x4c4f37, lo: 0x4c4f37, metal: .08, rough: .62 },
  c123: { len: 23.1, span: 33.5, R: 1.55, wing: 'high', eng: 2, radial: 1, prop: 2.1, blades: 3, tail: 'conv', fin: 5.0, ramp: 1, up: 0xb1b3ae, lo: 0xa7a9a4, metal: .45, rough: .42 },
  c130: { len: 29.8, span: 40.4, R: 1.75, wing: 'high', eng: 4, radial: 0, prop: 2.05, blades: 4, tail: 'conv', fin: 5.6, ramp: 1, up: 0xa9aca8, lo: 0xa2a5a1, metal: .4, rough: .45 },
  c47: { len: 19.4, span: 29.0, R: 1.18, wing: 'low', eng: 2, radial: 1, prop: 1.75, blades: 3, tail: 'conv', fin: 3.4, ramp: 0, up: 0xaeb0ac, lo: 0xa6a8a3, metal: .45, rough: .42 },
};
export function makeTransport({ type = 'cv2', nation = 'us' } = {}) {
  const S = TRANSPORTS[type] || TRANSPORTS.cv2, root = new THREE.Group(), paint = [], dark = [], glass = [], metal = [];
  const L = S.len, R = S.R, z = f => -L / 2 + f * L, up = S.ramp;
  // thân: mũi tròn, khoang hàng gần như hộp bo tròn, đuôi vểnh lên để lộ cửa sau (hoặc thon đều với C-47)
  const secs = up ? [[0, .16, .2, .08], [.035, .58, .62, .06], [.09, .9, .92, .02], [.17, 1, 1, 0], [.56, 1, 1, 0], [.66, .88, .8, .24], [.8, .55, .46, .62], [.93, .26, .24, .88], [1, .12, .14, .96]]
    : [[0, .14, .18, -.02], [.04, .6, .65, 0], [.11, .93, .95, 0], [.2, 1, 1, 0], [.5, .98, .98, .03], [.7, .72, .72, .2], [.88, .38, .4, .38], [1, .1, .12, .45]];
  paint.push(loft(secs.map(([f, rx, ry, cy]) => ({ z: z(f), rx: rx * R, ry: ry * R, cy: cy * R, pw: up ? 2.6 : 2.2 })), 32));
  // kính buồng lái: hai dải kính hai bên mũi và kính chắn gió
  for (const s of [-1, 1]) put(glass, new THREE.BoxGeometry(.04, .42, 1.3), s * R * .86, R * .48, z(.075), 0, s * .32, s * .18);
  put(glass, new THREE.BoxGeometry(R * 1.2, .5, .05), 0, R * .62, z(.052), -.62, 0, 0);
  // cánh
  const b = S.span / 2, c0 = S.span * .118, c1 = c0 * .55, wy = S.wing === 'high' ? R * .98 : -R * .55, wz = z(S.wing === 'high' ? .3 : .28);
  const sts = []; for (let i = 0; i <= 6; i++) { const u = i / 6, gull = type === 'cv2' ? Math.min(u, .3) * 1.1 + Math.max(0, u - .3) * .12 : u * (S.wing === 'low' ? .9 : .25); sts.push({ x: .2 + u * (b - .2), y: wy + gull, zLE: wz + u * (c0 - c1) * .3, chord: c0 + (c1 - c0) * u, thick: .15 - .04 * u }); }
  const wR = wing(sts); paint.push(wR, mirror(wR));
  if (S.wing === 'high') for (const s of [-1, 1]) put(paint, new THREE.BoxGeometry(R * .9, .35, c0 * .9), s * R * .25, R * .9, wz + c0 * .45, 0, 0, 0); // gốc cánh nối nóc thân
  const wingAt = x => { const u = (Math.abs(x) - .2) / (b - .2); const st = sts[Math.min(5, Math.floor(u * 6))]; return { y: st.y, zLE: st.zLE }; };
  // động cơ + cánh quạt
  const props = [], ex = S.eng === 2 ? [b * .3] : [b * .24, b * .47];
  for (const x0 of ex) for (const s of [-1, 1]) { const x = s * x0, w = wingAt(x), ny = w.y - (S.radial ? .55 : .45), r = S.radial ? .78 : .55, lenN = S.radial ? c0 * 1.05 : c0 * 1.5;
    paint.push(loft([{ z: w.zLE - 1.15, rx: r * .82, ry: r * .82, cx: x, cy: ny }, { z: w.zLE - .7, rx: r, ry: r, cx: x, cy: ny }, { z: w.zLE + lenN * .55, rx: r * .9, ry: r * .95, cx: x, cy: ny - .05 }, { z: w.zLE + lenN, rx: r * .3, ry: r * .4, cx: x, cy: ny + .1 }], 22));
    if (S.radial) put(dark, new THREE.CylinderGeometry(r * .78, r * .78, .08, 24), x, ny, w.zLE - 1.17, Math.PI / 2, 0, 0); // mặt trước nắp động cơ hình sao
    put(metal, new THREE.ConeGeometry(.28, .55, 16), x, ny, w.zLE - 1.45, -Math.PI / 2, 0, 0);
    const pr = propeller(S.prop, S.blades, .22); pr.position.set(x, ny, w.zLE - 1.3); root.add(pr); props.push(pr); }
  // đuôi
  const tz = z(up ? .84 : .82), ty = (up ? .62 : .3) * R + R * (up ? .35 : .65), fh = S.fin, fc = L * .2;
  const fin = []; for (let i = 0; i <= 5; i++) { const u = i / 5; fin.push({ y: ty + u * fh, x0: 0, zLE: tz - fc * .25 + u * fc * .42, chord: fc * (1 - .45 * u), thick: .1 }); } paint.push(wing(fin, true));
  if (type === 'c123' || type === 'c130') put(paint, new THREE.BoxGeometry(.25, fh * .35, fc * .6), 0, ty + fh * .1, tz - fc * .45, .5, 0, 0); // gờ sống lưng trước vây đuôi
  const hy = S.tail === 'T' ? ty + fh * .98 : ty + .15, hz = S.tail === 'T' ? tz + fc * .3 : tz, hb = S.span * .2, hc = L * .13;
  const hs = []; for (let i = 0; i <= 3; i++) { const u = i / 3; hs.push({ x: .15 + u * hb, y: hy + u * .1, zLE: hz + u * hc * .2, chord: hc * (1 - .4 * u), thick: .08 }); } const hR = wing(hs); paint.push(hR, mirror(hR));
  // cửa sau: lòng khoang tối + tấm dốc hạ xuống khi thả
  let ramp = null, door = null;
  if (up) {
    const ang = Math.atan2(.72 * R, .14 * L), hole = new THREE.Mesh(new THREE.PlaneGeometry(R * 1.3, L * .155), new THREE.MeshBasicMaterial({ color: 0x0b0b0a, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -3 }));
    hole.position.set(0, -R * .2 - .06, z(.73)); hole.rotation.x = Math.PI / 2 - ang; hole.visible = false; root.add(hole); door = hole;
    ramp = new THREE.Group(); ramp.position.set(0, -R * .78, z(.6)); root.add(ramp);
    const rg = []; put(rg, new THREE.BoxGeometry(R * 1.45, .1, L * .13), 0, 0, L * .065); ramp.add(paintMesh(rg, S.lo, S.lo, S.lo, { rough: S.rough, metal: S.metal }));
    ramp.rotation.x = -.54; ramp.visible = false;
  } else { door = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.7), new THREE.MeshBasicMaterial({ color: 0x0c0c0b, side: THREE.DoubleSide })); door.position.set(-R * 1.0, R * .05, z(.66)); door.rotation.y = Math.PI / 2; door.visible = false; root.add(door); }
  const pm = paintMesh(paint, S.up, S.lo, S.up, { rough: S.rough, metal: S.metal, dust: .55 });
  root.add(pm); if (dark.length) root.add(solid(dark, 0x161614, .7, .2)); if (metal.length) root.add(solid(metal, 0x55575a, .4, .6));
  if (glass.length) root.add(new THREE.Mesh(mergeGeometries(glass.map(g => g.index ? g.toNonIndexed() : g)), glassMat()));
  mark(root, pm, nation === 'vn' || nation === 'sv' ? 'vn' : 'us', [{ p: [R * .98, R * .25, z(.6)], n: [1, 0, 0], s: 1.6, d: 1.2 }, { p: [-R * .98, R * .25, z(.6)], n: [-1, 0, 0], s: 1.6, d: 1.2 }]);
  // cửa thả: điểm hàng/người rời máy bay (trong hệ toạ độ máy bay)
  const exit = up ? new THREE.Vector3(0, -R * .55, z(.74)) : new THREE.Vector3(-R * 1.05, -R * .2, z(.66));
  root.userData = { kind: 'transport', type, nation, exit, length: L, props, openRamp(k) { if (ramp) { ramp.visible = k > .02; ramp.rotation.x = .08 - (1 - k) * .62; } if (door) door.visible = k > .15; }, update(t) { for (const [i, p] of props.entries()) p.rotation.z = t * 38 + i; } };
  return root;
}
