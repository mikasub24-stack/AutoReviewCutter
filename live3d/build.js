// Bộ dựng theo tham số: kịch bản nói gì thì Live3D tự dựng cái đó bằng code, không cần mẫu có sẵn.
// Mỗi hàm trả về THREE.Group, gốc tọa độ ở giữa, trục z là chiều dài (qua sông), y = 0 là mặt đất bờ sông.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const rngOf = s => { let a = (s * 2654435761) >>> 0 || 1; return () => { a ^= a << 13; a >>>= 0; a ^= a >> 17; a ^= a << 5; a >>>= 0; return a / 4294967296; }; };

/* hộp có UV theo mét: vân gạch / đá không bị kéo giãn theo kích thước */
function boxM(w, h, d, uvScale = 2.4) {
  const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv, n = g.attributes.normal;
  for (let i = 0; i < uv.count; i++) { const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)); const su = ax > .5 ? d : w, sv = ay > .5 ? d : h; uv.setXY(i, uv.getX(i) * su / uvScale, uv.getY(i) * sv / uvScale); }
  return g;
}

/* vật liệu: tex(name) trả về bộ ảnh PBR (diff/nor/rough) nếu có, không có thì dùng màu trơn */
const MATS = new Map();   /* vật liệu dùng chung giữa các vật cùng cảnh: gộp được thành ít lưới */
export function buildMats(tex = null) { if (MATS.has(tex)) return MATS.get(tex); const out = buildMats0(tex); MATS.set(tex, out); out._c = new Map(); out.get = (k, f) => { if (!out._c.has(k)) out._c.set(k, f()); return out._c.get(k); }; return out; }
function buildMats0(tex) {
  const pbr = (name, color, fb) => { const T = tex && tex(name); if (!T || !T.diff) return new THREE.MeshStandardMaterial({ color: fb, roughness: .95 }); return new THREE.MeshStandardMaterial({ map: T.diff, normalMap: T.nor, roughnessMap: T.rough, roughness: 1, color, normalScale: new THREE.Vector2(1.2, 1.2) }); };
  return {
    stone: pbr('stone_wall_03', 0xd2cabe, 0x8a8478), brick: (m => { if (m.map) m.color.setRGB(.66, .84, 1.04); return m; })(pbr('castle_brick_broken_06', 0xb2a89f, 0x7a5646))   /* gạch cũ phong hóa: bớt đỏ cam */, rock: pbr('rock_boulder_cracked', 0xc8c0b4, 0x6f6a62),
    earth: pbr('dry_ground_01', 0xc8bca8, 0x7a6a52),
    steel: new THREE.MeshStandardMaterial({ color: 0x3f4640, roughness: .6, metalness: .55 }), rust: new THREE.MeshStandardMaterial({ color: 0x5a4636, roughness: .8, metalness: .35 }),
    wood: new THREE.MeshStandardMaterial({ color: 0x6e5539, roughness: .9 }), woodD: new THREE.MeshStandardMaterial({ color: 0x4a3825, roughness: .95 }),
    deck: new THREE.MeshStandardMaterial({ color: 0x5d564c, roughness: .92 }), dark: new THREE.MeshStandardMaterial({ color: 0x1e2120, roughness: .7, metalness: .3 }),
    canvas: new THREE.MeshStandardMaterial({ color: 0x4f5538, roughness: .9 }),
  };
}


/* gộp các khối cùng vật liệu thành một lưới: làng hàng trăm khối vẫn vẽ nhanh */
export function bake(g) {
  g.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(g.matrixWorld).invert(), by = new Map();
  g.traverse(q => { if (!q.isMesh || Array.isArray(q.material)) return; let geo = q.geometry.index ? q.geometry.toNonIndexed() : q.geometry.clone(); for (const k of Object.keys(geo.attributes)) if (!/^(position|normal|uv)$/.test(k)) geo.deleteAttribute(k); if (!geo.attributes.uv) geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count * 2), 2)); if (!geo.attributes.normal) geo.computeVertexNormals(); geo.morphAttributes = {};
    geo.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, q.matrixWorld)); const k = q.material.uuid; if (!by.has(k)) by.set(k, { m: q.material, list: [] }); by.get(k).list.push(geo); });
  const out = new THREE.Group(); for (const { m, list } of by.values()) { const mg = mergeGeometries(list, false); if (!mg) continue; const o = new THREE.Mesh(mg, m); o.castShadow = o.receiveShadow = true; out.add(o); }
  out.userData = g.userData; out.position.copy(g.position); out.rotation.copy(g.rotation); out.scale.copy(g.scale); return out;
}

const put = (g, geo, m, x, y, z, rx = 0, ry = 0, rz = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.rotation.set(rx, ry, rz); o.castShadow = o.receiveShadow = true; g.add(o); return o; };
/* thanh nối hai điểm (dầm, thanh chéo giàn thép) */
const beam = (g, m, a, b, s = .22, t = s) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), L = A.distanceTo(B); const o = new THREE.Mesh(new THREE.BoxGeometry(s, t, L), m); o.position.copy(A).add(B).multiplyScalar(.5); o.lookAt(B); o.castShadow = o.receiveShadow = true; g.add(o); return o; };

/* dốc đất dẫn từ mặt bờ lên mặt cầu */
function ramp(g, M, z0, dir, len, h, w) { if (h < .15) return; const geo = new THREE.BoxGeometry(w + 2, 1, len, 4, 1, 6), p = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) { const v = (p.getZ(i) + len / 2) / len, top = p.getY(i) > 0; const k = dir > 0 ? v : 1 - v; /* k = 1 sát cầu */ const y = top ? h * Math.pow(k, .9) : -1; p.setY(i, y); if (top) p.setX(i, p.getX(i) * (1 - .25 * (1 - k))); }
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (w + 2) / 3, uv.getY(i) * len / 3); geo.computeVertexNormals(); const o = new THREE.Mesh(geo, M.earth); o.position.set(0, 0, z0 + dir * len / 2 * -1); o.castShadow = o.receiveShadow = true; g.add(o); }

/**
 * Cầu qua sông.
 * type: 'steel' (giàn thép), 'stone' (vòm đá), 'wood' (cầu gỗ trên cọc), 'pontoon' (cầu phao)
 * span: khoảng cách giữa hai bờ (m); width: bề rộng mặt cầu; waterY, bedY: mặt nước và đáy sông
 * broken: true thì nhịp giữa sập xuống sông (cầu bị phá)
 */
export function makeBridge({ type = 'steel', span = 24, width = 5.5, waterY = -.3, bedY = -3.4, broken = false, seed = 3, tex = null } = {}) {
  const M = buildMats(tex), g = new THREE.Group(), R = rngOf(seed), L = span + 6, hw = width / 2;   /* mỗi đầu gối lên bờ 3 m */
  const deckH = type === 'stone' ? 2.6 : type === 'steel' ? 1.3 : type === 'wood' ? 1.1 : waterY + .5;
  const gap = broken ? [-L * .14, L * .14] : null, inGap = z => gap && z > gap[0] && z < gap[1];
  const deckSeg = (z0, z1, m = M.deck, th = .35) => { const segs = gap ? [[z0, Math.min(z1, gap[0])], [Math.max(z0, gap[1]), z1]].filter(([a, b]) => b - a > .2) : [[z0, z1]]; for (const [a, b] of segs) put(g, boxM(width, th, b - a), m, 0, deckH - th / 2, (a + b) / 2); };
  if (type !== 'pontoon') { ramp(g, M, -L / 2, 1, 6, deckH, width); ramp(g, M, L / 2, -1, 6, deckH, width); }

  if (type === 'steel') {   // giàn thép kiểu Warren, hai bên mặt cầu, trụ đá giữa sông
    const nP = Math.max(1, Math.round(span / 22)), bays = Math.max(6, Math.round(L / 4)), H = 4.2, bz = L / bays;
    deckSeg(-L / 2, L / 2, M.deck, .3);
    for (const sx of [-hw - .1, hw + .1]) {
      for (let i = 0; i < bays; i++) { const z0 = -L / 2 + i * bz, z1 = z0 + bz; if (inGap(z0 + bz / 2)) continue; const yTop = deckH + H * (1 - Math.pow((z0 + bz / 2) / (L / 2), 2) * .25);
        beam(g, M.steel, [sx, deckH, z0], [sx, deckH, z1], .3, .45); beam(g, M.steel, [sx, yTop, z0], [sx, yTop, z1], .32, .32);
        beam(g, M.steel, [sx, deckH, z0], [sx, yTop, z0], .2, .2); beam(g, M.rust, i % 2 ? [sx, deckH, z0] : [sx, yTop, z0], i % 2 ? [sx, yTop, z1] : [sx, deckH, z1], .16, .16);
        if (i % 2 === 0) beam(g, M.steel, [-hw - .1, yTop, z0 + bz / 2], [hw + .1, yTop, z0 + bz / 2], .16, .16); }
    }
    for (let k = 1; k <= nP; k++) { const z = -span / 2 + span * k / (nP + 1); if (inGap(z)) continue; put(g, boxM(width + 1.2, deckH - bedY, 2.2), M.stone, 0, (deckH + bedY) / 2 - .2, z); put(g, new THREE.CylinderGeometry(1.1, 1.1, deckH - bedY, 14, 1, false, 0, Math.PI), M.stone, 0, (deckH + bedY) / 2 - .2, z, 0, Math.PI / 2, 0); }
  } else if (type === 'stone') {   // vòm đá: nhiều nhịp, tường lan can, trụ có mũi rẽ nước
    const nA = Math.max(2, Math.round(span / 8)), aw = span / nA, pier = 1.4, rise = deckH - waterY - .6;
    for (let k = 0; k < nA; k++) { const zc = -span / 2 + aw * (k + .5); if (inGap(zc)) continue; const r = (aw - pier) / 2, sh = new THREE.Shape();
      sh.moveTo(-aw / 2, bedY); sh.lineTo(aw / 2, bedY); sh.lineTo(aw / 2, deckH); sh.lineTo(-aw / 2, deckH); sh.lineTo(-aw / 2, bedY);
      const hole = new THREE.Path(), yb = deckH - .8 - Math.min(r, rise); hole.moveTo(-r, bedY - .01); hole.lineTo(-r, yb); hole.absarc(0, yb, r, Math.PI, 0, true); hole.lineTo(r, bedY - .01); hole.lineTo(-r, bedY - .01); sh.holes.push(hole);
      const geo = new THREE.ExtrudeGeometry(sh, { depth: width, bevelEnabled: false }), uv = geo.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2.4, uv.getY(i) / 2.4); geo.translate(0, 0, -width / 2);
      put(g, geo, M.stone, 0, 0, zc, 0, Math.PI / 2, 0); }
    for (let k = 1; k < nA; k++) { const z = -span / 2 + aw * k; if (inGap(z)) continue; for (const s of [-1, 1]) put(g, new THREE.ConeGeometry(pier * .72, deckH - bedY - .9, 4, 1), M.stone, s * (hw + .5), (deckH + bedY - .9) / 2, z, 0, Math.PI / 4, 0); }
    deckSeg(-L / 2, L / 2, M.earth, .25);
    for (const sx of [-hw + .2, hw - .2]) { for (const [a, b] of (gap ? [[-L / 2, gap[0]], [gap[1], L / 2]] : [[-L / 2, L / 2]])) put(g, boxM(.4, .9, b - a), M.stone, sx, deckH + .45, (a + b) / 2); }
  } else if (type === 'wood') {   // cầu gỗ: hàng cọc, xà ngang, ván lát, lan can
    const step = 3.2, n = Math.ceil(L / step);
    for (let i = 0; i <= n; i++) { const z = -L / 2 + i * step; if (inGap(z)) continue; const bot = Math.abs(z) < span / 2 ? bedY : -1;
      for (const sx of [-hw + .3, hw - .3]) put(g, new THREE.CylinderGeometry(.16, .19, deckH - bot, 8), M.woodD, sx + (R() - .5) * .08, (deckH + bot) / 2 - .15, z, 0, 0, (R() - .5) * .04);
      beam(g, M.woodD, [-hw, deckH - .3, z], [hw, deckH - .3, z], .2, .25);
      if (i < n && !inGap(z + step / 2)) for (const sx of [-hw + .1, hw - .1]) { beam(g, M.wood, [sx, deckH + .95, z], [sx, deckH + .95, z + step], .1, .1); beam(g, M.wood, [sx, deckH, z], [sx, deckH + 1, z], .1, .1); } }
    for (let z = -L / 2; z < L / 2; z += .32) { if (inGap(z)) continue; put(g, new THREE.BoxGeometry(width, .07, .29), R() < .5 ? M.wood : M.woodD, 0, deckH - .1 + (R() - .5) * .02, z + .16, 0, (R() - .5) * .015, 0); }
  } else {   // cầu phao: thuyền phao nổi trên nước, mặt cầu gỗ đặt lên trên, nối hai bờ
    const n = Math.max(4, Math.round(span / 3.4));
    for (let i = 0; i < n; i++) { const z = -span / 2 + span * (i + .5) / n; if (inGap(z)) continue; const p = new THREE.Mesh(new THREE.CapsuleGeometry(.75, width + .6, 4, 12), M.canvas); p.rotation.z = Math.PI / 2; p.scale.set(1, 1, .8); p.position.set(0, waterY + .05, z); p.castShadow = p.receiveShadow = true; g.add(p); }
    for (let z = -L / 2; z < L / 2; z += .34) { if (inGap(z)) continue; const y = Math.abs(z) > span / 2 ? deckH + (Math.abs(z) - span / 2) / 3 * (.1 - deckH) : deckH; put(g, new THREE.BoxGeometry(width - .4, .08, .3), R() < .5 ? M.wood : M.woodD, 0, y, z + .17); }
    for (const sx of [-hw + .25, hw - .25]) beam(g, M.dark, [sx, deckH + .7, -span / 2], [sx, deckH + .7, span / 2], .04, .04);
  }

  if (broken && gap) {   // nhịp giữa sập: mảnh cầu nghiêng cắm xuống nước, đá vụn quanh chân
    const m = type === 'steel' ? M.steel : type === 'stone' ? M.stone : M.wood;
    for (const [z, s] of [[gap[0], 1], [gap[1], -1]]) { const len = (gap[1] - gap[0]) * .55, piece = new THREE.Group(); put(piece, boxM(width * .9, .4, len), type === 'stone' ? M.stone : M.deck, 0, 0, s * len / 2);
      if (type === 'steel') for (const sx of [-hw, hw]) { beam(piece, m, [sx, 0, 0], [sx, 0, s * len], .3, .4); beam(piece, M.rust, [sx, 0, 0], [sx, 3, s * len * .5], .16, .16); }
      piece.position.set(0, deckH - .2, z); piece.rotation.x = s * .62; g.add(piece); }
    for (let i = 0; i < 26; i++) { const r = .2 + R() * .5; put(g, new THREE.DodecahedronGeometry(r, 0), type === 'stone' ? M.stone : M.rock, (R() - .5) * width * 1.6, waterY - r * .2, (R() - .5) * (gap[1] - gap[0]), R() * 3, R() * 3, R() * 3); }
  }
  g.userData = { kind: 'bridge', type, span, length: L, deckH, broken };
  return bake(g);
}

/**
 * Lô cốt / công sự bê tông theo thời kỳ.
 * kind: 'pillbox' (lục giác, khe bắn), 'casemate' (hầm pháo vuông, mái dày), 'dugout' (hầm gỗ đất, mái gỗ phủ bao cát)
 */
export function makeBunker({ kind = 'pillbox', seed = 5, damage = 0, tex = null } = {}) {
  const M = buildMats(tex), g = new THREE.Group(), R = rngOf(seed);
  const conc = M.get('conc', () => new THREE.MeshStandardMaterial({ map: M.stone.map, normalMap: M.stone.normalMap, roughness: 1, color: 0xb8b4aa }));
  if (kind === 'pillbox') {
    const rOut = 2.6, h = 2.1, sides = 6, wallT = .6;
    for (let i = 0; i < sides; i++) { const a0 = i / sides * Math.PI * 2, a1 = (i + 1) / sides * Math.PI * 2, am = (a0 + a1) / 2, w = 2 * rOut * Math.sin(Math.PI / sides);
      const slit = i === 0 || i === 1 || i === 5; const x = Math.sin(am) * rOut * Math.cos(Math.PI / sides), z = Math.cos(am) * rOut * Math.cos(Math.PI / sides);
      if (slit) { put(g, boxM(w, h * .55, wallT), conc, x, h * .275, z, 0, am, 0); put(g, boxM(w, h * .27, wallT), conc, x, h * .865, z, 0, am, 0); for (const s of [-1, 1]) put(g, boxM(w * .3, h * .18, wallT), conc, x + Math.cos(am) * s * w * .35, h * .64, z - Math.sin(am) * s * w * .35, 0, am, 0); put(g, boxM(w * .4, h * .18, .05), M.dark, x * .95, h * .64, z * .95, 0, am, 0); }
      else put(g, boxM(w, h, wallT), conc, x, h / 2, z, 0, am, 0); }
    put(g, new THREE.CylinderGeometry(rOut + .35, rOut + .45, .55, 6), conc, 0, h + .27, 0, 0, Math.PI / 6, 0);
    put(g, new THREE.CylinderGeometry(rOut + 1.6, rOut + 2.4, .7, 10), M.earth, 0, .2, 0);   /* đất đắp quanh chân */
  } else if (kind === 'casemate') {
    put(g, boxM(7, 2.6, 6), conc, 0, 1.3, -1); put(g, boxM(7.8, .9, 6.8), conc, 0, 3.05, -1); put(g, boxM(3.2, 1.1, 1.4), M.dark, 0, 1.6, 2.05);
    const gun = new THREE.Mesh(new THREE.CylinderGeometry(.12, .16, 3.2, 10), M.dark); gun.rotation.x = Math.PI / 2; gun.position.set(0, 1.6, 3.1); g.add(gun);
    for (const s of [-1, 1]) put(g, boxM(2.2, 2.2, 1), conc, s * 4.2, 1.1, 1.6, 0, s * .5, 0);
    put(g, new THREE.BoxGeometry(10, 1.4, 4), M.earth, 0, .3, -4.8, -.25, 0, 0);
  } else {   // hầm gỗ đất
    put(g, new THREE.BoxGeometry(4.6, 1.2, 3.6), M.earth, 0, .3, 0, 0, 0, 0);
    for (let x = -2.1; x <= 2.1; x += .32) put(g, new THREE.CylinderGeometry(.14, .14, 3.8, 7), R() < .5 ? M.wood : M.woodD, x, 1.05, 0, Math.PI / 2, 0, 0);
    for (const s of [-1, 1]) put(g, new THREE.CylinderGeometry(.16, .16, 1.2, 7), M.woodD, s * 1.2, .5, 1.75);
    put(g, boxM(1.7, .9, .1), M.dark, 0, .55, 1.82);
  }
  if (damage > 0) { for (let i = 0; i < 10 * damage; i++) { const r = .15 + R() * .4; put(g, new THREE.DodecahedronGeometry(r, 0), conc, (R() - .5) * 6, r * .3, 1.5 + R() * 2.5, R() * 3, R() * 3, R() * 3); } }
  g.userData = { kind: 'bunker', type: kind };
  return bake(g);
}

/* tường có lỗ cửa: hình chữ nhật đùn dày th, khoét cửa sổ / cửa ra vào; mép trên vỡ khi nhà bị bắn */
function wallMesh(len, h, th, holes, m, R, broken = 0) {
  const sh = new THREE.Shape(); sh.moveTo(0, 0); sh.lineTo(len, 0);
  if (broken > 0) { const n = 8; for (let i = n; i >= 0; i--) { const x = len * i / n, cut = (R() < broken ? h * (.25 + R() * .55) : 0); sh.lineTo(x, h - cut); } } else { sh.lineTo(len, h); sh.lineTo(0, h); }
  sh.lineTo(0, 0);
  for (const [x, y, w, hh] of holes) { if (x < .2 || x + w > len - .2) continue; const p = new THREE.Path(); p.moveTo(x, y); p.lineTo(x + w, y); p.lineTo(x + w, y + hh); p.lineTo(x, y + hh); p.lineTo(x, y); sh.holes.push(p); }
  const g = new THREE.ExtrudeGeometry(sh, { depth: th, bevelEnabled: false }), uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2.4, uv.getY(i) / 2.4);
  const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o;
}

/* kiểu nhà theo nước / vùng và thời kỳ: vật liệu tường, mái, độ dốc mái, màu cửa */
const HOUSE_STYLE = {
  euro_brick: { wall: 'brick', roof: 0x7a3e2c, pitch: .75, trim: 0x3d3328, eave: .45 },       // nhà gạch châu Âu (Pháp, Đức, Hà Lan, Bỉ)
  euro_stone: { wall: 'stone', roof: 0x4c4f55, pitch: .8, trim: 0x37302a, eave: .35 },        // nhà đá, mái đá phiến (Normandie, Ý)
  plaster: { wall: 'plaster', roof: 0x8a4a32, pitch: .45, trim: 0x46392c, eave: .5 },         // nhà trát vữa mái ngói thấp (Địa Trung Hải, Nga thành thị)
  timber: { wall: 'wood', roof: 0x5c5148, pitch: .85, trim: 0x2e2620, eave: .5 },             // nhà gỗ (Nga, Ba Lan, nông thôn)
  viet_tile: { wall: 'plaster', roof: 0x7c4430, pitch: .6, trim: 0x3a2c20, eave: .9, low: true },  // nhà ngói ba gian Việt Nam
  viet_thatch: { wall: 'mud', roof: 0x8f7a4a, pitch: .7, trim: 0x3a2c20, eave: 1.0, low: true, thatch: true },  // nhà tranh vách đất
};
export function houseStyleFor(nation = '', era = 'ww2') { const n = String(nation).toLowerCase();
  if (/vn|viet|dv|nva|vc/.test(n)) return era === 'ww2' || era === 'french' ? 'viet_tile' : 'viet_thatch';
  if (/fr|de|ge|nl|be|uk|gb/.test(n)) return 'euro_brick'; if (/it|es|gr/.test(n)) return 'plaster'; if (/su|ru|pl|ua/.test(n)) return 'timber'; return 'euro_stone'; }

/**
 * Một ngôi nhà. style: khóa HOUSE_STYLE; floors: số tầng; w, d: rộng, sâu (m); damage 0..1: 0 nguyên, .5 thủng mái vỡ tường, 1 chỉ còn tường đổ
 */
export function makeHouse({ style = 'euro_brick', floors = 1, w = 7, d = 6, damage = 0, seed = 7, tex = null } = {}) {
  const M = buildMats(tex), S = HOUSE_STYLE[style] || HOUSE_STYLE.euro_brick, R = rngOf(seed), g = new THREE.Group();
  const plaster = M.get('plaster' + style, () => new THREE.MeshStandardMaterial({ map: M.stone.map, normalMap: M.stone.normalMap, roughness: 1, color: style === 'viet_tile' ? 0xe6dcc4 : 0xd9cdb4 }));
  const mud = M.get('mud', () => new THREE.MeshStandardMaterial({ map: M.earth.map, normalMap: M.earth.normalMap, roughness: 1, color: 0xb8a07a }));
  const wm = S.wall === 'brick' ? M.brick : S.wall === 'stone' ? M.stone : S.wall === 'wood' ? M.wood : S.wall === 'mud' ? mud : plaster;
  const fh = S.low ? 2.6 : 3.0, H = fh * floors, th = S.wall === 'wood' || S.wall === 'mud' ? .2 : .4;
  const trim = M.get('trim' + S.trim, () => new THREE.MeshStandardMaterial({ color: S.trim, roughness: .85 })), glass = M.get('glass', () => new THREE.MeshStandardMaterial({ color: 0x1b2226, roughness: .2, metalness: .3 }));
  const wins = (len, front) => { const out = [], n = Math.max(1, Math.floor(len / 2.4)); for (let f = 0; f < floors; f++) for (let i = 0; i < n; i++) { const x = (i + .5) * len / n - .45; if (front && f === 0 && i === (n >> 1)) out.push([x - .1, 0, 1.1, 2.1]); else out.push([x, f * fh + (S.low ? .9 : 1.0), .9, S.low ? 1.0 : 1.3]); } return out; };
  const brk = damage > .3 ? damage : 0;
  const walls = [[w, 0, d / 2, 0, true], [w, 0, -d / 2, Math.PI, false], [d, w / 2, 0, -Math.PI / 2, false], [d, -w / 2, 0, Math.PI / 2, false]];
  walls.forEach(([len, x, z, ry, front], k) => { if (damage > .85 && k > 1 && R() < .6) return; const holes = wins(len, front); const o = wallMesh(len, H, th, holes, wm, R, brk); const piv = new THREE.Group(); o.position.set(-len / 2, 0, -th / 2); piv.add(o); piv.position.set(x, 0, z); piv.rotation.y = ry; g.add(piv);
    for (const [hx, hy, hw, hh] of holes) { if (hx < .2 || hx + hw > len - .2) continue; const f = new THREE.Mesh(new THREE.BoxGeometry(hw + .14, hh + .14, .08), trim); f.position.set(hx + hw / 2 - len / 2, hy + hh / 2, th / 2 - .05); piv.add(f); if (hy > 0 && damage < .7) { const gl = new THREE.Mesh(new THREE.PlaneGeometry(hw, hh), glass); gl.position.set(hx + hw / 2 - len / 2, hy + hh / 2, -.02); piv.add(gl); } }
  });
  put(g, new THREE.BoxGeometry(w + .3, .3, d + .3), M.stone, 0, .15, 0);   /* nền móng */
  if (damage < .85) {   /* mái hai mái: thủng một phần khi bị bắn */
    const rh = (d / 2 + S.eave) * S.pitch, rl = Math.hypot(d / 2 + S.eave, rh), rm = M.get('roof' + style, () => new THREE.MeshStandardMaterial({ color: S.roof, roughness: S.thatch ? 1 : .8 })), ribM = M.get('rib' + style, () => new THREE.MeshStandardMaterial({ color: new THREE.Color(S.roof).multiplyScalar(.75), roughness: .85 }));
    for (const s of [-1, 1]) { const segs = 6; for (let i = 0; i < segs; i++) { if (damage > .3 && R() < damage * .7) continue; const seg = w + S.eave * 2, sw = seg / segs; const p = put(g, new THREE.BoxGeometry(sw + .02, S.thatch ? .35 : .12, rl), rm, -seg / 2 + sw * (i + .5), H + rh / 2, s * (d / 2 + S.eave) / 2, s * Math.atan2(rh, d / 2 + S.eave), 0, 0);
        if (!S.thatch) for (let r = .3; r < rl; r += .32) { const rib = new THREE.Mesh(new THREE.BoxGeometry(sw, .05, .06), ribM); rib.position.set(0, .08, -rl / 2 + r); p.add(rib); } } }
    for (const s of [-1, 1]) { const tri = new THREE.Shape(); tri.moveTo(-d / 2, 0); tri.lineTo(d / 2, 0); tri.lineTo(0, rh * .97); tri.lineTo(-d / 2, 0); const gg = new THREE.ExtrudeGeometry(tri, { depth: th, bevelEnabled: false }), uv = gg.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2.4, uv.getY(i) / 2.4); const o = put(g, gg, wm, s * w / 2 - (s > 0 ? th : 0), H, 0, 0, Math.PI / 2, 0); }
    if (!S.low && damage < .4) put(g, boxM(.6, 1.6, .6), M.brick, w * .25, H + rh * .7, d * .1);   /* ống khói */
  }
  if (damage > 0) for (let i = 0; i < 14 + damage * 40; i++) { const r = .12 + R() * .35; put(g, new THREE.DodecahedronGeometry(r, 0), R() < .5 ? wm : M.rock, (R() - .5) * (w + 3), r * .3, (R() - .5) * (d + 3), R() * 3, R() * 3, R() * 3); }
  g.userData = { kind: 'house', style, floors, damage, w, d };
  return bake(g);
}

/**
 * Làng / phố nhỏ: các nhà hai bên một con đường đất chạy dọc trục x, cùng kiểu theo nước; một phần nhà đổ nếu damage > 0.
 * n: số nhà; spread: chiều dài phố (m)
 */
export function makeVillage({ style = 'euro_brick', n = 8, spread = 60, roadW = 5, damage = 0, seed = 21, tex = null, avoid = null } = {}) {
  const g = new THREE.Group(), R = rngOf(seed), M = buildMats(tex), placed = [];
  const road = new THREE.Mesh(new THREE.PlaneGeometry(spread + 10, roadW, 20, 2), M.get('road', () => new THREE.MeshStandardMaterial({ map: M.earth.map, normalMap: M.earth.normalMap, color: 0x9c8a6c, roughness: 1 }))); road.rotation.x = -Math.PI / 2; road.position.y = .03; road.receiveShadow = true; g.add(road);
  for (let i = 0; i < n; i++) { const side = i % 2 ? 1 : -1, x = -spread / 2 + spread * (i + .5) / n + (R() - .5) * 3, w = 6 + R() * 3, d = 5 + R() * 2.5, z = side * (roadW / 2 + d / 2 + 1 + R() * 2);
    if (avoid && avoid(x, z, Math.max(w, d) / 2 + 1)) continue;
    const dmg = damage > 0 ? Math.min(1, damage * (.4 + R() * 1.2)) : 0, fl = /viet/.test(style) ? 1 : R() < .35 ? 2 : 1;
    const h = makeHouse({ style, floors: fl, w, d, damage: dmg, seed: seed * 31 + i, tex }); h.position.set(x, 0, z); h.rotation.y = side > 0 ? Math.PI : 0; g.add(h); placed.push({ x, z, r: Math.max(w, d) / 2, damage: dmg }); }
  g.userData = { kind: 'village', style, houses: placed };
  return bake(g);
}

/**
 * Pháo đài / thành cổ: tường dày có chân dốc, gờ, lỗ châu mai, cổng vòm có tháp cổng, hai đầu là tháp tròn (cổ) hoặc pháo đài góc nhọn (thời súng đại bác trở đi).
 * Mặt trước nhìn về +z, cổng ở x = 0, y = 0 là mặt đất; chân tường chìm xuống đất 1,5 m để đặt lên đất dốc không bị hở.
 * era: 'ancient' / 'medieval' ... cho răng cưa trên đỉnh; thời hiện đại thì lan can đặc có lỗ bắn.
 * damage 0..1: đỉnh tường sứt, lỗ đạn pháo, tường lở, đá vụn dưới chân.
 */
export function makeFortress({ era = 'ww2', width = 44, height = 8, gateW = 4.6, damage = .4, seed = 9, tex = null } = {}) {
  const M = buildMats(tex), g = new THREE.Group(), R = rngOf(seed), old = /ancient|medieval|classic|bronze|iron|feudal|roman/.test(String(era));
  /* đá ảnh gốc ngả vàng nâu: nhân màu kéo về xám đá cũ (tường thành phong hóa, không vàng đất) */
  const body = M.get('fortBody', () => { const m = M.stone.clone(); m.color = new THREE.Color().setRGB(.56, .68, 1.12); return m; });
  const base = M.get('fortBase', () => { const m = M.stone.clone(); m.color = new THREE.Color().setRGB(.38, .46, .78); return m; });
  const cap = M.get('fortCap', () => { const m = M.stone.clone(); m.color = new THREE.Color().setRGB(.66, .78, 1.22); return m; });
  const scar = M.get('fortScar', () => new THREE.MeshStandardMaterial({ color: 0x3e3b37, roughness: 1 }));
  const hole = M.get('fortHole', () => new THREE.MeshStandardMaterial({ color: 0x0d0c0b, roughness: 1 }));
  const T = 3.2, H = height, gw = gateW + 5.4, half = width / 2, front = T / 2;
  /* chân tường dốc (đắp đá), rộng hơn thân tường, chìm xuống đất */
  const plinth = (x, len, h = 2.2) => { const geo = boxM(len, h + 1.5, T + 1.4), p = geo.attributes.position; for (let i = 0; i < p.count; i++) if (p.getY(i) > 0) p.setZ(i, p.getZ(i) * (T + .1) / (T + 1.4)); geo.computeVertexNormals(); put(g, geo, base, x, (h - 1.5) / 2, 0); };
  const scars = (x0, x1, yMax, n) => { for (let i = 0; i < n; i++) { const r = .12 + R() * R() * .45, geo = new THREE.CircleGeometry(r, 9), p = geo.attributes.position; for (let k = 1; k < p.count; k++) { const s = .6 + R() * .7; p.setX(k, p.getX(k) * s); p.setY(k, p.getY(k) * s); } put(g, geo, scar, x0 + R() * (x1 - x0), 2.4 + R() * (yMax - 3), front + .02); } };
  /* lan can trên đỉnh: răng cưa (thời cổ) hoặc lan can đặc có lỗ bắn */
  const parapet = (x0, x1, y, z = front - .35) => { if (old) { for (let x = x0 + .5; x < x1 - .4; x += 1.7) put(g, boxM(1, 1.2, .7), body, x + .5, y + .6, z); put(g, boxM(x1 - x0, .35, .9), cap, (x0 + x1) / 2, y + .17, z); }
    else { for (let x = x0; x < x1 - .3; x += 2.7) { const w = Math.min(2.2, x1 - x); put(g, boxM(w, 1.15, .9), body, x + w / 2, y + .57, z); } put(g, boxM(x1 - x0 + .2, .22, 1.05), cap, (x0 + x1) / 2, y + 1.22, z); } };
  for (const sd of [-1, 1]) {
    const xa = sd * gw / 2, xb = sd * (half - 2), x0 = Math.min(xa, xb), x1 = Math.max(xa, xb), len = x1 - x0;
    plinth((x0 + x1) / 2, len + 1);
    /* thân tường chia cột 2,4 m: cột bị trúng pháo thì thấp xuống, mép vỡ lởm chởm; lan can chỉ còn trên cột lành */
    let run = null; const flush = xe => { if (run !== null && xe - run > .5) parapet(run, xe, H); run = null; };
    for (let x = x0; x < x1 - .01; x += 2.4) { const w = Math.min(2.4, x1 - x), hit = R() < damage * .45, h = hit ? H - (1 + R() * 2.6) * Math.min(1, damage + .3) : H;
      put(g, boxM(w, h + 1.5, T), body, x + w / 2, (h - 1.5) / 2, 0);
      if (hit) { flush(x); for (let k = 0; k < 4; k++) { const s = .4 + R() * .6; put(g, boxM(s, s * (.6 + R()), T * (.5 + R() * .4)), body, x + R() * w, h + s * .3, (R() - .5) * .8, R() * .4, R(), R() * .4); } for (let k = 0; k < 14 * damage; k++) { const r = .2 + R() * .55; put(g, new THREE.DodecahedronGeometry(r, 0), body, x + w / 2 + (R() - .5) * 3.5, r * .4, front + 1 + R() * 2.4, R() * 3, R() * 3, R() * 3); } }
      else if (run === null) run = x; }
    flush(x1);
    put(g, boxM(len, .28, T + .3), cap, (x0 + x1) / 2, H - 1.6, 0);   /* gờ ngang chạy dọc tường */
    for (let x = x0 + 1.6; x < x1 - 1; x += 3.4) put(g, boxM(.28, 1.1, .2), hole, x, 3.6, front + .02);   /* lỗ châu mai hẹp */
    if (damage > 0) scars(x0, x1, H, Math.round(4 + damage * 8));
    /* đầu tường: tháp tròn (thời cổ) hoặc pháo đài góc (thời đại bác, thế chiến) */
    const ex = sd * half;
    if (old) { put(g, new THREE.CylinderGeometry(3.3, 3.8, H + 3, 24, 1), body, ex, (H + 3) / 2 - .75, .6); for (let a = 0; a < 16; a++) { const an = a / 16 * Math.PI * 2; if (a % 2) put(g, boxM(1.1, 1.2, .7), body, ex + Math.sin(an) * 3.0, H + 2.85, .6 + Math.cos(an) * 3.0, 0, an, 0); } put(g, new THREE.CylinderGeometry(3.45, 3.45, .35, 24), cap, ex, H + 2.1, .6); }
    else { const sh = new THREE.Shape(); sh.moveTo(-3.4, -3); sh.lineTo(3.4, -3); sh.lineTo(4.2, 2.2); sh.lineTo(0, 5.4); sh.lineTo(-4.2, 2.2); sh.lineTo(-3.4, -3);
      const geo = new THREE.ExtrudeGeometry(sh, { depth: H + 2.2, bevelEnabled: false }), uv = geo.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2.4, uv.getY(i) / 2.4); geo.rotateX(-Math.PI / 2); geo.translate(0, -1.5, 0); put(g, geo, body, ex, 0, .4);
      for (const [a, b] of [[[-3.4, 3], [3.4, 3]], [[3.4, 3], [4.2, -2.2]], [[-3.4, 3], [-4.2, -2.2]]]) { const mx = (a[0] + b[0]) / 2, mz = (a[1] + b[1]) / 2, L = Math.hypot(b[0] - a[0], b[1] - a[1]); put(g, boxM(L, .25, 1.0), cap, ex + mx, H + .82, .4 + mz, 0, -Math.atan2(b[1] - a[1], b[0] - a[0]), 0); }
      put(g, boxM(1.4, 1.1, .2), hole, ex, 3.2, .4 + 5.42); }
  }
  /* tháp cổng: khối đá có vòm xuyên qua, nhô ra trước tường */
  { const GH = H + 2.2, sh = new THREE.Shape(); sh.moveTo(-gw / 2, -1.5); sh.lineTo(gw / 2, -1.5); sh.lineTo(gw / 2, GH); sh.lineTo(-gw / 2, GH); sh.lineTo(-gw / 2, -1.5);
    const ar = gateW / 2, sp = 3.4, ap = new THREE.Path(); ap.moveTo(-ar, 0); ap.lineTo(ar, 0); ap.lineTo(ar, sp); ap.absarc(0, sp, ar, 0, Math.PI, false); ap.lineTo(-ar, 0); sh.holes.push(ap);
    const geo = new THREE.ExtrudeGeometry(sh, { depth: T + 2, bevelEnabled: false, curveSegments: 14 }), uv = geo.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2.4, uv.getY(i) / 2.4); geo.translate(0, 0, -(T + 2) / 2 + .7); put(g, geo, body, 0, 0, 0);
    /* vòm đá viền cổng */ const ring = new THREE.Shape(); ring.absarc(0, sp, ar + .55, 0, Math.PI, false); ring.lineTo(-ar, sp); ring.absarc(0, sp, ar, Math.PI, 0, true); ring.lineTo(ar + .55, sp); const rg = new THREE.ExtrudeGeometry(ring, { depth: .25, bevelEnabled: false, curveSegments: 14 }), ru = rg.attributes.uv; for (let i = 0; i < ru.count; i++) ru.setXY(i, ru.getX(i) / 1.2, ru.getY(i) / 1.2); put(g, rg, cap, 0, 0, (T + 2) / 2 + .7);
    put(g, boxM(gw + .6, .3, T + 2.3), cap, 0, GH - 1.5, .7); parapet(-gw / 2, gw / 2, GH, front + 1.7 - .35);
    /* hai cánh cổng gỗ mở vào trong (cổng bị phá thì một cánh đổ) */
    for (const s of [-1, 1]) { const broke = damage > .55 && s > 0, leaf = new THREE.Mesh(boxM(ar, sp + ar * .8, .18), M.woodD), pv = new THREE.Group(); leaf.position.set(s * ar / 2 * -1, (sp + ar * .8) / 2, 0); leaf.castShadow = leaf.receiveShadow = true; pv.add(leaf); pv.position.set(s * ar, 0, -1.2); pv.rotation.y = broke ? 0 : s * 1.25; if (broke) { pv.rotation.x = -1.35; pv.position.z = -1; pv.position.y = .1; } g.add(pv); }
    if (damage > 0) scars(-gw / 2, gw / 2, GH, Math.round(3 + damage * 5));
  }
  g.userData = { kind: 'fortress', era, old };
  return bake(g);
}
