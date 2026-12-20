// Dựng công sự và gò đất / đồi cát lên cảnh trận (bố trí nằm ở native-field.js, thuần, có bài kiểm).
// Chỉ dùng hình khối dựng bằng mã (hộp, trụ, lưới địa hình): không dùng mô hình do AI sinh ra.
import * as THREE from 'three';
import { layoutField, shelterSpot, pushOutOfWalls } from './native-field.js';

// cảnh ven biển / có tàu: chỉ coi là sa mạc khi lời kể nói thẳng như vậy (bãi cát ven biển không phải sa mạc)
const SEA_RE = /\bsea\b|ocean|coast|harbou?r|\bport\b|naval|galley|\bship|\bfleet|\bbay\b|shore|bi[eể]n|c[aả]ng|v[iị]nh|b[oờ] bi[eể]n|h[aả]i qu[aâ]n|chi[eế]n thuy[eề]n|h[aạ]m đ[oộ]i/i;
const STRICT_DESERT_RE = /desert|sahara|gobi|sa m[aạ]c|libya|negev|sinai|bir hakeim|el alamein|tobruk/i;
const DESERT_RE = /desert|sahara|libya|gobi|arid|dune|sa m[aạ]c|bir hakeim|el alamein|tobruk|negev|sinai|kuwait|iraq/i;   // «cát» / «sand» một mình là bãi biển, không phải sa mạc
const hex = c => new THREE.Color(c);

// màu nền đất lấy từ chính mặt đất của cảnh (để gò đất và đất đào ăn khớp)
function groundColour(land) {
  const col = land && land.material && land.material.color ? land.material.color.clone() : hex(0xb59a68);
  const g = land && land.geometry && land.geometry.attributes && land.geometry.attributes.color;
  if (g && g.count > 8) { let r = 0, gg = 0, b = 0, n = 0; const step = Math.max(1, Math.floor(g.count / 40)); for (let i = 0; i < g.count; i += step) { r += g.getX(i); gg += g.getY(i); b += g.getZ(i); n++; } col.multiply(new THREE.Color(r / n, gg / n, b / n)); }
  return col;
}
export function looksDesert(sc, col, coast = false) {
  const text = [sc && sc.title, sc && sc.place, sc && sc.terrain && JSON.stringify(sc.terrain), sc && sc.war && JSON.stringify(sc.war), sc && sc.era].filter(Boolean).join(' ');
  if (coast) return false;                                  // có tàu trong trận: ven biển, không có đồi cát
  if (SEA_RE.test(text)) return STRICT_DESERT_RE.test(text);
  return DESERT_RE.test(text);                              // chỉ khi lời kể / địa hình nói thẳng là sa mạc; màu đất vàng không đủ
}

export function buildCover(scene, S, plan, opts = {}) {
  const { sc = {}, pre = false, sea = false, coast = false } = opts, land = scene.getObjectByName('native_terrain');
  if (!S.env || !S.env.hgt || (land && land.userData.water)) return null;
  const ground = groundColour(land), desert = looksDesert(sc, ground, coast);
  const field = layoutField(plan, sc.war || {}, { pre, sea, desert, seed: (sc.seed ?? 7) | 0 });
  if (!field.works.length && !field.mounds.length) return null;
  // gò đất nâng cả độ cao mà người, xe và máy quay đi trên đó
  if (!S.env._fieldWrapped) { const base = S.env.hgt; S.env._baseHgt = base; S.env.hgt = (x, z) => base(x, z) + field.moundH(x, z); S.env._fieldWrapped = true; }
  const H = (x, z) => S.env.hgt(x, z), group = new THREE.Group(); group.name = 'native_cover'; scene.add(group);
  const mat = (c, r = .95, m = 0) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: m });

  // ---- gò đất / đồi cát: lưới phủ lên mặt đất, cao đúng bằng moundH (cùng hàm với độ cao người đi)
  const sand = ground.clone().lerp(hex(desert ? 0xd2b680 : 0x8d7b58), desert ? .35 : .15), mm = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, vertexColors: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  for (const m of field.mounds) {
    const ex = m.r * m.sx + 1, ez = m.r + 1, N = 26, pos = [], col = [], idx = [], c = Math.cos(m.yaw), s = Math.sin(m.yaw);
    for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
      const lu = (i / N * 2 - 1) * ex, lv = (j / N * 2 - 1) * ez, x = m.x + lu * c - lv * s, z = m.z + lu * s + lv * c, y = H(x, z), h = field.moundH(x, z);
      pos.push(x, y + .03, z);
      // ngoài chân gò màu phải trùng màu mặt đất (không để lộ khung vuông); càng lên cao càng sáng và có gợn cát
      const t = clamp01(h / .35), ripple = desert ? Math.sin((lu * c2(m) + lv * s2(m)) * 2.6 + Math.sin(lv * .35) * 1.4) * .035 * t : 0, lit = 1 + t * Math.min(.12, h * .045) + ripple, k = 1 + t * (((i * 7 + j * 13) % 5) * .008 - .016);
      const tone = ground.clone().lerp(sand, t);
      col.push(clamp01(tone.r * lit * k), clamp01(tone.g * lit * k), clamp01(tone.b * lit * k));
    }
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const a = j * (N + 1) + i, b = a + 1, d = a + N + 1, e = d + 1; idx.push(a, d, b, b, d, e); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals();
    const mesh = new THREE.Mesh(g, mm); mesh.receiveShadow = true; mesh.castShadow = true; group.add(mesh);
  }
  function c2(m) { return Math.cos(m.yaw + .6); } function s2(m) { return Math.sin(m.yaw + .6); }

  // ---- công sự
  const dummy = new THREE.Object3D(), earth = ground.clone().multiplyScalar(.62);
  const yawOf = (ux, uz) => Math.atan2(-uz, ux);
  const eachWork = k => field.works.filter(w => w.kind === k);
  const rn = (() => { let a = 12345; return () => { a = (a * 1664525 + 1013904223) >>> 0; return a / 4294967296; }; })();
  // bao cát: hàng bao xếp so le, hai bao dày
  const bagGeo = new THREE.BoxGeometry(.56, .26, .34), bagMat = mat(0xffffff, 1);
  for (const w of eachWork('sandbags')) {
    const L = Math.hypot(w.bx - w.ax, w.bz - w.az), ux = (w.bx - w.ax) / L, uz = (w.bz - w.az) / L, rows = Math.max(2, Math.min(5, Math.round((w.h || 1) / .26))), per = Math.max(2, Math.floor(L / .56));
    const mesh = new THREE.InstancedMesh(bagGeo, bagMat, rows * per * 2); let n = 0;
    for (let row = 0; row < rows; row++) for (let i = 0; i < per; i++) for (const side of [-1, 1]) {
      const t = (i + .5 + (row % 2 ? .5 : 0) * (i < per - 1 ? 1 : 0)) / per * L, off = side * .17 + (rn() - .5) * .03, x = w.ax + ux * t - uz * off, z = w.az + uz * t + ux * off;
      dummy.position.set(x, H(x, z) + .13 + row * .245, z); dummy.rotation.set((rn() - .5) * .08, yawOf(ux, uz) + (rn() - .5) * .1, (rn() - .5) * .06); dummy.scale.set(.96 + rn() * .1, .9 + rn() * .2, 1); dummy.updateMatrix();
      mesh.setMatrixAt(n, dummy.matrix); const v = .86 + rn() * .2; mesh.setColorAt(n, new THREE.Color(0xa89868).multiplyScalar(v)); n++;
    }
    mesh.count = n; mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true; mesh.castShadow = true; mesh.receiveShadow = true; group.add(mesh);
  }
  // hào: dải tối dưới đất + bờ đất phía sau
  for (const w of eachWork('trench')) {
    const L = Math.hypot(w.bx - w.ax, w.bz - w.az), cx = (w.ax + w.bx) / 2, cz = (w.az + w.bz) / 2, y = Math.max(H(w.ax, w.az), H(cx, cz), H(w.bx, w.bz)) + .03, ang = yawOf((w.bx - w.ax) / L, (w.bz - w.az) / L);
    const strip = new THREE.Mesh(new THREE.BoxGeometry(L, .05, w.w || 1.5), mat(0x2a2318, 1)); strip.position.set(cx, y, cz); strip.rotation.y = ang; strip.receiveShadow = true; group.add(strip);
    const bx = cx - w.dir[0] * 1.5, bz = cz - w.dir[1] * 1.5, berm = new THREE.Mesh(new THREE.CapsuleGeometry(.5, Math.max(.1, L - 1), 4, 10), mat(earth, 1)), holder = new THREE.Group();
    berm.rotation.z = Math.PI / 2; berm.scale.set(.55, 1, .9); berm.castShadow = true; berm.receiveShadow = true;   // gối đất nằm dọc theo hào
    holder.add(berm); holder.rotation.y = ang; holder.position.set(bx, H(bx, bz) + .12, bz); group.add(holder);
  }
  // lô cốt bê tông
  for (const w of eachWork('bunker')) {
    const cx = (w.ax + w.bx) / 2, cz = (w.az + w.bz) / 2, g = new THREE.Group(), y0 = H(cx, cz);
    const body = new THREE.Mesh(new THREE.BoxGeometry(5, 1.9, 3.4), mat(0x8d8b83, .9)), roof = new THREE.Mesh(new THREE.BoxGeometry(5.4, .35, 3.8), mat(0x7a7870, .95)), slit = new THREE.Mesh(new THREE.BoxGeometry(2.8, .28, .3), mat(0x15130f, 1));
    body.position.y = .65; roof.position.y = 1.78; slit.position.set(0, 1.15, 1.72);
    const mound = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), mat(earth, 1)); mound.scale.set(3, .8, 1.8); mound.position.set(0, .15, -1.7);
    for (const o of [body, roof, slit, mound]) { o.castShadow = true; o.receiveShadow = true; g.add(o); }
    g.position.set(cx, y0, cz); g.rotation.y = Math.atan2(w.dir[0], w.dir[1]); group.add(g);
  }
  // rào thép gai: cọc + ba sợi + cuộn xoắn
  const wireMat = new THREE.LineBasicMaterial({ color: 0x45433e }), postGeo = new THREE.CylinderGeometry(.035, .04, 1.15, 5), postMat = mat(0x4a4a46, .7, .4);
  for (const w of eachWork('wire')) {
    const L = Math.hypot(w.bx - w.ax, w.bz - w.az), ux = (w.bx - w.ax) / L, uz = (w.bz - w.az) / L, posts = Math.max(2, Math.floor(L / 2.6) + 1), pts = [];
    const P = i => { const t = i / (posts - 1) * L; return [w.ax + ux * t, w.az + uz * t]; };
    for (let i = 0; i < posts; i++) { const [x, z] = P(i), p = new THREE.Mesh(postGeo, postMat); p.position.set(x, H(x, z) + .55, z); group.add(p); }
    for (const hh of [.3, .62, .95]) for (let i = 0; i < posts - 1; i++) { const [x0, z0] = P(i), [x1, z1] = P(i + 1); pts.push(x0, H(x0, z0) + hh, z0, x1, H(x1, z1) + hh - .05, z1); }
    const turns = Math.floor(L * 2.2), R = .42;   // cuộn xoắn dưới đáy
    for (let i = 0; i < turns * 10; i++) { const a0 = i / 10 * Math.PI * 2, a1 = (i + 1) / 10 * Math.PI * 2, t0 = i / (turns * 10) * L, t1 = (i + 1) / (turns * 10) * L, x0 = w.ax + ux * t0 + -uz * Math.cos(a0) * R, z0 = w.az + uz * t0 + ux * Math.cos(a0) * R, x1 = w.ax + ux * t1 + -uz * Math.cos(a1) * R, z1 = w.az + uz * t1 + ux * Math.cos(a1) * R; pts.push(x0, H(x0, z0) + .45 + Math.sin(a0) * R, z0, x1, H(x1, z1) + .45 + Math.sin(a1) * R, z1); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); group.add(new THREE.LineSegments(g, wireMat));
  }
  // chông sắt (nhím thép): ba thanh chéo nhau
  const hedgeMat = mat(0x3a3632, .6, .5), hedgeGeo = new THREE.BoxGeometry(.13, .13, 2.1);
  for (const w of eachWork('hedgehog')) {
    const g = new THREE.Group(); for (const [rx, ry, rz] of [[.78, 0, 0], [-.78, Math.PI / 2, 0], [0, 0, 1.2]]) { const b = new THREE.Mesh(hedgeGeo, hedgeMat); b.rotation.set(rx, ry, rz); b.castShadow = true; g.add(b); }
    g.position.set(w.ax, H(w.ax, w.az) + .75, w.az); g.rotation.y = w.yaw || 0; group.add(g);
  }
  // thời cổ: hàng cọc nhọn (palisade) và luỹ đất
  const stakeGeo = new THREE.CylinderGeometry(.075, .095, 1, 6), woodMat = mat(0x6b4d2f, .95);
  for (const w of eachWork('palisade')) {
    const L = Math.hypot(w.bx - w.ax, w.bz - w.az), ux = (w.bx - w.ax) / L, uz = (w.bz - w.az) / L, per = Math.floor(L / .2), mesh = new THREE.InstancedMesh(stakeGeo, woodMat, per * 2); let n = 0;
    for (let row = 0; row < 2; row++) for (let i = 0; i < per; i++) { const t = (i + .5 + row * .5) / per * L, x = w.ax + ux * t - uz * (row * .18), z = w.az + uz * t + ux * (row * .18), h = (w.h || 1.9) * (.88 + rn() * .2); dummy.position.set(x, H(x, z) + h / 2 - .1, z); dummy.rotation.set((rn() - .5) * .06, 0, (rn() - .5) * .06); dummy.scale.set(1, h, 1); dummy.updateMatrix(); mesh.setMatrixAt(n++, dummy.matrix); }
    mesh.count = n; mesh.instanceMatrix.needsUpdate = true; mesh.castShadow = true; group.add(mesh);
  }
  for (const w of eachWork('rampart')) {
    const L = Math.hypot(w.bx - w.ax, w.bz - w.az), cx = (w.ax + w.bx) / 2, cz = (w.az + w.bz) / 2, e = new THREE.Mesh(new THREE.CapsuleGeometry(.6, Math.max(.1, L - 1.2), 4, 10), mat(earth, 1)), holder = new THREE.Group();
    e.rotation.z = Math.PI / 2; e.scale.set(.75, 1, 1.2); e.castShadow = true; e.receiveShadow = true;
    holder.add(e); holder.rotation.y = yawOf((w.bx - w.ax) / L, (w.bz - w.az) / L); holder.position.set(cx, H(cx, cz) + .15, cz); group.add(holder);
  }

  return {
    field, group, desert,
    walls: field.walls,
    shelter: (uid, j, n, cx, cz, ex, ez) => shelterSpot(field, uid, j, n, cx, cz, ex, ez),
    pushOut: (x, z, r) => pushOutOfWalls(field.walls, x, z, r),
    remove() { scene.remove(group); group.traverse(o => { if (o.geometry) o.geometry.dispose(); }); }
  };
}
const clamp01 = v => Math.max(0, Math.min(1, v));
