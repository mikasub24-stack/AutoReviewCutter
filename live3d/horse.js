// Ngựa dựng bằng thủ tục (không dùng mô hình có sẵn): thân, cổ, đầu, chân, đuôi là các ống tiết diện elip vuốt mượt theo đường cong,
// màu lông theo giống (hồng, đỏ, ô, xám, vàng), cẳng chân sẫm; chân bước theo dáng đi thật: đi bộ 4 nhịp, nước kiệu chéo cặp, phi nước đại.
// Ngựa quay mặt về +z, chân chạm y = 0, cao tới vai khoảng 1,5 m.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const COATS = {
  bay: [0x6b3c20, 0x1c1410, 0x1a1210], chestnut: [0x8c4a22, 0x5a2e16, 0x6e3a1c], black: [0x1d1916, 0x141110, 0x100d0c],
  grey: [0x9b968e, 0x5c5852, 0xc8c4bc], dun: [0x8a6c44, 0x221a14, 0x241c16], white: [0xd8d2c6, 0x8a847a, 0xe4e0d8],
};
const COAT_LIST = ['bay', 'chestnut', 'bay', 'black', 'grey', 'dun', 'chestnut', 'bay', 'bay'];

// ống vuốt: mỗi mốc {c: tâm, w: nửa bề ngang, h: nửa bề cao}; nội suy mượt (Catmull-Rom) rồi quét vòng elip quanh đường tâm.
// side là trục ngang cố định (ngựa đối xứng trái phải) để vòng không xoắn. Hai đầu bịt kín.
function loft(marks, { seg = 48, ring = 18, side = V(1, 0, 0), color = null, colorAt = null, ex = 2 } = {}) {
  const curve = new THREE.CatmullRomCurve3(marks.map(m => m.c), false, 'centripetal');
  const n = marks.length, pos = [], col = [], idx = [], c = new THREE.Color();
  const lerp = (k, u) => { const f = u * (n - 1), i = Math.min(n - 2, Math.floor(f)), t = f - i, s = t * t * (3 - 2 * t); return marks[i][k] + (marks[i + 1][k] - marks[i][k]) * s; };
  for (let i = 0; i <= seg; i++) {
    const u = i / seg, p = curve.getPoint(u), T = curve.getTangent(u).normalize(), U = new THREE.Vector3().crossVectors(T, side).normalize(), X = new THREE.Vector3().crossVectors(U, T).normalize();
    const w = lerp('w', u), h = lerp('h', u), dy = marks[0].dy != null ? lerp('dy', u) : 0;
    for (let j = 0; j < ring; j++) {
      const a = j / ring * Math.PI * 2 - Math.PI / 2, ca = Math.cos(a), sa = Math.sin(a);
      const sx = Math.sign(ca) * Math.pow(Math.abs(ca), 2 / ex), sy = Math.sign(sa) * Math.pow(Math.abs(sa), 2 / ex);
      const q = p.clone().addScaledVector(X, w * sx).addScaledVector(U, h * sy + dy * (1 - Math.abs(sy)));
      pos.push(q.x, q.y, q.z); c.set(colorAt ? colorAt(u, q) : color ?? 0xffffff); col.push(c.r, c.g, c.b);
    }
  }
  for (let i = 0; i < seg; i++) for (let j = 0; j < ring; j++) { const a = i * ring + j, b = i * ring + (j + 1) % ring, d = a + ring, e = b + ring; idx.push(a, d, b, b, d, e); }
  for (const [i, flip] of [[0, true], [seg, false]]) {   // bịt hai đầu
    const p = curve.getPoint(i / seg), k = pos.length / 3; pos.push(p.x, p.y, p.z); const cc = col.slice(i * ring * 3, i * ring * 3 + 3); col.push(...cc);
    for (let j = 0; j < ring; j++) { const a = i * ring + j, b = i * ring + (j + 1) % ring; if (flip) idx.push(k, b, a); else idx.push(k, a, b); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
const M = (z, y, w, h, x = 0) => ({ c: V(x, y, z), w, h });

// một đoạn chân từ khớp này tới khớp sau, vẽ trong khung của khớp (khớp ở gốc, đoạn chĩa xuống -y)
function legPiece(len, r0, r1, col, mid = 1, z0 = 0, z1 = 0, bulge = .5) {   // đầu đoạn tròn (chỏm cầu) để khớp gối liền, không lộ mặt cắt
  return loft([M(z0, r0 * .85, r0 * .35, r0 * .35), M(z0, r0 * .45, r0 * .85, r0 * .85), M(z0, 0, r0 * .95, r0), M(z0 + (z1 - z0) * bulge, -len * bulge, (r0 + r1) / 2 * mid * .95, (r0 + r1) / 2 * mid),
    M(z1, -len, r1 * .95, r1), M(z1, -len - r1 * .5, r1 * .8, r1 * .8), M(z1, -len - r1 * .9, r1 * .3, r1 * .3)], { seg: 16, ring: 14, side: V(1, 0, 0), color: col });
}
export function buildHorse({ coat = null, seed = 0, cloth = null } = {}) {
  const R = (() => { let s = (seed * 9301 + 49297) % 233280; return () => (s = (s * 9301 + 49297) % 233280) / 233280; })();
  const [body, points, mane] = COATS[coat] || COATS[COAT_LIST[Math.floor(R() * COAT_LIST.length)]];
  const cb = new THREE.Color(body), cp = new THREE.Color(points), tmp = new THREE.Color();
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .62, metalness: 0 });
  const hairMat = new THREE.MeshStandardMaterial({ color: mane, roughness: .85 });
  const root = new THREE.Group(); root.name = 'horse';
  const torso = new THREE.Group(); root.add(torso);   // nhún lên xuống, chúi theo nhịp phi
  // thân: mông, bụng, ngực; bụng sâu hơn ở giữa, lưng võng nhẹ sau vai
  const hi = cb.clone().lerp(new THREE.Color(0xffffff), .12), lo = cb.clone().multiplyScalar(.62);   // lưng sáng, bụng và mặt trong sẫm: khối thân có bóng như lông thật
  const bodyCol = (u, q) => { const t = Math.max(0, Math.min(1, (q.y - .8) / .8)); return tmp.copy(lo).lerp(cb, Math.min(1, t * 1.6)).lerp(hi, Math.max(0, t - .7) * 2).getHex(); };
  torso.add(new THREE.Mesh(loft([
    M(-1.0, 1.36, .10, .10), M(-.93, 1.33, .27, .25), M(-.78, 1.28, .35, .36), M(-.52, 1.22, .37, .40), M(-.18, 1.16, .35, .41),
    M(.16, 1.16, .34, .42), M(.44, 1.20, .31, .43), M(.66, 1.27, .25, .40), M(.78, 1.36, .18, .30),
  ], { seg: 56, ring: 22, colorAt: bodyCol, ex: 2.15 }), mat));
  // cổ và đầu: gốc cổ nằm trong ngực, khớp ở vai để gật đầu theo bước
  const neck = new THREE.Group(); neck.position.set(0, 1.42, .66); torso.add(neck);
  const headCol = (u, q) => (u > .86 ? tmp.copy(cb).lerp(new THREE.Color(0x2a221e), (u - .86) / .14 * .7).getHex() : body);
  neck.add(new THREE.Mesh(loft([
    M(-.06, -.12, .20, .30), M(.12, .10, .16, .25), M(.26, .34, .12, .19), M(.36, .52, .095, .15), M(.42, .62, .10, .13),
    M(.52, .56, .115, .14), M(.64, .42, .09, .11), M(.75, .28, .075, .085), M(.82, .19, .062, .07), M(.86, .15, .045, .05),
  ], { seg: 50, ring: 18, colorAt: headCol }), mat));
  for (const sx of [-1, 1]) {   // tai, mắt
    const ear = new THREE.Mesh(new THREE.ConeGeometry(.032, .13, 8), mat); ear.geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Array(ear.geometry.attributes.position.count * 3).fill(0).map((_, i) => [cb.r, cb.g, cb.b][i % 3] * .8), 3));
    ear.position.set(sx * .055, .71, .40); ear.rotation.set(-.35, 0, -sx * .25); neck.add(ear);
    const eye = new THREE.Mesh(new THREE.SphereGeometry(.016, 10, 8), new THREE.MeshStandardMaterial({ color: 0x120c08, roughness: .2 })); eye.position.set(sx * .092, .555, .50); eye.scale.set(.6, 1, 1.2); neck.add(eye);
  }
  // dây cương: vòng mõm, dây sau tai, dây má; dây cương kéo về tay người cưỡi
  const strap = new THREE.MeshStandardMaterial({ color: 0x2a1c12, roughness: .7 });
  for (const [y, z, r, tilt] of [[.21, .80, .068, -.95], [.62, .42, .118, -.15]]) { const t = new THREE.Mesh(new THREE.TorusGeometry(r, .009, 6, 24), strap); t.position.set(0, y, z); t.rotation.set(Math.PI / 2 + tilt, 0, 0); t.scale.set(1.05, 1, .9); neck.add(t); }
  for (const sx of [-1, 1]) { const ch = new THREE.Mesh(new THREE.CylinderGeometry(.008, .008, .5, 5), strap); ch.position.set(sx * .085, .42, .62); ch.rotation.x = .95; neck.add(ch); }
  // bờm: dải lông dọc sống cổ, rủ sang một bên
  const maneG = loft([M(-.02, .14, .03, .07), M(.12, .36, .035, .08), M(.26, .58, .03, .07), M(.34, .72, .025, .05), M(.38, .76, .02, .03)], { seg: 24, ring: 10, color: 0xffffff });
  const maneM = new THREE.Mesh(maneG, hairMat); maneM.position.set(.02, .0, -.04); neck.add(maneM);
  // đuôi: chùm lông dài, đung đưa
  const tail = new THREE.Group(); tail.position.set(0, 1.36, -1.0); torso.add(tail);
  tail.add(new THREE.Mesh(loft([M(.02, .02, .05, .05), M(-.10, -.12, .07, .06), M(-.16, -.40, .09, .07), M(-.17, -.70, .08, .06), M(-.15, -.88, .03, .03)], { seg: 24, ring: 12, color: 0xffffff }), hairMat));
  // khăn yên (thời cổ không có bàn đạp): vải phủ lưng, rủ hai bên sườn
  if (cloth) {
    const cm = new THREE.MeshStandardMaterial({ color: cloth, roughness: .9, side: THREE.DoubleSide });
    const cg = loft([M(-.32, 1.18, .39, .44), M(-.05, 1.17, .38, .44), M(.24, 1.19, .37, .45)], { seg: 8, ring: 24, color: 0xffffff });
    const keep = [], ps = cg.attributes.position, ix = cg.index.array;   // chỉ giữ phần trên nửa thân (vải phủ lưng xuống tới giữa sườn)
    for (let i = 0; i < ix.length; i += 3) { const ok = [0, 1, 2].every(k => ps.getY(ix[i + k]) > 1.02); if (ok) keep.push(ix[i], ix[i + 1], ix[i + 2]); }
    cg.setIndex(keep); cg.computeVertexNormals(); const cl = new THREE.Mesh(cg, cm); cl.scale.set(1.04, 1.03, 1); cl.position.y = -.04; torso.add(cl);
  }
  // chân: khớp vai/hông → khuỷu/khớp gối sau → gối trước/khoeo → cổ chân → móng
  const legs = [];
  const hoofMat = new THREE.MeshStandardMaterial({ color: 0x2a2420, roughness: .5 });
  const mk = (front, sx) => {
    const top = new THREE.Group(); top.position.set(sx * .19, front ? 1.08 : 1.12, front ? .52 : -.62); torso.add(top);
    const L = front ? [.30, .36, .30, .17] : [.36, .38, .32, .17];
    const upCol = body, dn = tmp.copy(cb).lerp(cp, .85).getHex();
    const a = new THREE.Mesh(legPiece(L[0], front ? .12 : .15, front ? .085 : .10, upCol, 1.08, 0, front ? -.02 : .10, .35), mat); top.add(a);
    const j1 = new THREE.Group(); j1.position.set(0, -L[0], front ? -.02 : .10); top.add(j1);
    j1.add(new THREE.Mesh(legPiece(L[1], front ? .092 : .092, front ? .048 : .05, front ? upCol : tmp.copy(cb).lerp(cp, .25).getHex(), front ? 1.02 : 1.12, 0, front ? .0 : -.14, .3), mat));
    const j2 = new THREE.Group(); j2.position.set(0, -L[1], front ? 0 : -.14); j1.add(j2);
    j2.add(new THREE.Mesh(legPiece(L[2], .042, .040, dn, .86, 0, 0, .5), mat));
    const j3 = new THREE.Group(); j3.position.set(0, -L[2], 0); j2.add(j3);
    j3.add(new THREE.Mesh(legPiece(L[3] - .07, .045, .036, dn, .92, 0, .05, .4), mat));
    const hoof = new THREE.Mesh(new THREE.CylinderGeometry(.04, .052, .075, 14), hoofMat); hoof.position.set(0, -L[3] + .037, .05); hoof.rotation.x = .12; j3.add(hoof);
    return { front, sx, top, j1, j2, j3 };
  };
  for (const f of [true, false]) for (const sx of [-1, 1]) legs.push(mk(f, sx));
  // chiều cao tư thế đứng: dựng khớp sao cho móng chạm đất (tính ở lần cập nhật đầu)
  root.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  let phase = R(), idle = R() * 10;
  const PH = { walk: [.0, .25, .5, .75], trot: [.0, .5, .5, .0], gallop: [.4, .5, .0, .1] };   // thứ tự chân: trước trái, trước phải, sau trái, sau phải
  // mỗi khớp: góc đứng, biên độ lúc tiếp đất, gập khi nhấc chân
  const pose = (lg, ph, gait, amt) => {
    const duty = gait === 'walk' ? .64 : gait === 'trot' ? .46 : .36, A = (gait === 'walk' ? .32 : gait === 'trot' ? .42 : .62) * amt;
    let sw, lift;
    if (ph < duty) { sw = A - 2 * A * ph / duty; lift = 0; }
    else { const s = (ph - duty) / (1 - duty); sw = -A + 2 * A * (s * s * (3 - 2 * s)); lift = Math.sin(Math.PI * s); }
    if (lg.front) { lg.top.rotation.x = -sw * .85 + .02; lg.j1.rotation.x = -.04 - lift * .35 * amt; lg.j2.rotation.x = lift * (gait === 'gallop' ? 1.6 : 1.15) * amt; lg.j3.rotation.x = -lift * .5 * amt + (ph < duty ? .12 * Math.sin(Math.PI * ph / duty) : 0); }
    else { lg.top.rotation.x = -sw * .7 - .04; lg.j1.rotation.x = .1 + lift * .55 * amt; lg.j2.rotation.x = -.06 - lift * .9 * amt; lg.j3.rotation.x = .05 + lift * .6 * amt - (ph < duty ? .1 * Math.sin(Math.PI * ph / duty) : 0); }
  };
  // tốc độ (m/s) → dáng đi; mỗi khung: bước chân, nhún thân, gật đầu, đuôi
  const update = (dt, speed) => {
    const gait = speed < .25 ? 'stand' : speed < 2.3 ? 'walk' : speed < 5 ? 'trot' : 'gallop';
    const stride = gait === 'walk' ? 1.6 : gait === 'trot' ? 2.6 : 4.6, amt = gait === 'stand' ? 0 : Math.min(1, .55 + speed / 8);
    if (gait !== 'stand') phase = (phase + dt * Math.max(.7, speed / stride)) % 1; idle += dt;
    legs.forEach((lg, i) => { if (gait === 'stand') { lg.top.rotation.x = lg.front ? .02 : -.04; lg.j1.rotation.x = lg.front ? -.04 : .1; lg.j2.rotation.x = lg.front ? 0 : -.06; lg.j3.rotation.x = lg.front ? 0 : .05; } else pose(lg, (phase + PH[gait][i]) % 1, gait, amt); });
    const w = Math.PI * 2 * phase;
    torso.position.y = gait === 'gallop' ? .05 * Math.sin(w * 1) : gait === 'trot' ? .025 * Math.sin(w * 2) : gait === 'walk' ? .012 * Math.sin(w * 2) : .004 * Math.sin(idle * 1.4);
    torso.rotation.x = gait === 'gallop' ? .05 * Math.sin(w + 1.2) : 0;
    neck.rotation.x = gait === 'gallop' ? -.12 + .1 * Math.sin(w + 2) : gait === 'walk' ? .04 * Math.sin(w * 2) : gait === 'stand' ? .06 + .03 * Math.sin(idle * .5) : -.05;
    tail.rotation.x = -.25 - (gait === 'gallop' ? .45 : gait === 'trot' ? .2 : 0) + .05 * Math.sin(idle * 2.1); tail.rotation.z = .08 * Math.sin(idle * 1.3);
  };
  // nhóm ngoài để nâng cả ngựa cho móng chạm đất
  const base = new THREE.Group(); root.remove(torso); base.add(torso); root.add(base);
  const saddle = new THREE.Object3D(); saddle.position.set(0, 1.57, .02); torso.add(saddle);   // chỗ người cưỡi ngồi (giữa lưng)
  update(0, 0); root.updateMatrixWorld(true);   // dáng đứng: nâng cả ngựa cho móng thấp nhất chạm đất
  { let lo = 1e9; const v = new THREE.Vector3(); for (const lg of legs) { lg.j3.getWorldPosition(v); lo = Math.min(lo, v.y - .17); } base.position.y = -lo; }
  return { group: root, update, saddle, torso };
}
