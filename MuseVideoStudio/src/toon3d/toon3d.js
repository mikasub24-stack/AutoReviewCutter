// Muse «Hoạt hình 3D phẳng»: kiểu phim giải thích — cảnh 3D đơn giản tô màu trơn (đất, đá, thông, tường, xe), không vân ảnh, bóng đổ mềm,
// còn nhân vật là hình vẽ 2D có viền mực đứng trong cảnh (luôn quay mặt về máy quay), mặt vẽ đơn giản đổi theo cảm xúc.
// Toàn bộ hình do mã này vẽ (không ảnh, không mô hình tải về). Dùng three.js (MIT) đặt trong ./vendor.
import * as THREE from 'three';
import { toonify, createInk, clouds, farHills, jet, fighter, hangar, tower, tank2 } from './toon-look.js';
export { jet, fighter };

// ---------- tiện ích ----------
export function rng(seed) { let s = (seed >>> 0) || 1; return () => ((s = Math.imul(s ^ (s >>> 15), 2246822519) ^ Math.imul(s ^ (s >>> 13), 3266489917)) >>> 0) / 4294967296; }
const ease = k => k < 0 ? 0 : k > 1 ? 1 : k * k * (3 - 2 * k);
const lerp = (a, b, k) => a + (b - a) * k;
function noise2(seed) { const R = rng(seed), P = Array.from({ length: 256 }, () => R()); const h = (x, y) => P[(x * 73856093 ^ y * 19349663) & 255];
  return (x, y) => { const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    return lerp(lerp(h(xi, yi), h(xi + 1, yi), u), lerp(h(xi, yi + 1), h(xi + 1, yi + 1), u), v); }; }
const mat = (color, o = {}) => new THREE.MeshLambertMaterial({ color, flatShading: !!o.flat, vertexColors: !!o.vc, ...o.extra });

// ---------- trời ----------
const SKIES = {
  morning: { top: '#8fbfe6', bottom: '#f6dcc0', sun: '#ffe2bc', fog: '#efe2d4', amb: 1.2, key: 1.4 },
  day: { top: '#79b8e8', bottom: '#dcecf5', sun: '#fff6e4', fog: '#dfe9f0', amb: .95, key: 1.6 },
  winter: { top: '#9cc4e8', bottom: '#eef3f7', sun: '#fffaf0', fog: '#e6edf3', amb: 1.5, key: 1.25 },
  evening: { top: '#7f86b8', bottom: '#f4b98f', sun: '#ffd2a0', fog: '#f1c7a8', amb: .85, key: 1.5 },
  sunset: { top: '#e9977a', mid: '#f4b48e', bottom: '#fbdcb2', sun: '#fff1e2', fog: '#f0c6ae', amb: 1.15, key: 1.35, hill: '#bf8e98' },
  night: { top: '#0f1a3a', bottom: '#33456e', sun: '#9fb4ff', fog: '#2c3a5e', amb: .55, key: .6 },
};
function skyTexture(s) { const cv = document.createElement('canvas'); cv.width = 4; cv.height = 512; const c = cv.getContext('2d'), g = c.createLinearGradient(0, 0, 0, 512); g.addColorStop(0, s.top); if (s.mid) g.addColorStop(.45, s.mid); g.addColorStop(.7, s.bottom); g.addColorStop(1, s.bottom); c.fillStyle = g; c.fillRect(0, 0, 4, 512); const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t; }

// ---------- đất, đá, cây, tường ----------
// Nền: lưới gợn nhẹ; màu theo đỉnh (tuyết / đất / lối mòn) để không cần ảnh vân.
export function ground(o) {
  const { w = 260, d = 260, seg = 120, snow = true, seed = 1, path = null, col = snow ? '#f2f5f9' : '#d9c39b', pathCol = snow ? '#d9dde3' : '#c4a77c', height = 0 } = o;
  const g = new THREE.PlaneGeometry(w, d, seg, seg); g.rotateX(-Math.PI / 2); const N = noise2(seed), p = g.attributes.position, cols = [];
  const c0 = new THREE.Color(col), c1 = new THREE.Color(pathCol), tmp = new THREE.Color();
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i); let y = (N(x * .05, z * .05) - .5) * 1.2 + (N(x * .2, z * .2) - .5) * .25 + (height ? height(x, z) : 0); p.setY(i, y);
    let k = 0; if (path) { const dx = Math.abs(x - path(z)); k = 1 - ease((dx - 1.2) / 2.4); }
    tmp.copy(c0).lerp(c1, k * .9); const sh = .96 + N(x * .3 + 9, z * .3) * .06; tmp.multiplyScalar(sh); cols.push(tmp.r, tmp.g, tmp.b); }
  g.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3)); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true })); m.receiveShadow = true; return m;
}
// Đá / vách núi khối nhiều mặt: mặt nào ngửa lên trời thì phủ tuyết (đúng kiểu tranh khối).
export function rock(o) {
  const { r = 3, sx = 1, sy = 1, sz = 1, seed = 1, col = '#8c8379', snow = '#f4f7fb', snowUp = .8, detail = 1 } = o;
  let g = new THREE.IcosahedronGeometry(r, detail); if (g.index) g = g.toNonIndexed(); const R = rng(seed), p = g.attributes.position, key = new Map();
  for (let i = 0; i < p.count; i++) { const k = `${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`; if (!key.has(k)) key.set(k, .78 + R() * .42); const f = key.get(k); p.setXYZ(i, p.getX(i) * f * sx, p.getY(i) * f * sy, p.getZ(i) * f * sz); }
  g.computeVertexNormals(); const n = g.attributes.normal, cols = [], a = new THREE.Color(col), s = new THREE.Color(snow), tmp = new THREE.Color();
  for (let i = 0; i < p.count; i += 3) { const ny = (n.getY(i) + n.getY(i + 1) + n.getY(i + 2)) / 3, v = .9 + R() * .18; tmp.copy(ny > snowUp && snow ? s : a).multiplyScalar(ny > snowUp && snow ? 1 : v); for (let k = 0; k < 3; k++) cols.push(tmp.r, tmp.g, tmp.b); }
  g.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true })); m.castShadow = m.receiveShadow = true; return m;
}
// Vách đèo: dãy đá to chồng lên nhau dọc một đường, cao dần ra xa lối đi.
export function cliffRange(o) {
  const { x0, z0, z1, side = 1, seed = 1, h = 22, col = '#8a7f74', snowy = false } = o, G = new THREE.Group(), R = rng(seed);
  for (let z = z0; z < z1; z += 6 + R() * 4) for (let j = 0; j < 3; j++) { const r = 5 + R() * 3, sx = 1 + R() * .4, k = rock({ r, sx, sy: (h / (2 * r)) * (.55 + j * .3) * (.8 + R() * .35), sz: 1.1 + R() * .4, seed: seed * 97 + z * 13 + j, col, snowUp: snowy ? .8 : 2, detail: 1 });   // vách đá chỉ có tuyết trên đỉnh khi cảnh có tuyết
    k.position.set(x0 + side * (r * sx * .75 + j * 9 + R() * 2), -1.5, z); k.rotation.y = R() * 6; G.add(k); }
  return G;
}
export function pine(o = {}) {
  const { h = 6, seed = 1, col = '#2f6a4d', snow = false } = o, R = rng(seed), G = new THREE.Group(), lw = .9 + R() * .3;
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(.18, .26, h * .3, 6), mat('#6b4a33')); trunk.position.y = h * .15; trunk.castShadow = true; G.add(trunk);
  const c = new THREE.Color(col).multiplyScalar(.9 + R() * .2);
  for (let i = 0; i < 3; i++) { const r = h * (.33 - i * .07) * lw, hh = h * (.42 - i * .06); const m = new THREE.Mesh(new THREE.ConeGeometry(r, hh, 7), mat(c.getHex(), { flat: true })); m.position.y = h * (.32 + i * .2) + hh / 2 - h * .05; m.castShadow = true; G.add(m);
    if (snow) { const s = new THREE.Mesh(new THREE.ConeGeometry(r * .55, hh * .35, 7), mat('#f4f7fb', { flat: true })); s.position.y = m.position.y + hh * .33; G.add(s); } }
  G.rotation.y = R() * 6; G.userData.tree = h * .4; return G;
}
// Tường đá xây chắn đèo: từng viên đá hộp, màu lệch nhẹ, răng cưa trên đỉnh.
export function wall(o) {
  const { x = 0, z = 0, w = 30, h = 6, d = 3, seed = 3, col = '#c8b48f', snowTop = true } = o, G = new THREE.Group(), R = rng(seed), base = new THREE.Color(col);
  const core = new THREE.Mesh(new THREE.BoxGeometry(w, h, d * .9), mat(base.clone().multiplyScalar(.7).getHex())); core.position.set(0, h / 2, 0); G.add(core);
  let y = 0; const rowH = .9; while (y < h - .05) { let xx = -w / 2 - R() * 1.2; while (xx < w / 2) { const bw = 1.4 + R() * 1.6, a = Math.max(-w / 2, xx), b = Math.min(w / 2, xx + bw); if (b - a > .25) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(b - a - .08, rowH - .08, d), mat(base.clone().multiplyScalar(.88 + R() * .2).getHex())); m.position.set((a + b) / 2, y + rowH / 2, (R() - .5) * .12); m.castShadow = m.receiveShadow = true; G.add(m); } xx += bw; } y += rowH; }
  for (let mx = -w / 2 + .6; mx < w / 2 - .5; mx += 2.2) { const m = new THREE.Mesh(new THREE.BoxGeometry(1.3, 1.1, d), mat(base.clone().multiplyScalar(.95).getHex())); m.position.set(mx + .65, h + .55, 0); m.castShadow = true; G.add(m);
    if (snowTop) { const s = new THREE.Mesh(new THREE.BoxGeometry(1.36, .18, d + .06), mat('#f6f8fb')); s.position.set(mx + .65, h + 1.18, 0); G.add(s); } }
  if (snowTop) { const s = new THREE.Mesh(new THREE.BoxGeometry(w + .1, .14, d + .08), mat('#f6f8fb')); s.position.set(0, h + .05, 0); G.add(s); }
  G.position.set(x, 0, z); return G;
}
export function snowfall(n = 1400, area = 70, seed = 9) {
  const R = rng(seed), g = new THREE.BufferGeometry(), p = new Float32Array(n * 3); for (let i = 0; i < n; i++) { p[i * 3] = (R() - .5) * area; p[i * 3 + 1] = R() * 30; p[i * 3 + 2] = (R() - .5) * area; }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); const cv = document.createElement('canvas'); cv.width = cv.height = 32; const c = cv.getContext('2d'); c.fillStyle = '#fff'; c.beginPath(); c.arc(16, 16, 12, 0, 7); c.fill();
  const t = new THREE.CanvasTexture(cv), pts = new THREE.Points(g, new THREE.PointsMaterial({ size: .22, map: t, transparent: true, alphaTest: .4, color: '#ffffff', depthWrite: false }));
  pts.userData.step = (dt, T) => { for (let i = 0; i < n; i++) { let y = p[i * 3 + 1] - dt * (1.4 + (i % 5) * .2); if (y < 0) y += 30; p[i * 3 + 1] = y; p[i * 3] += Math.sin(T * .9 + i) * dt * .25; } g.attributes.position.needsUpdate = true; };
  return pts;
}


// ---------- xe (khối màu trơn, kiểu đồ chơi) ----------
const box = (w, h, d, col, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat(col, { flat: true })); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m; };
const cyl = (r, l, col, x, y, z, axis = 'x') => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, l, 14), mat(col, { flat: true })); if (axis === 'x') m.rotation.z = Math.PI / 2; else if (axis === 'z') m.rotation.x = Math.PI / 2; m.position.set(x, y, z); m.castShadow = true; return m; };
export function tank(o = {}) { if (!o.old) return tank2(o);
  const { col = '#5f7d3a', dark = '#2e3328' } = o, c = new THREE.Color(col), hull = c.getHex(), top = c.clone().multiplyScalar(1.12).getHex(), G = new THREE.Group();
  for (const s of [-1, 1]) { G.add(box(.9, 1, 6.4, dark, s * 1.45, .55, 0)); for (let i = 0; i < 5; i++) G.add(cyl(.42, .95, '#55574f', s * 1.45, .45, -2.4 + i * 1.2)); }
  G.add(box(2.2, .9, 6, hull, 0, 1.25, 0)); const glacis = box(2.2, .9, 1.4, top, 0, 1.15, 3.1); glacis.rotation.x = .5; G.add(glacis);
  const tur = new THREE.Group(); tur.add(box(1.9, .85, 2.3, top, 0, 2.1, -.2)); tur.add(cyl(.12, 3.6, dark, 0, 2.15, 2.6, 'z')); tur.add(cyl(.32, .3, top, .5, 2.65, -.6, 'y')); G.add(tur); G.userData.turret = tur;
  return G;
}
export function truck(o = {}) {
  const { col = '#6b7448' } = o, G = new THREE.Group();
  G.add(box(2.1, 1.4, 1.8, col, 0, 1.35, 2.2)); G.add(box(2.2, .3, 4, '#4a4a3f', 0, .85, -.6)); const tarp = box(2.2, 1.5, 3.8, new THREE.Color(col).multiplyScalar(.85).getHex(), 0, 1.75, -.7); G.add(tarp);
  for (const z of [2.2, -.5, -1.9]) for (const s of [-1, 1]) G.add(cyl(.45, .4, '#2b2b2b', s * 1.05, .45, z));
  return G;
}
export function plane(o = {}) {
  const { col = '#6d7b5a' } = o, G = new THREE.Group();
  G.add(cyl(.55, 7, col, 0, 0, 0, 'z')); G.add(box(10, .15, 1.6, col, 0, 0, .6)); G.add(box(3.6, .12, .9, col, 0, .1, -3.1)); G.add(box(.12, 1.2, .9, col, 0, .6, -3.1));
  const prop = box(2.2, .12, .12, '#2b2b2b', 0, 0, 3.6); G.add(prop); G.userData.prop = prop; G.add(box(.8, .45, 1, '#9cc4dd', 0, .5, 1));
  return G;
}


// Nổ / bụi kiểu hoạt hình: quả cầu cam chớp rồi cụm khói xám nở ra và tan.
// Hình vẽ tay cho nổ / khói (như phim mẫu): cụm mây tròn có viền mực, lửa hình sao răng cưa — vẽ lên canvas, dùng làm sprite quay về máy quay.
const FX = {};
function fxTex(kind) { if (FX[kind]) return FX[kind]; const cv = document.createElement('canvas'); cv.width = cv.height = 256; const c = cv.getContext('2d'), INK = '#2a2420';
  c.lineJoin = 'round'; c.lineWidth = 9;
  if (kind === 'fire') { c.translate(128, 128); const star = (r1, r2, n, col) => { c.beginPath(); for (let i = 0; i < n * 2; i++) { const r = i % 2 ? r2 : r1, a = i * Math.PI / n + .2; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); c.fillStyle = col; c.fill(); c.strokeStyle = INK; c.stroke(); };
    star(118, 70, 11, '#f39c32'); c.lineWidth = 0; star(80, 48, 9, '#ffd25a'); c.beginPath(); c.arc(0, 0, 30, 0, 7); c.fillStyle = '#fff6d6'; c.fill(); }
  else { const col = kind === 'dark' ? '#6e6a66' : kind === 'exhaust' ? '#8d8a86' : '#e9e4da', sh = kind === 'dark' ? '#57534f' : kind === 'exhaust' ? '#74716d' : '#cfc8bc';
    const blobs = [[128, 150, 70], [80, 160, 50], [178, 158, 52], [104, 104, 52], [158, 106, 50], [128, 80, 42]];
    c.fillStyle = INK; for (const [x, y, r] of blobs) { c.beginPath(); c.arc(x, y, r + 6, 0, 7); c.fill(); }
    c.fillStyle = col; for (const [x, y, r] of blobs) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); }
    c.save(); c.beginPath(); for (const [x, y, r] of blobs) { c.moveTo(x + r, y); c.arc(x, y, r, 0, 7); } c.clip();   /* bóng: một dải lưỡi liềm dưới phải của cả cụm, không vẽ vòng trong */
    c.fillStyle = sh; c.fillRect(0, 0, 256, 256); c.fillStyle = col; for (const [x, y, r] of blobs) { c.beginPath(); c.arc(x - r * .1, y - r * .16, r * .93, 0, 7); c.fill(); } c.restore();
    c.fillStyle = 'rgba(255,255,255,.55)'; for (const [x, y, r] of blobs.slice(3)) { c.beginPath(); c.arc(x - r * .3, y - r * .35, r * .22, 0, 7); c.fill(); } }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return FX[kind] = t; }
export function fxSprite(kind) { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: fxTex(kind), transparent: true, depthWrite: false })); sp.userData.noInk = true; sp.userData.occ = true; sp.layers.enable(5); return sp; }

// Nổ kiểu hoạt hình: lửa hình sao bật ra rồi tắt, các cụm khói vẽ tay nở, bay lên và tan; đất đá văng; hố cháy sém.
export function blast(scene, x, y, z, t0, big = 1) {
  const G = new THREE.Group(); G.position.set(x, y, z); if (big >= 1) (scene.userData.flashes ||= []).push(t0);
  if (big >= .6) (scene.userData.sounds ||= []).push({ kind: 'boom', t: t0, pan: Math.max(-1, Math.min(1, x / 25)), gain: Math.min(1.2, .6 + big * .4) });
  const fire = fxSprite('fire'); G.add(fire);
  const puffs = Array.from({ length: 6 }, (_, i) => { const m = fxSprite(i % 3 === 2 ? 'dark' : 'smoke'); m.userData.o = [Math.cos(i * 2.1) * .9, .4 + (i % 3) * .5, Math.sin(i * 1.7) * .9]; m.material.rotation = i * 1.3; G.add(m); return m; });
  G.visible = false; scene.add(G); (scene.userData.blasts ||= []).push(G); G.userData.big = big;
  const deb = big >= .6 ? Array.from({ length: 10 }, (_, i) => { const m = new THREE.Mesh(new THREE.BoxGeometry(.28, .12, .2), new THREE.MeshLambertMaterial({ color: i % 2 ? '#5a4a3a' : '#7a6a58' })); m.userData.v = new THREE.Vector3(Math.cos(i * 2.4) * (2 + (i % 3)), 5 + (i % 4) * 1.6, Math.sin(i * 1.9) * (2 + (i % 2) * 2)); G.add(m); return m; }) : [];
  const crater = big >= .6 ? new THREE.Mesh(new THREE.CircleGeometry(1.5 * big, 18), new THREE.MeshBasicMaterial({ color: '#3d342c', transparent: true, opacity: .55, depthWrite: false })) : null;
  if (crater) { crater.rotation.x = -Math.PI / 2; crater.position.set(x, y + .04, z); crater.visible = false; crater.userData.noInk = true; scene.add(crater); }
  G.userData.flick = T => { const k = T - t0; if (crater) crater.visible = k >= .1; G.visible = k >= 0 && k < 3.4; if (!G.visible) return;
    for (const m of deb) { const v = m.userData.v, kk = Math.min(k, 1.6); m.position.set(v.x * kk, Math.max(.06, v.y * kk - 9.8 * kk * kk / 2 + .3), v.z * kk); m.rotation.set(k * 7 + v.x, k * 5, k * 3); m.visible = k < 2.6; }
    const fk = k / .45; fire.visible = fk < 1; if (fire.visible) { const pop = fk < .3 ? fk / .3 * 1.15 : 1.15 - (fk - .3) * .5; fire.scale.setScalar(big * 4.2 * pop); fire.position.y = 1.2 * big; fire.material.rotation = k * 2; }
    puffs.forEach((m, i) => { const g = Math.min(1, (k - .08) / .9), o = m.userData.o; m.visible = k > .08; const out = Math.max(0, (k - 2.2) / 1.2); m.scale.setScalar(big * (1.2 + 2.4 * Math.max(0, g)) * (.75 + (i % 3) * .18) * (1 - .45 * out)); m.position.set(o[0] * (1 + k * .4), o[1] + k * (.7 + (i % 4) * .25), o[2] * (1 + k * .4)); m.material.opacity = out < .8 ? 1 : Math.max(0, 1 - (out - .8) / .2); }); };
  return G;
}
// Bom rơi từ máy bay: chấm đen rơi theo đường cong, chạm đất thì nổ.
export function bomb(scene, from, to, t0, t1) {
  const m = new THREE.Mesh(new THREE.CapsuleGeometry(.18, .5, 4, 8), new THREE.MeshLambertMaterial({ color: '#2c2c2c' })); m.visible = false; scene.add(m);
  const B = blast(scene, to.x, to.y, to.z, t1, 1.1);
  (scene.userData.sounds ||= []).push({ kind: 'bomb', t: Math.max(0, t1 - 2.4), pan: Math.max(-1, Math.min(1, to.x / 25)), gain: .9 });   // còi bom rơi (bản thu 2,4 giây, dứt đúng lúc chạm đất)
  m.userData.flick = T => { const k = (T - t0) / (t1 - t0); m.visible = k >= 0 && k < 1; if (!m.visible) return; m.position.set(from.x + (to.x - from.x) * k, from.y + (to.y - from.y) * k * k, from.z + (to.z - from.z) * k); m.rotation.x = -.4 - k; };
  return [m, B];
}
// Loạt đạn bắn xuống (vệt sáng) và bụi tung dọc đường bắn.
export function strafe(scene, a, b, t0, n = 7) {
  const out = [];
  (scene.userData.sounds ||= []).push({ kind: 'mg', t: t0, pan: Math.max(-1, Math.min(1, a.x / 25)), gain: .8 }, { kind: 'mg', t: t0 + .45, pan: Math.max(-1, Math.min(1, b.x / 25)), gain: .8 });
  for (let i = 0; i < n; i++) { const k = i / (n - 1), p = new THREE.Vector3().lerpVectors(a, b, k); out.push(blast(scene, p.x, p.y, p.z, t0 + k * .9, .35)); }
  const tr = new THREE.Mesh(new THREE.BoxGeometry(.06, .06, 3), new THREE.MeshBasicMaterial({ color: '#ffe08a' })); tr.visible = false; scene.add(tr); out.push(tr);
  tr.userData.flick = T => { const k = (T - t0) / .9; tr.visible = k >= 0 && k < 1 && Math.floor(T * 20) % 2 === 0; if (tr.visible) { const p = new THREE.Vector3().lerpVectors(a, b, k); tr.position.set(p.x, p.y + 1.5, p.z + 1); tr.lookAt(p); } };
  return out;
}

// ---------- nhân vật vẽ 2D (của Muse): đầu tròn to, thân ngắn, chân que, viền mực ----------
const INK = '#2a2420';
function shadeHex(h, k) { const c = new THREE.Color(h); return '#' + (k < 0 ? c.multiplyScalar(1 + k) : c.lerp(new THREE.Color(1, 1, 1), k)).getHexString(); }
export const KITS = {
  mac: { tunic: '#b8342c', tunic2: '#8f2420', helmet: 'bronze', crest: '#c9302a', shield: 'round', shieldCol: '#c99a3e', spear: 1.25, skin: '#fbe9d6' },
  per: { tunic: '#6c3f8e', tunic2: '#4d2a68', helmet: 'tiara', capCol: '#efe3c8', shield: 'spara', shieldCol: '#c4a16a', spear: 1.0, skin: '#f3dcc3', beard: true },
  leader_per: { tunic: '#7b2f56', tunic2: '#561e3b', helmet: 'tiara', capCol: '#e2b64a', shield: null, spear: 0, skin: '#f3dcc3', beard: true, cape: '#3d2a68' },
  leader_mac: { tunic: '#9e2b2b', tunic2: '#721c1c', helmet: 'bronze', crest: '#f2efe6', shield: null, spear: 0, skin: '#fbe9d6', cape: '#5a1f6e' },
};
// face: 'calm' | 'shout' | 'worry' | 'smile' | 'grim'
export function drawChibi(c, o, t) {
  // pose: stand | walk | run | point | cheer | throw | guard | fall ; tilt: nghiêng đầu ; eye: [dx, dy] hướng nhìn ; blink tự động theo phase
  const k = o.kitDef || KITS[o.kit] || KITS.mac, pose = o.pose || (o.walk ? 'walk' : 'stand'), ph = o.phase || 0, moving = pose === 'walk' || pose === 'run', run = pose === 'run';
  const sw = moving ? Math.sin((t + ph) * (run ? 13 : 8.5)) : 0, bob = moving ? Math.abs(sw) * (run ? 7 : 4) : Math.sin((t + ph) * 2) * 1.2, look = o.look || 1;
  const face = o.face || 'calm', blink = !o.noBlink && ((t + ph * 3.7) % 3.4) < .13, eye = o.eye || [0, 0];
  const W = c.canvas.width, H = c.canvas.height; c.clearRect(0, 0, W, H); c.save(); c.translate(W / 2, H - 14); if (look < 0) c.scale(-1, 1);
  if (pose === 'fall') { c.translate(-10, -40); c.scale(.62, .62); c.rotate(-1.4); }
  if (pose === 'sit') c.translate(0, 44);
  c.translate(0, -bob); if (run) c.rotate(.13); if (pose === 'cheer') c.translate(0, -Math.abs(Math.sin((t + ph) * 6)) * 10); c.lineJoin = c.lineCap = 'round';
  const line = (w = 6) => { c.lineWidth = w; c.strokeStyle = INK; };
  const fillStroke = (f, w) => { c.fillStyle = f; c.fill(); line(w); c.stroke(); };
  // giáo sau lưng (vẽ trước thân)
  if (k.rifle && o.spear !== false) { c.save(); const aim = pose === 'aim' || pose === 'throw'; c.translate(aim ? 10 : 26, aim ? -150 : -110); c.rotate(aim ? -.06 : -1.15); c.beginPath(); c.roundRect(-20, -6, 150, 12, 4); fillStroke('#3b3b3b', 4); c.beginPath(); c.roundRect(-60, -9, 60, 20, 6); fillStroke('#7a5432', 4); c.restore(); }
  if (k.spear && o.spear !== false) { c.save(); c.translate(30, -150); c.rotate(pose === 'throw' || o.raise ? -.55 + Math.sin((t + ph) * 3) * .12 : -.08); c.beginPath(); c.roundRect(-4, -200 * k.spear, 8, 330 * k.spear, 4); fillStroke('#7a5432', 4); c.beginPath(); c.moveTo(-10, -200 * k.spear); c.lineTo(0, -238 * k.spear); c.lineTo(10, -200 * k.spear); c.closePath(); fillStroke('#d7dade', 4); c.restore(); }
  if (k.cape) { c.beginPath(); c.moveTo(-34, -168); c.quadraticCurveTo(-56, -90, -48, -50); c.lineTo(44, -50); c.quadraticCurveTo(52, -100, 34, -168); c.closePath(); fillStroke(k.cape, 5); }
  const wave = Math.sin((t + ph) * 7) * .18, A = { stand: [.25, -.25], walk: [.25 + sw * .35, -.25 - sw * .35], run: [.6 + sw * .7, -.6 - sw * .7], point: [.3, -1.75 + wave * .3], cheer: [2.7 + wave, -2.7 - wave], throw: [.4, -2.7 + wave], guard: [1.25, -.5], fall: [2.2, -2.4], aim: [1.2, -1.45], sit: [.6, -.6], talk: [.3, -.95 + Math.sin((t + ph) * 4.5) * .4], reach: [.25, -1.5], give: [-1.2, -1.45] }[pose] || [.25, -.25];
  if (!k.modern) {
  // chân que + giày
  for (const s of [-1, 1]) { const a = pose === 'sit' ? -1.35 - s * .12 : sw * (run ? .75 : .45) * s; c.save(); c.translate(s * 14, -60); c.rotate(a); c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 52); line(7); c.stroke(); c.beginPath(); c.ellipse(6 * (look < 0 ? 1 : 1), 54, 13, 7, 0, 0, 7); fillStroke('#4a3324', 4); c.restore(); }
  // thân: áo chẽn hình chuông ngắn
  c.beginPath(); c.moveTo(-30, -170); c.quadraticCurveTo(-36, -110, -44, -62); c.quadraticCurveTo(0, -50, 44, -62); c.quadraticCurveTo(36, -110, 30, -170); c.quadraticCurveTo(0, -178, -30, -170); c.closePath(); fillStroke(k.tunic, 6);
  c.save(); c.clip(); c.fillStyle = k.tunic2; c.fillRect(8, -180, 50, 130); c.restore(); c.beginPath(); c.moveTo(-30, -170); c.quadraticCurveTo(-36, -110, -44, -62); c.quadraticCurveTo(0, -50, 44, -62); c.quadraticCurveTo(36, -110, 30, -170); c.quadraticCurveTo(0, -178, -30, -170); line(6); c.stroke();
  c.beginPath(); c.roundRect(-36, -104, 72, 10, 4); fillStroke('#6b4a2c', 4); c.beginPath(); c.roundRect(-6, -106, 12, 14, 3); fillStroke('#d8b04a', 3);
  // tay
  const arm = (s, ang) => { c.save(); c.translate(s * 28, -158); c.rotate(ang); c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 46); line(16); c.stroke(); c.lineWidth = 10; c.strokeStyle = k.tunic; c.stroke(); c.beginPath(); c.arc(0, 50, 9, 0, 7); fillStroke(k.skin, 4); c.restore(); };
  arm(-1, o.raise ? 2.6 : A[0]); arm(1, o.raise ? -.6 : A[1]);
  } else {
    // Quân phục thời hiện đại (kiểu phim mẫu): quần sẫm, ủng cao, áo dài tới hông có cổ đứng, nẹp cúc, hai túi ngực nắp, thắt lưng da khoá đồng, tay áo có cổ tay, găng / bàn tay tròn.
    const pants = k.pants || shadeHex(k.tunic, -.2), lw = 4.5;
    for (const s of [-1, 1]) { const a = pose === 'sit' ? -1.35 - s * .12 : sw * (run ? .75 : .45) * s; c.save(); c.translate(s * 15, -84); c.rotate(a);
      c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 40); c.lineWidth = 20; c.strokeStyle = INK; c.stroke(); c.lineWidth = 13; c.strokeStyle = pants; c.stroke();
      c.beginPath(); c.roundRect(-10, 34, 20, 36, 4); fillStroke(k.boot || '#2c2a2a', lw); c.beginPath(); c.ellipse(6, 68, 15, 8, 0, 0, 7); fillStroke(k.boot || '#2c2a2a', lw); c.restore(); }
    const body = () => { c.beginPath(); c.moveTo(-32, -176); c.quadraticCurveTo(-37, -130, -40, -78); c.quadraticCurveTo(0, -70, 40, -78); c.quadraticCurveTo(37, -130, 32, -176); c.quadraticCurveTo(0, -184, -32, -176); c.closePath(); };
    body(); fillStroke(k.tunic, lw + .5); c.save(); body(); c.clip(); c.fillStyle = k.tunic2; c.fillRect(12, -190, 50, 130); c.restore(); body(); line(lw + .5); c.stroke();
    c.lineWidth = 3; c.strokeStyle = 'rgba(42,36,32,.75)'; c.beginPath(); c.moveTo(0, -172); c.lineTo(0, -104); c.stroke();
    c.fillStyle = 'rgba(42,36,32,.75)'; for (const y of [-160, -140, -120]) { c.beginPath(); c.arc(0, y, 2.6, 0, 7); c.fill(); }
    for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s > 0 ? 7 : -27, -158, 20, 22, 3); c.lineWidth = 3; c.strokeStyle = 'rgba(42,36,32,.7)'; c.stroke(); c.beginPath(); c.moveTo(s > 0 ? 6 : -28, -152); c.lineTo(s > 0 ? 28 : -6, -152); c.stroke(); }
    c.beginPath(); c.moveTo(-17, -180); c.lineTo(0, -166); c.lineTo(17, -180); c.lineTo(15, -170); c.lineTo(0, -160); c.lineTo(-15, -170); c.closePath(); fillStroke(k.collar || k.tunic, 3);
    if (k.tabs) for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s * 9 - 4, -176, 8, 6, 1); c.fillStyle = k.tabs; c.fill(); }
    c.beginPath(); c.roundRect(-40, -106, 80, 12, 3); fillStroke(k.belt || '#5a3d26', 3.5); c.beginPath(); c.roundRect(-8, -108, 16, 16, 2); fillStroke('#d6b14e', 3);
    if (k.strap) { c.beginPath(); c.moveTo(-26, -174); c.lineTo(30, -104); c.lineWidth = 10; c.strokeStyle = INK; c.stroke(); c.lineWidth = 6; c.strokeStyle = k.belt || '#5a3d26'; c.stroke(); }
    const arm = (s, ang) => { c.save(); c.translate(s * 30, -166); c.rotate(ang); c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 50); c.lineWidth = 21; c.strokeStyle = INK; c.stroke(); c.lineWidth = 14; c.strokeStyle = k.tunic; c.stroke();
      c.beginPath(); c.moveTo(-7, 44); c.lineTo(7, 44); c.lineWidth = 3; c.strokeStyle = 'rgba(42,36,32,.6)'; c.stroke(); c.beginPath(); c.ellipse(0, 57, 11, 12, 0, 0, 7); fillStroke(k.glove || k.skin, lw); c.restore(); };
    arm(-1, o.raise ? 2.6 : A[0]); arm(1, o.raise ? -.6 : A[1]);
  }
  const shY = pose === 'guard' ? -38 : 0;
  // khiên
  if (k.shield === 'round' && o.shield !== false) { c.beginPath(); c.arc(-30, -112 + shY, 40, 0, 7); fillStroke(k.shieldCol, 6); c.beginPath(); c.arc(-30, -112 + shY, 30, 0, 7); c.lineWidth = 3; c.strokeStyle = 'rgba(80,50,20,.5)'; c.stroke(); c.beginPath(); c.arc(-30, -112 + shY, 7, 0, 7); fillStroke('#e4c27a', 3); }
  if (k.shield === 'spara' && o.shield !== false) { c.beginPath(); c.roundRect(-62, -176 + shY, 48, 120, 8); fillStroke(k.shieldCol, 6); c.strokeStyle = 'rgba(90,60,25,.55)'; c.lineWidth = 3; for (let y = -166 + shY; y < -60 + shY; y += 11) { c.beginPath(); c.moveTo(-58, y); c.lineTo(-18, y); c.stroke(); } }
  const star = (x, y, r) => { if (!k.star) return; c.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * .45 : r; c.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); } c.closePath(); c.fillStyle = k.star; c.fill(); };
  // đầu to
  c.save(); c.translate(0, -238); c.rotate((o.tilt || 0) + (pose === 'cheer' ? Math.sin((t + ph) * 6) * .08 : 0) + (run ? -.1 : 0));
  c.beginPath(); c.ellipse(0, 0, 64, 62, 0, 0, 7); fillStroke(k.skin, 6);
  if (k.helmet === 'bronze') { c.beginPath(); c.moveTo(-66, 2); c.quadraticCurveTo(-66, -70, 0, -70); c.quadraticCurveTo(66, -70, 66, 2); c.lineTo(52, 4); c.quadraticCurveTo(48, -30, 0, -34); c.quadraticCurveTo(-48, -30, -52, 4); c.closePath(); fillStroke('#c8963f', 6); c.fillStyle = 'rgba(255,240,190,.45)'; c.beginPath(); c.ellipse(-22, -50, 20, 8, -.3, 0, 7); c.fill();
    c.beginPath(); c.moveTo(-40, -66); c.quadraticCurveTo(0, -120, 44, -64); c.quadraticCurveTo(0, -92, -40, -66); fillStroke(k.crest, 5); }
  if (k.hat === 'ushanka') { const fur = k.helmetCol || '#6b5a48';
    for (const sd of [-1, 1]) { c.beginPath(); c.roundRect(sd * 58 - 14, -16, 28, 50, 10); fillStroke(fur, 5); }
    c.beginPath(); c.moveTo(-64, -14); c.quadraticCurveTo(-66, -84, 0, -86); c.quadraticCurveTo(66, -84, 64, -14); c.closePath(); fillStroke(k.capCol && k.capCol !== '#efe3c8' ? k.capCol : '#5d6448', 5);
    c.beginPath(); c.roundRect(-58, -44, 116, 30, 12); fillStroke(fur, 5); star(0, -30, 9); }
  else if (k.hat === 'pilotka') { c.save(); c.rotate(-.12); c.beginPath(); c.moveTo(-50, -42); c.quadraticCurveTo(-46, -80, 0, -78); c.quadraticCurveTo(46, -80, 50, -42); c.quadraticCurveTo(0, -56, -50, -42); fillStroke(k.helmetCol || '#6d7046', 5);
    c.beginPath(); c.moveTo(-48, -44); c.quadraticCurveTo(0, -58, 48, -44); c.lineTo(46, -36); c.quadraticCurveTo(0, -48, -46, -36); c.closePath(); fillStroke(shadeHex(k.helmetCol || '#6d7046', -.15), 4); star(-18, -48, 7); c.restore();
    c.beginPath(); c.moveTo(-60, -10); c.quadraticCurveTo(-58, -42, -30, -46); c.quadraticCurveTo(-50, -26, -52, -6); c.closePath(); c.fillStyle = k.hair || '#4a3324'; c.fill(); }
  else if (k.hat === 'tanker') { const lc = k.helmetCol || '#4b3a2c'; c.beginPath(); c.moveTo(-68, 18); c.quadraticCurveTo(-72, -80, 0, -80); c.quadraticCurveTo(72, -80, 68, 18); c.lineTo(52, 22); c.quadraticCurveTo(52, -30, 0, -32); c.quadraticCurveTo(-52, -30, -52, 22); c.closePath(); fillStroke(lc, 5);
    c.lineWidth = 4; c.strokeStyle = 'rgba(20,14,10,.55)'; for (const x of [-26, 0, 26]) { c.beginPath(); c.moveTo(x, -78); c.quadraticCurveTo(x * 1.3, -56, x * 1.5, -32); c.stroke(); } }
  else if (k.helmet === 'helmet' && !k.hat) { c.beginPath(); c.moveTo(-72, 0); c.quadraticCurveTo(-70, -78, 0, -78); c.quadraticCurveTo(70, -78, 72, 0); c.quadraticCurveTo(0, -18, -72, 0); fillStroke(k.helmetCol || '#5d6b45', 6); c.fillStyle = 'rgba(255,255,255,.18)'; c.beginPath(); c.ellipse(-24, -52, 22, 9, -.3, 0, 7); c.fill();
    if (k.medic) { c.beginPath(); c.arc(0, -40, 17, 0, 7); c.fillStyle = '#f4f1ea'; c.fill(); c.lineWidth = 3; c.strokeStyle = '#2a2420'; c.stroke(); c.fillStyle = '#c8352b'; c.fillRect(-4, -51, 8, 22); c.fillRect(-11, -44, 22, 8); } }   // quân y: chữ thập đỏ trên mũ sắt
  if (k.helmet === 'cap' && !k.hat) { c.beginPath(); c.moveTo(-62, -18); c.quadraticCurveTo(-60, -70, 0, -70); c.quadraticCurveTo(60, -70, 62, -18); c.closePath(); fillStroke(k.helmetCol || '#5d6b45', 6); c.beginPath(); c.moveTo(-10, -20); c.quadraticCurveTo(50, -26, 74, -8); c.quadraticCurveTo(40, -6, -10, -14); fillStroke(shadeHex(k.helmetCol || '#5d6b45', -.3), 4); }
  if ((k.helmet === 'hair' || !k.helmet) && !k.hat) { c.beginPath(); c.moveTo(-64, -2); c.quadraticCurveTo(-70, -72, 0, -70); c.quadraticCurveTo(70, -72, 64, -2); c.quadraticCurveTo(40, -44, 0, -40); c.quadraticCurveTo(-40, -44, -64, -2); fillStroke(k.hair || '#4a3324', 5); }
  if (k.helmet === 'tiara') { c.beginPath(); c.moveTo(-68, 34); c.quadraticCurveTo(-74, -78, 0, -76); c.quadraticCurveTo(74, -78, 68, 34); c.lineTo(52, 40); c.quadraticCurveTo(50, -18, 0, -24); c.quadraticCurveTo(-50, -18, -52, 40); c.closePath(); fillStroke(k.capCol, 6); c.strokeStyle = 'rgba(120,90,40,.45)'; c.lineWidth = 3; c.beginPath(); c.moveTo(-58, -26); c.quadraticCurveTo(0, -42, 58, -26); c.stroke(); }
  // mặt
  c.fillStyle = INK; const ex = 22, ey = 4;
  if (face === 'smile') { for (const s of [-1, 1]) { c.beginPath(); c.arc(s * ex, ey + 4, 9, Math.PI * 1.1, Math.PI * 1.9); line(5); c.stroke(); } }
  else if (blink || face === 'ouch') { for (const s of [-1, 1]) { c.beginPath(); if (face === 'ouch') { c.moveTo(s * ex - 7, ey - 6); c.lineTo(s * ex + 7 * s, ey); c.lineTo(s * ex - 7, ey + 6); } else { c.moveTo(s * ex - 8, ey + 1); c.lineTo(s * ex + 8, ey + 1); } line(5); c.stroke(); } }
  else { for (const s of [-1, 1]) { const big = face === 'shout' || face === 'scared'; c.beginPath(); c.ellipse(s * ex + eye[0], ey + eye[1], big ? 7.5 : 6.5, big ? 10 : 8, 0, 0, 7); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(s * ex + 2 + eye[0], ey - 3 + eye[1], 2.2, 0, 7); c.fill(); c.fillStyle = INK; } }
  line(4); for (const s of [-1, 1]) { c.beginPath(); const tilt = face === 'worry' || face === 'scared' ? -.35 : face === 'grim' || face === 'shout' || face === 'angry' ? .45 : 0; c.moveTo(s * (ex - 10), ey - 18 + s * tilt * 6 * (face === 'worry' ? -1 : 1)); c.lineTo(s * (ex + 10), ey - 18 - s * tilt * 6 * (face === 'worry' ? -1 : 1)); c.stroke(); }
  if (k.modern) { c.beginPath(); c.moveTo(3, 6); c.quadraticCurveTo(9, 16, 1, 19); line(3.5); c.stroke();
    if (!blink && (face === 'calm' || face === 'grim' || face === 'angry')) { c.fillStyle = k.skin; for (const sd of [-1, 1]) { c.beginPath(); c.rect(sd * ex - 10, ey - 12, 20, 9); c.fill(); c.beginPath(); c.moveTo(sd * ex - 9, ey - 3); c.lineTo(sd * ex + 9, ey - 3); line(3.5); c.stroke(); } } }
  if (o.mus && !k.beard) { c.beginPath(); c.moveTo(-26, 24); c.quadraticCurveTo(-14, 10, 0, 18); c.quadraticCurveTo(14, 10, 26, 24); c.quadraticCurveTo(14, 30, 0, 24); c.quadraticCurveTo(-14, 30, -26, 24); c.fillStyle = o.musCol || '#3a2a20'; c.fill(); }
  if (k.beard) { c.beginPath(); c.moveTo(-34, 26); c.quadraticCurveTo(-30, 66, 0, 70); c.quadraticCurveTo(30, 66, 34, 26); c.quadraticCurveTo(0, 40, -34, 26); fillStroke('#3a2a20', 4); }
  // Đang nói: miệng há / khép theo nhịp âm tiết (~7 lần mỗi giây), rõ cả khi có ria (miệng hạ thấp dưới ria).
  const my = o.mus ? 38 : 31, ph2 = (t + ph) * 7.2, open = o.talking ? Math.max(0, Math.sin(ph2 * Math.PI)) * (.6 + .4 * Math.abs(Math.sin(ph2 * 1.7))) : 0, flap = o.talking;
  c.fillStyle = '#7a2b22'; if (flap && open > .18) { c.beginPath(); c.ellipse(0, my, 10 + 3 * open, 3 + 11 * open, 0, 0, 7); c.fill(); line(4); c.stroke(); c.fillStyle = '#d9616b'; c.beginPath(); c.ellipse(0, my + 6 * open, 6 * open + 1, 3 * open + .5, 0, 0, 7); c.fill(); }
  else if (flap) { c.beginPath(); c.moveTo(-9, my); c.quadraticCurveTo(0, my + 3, 9, my); line(4); c.stroke(); }
  else if (face === 'shout' || face === 'scared' || face === 'ouch') { c.beginPath(); c.ellipse(0, 32, 11, 14, 0, 0, 7); c.fill(); line(4); c.stroke(); }
  else if (face === 'smile') { c.beginPath(); c.arc(0, 26, 14, .15, Math.PI - .15); line(4); c.stroke(); }
  else if (face === 'worry' || face === 'angry') { c.beginPath(); c.moveTo(-10, 34); c.quadraticCurveTo(0, 26, 10, 34); line(4); c.stroke(); }
  else { c.beginPath(); c.moveTo(-9, 30); c.lineTo(9, 30); line(4); c.stroke(); }
  if (!k.beard && !k.modern) { c.fillStyle = 'rgba(240,120,110,.35)'; for (const s of [-1, 1]) { c.beginPath(); c.ellipse(s * 38, 20, 10, 6, 0, 0, 7); c.fill(); } }
  c.restore(); c.restore();
}
// Một nhân vật trong cảnh: tấm hình đứng thẳng, luôn quay về máy quay, bóng tròn mềm dưới chân.
const shadowTex = (() => { let t; return () => { if (t) return t; const cv = document.createElement('canvas'); cv.width = cv.height = 64; const c = cv.getContext('2d'), g = c.createRadialGradient(32, 32, 2, 32, 32, 30); g.addColorStop(0, 'rgba(40,40,60,.55)'); g.addColorStop(1, 'rgba(40,40,60,0)'); c.fillStyle = g; c.fillRect(0, 0, 64, 64); t = new THREE.CanvasTexture(cv); return t; }; })();
const _wp = new THREE.Vector3();
export function chibi(o) {
  const cv = document.createElement('canvas'); cv.width = 256; cv.height = 400; const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  const h = o.h || 1.9, G = new THREE.Group();
  const card = new THREE.Mesh(new THREE.PlaneGeometry(h * 256 / 400, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: .5, side: THREE.DoubleSide })); card.position.y = h / 2 - .04; G.add(card);
  const sh = new THREE.Mesh(new THREE.PlaneGeometry(h * .62, h * .28), new THREE.MeshBasicMaterial({ map: shadowTex(), transparent: true, depthWrite: false })); sh.rotation.x = -Math.PI / 2; sh.position.y = .03; sh.userData.noInk = true; G.add(sh);
  G.userData = { o, cv, tex, card, every: o.walk ? 1 : 3, n: 0 };
  G.userData.step = (T, cam) => { const u = G.userData, live = u.o.talking || /walk|run|fall|aim|give|reach|talk/.test(u.o.pose || '') || u.o.walk;   // vẽ lại theo thời gian (không theo số khung) để cử động đều ở mọi tốc độ khung
    if (u.last == null || live || T < u.last || T - u.last >= 1 / 15) { drawChibi(cv.getContext('2d'), u.o, T); tex.needsUpdate = true; u.last = T; } const wp = G.getWorldPosition(_wp), dx = cam.position.x - wp.x, dz = cam.position.z - wp.z; let ry = G.rotation.y; for (let q = G.parent; q && !q.isScene; q = q.parent) ry += q.rotation.y; card.rotation.y = Math.atan2(dx, dz) - ry; };
  return G;
}

// Đặt vật đứng lên mặt đất / mặt đá bên dưới (bắn tia từ trên xuống), để người và cây không lơ lửng.
const ray = new THREE.Raycaster(), DOWN = new THREE.Vector3(0, -1, 0);
export function dropOn(scene, obj, x, z, lift = 0) { scene.updateMatrixWorld(true); const solid = []; scene.traverse(o => { if (o.isMesh && !o.userData.noHit && !(o.parent && o.parent.userData && o.parent.userData.cv)) solid.push(o); });
  ray.set(new THREE.Vector3(x, 200, z), DOWN); const h = ray.intersectObjects(solid, false)[0]; obj.position.set(x, (h ? h.point.y : 0) + lift, z); return obj; }

// ---------- cảnh ----------
export const SCENES = {
  // Cổng Ba Tư, mùa đông 330 TCN: đèo hẹp, tường đá chắn ngang, quân Ba Tư trên tường và trên vách, quân Macedonia tiến lên lối mòn trong tuyết.
  persianGate(S) {
    const { scene } = S, path = z => Math.sin(z * .05) * 2.5;
    scene.add(ground({ snow: true, path, seed: 4 }));
    scene.add(cliffRange({ x0: -15, z0: -70, z1: 40, side: -1, seed: 3, h: 18, col: '#a59b8f' }));
    scene.add(cliffRange({ x0: 15, z0: -70, z1: 40, side: 1, seed: 7, h: 18, col: '#9d9387' }));
    for (const [x, z, s] of [[-40, -110, 3], [-5, -125, 3.6], [36, -112, 3.2], [70, -90, 2.6], [-75, -95, 2.8]]) { const m = rock({ r: 10 * s, sy: 1.3, seed: x * 7 + z, col: '#8f8a9e', snowUp: .5, detail: 2 }); m.position.set(x, -4, z); scene.add(m); }
    const R = rng(5); for (let i = 0; i < 70; i++) { const side = i % 2 ? 1 : -1, x = side * (30 + R() * 40), z = -80 + R() * 130; const t = pine({ h: 4 + R() * 4, seed: i + 11, snow: true }); dropOn(scene, t, x, z, -.3); scene.add(t); }
    for (let i = 0; i < 10; i++) { const t = pine({ h: 4 + R() * 3, seed: 200 + i, snow: true }); t.position.set((i % 2 ? 1 : -1) * (7 + R() * 4), 0, 4 + i * 3.5); scene.add(t); }
    scene.add(wall({ x: 0, z: -18, w: 32, h: 5.5, d: 3, seed: 21 }));
    const actors = [];
    const PF = ['grim', 'shout', 'angry', 'grim', 'smile', 'shout'], PP = ['stand', 'throw', 'point', 'guard', 'stand', 'cheer', 'throw', 'stand', 'point', 'guard'];
    for (let i = 0; i < 10; i++) { const a = chibi({ kit: 'per', face: PF[i % PF.length], pose: PP[i], tilt: (R() - .5) * .25, eye: [(R() - .5) * 6, 2], phase: i * .37, h: 1.6 + R() * .2 }); a.position.set(-13 + i * 2.6 + (i > 4 ? 2.6 : 0), 5.6 + 1.1, -18.9); scene.add(a); actors.push(a); }
    for (let i = 0; i < 8; i++) { const a = chibi({ kit: 'per', face: i % 3 ? 'grim' : 'shout', pose: i % 3 ? 'stand' : 'throw', phase: i * .5, h: 1.5 + R() * .2 }); dropOn(scene, a, (i % 2 ? 1 : -1) * (17 + (i >> 1) * 1.4), -26 + (i >> 1) * 3); scene.add(a); actors.push(a); }
    const L = chibi({ kit: 'leader_per', face: 'angry', pose: 'point', h: 1.95 }); L.position.set(0, 5.6 + 1.1, -19.2); scene.add(L); actors.push(L);
    for (let r = 0; r < 6; r++) for (let c = 0; c < 4; c++) { const z = 6 + r * 2.6, MF = ['worry', 'calm', 'scared', 'grim', 'worry', 'calm', 'angry'], a = chibi({ kit: 'mac', face: MF[(r * 4 + c * 3) % MF.length], walk: true, tilt: (R() - .5) * .3 - (r < 2 ? .12 : 0), eye: r < 2 ? [0, -4] : [(R() - .5) * 5, 0], phase: r * .21 + c * .53, h: 1.65 + R() * .2 }); a.userData.z0 = z; a.userData.dx = -2.7 + c * 1.8 + (r % 2) * .5; a.position.set(path(z) + a.userData.dx, 0, z); scene.add(a); actors.push(a); }
    S.onStep = T => { for (const a of actors) if (a.userData.o.walk) { a.position.z = a.userData.z0 - T * .9; a.position.x = path(a.position.z) + a.userData.dx; } };
    scene.add(S.snow = snowfall(1600, 80));
  },
};

// ---------- dựng một truyện (nhiều cảnh) ----------
const XRAY = new THREE.MeshBasicMaterial({ color: '#4f86e8', transparent: true, opacity: .5, depthWrite: false });
export function createStage(canvas, W, H, auto = null) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, alpha: true }); renderer.setSize(W, H, false); renderer.setPixelRatio(1); renderer.localClippingEnabled = true;
  renderer.localClippingEnabled = true; renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const cam = new THREE.PerspectiveCamera(38, W / H, .1, 600);
  let S = null, cur = -1; const ink = createInk(renderer, W, H); const sceneEvents = new Map();   // tiếng động của từng cảnh (giờ tuyệt đối) để trộn bản thu thật khi xuất
  // Bỏ cảnh cũ khỏi card đồ họa trước khi dựng cảnh mới: hình khối, vật liệu, ảnh (mặt người, bầu trời, chữ) và bóng đổ của đèn. Không bỏ thì một truyện dài
  // (vài chục cảnh, mỗi cửa sổ vẽ dựng lại từng cảnh) đầy dần bộ nhớ card, card mất ngữ cảnh vẽ và mọi khung sau đó ra đen. Vật dùng chung giữa các cảnh vẫn an toàn:
  // three.js nạp lại lên card ở lần vẽ sau.
  function freeScene(scene) {
    const seen = new Set(), tex = v => { if (v && v.isTexture && !seen.has(v)) { seen.add(v); v.dispose(); } };
    scene.traverse(o => {
      if (o.geometry && !seen.has(o.geometry)) { seen.add(o.geometry); o.geometry.dispose(); }
      for (const m of [].concat(o.material || [])) { if (!m || seen.has(m)) continue; seen.add(m); for (const k of Object.keys(m)) tex(m[k]); if (m.uniforms) for (const u of Object.values(m.uniforms)) tex(u && u.value); m.dispose(); }
      if (o.isLight && o.shadow && o.shadow.map) { o.shadow.map.dispose(); o.shadow.map = null; }
    });
    tex(scene.background); tex(scene.environment);
    renderer.renderLists.dispose();
  }
  function build(sc) {
    if (S && S.scene) freeScene(S.scene);
    const snowy = (sc.nativeStage?.terrain?.snow || 0) > .3 || /snow|blizzard|winter/.test(String(sc.war?.weather || '')), key = sc.sky || (snowy && !/evening|night/.test(sc.tod || '') ? 'winter' : /sunset|dusk|dawn|sunrise|golden/.test(sc.tod || '') ? 'sunset' : sc.tod), scene = new THREE.Scene(), sky = SKIES[key] || SKIES.day; scene.background = skyTexture(sky); scene.fog = new THREE.Fog(sky.fog, sc.fogNear ?? 40, sc.fogFar ?? 220);
    scene.add(new THREE.HemisphereLight('#ffffff', '#d8d2c8', sky.amb));
    const sun = new THREE.DirectionalLight(sky.sun, sky.key); sun.position.set(-30, 50, 25); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); const sc2 = sun.shadow.camera; sc2.left = sc2.bottom = -60; sc2.right = sc2.top = 60; sc2.near = 1; sc2.far = 200; sun.shadow.bias = -.0006; sun.shadow.radius = 4; scene.add(sun);
    S = { scene, sc, onStep: null, snow: null, sky, skyKey: key }; if (SCENES[sc.draw]) SCENES[sc.draw](S); else if (auto) auto(S, curStory); else SCENES.persianGate(S);
    // Lớp nét vẽ: mây vẽ tay, đồi xa (ngoài trời), tô cel.
    if (!S.indoor) { clouds(scene, { ...sky, name: key }, 7, (sc.nativeStage?.seed || 3)); farHills(scene, sky.hill || new THREE.Color(sky.fog).lerp(new THREE.Color(sky.top), snowy ? .35 : .6).multiplyScalar(snowy ? .92 : .8).getStyle());   /* núi xa ngày thường xám xanh, không trắng như phủ tuyết */ }
    toonify(scene); return S;
  }
  let glLost = false; canvas.addEventListener?.('webglcontextlost', e => { glLost = true; e.preventDefault?.(); });
  const lost = () => glLost || renderer.getContext().isContextLost();   // card đồ họa mất ngữ cảnh vẽ: khung sẽ ra đen
  let curStory = null;
  function frame(story, t, onPass = null) {
    const i = Math.max(0, story.scenes.findIndex(s => t >= s.t0 && t < s.t1)); const sc = story.scenes[i] || story.scenes[0];
    curStory = story; if (i !== cur) { cur = i; build(sc); S.T = 0; if (!sceneEvents.has(i)) sceneEvents.set(i, [...(S.scene.userData.sounds || []), ...(S.sounds || [])].map(e => ({ ...e, t: +(sc.t0 + e.t).toFixed(3) })).filter(e => e.t >= sc.t0 && e.t < sc.t1)); }
    const lt = t - sc.t0, f = lt / Math.max(.01, sc.t1 - sc.t0), dt = 1 / (story.fps || 30);
    S.onStep && S.onStep(lt);   // dời vật trước, rồi máy quay mới bám theo (không trễ một khung, khung lẻ cũng đúng)
    let c = sc.cam && sc.cam.p0 ? sc.cam : null, k = ease(f);
    if (S.shots && S.shots.length) { c = S.shots.find(q => f >= q.a && f < q.b) || S.shots[S.shots.length - 1]; k = Math.min(1, Math.max(0, (f - c.a) / Math.max(1e-3, c.b - c.a))); }
    if (c) {
      // Chuyển động máy trong một cú máy kiểu phim giải thích: «reveal» kéo lùi nhanh lúc mở cú máy rồi trôi chậm; «orbit» lượn quanh chủ thể; còn lại trôi đều.
      const P0 = new THREE.Vector3(...c.p0), P1 = new THREE.Vector3(...c.p1), L0 = new THREE.Vector3(...c.l0), L1 = new THREE.Vector3(...c.l1), look = L0.clone().lerp(L1, k);
      let pos;
      if (c.move === 'reveal') { const start = P0.clone().lerp(L0, .42), q = Math.min(1, k / .22), eo = 1 - Math.pow(1 - q, 3); pos = k < .22 ? start.lerp(P0, eo) : P0.clone().lerp(P1, (k - .22) / .78); }
      else if (c.move === 'orbit') { const r = P0.clone().sub(L0), a = (k - .5) * (c.orbit || .55); pos = L0.clone().add(r.applyAxisAngle(new THREE.Vector3(0, 1, 0), a)); }
      else pos = P0.lerp(P1, k);
      cam.position.copy(pos); cam.lookAt(look); if (c.fov && cam.fov !== c.fov) { cam.fov = c.fov; cam.updateProjectionMatrix(); } if (c.posFn) cam.position.copy(c.posFn(k)); if (c.lookFn) cam.lookAt(c.lookFn(k)); }
    if (!S.props) { S.props = []; S.scene.traverse(o => { if (o.userData && typeof o.userData.tree === 'number') S.props.push(o); }); }
    for (const p of S.props) { const dx = p.position.x - cam.position.x, dz = p.position.z - cam.position.z; p.visible = dx * dx + dz * dz > ((p.userData.tree + 1.2) * p.scale.x) ** 2; }   // cây sát máy quay thì bỏ (không lọt vào trong cây)
    for (const g of S.scene.userData.blasts || []) if (g.visible && g.position.distanceTo(cam.position) < 9 * Math.max(.5, g.userData.big)) g.visible = false;
    for (const [g, r] of S.scene.userData.near || []) { const close = g.position.distanceTo(cam.position) < r; if (close && g.visible) { g.visible = false; g.userData.nearHid = true; } else if (!close && g.userData.nearHid) { g.visible = true; g.userData.nearHid = false; } }   // khói xả / xe sát ống kính thì bỏ, không che nửa khung   // khói nổ trùm lên máy quay thì bỏ
    // Người to sát ống kính bị mép khung cắt (chỉ còn cái đầu nhô lên từ mép dưới, hay nửa mặt ở mép bên) thì bỏ khỏi cú máy; nhân vật chính của cú máy luôn giữ.
    if (c) { const fnShot = !!c.posFn; cam.updateMatrixWorld(); const keep = new Set([...(c.focus || []), c.who].filter(Boolean)), pv = new THREE.Vector3();
      for (const g of S.scene.userData.figs || []) { if (g.userData.nearHid) continue; let cut = false;
        if (!fnShot && !keep.has(g)) { const hh = (g.userData.o && g.userData.o.h) || 1.9; pv.copy(g.position); pv.y += hh * .97; pv.project(cam); const hy = pv.y, hx = pv.x, front = pv.z < 1; pv.copy(g.position).project(cam);
          cut = front && hy - pv.y > .5 && ((pv.y < -1.02 && hy < .2) || Math.abs(hx) > (hy - pv.y > .8 ? .6 : .8)); }
        if (cut && g.visible) { g.visible = false; g.userData.cutHid = true; } else if (!cut && g.userData.cutHid) { g.visible = true; g.userData.cutHid = false; } }
      // Hai người đứng gần như thẳng hàng với máy quay: đầu người sau nhô lên trên đầu người trước. Bỏ người sau (hoặc người trước nếu người sau là nhân vật chính của cú máy).
      if (!fnShot) { const box = []; for (const g of S.scene.userData.figs || []) { if (!g.visible) continue; const hh = (g.userData.o && g.userData.o.h) || 1.9; pv.copy(g.position); pv.y += hh * .97; pv.project(cam); if (pv.z >= 1) continue; const hy = pv.y, hx = pv.x; pv.copy(g.position).project(cam); const ht = hy - pv.y; if (ht < .3) continue; box.push({ g, x: hx, top: hy, ht, w: ht * .64 * cam.aspect ** -1 * .9, d: cam.position.distanceTo(g.position) }); }
        box.sort((p, q) => p.d - q.d);
        for (let i = 0; i < box.length; i++) for (let j = i + 1; j < box.length; j++) { const A = box[i], B = box[j]; if (!A.g.visible || !B.g.visible) continue; const ov = Math.min(A.x + A.w / 2, B.x + B.w / 2) - Math.max(A.x - A.w / 2, B.x - B.w / 2);
          if (ov > .45 * Math.min(A.w, B.w) && B.top > A.top - A.ht * .45 && B.top < A.top + B.ht * .5) { const hideB = !keep.has(B.g) || keep.has(A.g), v = hideB ? B.g : A.g; if (hideB || !keep.has(A.g)) { v.visible = false; v.userData.cutHid = true; } } } }
      // cận một người mà xe chạy vào giữa máy quay và người đó thì bỏ xe khỏi cú máy đó
      const subj = (c.focus && c.focus[0]) || c.who; for (const g of S.scene.userData.gveh || []) { let cut = false;
        if (!fnShot && subj && /close|low|two|ots|group/.test(c.kind || '')) { const ds = cam.position.distanceTo(subj.position), was = g.visible; g.visible = true; const dv = (S._bx ||= new THREE.Box3()).setFromObject(g).distanceToPoint(cam.position); g.visible = was; pv.copy(g.position).project(cam); cut = dv < ds - .3 && Math.abs(pv.x) < 1.6 && pv.z < 1; }
        if (cut && g.visible) { g.visible = false; g.userData.cutHid = true; } else if (!cut && g.userData.cutHid) { g.visible = true; g.userData.cutHid = false; } } }
    { const sh = (S.scene.userData.flashes || []).map(t0 => lt - t0).filter(d => d >= 0 && d < .6); if (sh.length) { const a = .22 * (1 - Math.min(...sh) / .6); cam.position.x += Math.sin(lt * 71) * a; cam.position.y += Math.sin(lt * 53 + 1) * a * .7; } }   // rung máy quay khi nổ gần
    S.snow && S.snow.userData.step(dt, lt);
    S.scene.traverse(o => o.userData && o.userData.step && o !== S.snow && o.userData.step(lt, cam));
    // Nhìn xuyên (explain xray): mọi khối không phải người tạm thành kính xanh trong suốt, người vẫn rõ.
    const xr = (sc.explain || []).some(x => x.kind === 'xray' && f >= x.f0 && f < x.f1);
    if (xr !== !!S.xray) { S.xray = xr; let only = null; S.scene.traverse(o => { if (o.userData && o.userData.xray) (only ||= []).push(o); }); const under = o => { for (let q = o; q; q = q.parent) if (only.includes(q)) return true; return false; }; S.scene.traverse(o => { if (!o.isMesh || (o.parent && o.parent.userData && o.parent.userData.cv) || (only && !under(o))) return; if (xr) { o.userData.mat0 = o.material; o.material = XRAY; o.userData.ro0 = o.renderOrder; o.renderOrder = 1; } else if (o.userData.mat0) { o.material = o.userData.mat0; o.renderOrder = o.userData.ro0 || 0; } });
      // người ngồi trong xe vẽ sau lớp kính để rõ nét, không bị nhuộm xanh
      S.scene.traverse(o => { if (o.userData && o.userData.cv && o.userData.card) { const m = o.userData.card.material; if (xr && only) { m.transparent = true; o.userData.card.renderOrder = 2; } else { m.transparent = true; o.userData.card.renderOrder = 0; } m.needsUpdate = true; } }); }
    // Cận cảnh có hậu cảnh mờ: vẽ hai lượt (nền không có nhân vật chính → lớp 2D làm mờ; rồi chỉ nhân vật chính trên nền trong suốt).
    const focus = c && c.dof && onPass ? (c.focus || S.leads || []).filter(Boolean) : null;
    // có xe gần bằng hoặc gần hơn nhân vật chính trong khung thì vẽ một lượt rõ cả cảnh (không mờ hậu cảnh) để xe giữ nét viền
    if (focus && focus.length) { const fd = cam.position.distanceTo(focus[0].getWorldPosition(new THREE.Vector3())) + 5; if ((S.scene.userData.near || []).some(([g]) => !g.isSprite && g.visible && cam.position.distanceTo(g.position) < fd)) focus.length = 0; }
    if (focus && focus.length) {
      const inFg = o => { for (let q = o; q; q = q.parent) if (focus.includes(q)) return true; return false; }, hidden = [];
      S.scene.traverse(o => { if ((o.isMesh || o.isPoints) && inFg(o) && o.visible) { o.visible = false; hidden.push(o); } });
      toonify(S.scene); renderer.render(S.scene, cam); ink(S.scene, cam); onPass('bg', c.dof);
      for (const o of hidden) o.visible = true; hidden.length = 0;
      S.scene.traverse(o => { if ((o.isMesh || o.isPoints) && !inFg(o) && o.visible) { o.visible = false; hidden.push(o); } });
      const bg = S.scene.background; S.scene.background = null; renderer.setClearColor(0x000000, 0); renderer.render(S.scene, cam); ink(S.scene, cam); onPass('fg');
      S.scene.background = bg; for (const o of hidden) o.visible = true;
    } else { toonify(S.scene); renderer.render(S.scene, cam); ink(S.scene, cam); onPass && onPass('full'); }
    last = { sc, f, S, lt };
  }
  let last = null;
  return { frame, renderer, cam, current: () => last, events: () => sceneEvents, lost };
}

// Một khung hoàn chỉnh lên canvas 2D: cảnh 3D (có lượt nền mờ cho cận cảnh) rồi lớp hình giải thích.
export function composeFrame(st, story, t, ctx, W, H, glCanvas, explain = null) {
  st.frame(story, t, (kind, blur) => {
    if (kind === 'bg') { const px = Math.round((typeof blur === 'number' ? blur : 7) * H / 720), pad = px * 2; ctx.filter = `blur(${px}px)`; ctx.drawImage(glCanvas, -pad, -pad, W + pad * 2, H + pad * 2); ctx.filter = 'none'; }
    else ctx.drawImage(glCanvas, 0, 0, W, H);
  });
  const cur = st.current();
  // Chớp trắng ngắn khi bom / pháo nổ (như phim mẫu), mờ dần trong ~0,2 giây.
  if (cur) { const fl = (cur.S.scene.userData.flashes || []).map(t0 => cur.lt - t0).filter(d => d >= 0 && d < .16); if (fl.length) { ctx.fillStyle = `rgba(255,250,235,${(.32 * (1 - Math.min(...fl) / .16)).toFixed(3)})`; ctx.fillRect(0, 0, W, H); } }
  if (explain && cur) explain(ctx, W, H, cur.sc, cur.f, null, { kitA: cur.S.kitA, kitOf: cur.S.kitOf, era: story.era });
}
