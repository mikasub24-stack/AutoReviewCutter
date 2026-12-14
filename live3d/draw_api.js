// Bộ công cụ vẽ 3D của Live3D. Mọi hình đều trơn, bo cạnh, có chi tiết bề mặt: không có khối hộp thô.
import * as THREE from 'three';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import * as NAT from './nature.js';
import { makeOcean } from './ocean.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { makeTank } from './tank.js';
import { makeFighter, makeBomber, makeHelicopter, makeJet } from './aircraft.js';
import { makeDestroyer, makePatrolBoat, makeLandingCraft, makeSampan } from './boats.js';

const NATIONS = {
  us: { name: 'Mỹ', banner: '3C5AA0', uniform: ['6B6747', '5D6240', '7A7650'] }, de: { name: 'Đức', banner: 'B03A2E', uniform: ['55574A', '4A5155', '404040'] },
  su: { name: 'Liên Xô', banner: 'C0392B', uniform: ['6A6A3E', '5B5B38', '7A7448'] }, jp: { name: 'Nhật', banner: 'BC002D', uniform: ['8A7A4A', '7C6E44', '6C6240'] },
  vn: { name: 'Việt Nam', banner: 'DA251D', uniform: ['4A5A3A', '3E4C30', '5A6A48'] }, gb: { name: 'Anh', banner: '1F3A7A', uniform: ['7A6A48', '6A5E40', '8A7A58'] },
  fr: { name: 'Pháp', banner: '2A4DA0', uniform: ['6A7A8A', '5A6A78', '7A8A98'] },
};
const SKY = { morning: 'kloofendal_misty_morning_puresky', day: 'kloofendal_48d_partly_cloudy_puresky', evening: 'belfast_sunset_puresky', night: 'moonlit_golf', overcast: 'kloofendal_overcast_puresky' };
const V3 = (a, b, c) => Array.isArray(a) ? new THREE.Vector3(a[0], a[1], a[2]) : (a && a.isVector3 ? a.clone() : new THREE.Vector3(a || 0, b || 0, c || 0));

function chain(o) {
  o.at = function (x, y, z) { if (Array.isArray(x)) [x, y, z] = x; this.position.set(x || 0, y || 0, z || 0); return this; };
  o.rot = function (x, y, z) { this.rotation.set((x || 0) * Math.PI / 180, (y || 0) * Math.PI / 180, (z || 0) * Math.PI / 180); return this; };
  o.size = function (x, y, z) { this.scale.set(x, y == null ? x : y, z == null ? x : z); return this; };
  o.shadow = function (cast = true, recv = true) { this.traverse(q => { if (q.isMesh) { q.castShadow = cast; q.receiveShadow = recv; } }); return this; };
  o.name_ = function (n) { this.name = n; return this; };
  return o;
}
// hộp bo tròn mịn: đẩy từng đỉnh về mặt cầu bo ở góc (thay cho khối hộp thô)
function roundedBox(w, h, d, r, seg) {
  r = Math.min(r, w / 2 - 1e-3, h / 2 - 1e-3, d / 2 - 1e-3); const g = new THREE.BoxGeometry(w, h, d, seg, seg, seg), p = g.attributes.position, v = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  const hx = w / 2 - r, hy = h / 2 - r, hz = d / 2 - r;
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); c.set(Math.max(-hx, Math.min(hx, v.x)), Math.max(-hy, Math.min(hy, v.y)), Math.max(-hz, Math.min(hz, v.z))); n.copy(v).sub(c); if (n.lengthSq() < 1e-12) n.set(0, 1, 0); n.normalize(); p.setXYZ(i, c.x + n.x * r, c.y + n.y * r, c.z + n.z * r); }
  g.computeVertexNormals(); return g;
}

export async function makeDraw({ scene, renderer, cam, root, base = './' }) {
  let worldGltf = null; const pend = [], tl_ = new THREE.TextureLoader(), anims = [], persons = [], texCache = {};
  const D = { THREE, NAT, root, nations: NATIONS, duration: 6, W: renderer.domElement.width, H: renderer.domElement.height, persons, anims, pend };
  const R = NAT.rng(7); D.rand = R; D.noise = NAT.fbm3;

  // ---- chất liệu
  const tex = (name, rep = 1) => {
    const key = name + '|' + rep; if (texCache[key]) return texCache[key];
    const set = {}; texCache[key] = set;
    for (const [k, f] of [['map', 'diff'], ['normalMap', 'nor'], ['roughnessMap', 'rough']]) pend.push(tl_.loadAsync(`${base}assets/env/textures/${name}/${name}_${f}.jpg`).then(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = 16; if (k === 'map') t.colorSpace = THREE.SRGBColorSpace; set[k] = t; return t; }).catch(() => null));
    return set;
  };
  D.mat = (o = {}) => {
    if (o.isMaterial) return o;
    const m = new THREE.MeshStandardMaterial({ color: new THREE.Color(o.color == null ? '#b8b0a4' : o.color), metalness: o.metal == null ? 0 : o.metal, roughness: o.rough == null ? .6 : o.rough, emissive: new THREE.Color(o.emissive || 0x000000), emissiveIntensity: o.glow == null ? 1 : o.glow, transparent: o.opacity != null && o.opacity < 1, opacity: o.opacity == null ? 1 : o.opacity, side: o.double ? THREE.DoubleSide : THREE.FrontSide });
    if (o.tex) { const set = tex(o.tex, o.repeat || 1); const apply = () => { if (set.map) m.map = set.map; if (set.normalMap) { m.normalMap = set.normalMap; m.normalScale.set(o.bump || 1, o.bump || 1); } if (set.roughnessMap && o.rough == null) { m.roughnessMap = set.roughnessMap; m.roughness = 1; } m.needsUpdate = true; }; pend.push(Promise.all(pend.slice(-3)).then(apply)); }
    return m;
  };
  const M = m => D.mat(m || {});
  D.glass = (c = '#cfe8ff', op = .25) => D.mat({ color: c, rough: .03, metal: 0, opacity: op, double: true });
  D.metal = (c = '#8a8d92', r = .35) => D.mat({ color: c, metal: 1, rough: r });

  // ---- hình khối (đều bo tròn, mịn)
  const mesh = (g, m) => { const o = new THREE.Mesh(g, M(m)); o.castShadow = o.receiveShadow = true; return chain(o); };
  D.box = (w = 1, h = 1, d = 1, m, bevel) => mesh(roundedBox(w, h, d, bevel == null ? Math.min(w, h, d) * .12 : bevel, 12), m);
  D.sphere = (r = .5, m) => mesh(new THREE.SphereGeometry(r, 64, 40), m);
  D.cylinder = (rt = .5, rb = .5, h = 1, m, seg = 64) => { const g = new THREE.CylinderGeometry(rt, rb, h, seg, 6); return mesh(g, m); };
  D.cone = (r = .5, h = 1, m) => mesh(new THREE.ConeGeometry(r, h, 64, 6), m);
  D.torus = (R_ = .5, r = .12, m) => mesh(new THREE.TorusGeometry(R_, r, 36, 96), m);
  D.capsule = (r = .2, len = 1, m) => mesh(new THREE.CapsuleGeometry(r, len, 16, 40), m);
  D.plane = (w = 1, d = 1, m, seg = 1) => { const g = new THREE.PlaneGeometry(w, d, seg, seg); g.rotateX(-Math.PI / 2); const o = mesh(g, m); o.castShadow = false; return o; };
  // mặt tròn xoay: points = [[bán kính, độ cao], ...] (cốc, bình, cột, chai, cây đèn...)
  D.lathe = (pts, m, seg = 96) => { const g = new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0], p[1])), seg); g.computeVertexNormals(); return mesh(g, m); };
  // đùn hình 2D (đường kín [[x,y],...]) thành khối có bo mép
  D.extrude = (pts, depth = .2, m, bevel = .02) => { const sh = new THREE.Shape(pts.map(p => new THREE.Vector2(p[0], p[1]))); const g = new THREE.ExtrudeGeometry(sh, { depth, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 5, curveSegments: 32 }); g.translate(0, 0, -depth / 2); g.computeVertexNormals(); return mesh(g, m); };
  // ống / dây / nhánh đi theo đường cong 3D
  D.tube = (pts, r = .05, m, seg = 120, taper = 1) => { const c = new THREE.CatmullRomCurve3(pts.map(p => V3(p))); const g = new THREE.TubeGeometry(c, seg, r, 20, false); if (taper !== 1) { const p = g.attributes.position; const n = g.parameters.tubularSegments + 1, rs = g.parameters.radialSegments + 1; for (let i = 0; i < n; i++) { const k = 1 + (taper - 1) * i / (n - 1); const cp = c.getPoint(i / (n - 1)); for (let j = 0; j < rs; j++) { const idx = i * rs + j; p.setXYZ(idx, cp.x + (p.getX(idx) - cp.x) * k, cp.y + (p.getY(idx) - cp.y) * k, cp.z + (p.getZ(idx) - cp.z) * k); } } g.computeVertexNormals(); } return mesh(g, m); };
  // mặt phẳng nhấp nhô (đồi, vải, mặt nước): fn(x,z)->y

  // ====== TẠO HÌNH HỮU CƠ BẰNG KHỐI MỀM (SDF + surface nets): vẽ được bất kỳ hình nào: thú, người, quả, đá lạ, quái vật...
  const S = {};
  const len3 = (x, y, z) => Math.sqrt(x * x + y * y + z * z), cl = (v, a, b) => Math.max(a, Math.min(b, v));
  S.sphere = (c, r) => (x, y, z) => len3(x - c[0], y - c[1], z - c[2]) - r;
  S.ellipsoid = (c, r) => (x, y, z) => { const px = (x - c[0]) / r[0], py = (y - c[1]) / r[1], pz = (z - c[2]) / r[2], k0 = len3(px, py, pz), k1 = len3(px / r[0], py / r[1], pz / r[2]); return k1 < 1e-9 ? -Math.min(...r) : k0 * (k0 - 1) / k1; };
  S.capsule = (A, B, r) => (x, y, z) => { const bax = B[0] - A[0], bay = B[1] - A[1], baz = B[2] - A[2], pax = x - A[0], pay = y - A[1], paz = z - A[2], h = cl((pax * bax + pay * bay + paz * baz) / (bax * bax + bay * bay + baz * baz), 0, 1); return len3(pax - bax * h, pay - bay * h, paz - baz * h) - r; };
  S.cone = (A, B, r1, r2) => { const bx = B[0] - A[0], by = B[1] - A[1], bz = B[2] - A[2], l2 = bx * bx + by * by + bz * bz, rr = r1 - r2, a2 = l2 - rr * rr, il2 = 1 / l2;
    return (x, y, z) => { const px = x - A[0], py = y - A[1], pz = z - A[2], yy = px * bx + py * by + pz * bz, zz = yy - l2, qx = px * l2 - bx * yy, qy = py * l2 - by * yy, qz = pz * l2 - bz * yy, x2 = qx * qx + qy * qy + qz * qz, y2 = yy * yy * l2, z2 = zz * zz * l2, k = Math.sign(rr) * rr * rr * x2;
      if (Math.sign(zz) * a2 * z2 > k) return Math.sqrt(x2 + z2) * il2 - r2; if (Math.sign(yy) * a2 * y2 < k) return Math.sqrt(x2 + y2) * il2 - r1; return (Math.sqrt(x2 * a2 * il2) + yy * rr) * il2 - r1; }; };
  S.box = (c, h, r = 0) => (x, y, z) => { const qx = Math.abs(x - c[0]) - h[0] + r, qy = Math.abs(y - c[1]) - h[1] + r, qz = Math.abs(z - c[2]) - h[2] + r; return len3(Math.max(qx, 0), Math.max(qy, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qy, qz), 0) - r; };
  S.torus = (c, R_, r) => (x, y, z) => { const qx = Math.hypot(x - c[0], z - c[2]) - R_, qy = y - c[1]; return Math.hypot(qx, qy) - r; };
  S.union = (...f) => (x, y, z) => { let d = 1e9; for (const g of f) d = Math.min(d, g(x, y, z)); return d; };
  S.smooth = (k, ...f) => (x, y, z) => { let d = f[0](x, y, z); for (let i = 1; i < f.length; i++) { const e = f[i](x, y, z), h = cl(.5 + .5 * (e - d) / k, 0, 1); d = e * (1 - h) + d * h - k * h * (1 - h); } return d; };
  S.sub = (a_, b_) => (x, y, z) => Math.max(a_(x, y, z), -b_(x, y, z));
  S.inter = (a_, b_) => (x, y, z) => Math.max(a_(x, y, z), b_(x, y, z));
  S.mirrorX = f => (x, y, z) => f(Math.abs(x), y, z);
  S.move = (f, dx, dy, dz) => (x, y, z) => f(x - dx, y - dy, z - dz);
  S.scale = (f, s) => (x, y, z) => f(x / s, y / s, z / s) * s;
  S.twist = (f, k) => (x, y, z) => { const c = Math.cos(k * y), s = Math.sin(k * y); return f(c * x - s * z, y, s * x + c * z); };
  S.bend = (f, k) => (x, y, z) => { const c = Math.cos(k * x), s = Math.sin(k * x); return f(c * x - s * y, s * x + c * y, z); };
  S.noise = (f, amp = .03, freq = 6, oct = 4, seed = 0) => (x, y, z) => f(x, y, z) + (NAT.fbm3(x * freq + seed, y * freq, z * freq, oct) - .5) * 2 * amp;
  S.round = (f, r) => (x, y, z) => f(x, y, z) - r;
  D.S = S;
  // lưới từ trường vô hướng -> mặt mịn (surface nets). colorFn(x,y,z)->màu, tùy chọn
  D.sdf = (fn, { min = [-1, -1, -1], max = [1, 1, 1], res = 90, color = null, mat = null, rough = .7 } = {}) => {
    const Lx = max[0] - min[0], Ly = max[1] - min[1], Lz = max[2] - min[2], h = Math.max(Lx, Ly, Lz) / res, nx = Math.ceil(Lx / h), ny = Math.ceil(Ly / h), nz = Math.ceil(Lz / h), sx = nx + 1, sy = ny + 1;
    const V = new Float32Array(sx * sy * (nz + 1)); for (let k = 0; k <= nz; k++) for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) V[i + sx * (j + sy * k)] = fn(min[0] + i * h, min[1] + j * h, min[2] + k * h);
    const cid = new Int32Array(nx * ny * nz).fill(-1), pos = [], E = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]];
    const cx = [0, 1, 0, 1, 0, 1, 0, 1], cy = [0, 0, 1, 1, 0, 0, 1, 1], cz = [0, 0, 0, 0, 1, 1, 1, 1], cv = new Float32Array(8);
    for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      let m = 0; for (let c = 0; c < 8; c++) { const v = V[(i + cx[c]) + sx * ((j + cy[c]) + sy * (k + cz[c]))]; cv[c] = v; if (v < 0) m |= 1 << c; } if (m === 0 || m === 255) continue;
      let ax = 0, ay = 0, az = 0, n = 0; for (const [p, q] of E) { if ((cv[p] < 0) === (cv[q] < 0)) continue; const t = cv[p] / (cv[p] - cv[q]); ax += cx[p] + (cx[q] - cx[p]) * t; ay += cy[p] + (cy[q] - cy[p]) * t; az += cz[p] + (cz[q] - cz[p]) * t; n++; }
      cid[i + nx * (j + ny * k)] = pos.length / 3; pos.push(min[0] + (i + ax / n) * h, min[1] + (j + ay / n) * h, min[2] + (k + az / n) * h); }
    const idx = [], at = (i, j, k) => cid[i + nx * (j + ny * k)];
    const quad = (a_, b_, c_, d_, flip) => { if (a_ < 0 || b_ < 0 || c_ < 0 || d_ < 0) return; if (flip) idx.push(a_, c_, b_, a_, d_, c_); else idx.push(a_, b_, c_, a_, c_, d_); };
    for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const v0 = V[i + sx * (j + sy * k)] < 0;
      if (j > 0 && k > 0 && (V[i + 1 + sx * (j + sy * k)] < 0) !== v0) quad(at(i, j - 1, k - 1), at(i, j, k - 1), at(i, j, k), at(i, j - 1, k), v0);
      if (i > 0 && k > 0 && (V[i + sx * (j + 1 + sy * k)] < 0) !== v0) quad(at(i - 1, j, k - 1), at(i - 1, j, k), at(i, j, k), at(i, j, k - 1), v0);
      if (i > 0 && j > 0 && (V[i + sx * (j + sy * (k + 1))] < 0) !== v0) quad(at(i - 1, j - 1, k), at(i, j - 1, k), at(i, j, k), at(i - 1, j, k), v0);
    }
    const g = new THREE.BufferGeometry(), P = new Float32Array(pos), N = new Float32Array(pos.length), C = new Float32Array(pos.length), e = h * .6, col = new THREE.Color();
    for (let i = 0; i < P.length; i += 3) { const x = P[i], y = P[i + 1], z = P[i + 2]; let gx = fn(x + e, y, z) - fn(x - e, y, z), gy = fn(x, y + e, z) - fn(x, y - e, z), gz = fn(x, y, z + e) - fn(x, y, z - e); const l = len3(gx, gy, gz) || 1; N[i] = gx / l; N[i + 1] = gy / l; N[i + 2] = gz / l; if (color) { const c = color(x, y, z, N[i], N[i + 1], N[i + 2]); col.set(c); } else col.set(1, 1, 1); C[i] = col.r; C[i + 1] = col.g; C[i + 2] = col.b; }
    for (let t = 0; t < idx.length; t += 3) { const a_ = idx[t] * 3, b_ = idx[t + 1] * 3, c_ = idx[t + 2] * 3; const ux = P[b_] - P[a_], uy = P[b_ + 1] - P[a_ + 1], uz = P[b_ + 2] - P[a_ + 2], vx = P[c_] - P[a_], vy = P[c_ + 1] - P[a_ + 1], vz = P[c_ + 2] - P[a_ + 2]; const nx_ = uy * vz - uz * vy, ny_ = uz * vx - ux * vz, nz_ = ux * vy - uy * vx; if (nx_ * N[a_] + ny_ * N[a_ + 1] + nz_ * N[a_ + 2] < 0) { const q = idx[t + 1]; idx[t + 1] = idx[t + 2]; idx[t + 2] = q; } }
    g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setIndex(idx);
    const m = mat ? D.mat(mat) : new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: rough, metalness: 0 }); m.vertexColors = true; m.needsUpdate = true;
    const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return chain(o); };
  D.heightAt = (x, z) => 0;
  D.terrain = (w, d, fn, m, seg = 200) => { D.heightAt = fn; return D.surface(w, d, fn, m, seg); };
  D.surface = (w, d, fn, m, seg = 160) => { const g = new THREE.PlaneGeometry(w, d, seg, seg); g.rotateX(-Math.PI / 2); const p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, fn(p.getX(i), p.getZ(i))); g.computeVertexNormals(); return mesh(g, m); };
  // khối hữu cơ: cầu bị nhiễu (đá, mây, bụi cây, đất)
  D.blob = (r = .5, m, rough = .25, seed = 1, detail = 5) => { const g = new THREE.IcosahedronGeometry(r, detail), p = g.attributes.position, v = new THREE.Vector3(); g.deleteAttribute('uv'); g.deleteAttribute('normal'); const mg = mergeVertices(g, 1e-4); const q = mg.attributes.position; for (let i = 0; i < q.count; i++) { v.fromBufferAttribute(q, i); const k = 1 + (NAT.fbm3(v.x / r * 1.4 + seed, v.y / r * 1.4, v.z / r * 1.4 + seed * 3, 4) - .5) * rough * 2; q.setXYZ(i, v.x * k, v.y * k, v.z * k); } mg.computeVertexNormals(); return mesh(mg, m); };
  D.group = () => chain(new THREE.Group());
  D.add = (o, parent) => { (parent || root).add(o); return o; };
  D.text = (str, { size = .3, color = '#fff', font = 'bold 120px sans-serif', w = 1024 } = {}) => { const c = document.createElement('canvas'); c.width = w; c.height = 256; const x = c.getContext('2d'); x.font = font; x.fillStyle = color; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(str, w / 2, 128); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; const o = new THREE.Mesh(new THREE.PlaneGeometry(size * 4, size), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false })); return chain(o); };

  // ---- thiên nhiên và vật có sẵn từ thư viện Muse
  D.tree = (kind = 'broad', seed = 1) => { const nm = kind === 'palm' ? 'W_palm' : 'W_tree_' + (kind === 'pine' ? 'pine' : 'broad') + '_' + (Math.abs(seed | 0) % 3); if (worldGltf && worldGltf.scene.getObjectByName(nm)) return D.model(nm); const f = { broad: NAT.broadleaf, pine: NAT.pine, palm: NAT.palm }[kind] || NAT.broadleaf; return mesh(f(seed), new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .9 })); };
  D.rock = (seed = 1, m) => { const o = mesh(NAT.rock(seed, 1), m || D.mat({ color: '#8c8680', rough: .95 })); (Array.isArray(o.material) ? o.material : [o.material]).forEach(q => { q.vertexColors = true; q.needsUpdate = true; }); return o; };
  D._setWorld = g => { worldGltf = g; };
  // xe tăng chi tiết dựng bằng code: D.tank('us'|'de'|'su'|'jp'|'vn'|'gb') -> nhóm 3D, .userData.update(quangDuong) quay bánh + chạy xích, .userData.turret/.gun/.tip
  D.tank = (nation = 'us', opt = {}) => chain(makeTank({ nation, ...opt }));
  // máy bay dựng bằng code: D.aircraft('fighter'|'bomber'|'helicopter'|'jet', nation) -> nhóm; .userData.update(t) quay cánh quạt; .userData.guns = các điểm nòng súng
  D.aircraft = (kind = 'fighter', nation = 'us', opt = {}) => chain(({ fighter: makeFighter, bomber: makeBomber, helicopter: makeHelicopter, jet: makeJet }[kind] || makeFighter)({ nation, ...opt }));
  // tàu thuyền dựng bằng code: D.boat('destroyer'|'patrol_boat'|'landing_craft'|'sampan', nation) ; .userData.update(t) cho cờ, .userData.guns/turrets
  D.boat = (kind = 'destroyer', nation = 'us', opt = {}) => chain(({ destroyer: makeDestroyer, patrol_boat: makePatrolBoat, landing_craft: makeLandingCraft, sampan: makeSampan }[kind] || makeDestroyer)({ nation, ...opt }));
  D.model = name => { const src = worldGltf && worldGltf.scene.getObjectByName(name.startsWith('W_') ? name : 'W_' + name); if (!src) { console.warn('Không có vật:', name); return chain(new THREE.Group()); } const o = src.clone(true); (D._fixMats || (() => { }))(o); o.traverse(q => { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); return chain(o); };
  D.models = () => { const a = []; worldGltf && worldGltf.scene.children.forEach(c => a.push(c.name)); return a; };

  // ---- mặt đất, bầu trời, ánh sáng
  D.ground = (name = 'dry_ground_01', size = 400, rep = 80, tint = '#ffffff') => { const m = D.mat({ tex: name, repeat: rep, color: tint }); const o = D.plane(size, size, m); o.receiveShadow = true; D.add(o); return o; };
  // ---- nước: sóng nhiều tầng (đỉnh dịch chuyển + pháp tuyến), phản chiếu trời, bọt trắng ven bờ
  const waveTex = (S = 512, seed = 3) => { const c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'), id = x.createImageData(S, S), h = new Float32Array(S * S), r = NAT.rng(seed);
    const ph = []; for (let k = 0; k < 14; k++) { const a = r() * 6.283, f = 2 + Math.floor(r() * 10); ph.push([Math.cos(a) * f, Math.sin(a) * f, r() * 6.283, .5 / (1 + f * .25)]); }
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { let s = 0; for (const [fx, fy, p, am] of ph) s += Math.sin((i / S * fx + j / S * fy) * 6.283 + p) * am; h[j * S + i] = s; }
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const dx = h[j * S + (i + 1) % S] - h[j * S + (i + S - 1) % S], dy = h[((j + 1) % S) * S + i] - h[((j + S - 1) % S) * S + i]; const n = new THREE.Vector3(-dx * 1.6, -dy * 1.6, 1).normalize(), o = (j * S + i) * 4; id.data[o] = (n.x * .5 + .5) * 255; id.data[o + 1] = (n.y * .5 + .5) * 255; id.data[o + 2] = (n.z * .5 + .5) * 255; id.data[o + 3] = 255; }
    x.putImageData(id, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 16; return t; };
  D.water = (size = 400, y = 0, color = '#0f3243', { wave = .5, scale = 26 } = {}) => { const oc = makeOcean(scene, { size, y, color, wave, scale, seg: Math.max(120, Math.min(300, Math.round(size / 1.4))) }); D.animate(t => oc.update(0, t)); oc.mesh.userData.ocean = oc; return oc.mesh; };
  // bọt ven bờ: lấy từ chính hàm địa hình, chỗ cao độ gần mặt nước thì trắng, sóng liếm vào bờ
  D.shoreFoam = (w, d, fn, y = 0, { band = .9 } = {}) => { const S = 1024, c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'), id = x.createImageData(S, S), r = NAT.rng(5);
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const X = (i / S - .5) * w, Z = (j / S - .5) * d, h = fn(X, Z) - y, n = NAT.fbm3(X * .9, 0, Z * .9, 4), k = Math.max(0, 1 - Math.abs(h + .15 + (n - .5) * .5) / band), s = k * k * (.55 + n * .9), o = (j * S + i) * 4; id.data[o] = id.data[o + 1] = id.data[o + 2] = 255; id.data[o + 3] = Math.min(255, s * 255); }
    x.putImageData(id, 0, 0); const t = new THREE.CanvasTexture(c); t.anisotropy = 16;
    const f = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, opacity: .85 })); f.rotation.x = -Math.PI / 2; f.position.y = y + .04; D.add(f); D.animate(tt => { f.material.opacity = .65 + Math.sin(tt * 1.1) * .2; f.position.y = y + .04 + Math.sin(tt * .8) * .05; }); return f; };
  // ---- mái nhà thật: ngói từng viên, gờ nóc, diềm mái, ống khói gạch
  D.gableRoof = (w = 4, d = 3, rise = 1.5, { over = .35, color = '#6a3d2f', tile = .26 } = {}) => {
    const G = D.group(), R = NAT.rng(41), hw = w / 2 + over, slope = Math.hypot(hw, rise), ang = Math.atan2(rise, hw), len = d + over * 2, rows = Math.ceil(slope / (tile * .72)), cols = Math.ceil(len / tile);
    const base = new THREE.Color(color), shingle = new THREE.BoxGeometry(tile * .96, .035, tile * .9), mat = new THREE.MeshStandardMaterial({ roughness: .85, metalness: 0, color: 0xffffff });
    for (const sd of [-1, 1]) {
      const deck = new THREE.Mesh(new THREE.BoxGeometry(slope, .07, len), new THREE.MeshStandardMaterial({ color: '#3a2a22', roughness: .9 })); deck.position.set(sd * hw / 2, rise / 2, 0); deck.rotation.z = -sd * ang; deck.castShadow = deck.receiveShadow = true; G.add(deck);
      const im = new THREE.InstancedMesh(shingle, mat, rows * cols); im.castShadow = im.receiveShadow = true; const mm = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), cc = new THREE.Color(); let n = 0;
      for (let rI = 0; rI < rows; rI++) for (let cI = 0; cI < cols; cI++) {
        const z = -len / 2 + (cI + .5 + (rI % 2) * .5) * tile, t1 = (rI + .5) * tile * .72;
        if (Math.abs(z) > len / 2 || t1 > slope) { im.setMatrixAt(n, mm.makeScale(0, 0, 0)); im.setColorAt(n++, cc.set(0)); continue; }
        const lift = .045 + rI * .003 + (R() - .5) * .01; e.set((R() - .5) * .05 - .06, (R() - .5) * .03, (R() - .5) * .05); q.setFromEuler(e);
        const X = sd * (hw - t1 * Math.cos(ang)) + sd * Math.sin(ang) * lift, Y = t1 * Math.sin(ang) + Math.cos(ang) * lift;
        const sq = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, 0, -sd * ang)); sq.multiply(q);
        mm.compose(new THREE.Vector3(X, Y, z), sq, new THREE.Vector3(1, 1, 1)); im.setMatrixAt(n, mm);
        const k = 1 + (R() - .5) * .3; cc.copy(base).multiplyScalar(k); if (R() < .06) cc.multiplyScalar(.6); im.setColorAt(n++, cc); }
      im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true; G.add(im);
      const fas = new THREE.Mesh(new THREE.BoxGeometry(.07, .22, len), new THREE.MeshStandardMaterial({ color: '#e7dccb', roughness: .7 })); fas.position.set(sd * (hw - .01), .02, 0); fas.castShadow = true; G.add(fas);
    }
    const ridge = new THREE.Mesh(new THREE.CylinderGeometry(.09, .09, len + .05, 14), new THREE.MeshStandardMaterial({ color: new THREE.Color(color).multiplyScalar(.75), roughness: .7 })); ridge.rotation.x = Math.PI / 2; ridge.position.y = rise + .03; ridge.castShadow = true; G.add(ridge);
    for (const sz of [-1, 1]) { const gb = D.extrude([[-hw, 0], [hw, 0], [0, rise]], .08, D.mat({ color: '#e7dccb', rough: .7 }), .0); gb.position.set(0, 0, sz * (d / 2 + over) - .04); G.add(gb); }
    return G; };
  D.chimney = (w = .5, h = 1.4, color = '#8a4b3a') => { const G = D.group(), R = NAT.rng(9), bm = new THREE.MeshStandardMaterial({ roughness: .9, color: 0xffffff }), bg = new THREE.BoxGeometry(w / 2 - .01, .08, w * .5 - .01), cols = Math.floor(h / .09), im = new THREE.InstancedMesh(bg, bm, cols * 4), mm = new THREE.Matrix4(), cc = new THREE.Color(); let n = 0;
    for (let r = 0; r < cols; r++) for (let k = 0; k < 4; k++) { const off = (r % 2) * .05, sx = k < 2 ? 1 : -1, ax = k % 2 ? 1 : 0; const side = [[w / 4 + off, 0, w / 2 - .02], [-w / 4 + off, 0, w / 2 - .02], [w / 4 - off, 0, -w / 2 + .02], [-w / 4 - off, 0, -w / 2 + .02]][k]; mm.makeTranslation(side[0], r * .09 + .045, side[2]); im.setMatrixAt(n, mm); im.setColorAt(n++, cc.set(color).multiplyScalar(.85 + R() * .3)); }
    im.castShadow = true; G.add(im); const core = D.box(w - .06, h, w - .06, D.mat({ color: '#2b2420', rough: 1 }), 0); core.position.y = h / 2; G.add(core);
    const cap = D.box(w + .14, .09, w + .14, D.mat({ color: '#6e6a64', rough: .85 }), .02); cap.position.y = h + .04; G.add(cap); return G; };
  const hdr = new RGBELoader(); let sunLight = null;
  D.sky = (name = 'day', { az = 0, exposure = 1, blur = 0 } = {}) => { const f = SKY[name] || name; pend.push(hdr.loadAsync(`${base}assets/env/hdri/${f}.hdr`).then(t => { t.mapping = THREE.EquirectangularReflectionMapping; scene.background = t; scene.environment = t; scene.backgroundRotation.y = scene.environmentRotation.y = az * Math.PI / 180; scene.backgroundBlurriness = blur; renderer.toneMappingExposure = exposure; })); };
  D.fog = (color = '#cfd6dd', near = 60, far = 600) => { scene.fog = new THREE.Fog(new THREE.Color(color), near, far); };
  D.sun = (az = 40, el = 42, intensity = 3.2, color = '#fff2dc', shadowSize = 30) => { if (sunLight) { scene.remove(sunLight); } const L = new THREE.DirectionalLight(new THREE.Color(color), intensity), a = az * Math.PI / 180, e = el * Math.PI / 180; L.position.set(Math.sin(a) * Math.cos(e) * 80, Math.sin(e) * 80, Math.cos(a) * Math.cos(e) * 80); L.castShadow = true; L.shadow.mapSize.set(4096, 4096); const c = L.shadow.camera; c.left = c.bottom = -shadowSize; c.right = c.top = shadowSize; c.near = 1; c.far = 220; L.shadow.bias = -.0004; L.shadow.normalBias = .03; scene.add(L); scene.add(L.target); sunLight = L; return L; };
  D.light = (x = 0, y = 3, z = 0, color = '#ffd9a0', intensity = 60, dist = 0, shadow = false) => { const L = new THREE.PointLight(new THREE.Color(color), intensity, dist, 2); L.position.set(x, y, z); L.castShadow = shadow; if (shadow) L.shadow.mapSize.set(1024, 1024); scene.add(L); return L; };
  D.spot = (pos, target, color = '#fff', intensity = 200, angle = 35, pen = .5) => { const L = new THREE.SpotLight(new THREE.Color(color), intensity, 0, angle * Math.PI / 180, pen, 2); L.position.copy(V3(pos)); L.target.position.copy(V3(target)); L.castShadow = true; L.shadow.mapSize.set(2048, 2048); scene.add(L, L.target); return L; };
  D.ambient = (color = '#8899aa', k = .4) => { const L = new THREE.HemisphereLight(new THREE.Color(color), 0x332a22, k); scene.add(L); return L; };

  // ---- người (nhân vật Muse: quân phục, mũ, trang bị, tư thế)
  D.person = (o = {}) => { const row = { id: o.name || ('P' + persons.length), role: o.role || 'soldier', side: o.nation || 'us', skin: o.skin, facial: o.facial, name: o.name || ('P' + persons.length), keys: [{ f: 0, pose: o.pose || 'stand', px: o.x || 0, pz: o.z || 0, py: o.y || 0, ry: (o.ry || 0) * Math.PI / 180, face: o.face || 'neutral' }] }; persons.push(row); return row; };

  // ---- máy quay
  const cs = { fn: null }; D.camState = cs;
  D.camera = {
    set(pos, target, fov = 38) { cs.fn = () => ({ pos: V3(pos), look: V3(target), fov }); },
    orbit(center, radius = 8, height = 2.2, secs = 12, fov = 38, startDeg = 0) { const c = V3(center); cs.fn = t => { const a = startDeg * Math.PI / 180 + t / secs * Math.PI * 2; return { pos: new THREE.Vector3(c.x + Math.sin(a) * radius, c.y + height, c.z + Math.cos(a) * radius), look: c, fov }; }; },
    path(keys) { const P = new THREE.CatmullRomCurve3(keys.map(k => V3(k.pos))), L = new THREE.CatmullRomCurve3(keys.map(k => V3(k.look))), T = keys.map(k => k.t); cs.fn = t => { let i = 0; while (i < T.length - 2 && t > T[i + 1]) i++; const u0 = Math.max(0, Math.min(1, (t - T[i]) / Math.max(1e-6, T[i + 1] - T[i]))), s = u0 * u0 * (3 - 2 * u0), k = (i + s) / (T.length - 1); return { pos: P.getPoint(k), look: L.getPoint(k), fov: keys[i].fov || 38 }; }; },
  };
  D.animate = fn => anims.push(fn);
  D.dolly = D.camera;
  D.ready = () => Promise.all(pend);
  return D;
}
