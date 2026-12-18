// Tàu thuyền dựng bằng code: khu trục hạm, tàu tuần tra sông PBR, xuồng đổ bộ LCVP, thuyền sampan.
// Mũi hướng -Z, mực nước y=0. userData: { guns:[Object3D], turrets:[{yaw,tip}], update(t) }
import { flagCanvas } from './flags.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { put, box, cyl, ball, lathe, weather, fbm, ss } from './tank.js';

function ringsToGeo(rings) {
  const n = rings[0].length, pos = [], idx = [];
  for (const r of rings) for (const p of r) pos.push(p[0], p[1], p[2]);
  for (let i = 0; i < rings.length - 1; i++) for (let k = 0; k < n; k++) { const a = i * n + k, b = i * n + (k + 1) % n, c = a + n, d = b + n; idx.push(a, b, c, b, d, c); }
  for (const [ri, flip] of [[0, false], [rings.length - 1, true]]) { const r = rings[ri], cx = r.reduce((s, p) => s + p[0], 0) / n, cy = r.reduce((s, p) => s + p[1], 0) / n, cz = r.reduce((s, p) => s + p[2], 0) / n, ci = pos.length / 3; pos.push(cx, cy, cz); for (let k = 0; k < n; k++) { const a = ri * n + k, b = ri * n + (k + 1) % n; flip ? idx.push(ci, a, b) : idx.push(ci, b, a); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(pos.length / 3 * 2), 2)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
// thân tàu: mặt cắt {z, hw (nửa rộng), top, bot, pw}
function hull(secs, seg = 36) {
  return ringsToGeo(secs.map(s => { const r = [], pw = s.pw || 3, cy = (s.top + s.bot) / 2, ry = (s.top - s.bot) / 2; for (let k = 0; k < seg; k++) { const a = k / seg * 6.2832, c = Math.cos(a), sn = Math.sin(a); r.push([(s.cx || 0) + s.hw * Math.sign(c) * Math.pow(Math.abs(c), 2 / pw), cy + ry * Math.sign(sn) * Math.pow(Math.abs(sn), 2 / (sn < 0 ? 2.2 : pw)), s.z]); } return r; }));
}
const clean = x => { const q = x.index ? x.toNonIndexed() : x.clone(); for (const k of Object.keys(q.attributes)) if (!['position', 'normal', 'uv'].includes(k)) q.deleteAttribute(k); if (!q.attributes.uv) q.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(q.attributes.position.count * 2), 2)); return q; };
function paintShip(geos, { side, deck, below, wl = .3, rough = .65, metal = .15, noise = 1, ns = 1 }) {
  const g = mergeGeometries(geos.map(clean), false), p = g.attributes.position, nr = g.attributes.normal, col = new Float32Array(p.count * 3), S = new THREE.Color(side), D = new THREE.Color(deck), B = new THREE.Color(below), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) { const y = p.getY(i), ny = nr.getY(i); c.copy(S); const isDeck = ss(ny, .55, .85); if (isDeck > 0) c.lerp(D, isDeck); c.lerp(B, 1 - ss(y, wl - .25, wl + .15));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: rough, metalness: metal, side: THREE.DoubleSide }); weather(m, 6, 0, noise, ns);
  const mesh = new THREE.Mesh(g, m); mesh.castShadow = mesh.receiveShadow = true; return mesh;
}
const solid = (geos, hex, rough = .6, metal = .3, extra = {}) => { const m = new THREE.MeshStandardMaterial({ color: hex, roughness: rough, metalness: metal, side: THREE.DoubleSide, ...extra }); const mesh = new THREE.Mesh(mergeGeometries(geos.map(clean), false), m); mesh.castShadow = mesh.receiveShadow = true; return mesh; };

// cờ tàu vẽ canvas
function flagTex(n) {
  const W = 192, H = 128, cv = document.createElement('canvas'); cv.width = W; cv.height = H; const x = cv.getContext('2d');
  const star = (cx, cy, R, r, f) => { x.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r : R; x.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); } x.closePath(); x.fillStyle = f; x.fill(); };
  if (n === 'us') { for (let i = 0; i < 13; i++) { x.fillStyle = i % 2 ? '#e8e6de' : '#b22234'; x.fillRect(0, i * H / 13, W, H / 13 + 1); } x.fillStyle = '#3c3b6e'; x.fillRect(0, 0, W * .42, H * 7 / 13); x.fillStyle = '#eee'; for (let r = 0; r < 4; r++) for (let c = 0; c < 5; c++) { x.fillRect(10 + c * 14, 10 + r * 14, 4, 4); } }
  else if (n === 'jp') { x.fillStyle = '#f0eee6'; x.fillRect(0, 0, W, H); x.fillStyle = '#c1272d'; x.beginPath(); x.arc(W * .4, H / 2, H * .3, 0, 6.2832); x.fill(); for (let i = 0; i < 16; i++) { const a = i / 16 * 6.2832; x.beginPath(); x.moveTo(W * .4, H / 2); x.lineTo(W * .4 + Math.cos(a - .09) * H * .95, H / 2 + Math.sin(a - .09) * H * .95); x.lineTo(W * .4 + Math.cos(a + .09) * H * .95, H / 2 + Math.sin(a + .09) * H * .95); x.fill(); } }
  else if (n !== 'gb' && n !== 'vn' && n !== 'su' && flagCanvas(n)) { x.drawImage(flagCanvas(n), 0, 0, W, H); }   /* các nước còn lại (Đức: đen-trắng-đỏ có chữ thập sắt) dùng chung bộ cờ flags.js */
  else if (n === 'gb') { x.fillStyle = '#eee'; x.fillRect(0, 0, W, H); x.fillStyle = '#b42a26'; x.fillRect(0, 0, W * .46, H * .5); x.fillStyle = '#eee'; x.fillRect(W * .2, 0, W * .06, H * .5); x.fillRect(0, H * .22, W * .46, H * .06); x.fillStyle = '#b42a26'; x.fillRect(W * .215, 0, W * .03, H * .5); x.fillRect(0, H * .235, W * .46, H * .03); }
  else if (n === 'vn') { x.fillStyle = '#d4281d'; x.fillRect(0, 0, W, H); star(W / 2, H / 2, 40, 16, '#f6d12e'); }
  else if (n === 'su') { x.fillStyle = '#b8201c'; x.fillRect(0, 0, W, H); star(30, 28, 20, 8, '#f3d54a'); }
  else { x.fillStyle = '#e8c33a'; x.fillRect(0, 0, W, H); x.fillStyle = '#c82a22'; for (let i = 0; i < 3; i++) x.fillRect(0, H * (.22 + i * .26), W, H * .1); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function flag(parent, x, y, z, w, h, nation) {
  const g = new THREE.PlaneGeometry(w, h, 12, 4); g.translate(w / 2, 0, 0); const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ map: flagTex(nation), side: THREE.DoubleSide, roughness: .9 })); m.position.set(x, y, z); m.rotation.y = -Math.PI / 2; parent.add(m);
  const p0 = g.attributes.position.array.slice(); return t => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const u = p0[i * 3] / w; p.setZ(i, Math.sin(u * 7 - t * 7) * .1 * w * u); } p.needsUpdate = true; };
}
const NAVY = { us: { side: 0x6f787d, deck: 0x4d5558, below: 0x5e2a22 }, de: { side: 0x7d858a, deck: 0x58585a, below: 0x4a2a24 }, jp: { side: 0x4f5a5c, deck: 0x6a5a44, below: 0x4a2a24 }, gb: { side: 0x6e7a82, deck: 0x4f5558, below: 0x5a2a22 }, sv: { side: 0x5a6450, deck: 0x44463a, below: 0x4a3a30 } };

// ---------- khu trục hạm ----------
export function makeDestroyer({ nation = 'us', scale = 1 } = {}) {
  const C = NAVY[nation] || NAVY.us, root = new THREE.Group(), paint = [], dark = [], met = [], timber = [], turrets = [], guns = [], upd = [];
  paint.push(hull([{ z: -54, hw: .08, top: 8.2, bot: 3.0, pw: 2.2 }, { z: -51, hw: .7, top: 7.6, bot: .2, pw: 2.4 }, { z: -47, hw: 2.0, top: 6.9, bot: -2.0, pw: 2.5 }, { z: -41, hw: 3.8, top: 6.1, bot: -3.5 }, { z: -33, hw: 5.1, top: 5.2, bot: -4.3 }, { z: -20, hw: 5.9, top: 4.5, bot: -4.7 }, { z: -8, hw: 6.1, top: 4.3, bot: -4.8 }, { z: 22, hw: 6.1, top: 4.3, bot: -4.8 }, { z: 42, hw: 5.2, top: 4.3, bot: -3.8 }, { z: 52, hw: 4.6, top: 4.3, bot: -2.2 }]));
  // sàn trên + lầu chỉ huy + ống khói
  const deckY = 4.3; box(paint, 8.4, 2.4, 14, 0, deckY + 1.2, -22 + 8, 0, 0, 0); box(paint, 6.8, 2.2, 8.2, 0, deckY + 3.5, -17, 0, 0, 0); box(paint, 6.0, 2.0, 5.8, 0, deckY + 5.6, -16.5, 0, 0, 0);
  box(dark, 6.1, .7, .05, 0, deckY + 5.8, -19.45, 0, 0, 0); for (const s of [-1, 1]) box(dark, .05, .7, 4.8, s * 3.05, deckY + 5.8, -16.5, 0, 0, 0); for (const s of [-1, 1]) box(dark, .05, .55, 6.5, s * 3.45, deckY + 3.7, -17, 0, 0, 0);
  box(paint, 3.2, 1.6, 3.0, 0, deckY + 7.4, -16, 0, 0, 0); box(dark, 3.25, .5, .05, 0, deckY + 7.5, -17.55, 0, 0, 0);
  for (const z of [0, 14]) { put(paint, new THREE.CylinderGeometry(1.6, 1.9, 6.0, 24), 0, deckY + 4.2, z, 0, 0, 0, 1, 1, 1.35); cyl(dark, 1.62, 1.62, .5, 0, deckY + 7.4, z, 0, 0, 0, 24); box(paint, 3.4, 1.4, 4.4, 0, deckY + .7, z + 1, 0, 0, 0); }
  box(paint, 7.0, 2.0, 8.0, 0, deckY + 1.0, 8, 0, 0, 0);
  // cột + radar + dây
  cyl(met, .22, .3, 14, 0, deckY + 14, -14, 0, 0, 0, 10); box(met, 6, .18, .2, 0, deckY + 17, -14, 0, 0, 0); box(met, 4, .15, .15, 0, deckY + 13, -14, 0, 0, 0);
  box(dark, 3.6, 1.5, .25, 0, deckY + 20.2, -14, 0, 0, 0); cyl(met, .08, .08, 1.2, 0, deckY + 19, -14, 0, 0, 0, 6); cyl(met, .05, .05, 6, 0, deckY + 22.5, -14, 0, 0, 0, 5);
  for (const s of [-1, 1]) { cyl(met, .035, .035, 14.5, s * 3.2, deckY + 9.5, -12.5, 0, 0, s * .22 + 0, 4); }
  cyl(met, .15, .2, 11, 0, deckY + 12, 30, 0, 0, 0, 8); box(met, 3, .12, .12, 0, deckY + 14, 30, 0, 0, 0);
  // tháp pháo 5 inch: 2 trước, 2 sau (hai nòng, mộc đỡ, nâng hạ)
  const turret = (z, y, s) => { const yaw = new THREE.Group(); yaw.position.set(0, y, z); root.add(yaw); const sh = []; box(sh, 3.4, 1.7, 3.4, 0, 1.1, 0, 0, 0, 0); put(sh, new THREE.CylinderGeometry(1.7, 2.0, .8, 22), 0, .35, 0); box(sh, 2.8, 1.5, 2.8, 0, 1.9, -.5, -.18, 0, 0); yaw.add(solid(sh, C.side, .6, .2));
    const gun = new THREE.Group(); gun.position.set(0, 1.4, -1.5); yaw.add(gun); const gp = []; for (const sx of [-.55, .55]) { cyl(gp, .16, .14, 6.0, sx, 0, -3.2, Math.PI / 2, 0, 0, 12); cyl(gp, .21, .21, .4, sx, 0, -6.1, Math.PI / 2, 0, 0, 12); cyl(gp, .24, .24, 1.4, sx, 0, -.7, Math.PI / 2, 0, 0, 12); } gun.add(solid(gp, 0x4a4d4e, .5, .6));
    const tip = new THREE.Object3D(); tip.position.set(0, 0, -6.4); gun.add(tip); turrets.push({ yaw, gun, tip }); guns.push(tip); };
  turret(-35, 6.1, 1); turret(-26.5, 7.0, 1); const t3 = turret(34, 6.0, -1), t4 = turret(25, 6.1, -1); for (const T of turrets.slice(2)) T.yaw.rotation.y = Math.PI;
  // bệ phòng không Bofors/Oerlikon + ống phóng ngư lôi + thùng mìn sâu
  const aa = (x, y, z) => { cyl(dark, .8, .9, .5, x, y, z, 0, 0, 0, 14); for (const dx of [-.14, .14]) cyl(met, .05, .05, 2.2, x + dx, y + .8, z - 1.1, Math.PI / 2 - .3, 0, 0, 8); box(dark, .5, .5, .6, x, y + .5, z + .2, 0, 0, 0); };
  for (const [x, z] of [[-3.2, -21], [3.2, -21], [-3.5, -9], [3.5, -9], [-3.8, 20], [3.8, 20], [0, 40]]) aa(x, deckY + (z < 0 && z > -22 ? 2.6 : 0.4), z);
  for (let k = 0; k < 5; k++) { const a = k / 5 * 6.2832; cyl(met, .28, .28, 4.4, Math.cos(a) * .75, deckY + 1.6 + Math.sin(a) * .75, 5, Math.PI / 2, 0, 0, 12); }
  for (const s of [-1, 1]) for (let k = 0; k < 4; k++) put(dark, new THREE.CylinderGeometry(.3, .3, .6, 10), s * (2.0 + k * .0), deckY + .4, 44 + k * .0 + (k % 2) * .6 - 2 + k, 0, 0, 0);
  for (const s of [-1, 1]) { box(met, .06, 1.3, .06, s * 6.0, deckY + .65, 0, 0, 0, 0); } // trụ lan can
  // lan can và xuồng cứu sinh
  const rail = []; for (const s of [-1, 1]) { for (let z = -42; z <= 50; z += 1.8) cyl(rail, .025, .025, 1.0, s * (Math.min(6, 6.1 * Math.min(1, (z + 48) / 14)) - .12) * (z > 38 ? (52 - z) / 14 * .25 + .75 : 1), deckY + .5, z, 0, 0, 0, 4); cyl(rail, .018, .018, 92, s * 5.9, deckY + 1.0, 4, Math.PI / 2, 0, 0, 4); }
  for (const s of [-1, 1]) { put(paint, new THREE.CapsuleGeometry(.7, 5.0, 4, 12), s * 3.6, deckY + 3.4, 2.6, Math.PI / 2, 0, 0); }
  const pm = paintShip(paint, { ...C, wl: .3, ns: .12 }); root.add(pm); root.add(solid(dark, 0x1c1d1c, .7, .3)); root.add(solid(met, 0x555957, .55, .6)); root.add(solid(rail, 0x6a6d6a, .5, .5));
  // số hiệu thân + cờ
  { const cv = document.createElement('canvas'); cv.width = 256; cv.height = 96; const x = cv.getContext('2d'); x.fillStyle = '#eceae2'; x.font = 'bold 80px Arial'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(nation === 'jp' ? '17' : nation === 'de' ? 'Z6' : '445', 128, 52); const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
    for (const sd of [-1, 1]) { const pl = new THREE.Mesh(new THREE.PlaneGeometry(6.5, 2.4), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 })); pl.position.set(sd * 4.05, 2.4, -39); pl.rotation.set(0, sd * Math.PI / 2, 0); root.add(pl); } }
  const f1 = flag(root, 0, deckY + 14.2, 31.5, 5.0, 3.0, nation); const f2 = flag(root, 0, deckY + 4.0, 51.8, 2.4, 1.6, nation); upd.push(f1, f2);
  const sl = [{ p: [3.3, deckY + 4.6, -16], r: Math.PI, pose: 'stand' }, { p: [-3.3, deckY + 4.6, -15], r: Math.PI, pose: 'stand' }]; for (const [x, z, r] of [[3.6, -40, 3.14], [-3.2, -38, 3.0], [4.2, -6, 1.6], [-4.4, -2, 4.7], [3.8, 12, 1.5], [-3.9, 18, 4.6], [3.0, 30, 3.3], [-2.4, 28, 3.0], [2.5, 46, 0.2], [-2.2, 44, .4]]) sl.push({ p: [x, deckY, z], r, pose: (x * z) % 3 > 1 ? 'aim' : 'stand' });
  root.userData = { guns, turrets, nation, kind: 'destroyer', slots: sl, update(t) { upd.forEach(f => f(t)); } }; root.scale.setScalar(scale); return root;
}

// ---------- tàu tuần tra sông PBR ----------
export function makePatrolBoat({ nation = 'us', scale = 1 } = {}) {
  const root = new THREE.Group(), paint = [], dark = [], met = [], guns = [], upd = [], olive = nation === 'sv' ? 0x6b705a : 0x5a6548;
  paint.push(hull([{ z: -4.8, hw: .12, top: .9, bot: .1, pw: 2.4 }, { z: -3.9, hw: .8, top: 1.0, bot: -.25 }, { z: -2.0, hw: 1.55, top: 1.05, bot: -.45 }, { z: 1.0, hw: 1.7, top: 1.05, bot: -.5 }, { z: 3.6, hw: 1.6, top: 1.05, bot: -.45 }, { z: 4.6, hw: 1.5, top: 1.05, bot: -.4 }], 28));
  for (const s of [-1, 1]) { box(paint, .12, .55, 7.4, s * 1.66, 1.3, .5, 0, 0, 0); box(paint, .12, .5, 2.2, s * 1.2, 1.28, -3.5, 0, s * .42, 0); } box(paint, 3.2, .5, .12, 0, 1.3, 4.5, 0, 0, 0); box(paint, 1.6, .22, 2.0, 0, 1.12, -3.0, -.06, 0, 0);
  box(paint, 2.4, 1.0, 2.3, 0, 1.55, .8, 0, 0, 0); box(dark, 2.45, .35, .04, 0, 1.75, -.38, 0, 0, 0); for (const s of [-1, 1]) box(dark, .04, .35, 1.6, s * 1.22, 1.75, .9, 0, 0, 0);
  box(paint, 2.6, .08, 2.5, 0, 2.08, .8, 0, 0, 0); cyl(met, .04, .04, 2.0, .8, 3.0, 1.6, 0, 0, 0, 6); box(dark, 1.0, .5, .08, .8, 3.9, 1.6, 0, 0, 0); cyl(met, .02, .02, 2.5, -.8, 3.2, 1.6, 0, 0, 0, 5);
  // tháp súng trước: ụ + 2 nòng .50, súng sau, M60 hai bên
  put(paint, new THREE.CylinderGeometry(.7, .8, .5, 18), 0, 1.4, -2.3); put(paint, new THREE.SphereGeometry(.6, 16, 10, 0, 6.2832, 0, Math.PI / 2), 0, 1.45, -2.3, 0, 0, 0, 1, 1, 1);
  const fg = new THREE.Group(); fg.position.set(0, 1.85, -2.3); root.add(fg); const gp = []; for (const sx of [-.12, .12]) cyl(gp, .035, .03, 1.4, sx, 0, -.9, Math.PI / 2, 0, 0, 8); cyl(gp, .12, .12, .5, 0, 0, -.1, Math.PI / 2, 0, 0, 10); fg.add(solid(gp, 0x222322, .5, .6)); const t1 = new THREE.Object3D(); t1.position.set(0, 0, -1.65); fg.add(t1); guns.push(t1);
  cyl(dark, .03, .03, 1.1, 0, 1.35, 4.3, Math.PI / 2 + .1, 0, 0, 8); box(dark, .2, .4, .3, 0, 1.15, 4.3, 0, 0, 0); { const t = new THREE.Object3D(); t.position.set(0, 1.35, 3.7); root.add(t); guns.push(t); }
  for (const s of [-1, 1]) { cyl(dark, .025, .025, .9, s * 1.45, 1.35, 1.8, Math.PI / 2, 0, 0, 6); const t = new THREE.Object3D(); t.position.set(s * 1.45, 1.35, 1.3); root.add(t); guns.push(t); }
  // ống xả nước + lan can + dây an toàn
  for (const s of [-1, 1]) for (let z = -3; z <= 4; z += 1.4) cyl(met, .018, .018, .7, s * 1.6, 1.4, z, 0, 0, 0, 4); for (const s of [-1, 1]) cyl(met, .012, .012, 8, s * 1.6, 1.75, .5, Math.PI / 2, 0, 0, 4);
  const pm = paintShip(paint, { side: olive, deck: 0x4c5342, below: 0x3a3a34, wl: .15, rough: .55, metal: .05 }); root.add(pm); root.add(solid(dark, 0x1c1d1a, .6, .4)); root.add(solid(met, 0x66685f, .5, .6));
  upd.push(flag(root, 0, 2.2, 4.3, 1.1, .7, nation));
  root.userData = { guns, nation, kind: 'patrol_boat', slots: [{ p: [0, 1.05, -2.0], r: Math.PI, pose: 'aim' }, { p: [0, 1.05, 4.0], r: 0, pose: 'aim' }, { p: [.1, 2.08, .9], r: Math.PI, pose: 'stand' }, { p: [-1.25, 1.05, 2.9], r: Math.PI * .5, pose: 'kneel' }], update(t) { upd.forEach(f => f(t)); } }; root.scale.setScalar(scale); return root;
}

// ---------- xuồng đổ bộ LCVP ----------
export function makeLandingCraft({ nation = 'us', scale = 1 } = {}) {
  const root = new THREE.Group(), paint = [], dark = [], met = [], guns = [], upd = [], col = 0x59614a;
  paint.push(hull([{ z: -6.0, hw: 1.15, top: .9, bot: -.1, pw: 6 }, { z: -5.5, hw: 1.5, top: 1.0, bot: -.5, pw: 6 }, { z: -3.5, hw: 1.6, top: 1.0, bot: -.7, pw: 5 }, { z: 3.0, hw: 1.6, top: 1.0, bot: -.7, pw: 5 }, { z: 5.2, hw: 1.5, top: 1.0, bot: -.5, pw: 5 }], 24));
  for (const s of [-1, 1]) { box(paint, .14, .95, 9.3, s * 1.55, 1.45, -.2, 0, 0, 0); box(paint, .14, .95, 2.0, s * 1.35, 1.45, -5.5, 0, s * .35, 0); }
  box(paint, 3.2, .95, .14, 0, 1.45, 4.4, 0, 0, 0); box(dark, 2.8, .04, 8.4, 0, 1.02, -.9, 0, 0, 0);
  box(paint, 2.5, .1, 1.9, 0, 1.55, -6.7, .75, 0, 0); box(dark, 2.6, .05, .06, 0, 2.35, -7.3, 0, 0, 0);
  box(paint, 1.2, 1.4, 1.1, 1.0, 1.7, 4.1, 0, 0, 0); box(dark, 1.24, .35, .04, 1.0, 2.1, 3.55, 0, 0, 0); cyl(met, .03, .03, 1.2, .8, 3.2, 4.1, 0, 0, 0, 5);
  for (const s of [-1, 1]) { cyl(dark, .5, .55, .4, s * 1.45, 2.0, 2.9, 0, 0, 0, 12); cyl(met, .028, .028, 1.1, s * 1.45, 2.4, 2.3, Math.PI / 2 - .1, 0, 0, 6); const t = new THREE.Object3D(); t.position.set(s * 1.45, 2.4, 1.75); root.add(t); guns.push(t); }
  const pm = paintShip(paint, { side: col, deck: 0x4a5040, below: 0x3a3a34, wl: .15, rough: .6, metal: .05, ns: .5 }); root.add(pm); root.add(solid(dark, 0x1d1e1b, .7, .3)); root.add(solid(met, 0x66685f, .5, .6));
  upd.push(flag(root, 1.0, 3.4, 4.1, 1.1, .7, nation)); const slots = []; for (let i = 0; i < 12; i++) slots.push({ p: [((i % 3) - 1) * .85, 1.02, -4.2 + (i / 3 | 0) * 1.15], r: Math.PI + ((i * 7) % 5 - 2) * .06, pose: i % 4 === 3 ? 'aim' : 'stand' }); slots.push({ p: [1.0, 1.02, 3.6], r: Math.PI, pose: 'stand' });
  root.userData = { guns, nation, kind: 'landing_craft', slots, update(t) { upd.forEach(f => f(t)); } }; root.scale.setScalar(scale); return root;
}

// ---------- thuyền sampan ----------
// xuồng công binh vải bạt (qua sông thời Thế chiến 2): thành thấp, lính QUỲ hai bên và cùng nhịp mái chèo; slots pose «paddle»
export function makeAssaultBoat({ scale = 1 } = {}) {
  const root = new THREE.Group(), paint = [];
  paint.push(hull([{ z: -2.9, hw: .12, top: .72, bot: .15, pw: 2.2 }, { z: -2.3, hw: .55, top: .6, bot: -.15 }, { z: -1.0, hw: .78, top: .55, bot: -.26 }, { z: 1.2, hw: .8, top: .55, bot: -.26 }, { z: 2.6, hw: .74, top: .57, bot: -.22 }, { z: 2.85, hw: .7, top: .6, bot: -.15, pw: 6 }], 22));
  root.add(paintShip(paint, { side: 0x6a6c4a, deck: 0x34372a, below: 0x2a2c22, wl: .05, rough: .9, metal: 0, noise: 1.4 }));
  const rim = []; for (const sx of [-1, 1]) { const g = new THREE.BoxGeometry(.08, .1, 4.9); g.translate(sx * .77, .58, .1); rim.push(g); } root.add(solid(rim, 0x8a8560, .85, 0));
  const seats = [], paddles = [];
  for (const z of [-1.6, -.35, .9, 2.0]) for (const sx of [-1, 1]) {
    if (z === 2.0 && sx === -1) continue;   /* người lái ở đuôi, một bên */
    seats.push({ p: [sx * .4, .34, z], r: Math.PI, pose: 'paddle' });
    const pv = new THREE.Group(); pv.position.set(sx * .86, .95, z - .1); pv.rotation.z = sx * .32; root.add(pv);
    const sh = solid([new THREE.CylinderGeometry(.022, .022, 1.55, 6)], 0x6b5435, .85, 0); sh.position.y = -.72; pv.add(sh);
    const bl = solid([new THREE.BoxGeometry(.02, .5, .17)], 0x5c472c, .85, 0); bl.position.y = -1.42; pv.add(bl);
    paddles.push(pv);
  }
  root.userData = { guns: [], kind: 'assault_boat', slots: seats, update(t) { const a = Math.sin(t * 2.3); for (const pv of paddles) pv.rotation.x = a * .55 - .1; } };
  root.scale.setScalar(scale); return root;
}
export function makeSampan({ scale = 1, plain = false } = {}) {   /* plain: thuyền gỗ chèo tay ở châu Âu, không mui tre, người chèo là lính (không nón lá) */
  const root = new THREE.Group(), paint = [], wood = 0x5b4128;
  paint.push(hull([{ z: -3.2, hw: .06, top: .75, bot: .2, pw: 2.2 }, { z: -2.4, hw: .35, top: .5, bot: -.1 }, { z: -.8, hw: .65, top: .42, bot: -.3 }, { z: 1.0, hw: .68, top: .4, bot: -.32 }, { z: 2.4, hw: .45, top: .46, bot: -.2 }, { z: 3.2, hw: .08, top: .8, bot: .2, pw: 2.2 }], 22));
  const pm = paintShip(paint, { side: wood, deck: 0x3a2a1a, below: 0x2a2018, wl: .1, rough: .85, metal: 0, noise: 1.2 }); root.add(pm);
  // mui cong bằng tre đan
  const ribs = [], mat = []; for (let k = 0; k < 20; k++) { const z = -.4 + k * .125; put(ribs, new THREE.TorusGeometry(.62, .018, 5, 16, Math.PI), 0, .42, z, 0, 0, 0, 1, .9, 1); } for (let a = 0; a < 12; a++) { const th = Math.PI * (.04 + a * .084); cyl(ribs, .014, .014, 2.4, Math.cos(th) * .62, .42 + Math.sin(th) * .56, .7, Math.PI / 2, 0, 0, 5); }
  if (!plain) root.add(solid(ribs, 0x9a8450, .9, 0));   // người chèo thuyền đội nón lá (nhân vật có xương, gắn bởi engine), mái chèo
  const oar = new THREE.Group(); oar.position.set(.5, .5, 2.7); oar.rotation.set(.6, 0, -.25); root.add(oar); oar.add(solid([new THREE.CylinderGeometry(.025, .02, 3.0, 6)], 0x6a5030, .9, 0)); const bl = solid([new THREE.BoxGeometry(.18, .6, .02)], 0x6a5030, .9, 0); bl.position.y = -1.4; oar.add(bl);
  root.userData = { guns: [], kind: 'sampan', slots: plain ? [{ p: [0, .36, 1.9], r: Math.PI, pose: 'stand' }, { p: [0, .3, -.6], r: Math.PI, pose: 'sit' }] : [{ p: [0, .36, 2.0], r: Math.PI, pose: 'stand', hat: 'nonla', civ: true }], update(t) { oar.rotation.x = .6 + Math.sin(t * 1.8) * .12; } }; root.scale.setScalar(scale); return root;
}

// ---------- chiến thuyền chèo (galley / trireme) thời cổ ----------
// Thân gỗ dài ~38 m rộng ~5 m, mũi húc đồng, hai hàng mái chèo mỗi bên, khiên tròn dọc mạn, cột buồm cuốn buồm, lái cong cao.
// userData.tick(dt, rate): rate 0 = mái chèo xếp lên, 1 = chèo hết sức. slots: chỗ đứng cho lính trên boong (mũi hướng -Z, mực nước y=0).
export function makeGalley({ nation = 'x', side = 0, scale = 1, oars = 14, sail = false } = {}) {
  const PAL = [{ hull: 0x6a4a2c, trim: 0x8e2f25, shield: 0x8e2f25, sailC: 0xe8dcc0 }, { hull: 0x4a3a2a, trim: 0x2f3f7a, shield: 0x2f3f7a, sailC: 0xd8cfb0 }][side === 1 ? 1 : 0];
  const root = new THREE.Group(), paint = [], dark = [], wood = [], bronze = [], shA = [], shB = [], bosses = [];
  const secs = [{ z: -18.6, hw: .06, top: 1.0, bot: .25, pw: 2.2 }, { z: -17.4, hw: .55, top: 1.15, bot: -.1 }, { z: -14, hw: 1.5, top: 1.3, bot: -.6 }, { z: -8, hw: 2.1, top: 1.4, bot: -.85 }, { z: 0, hw: 2.45, top: 1.4, bot: -.95 }, { z: 8, hw: 2.15, top: 1.45, bot: -.8 }, { z: 13, hw: 1.5, top: 1.9, bot: -.45 }, { z: 16.2, hw: .85, top: 2.9, bot: -.1 }, { z: 17.4, hw: .3, top: 3.9, bot: .6, pw: 2.2 }];
  const hwAt = z => { for (let i = 0; i + 1 < secs.length; i++) if (z <= secs[i + 1].z) { const a = secs[i], b = secs[i + 1], t = (z - a.z) / (b.z - a.z); return a.hw + (b.hw - a.hw) * t; } return secs[secs.length - 1].hw; };
  paint.push(hull(secs, 30));
  // mũi húc đồng + sống mũi, mắt vẽ hai bên, bệ lái cong
  put(bronze, new THREE.ConeGeometry(.36, 2.7, 10), 0, .05, -19.2, -Math.PI / 2, 0, 0); put(bronze, new THREE.ConeGeometry(.3, 1.6, 8), 0, .55, -19.0, -Math.PI / 2, 0, 0); box(wood, .28, .35, 2.4, 0, -.05, -17.6, 0, 0, 0);
  for (const s of [-1, 1]) { put(shA, new THREE.SphereGeometry(.22, 10, 8), s * .62, 1.0, -16.6); put(dark, new THREE.SphereGeometry(.1, 8, 6), s * .78, 1.02, -16.62); }
  box(wood, .3, 2.8, .5, 0, 3.1, 16.9, -.35, 0, 0); put(wood, new THREE.SphereGeometry(.28, 10, 8), 0, 4.6, 17.4); box(wood, .14, 2.0, .14, 0, 3.3, 17.8, -.9, 0, 0);
  // lan can, sàn đi giữa, băng chèo
  for (const s of [-1, 1]) { for (let z = -12; z <= 11; z += 1.6) box(wood, .08, .55, .08, s * (hwAt(z) - .08), 1.7, z, 0, 0, 0); for (let z = -12; z < 11; z += 1.6) { const a = hwAt(z), b = hwAt(z + 1.6); box(wood, .07, .07, 1.65, s * ((a + b) / 2 - .08), 1.95, z + .8, 0, s * Math.atan2(b - a, 1.6) * -1, 0); } }
  box(wood, 1.4, .07, 24, 0, 1.46, -1, 0, 0, 0); for (let z = -11; z <= 10; z += 2.2) box(wood, 4.0, .08, .35, 0, 1.4, z, 0, 0, 0);
  // khiên tròn treo dọc mạn, xen hai màu
  let n = 0; for (const s of [-1, 1]) for (let z = -13; z <= 12; z += 1.35, n++) { const g = new THREE.CylinderGeometry(.46, .46, .06, 18); const arr = n % 2 ? shA : shB; put(arr, g, s * (hwAt(z) + .09), 1.5, z, 0, 0, Math.PI / 2); put(bosses, new THREE.SphereGeometry(.12, 8, 6), s * (hwAt(z) + .15), 1.5, z); }
  // cột buồm, vòm cuốn buồm
  cyl(wood, .16, .2, 9.6, 0, 6.2, -2.5, 0, 0, 0, 10); cyl(wood, .09, .09, 8.6, 0, 10.2, -2.5, 0, 0, Math.PI / 2, 8);
  const sailG = [];
  if (sail) { box(sailG, 7.8, 5.0, .05, 0, 7.5, -2.5, 0, 0, 0); } else cyl(sailG, .32, .32, 7.8, 0, 9.7, -2.5, 0, 0, Math.PI / 2, 12);
  root.add(paintShip(paint, { side: PAL.hull, deck: 0x8a6a42, below: 0x2e2218, wl: .1, rough: .85, metal: 0, noise: 1.3, ns: .8 }));
  root.add(solid(wood, 0x7a5a38, .85, 0)); root.add(solid(dark, 0x1c1a18, .8, .1)); root.add(solid(bronze, 0x9a7a3a, .45, .75)); root.add(solid(shA, PAL.shield, .75, .05)); root.add(solid(shB, 0xc9a45a, .6, .25)); root.add(solid(bosses, 0xb88a3a, .4, .8)); root.add(solid(sailG, PAL.sailC, .95, 0));
  // dải màu ở mép thân
  { const tr = []; for (const s of [-1, 1]) for (let z = -13; z < 12; z += 1) { const a = hwAt(z), b = hwAt(z + 1); box(tr, .1, .22, 1.05, s * ((a + b) / 2 + .02), 1.18, z + .5, 0, s * -Math.atan2(b - a, 1), 0); } root.add(solid(tr, PAL.trim, .8, 0)); }
  // mái chèo: gốc xoay ở mạn thuyền, chia hai nhóm theo mạn, vung theo nhịp chung
  const pivots = [];
  for (const s of [-1, 1]) for (let i = 0; i < oars; i++) {
    const z = -11 + i * (19 / (oars - 1)), pv = new THREE.Group(); pv.position.set(s * (hwAt(z) + .02), 1.1, z); pv.rotation.order = 'YZX'; const g = new THREE.Group(); g.rotation.y = s < 0 ? Math.PI : 0; g.add(pv); root.add(g); g.position.copy(pv.position); pv.position.set(0, 0, 0);
    const parts = []; cyl(parts, .045, .035, 5.0, 1.5, 0, 0, 0, 0, Math.PI / 2, 8); box(parts, 1.0, .05, .22, 3.8, 0, 0, 0, 0, 0); box(parts, .5, .22, .22, -.8, 0, 0, 0, 0, 0);
    pv.add(solid(parts, 0x8a6a42, .8, 0)); pivots.push({ pv, ph: (i * .0) + (s < 0 ? 0 : 0), s });
  }
  const flagU = flag(root, 0, 4.9, 17.7, 2.2, 1.4, nation);
  const slots = []; const zs = [-11, -8, -5, -2, 1, 4, 7, 10]; zs.forEach((z, i) => { const sd = i % 2 ? 1 : -1; slots.push({ p: [sd * 1.15, 1.46, z + (i % 4) * .15], r: sd * Math.PI / 2 + (i % 3 - 1) * .12, pose: 'stand' }); });
  slots.push({ p: [0, 2.7, 15.2], r: Math.PI, pose: 'stand' }, { p: [0, 1.46, -13.2], r: Math.PI, pose: 'stand' });
  const ud = { guns: [], kind: 'galley', nation, slots, half: 18.6, depth: 1.0, amp: 0, ph: 0, update(t) { flagU(t); },
    tick(dt, rate) { this.amp += (rate - this.amp) * Math.min(1, dt * 2.2); this.ph += dt * (1.6 + 1.6 * this.amp); const sw = Math.sin(this.ph), up = Math.max(0, Math.cos(this.ph));
      for (const o of pivots) { o.pv.rotation.y = this.amp * .42 * sw; o.pv.rotation.z = -.12 - this.amp * .42 + this.amp * .32 * up; } } };
  ud.tick(1, 0); root.userData = ud; root.scale.setScalar(scale); return root;
}
