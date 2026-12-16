// Thả dù theo kịch bản: máy bay vận tải bay ngang khu thả, hạ cửa sau, hàng hoặc lính rời máy bay theo hàng,
// dây mở dù kéo dù bung, dù lắc nhẹ rồi rơi đều; chạm đất thì dù đổ nghiêng theo gió và xẹp xuống.
// Lính dù tiếp đất kiểu lăn (chân khép, ngã nghiêng, lăn) rồi đứng dậy. Mọi thứ dựng bằng code, không dùng mẫu có sẵn.
import * as THREE from 'three';
import { makeTransport } from './aircraft.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
export const CANOPY_COLORS = { olive: 0x5b5c3f, white: 0xd8d5ca, camo: 0x5b5c3f, red: 0x8a2e24, yellow: 0xb39a33, blue: 0x35506c };
const SPEED = 52;       // m/s, tốc độ thả hàng của máy bay vận tải cánh quạt
const DESCENT = { airdrop: 8.4, paradrop: 6.7 };   // m/s: dù hàng G-12, dù người T-10

// Vòm dù tròn: các múi phồng giữa hai dây treo, lỗ thông hơi ở đỉnh, mép dù hơi khum vào trong.
function canopyGeo(R, depth, gores) {
  const rings = 16, seg = gores * 4, pos = [], col = [], idx = [];
  for (let i = 0; i <= rings; i++) {
    const s = i / rings, th = .08 + s * (Math.PI / 2 * 1.05 - .08);
    for (let k = 0; k <= seg; k++) {
      const ph = k / seg * Math.PI * 2, bulge = Math.abs(Math.sin(ph * gores / 2)), sc = 1 + .075 * bulge * Math.sin(s * Math.PI * .92);
      pos.push(Math.cos(ph) * R * Math.sin(th) * sc, depth * Math.cos(th) + .05 * R * bulge * s, Math.sin(ph) * R * Math.sin(th) * sc);
      const g = (Math.floor(ph / (Math.PI * 2) * gores) % 2 ? .93 : 1) * (.86 + .14 * bulge); col.push(g, g, g);
    }
  }
  for (let i = 0; i < rings; i++) for (let k = 0; k < seg; k++) { const a = i * (seg + 1) + k, b = a + 1, c = a + seg + 1, d = c + 1; idx.push(a, c, b, b, c, d); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
// Một bộ dù: gốc nhóm là điểm các dây treo chụm lại (nối với dây đai của hàng hoặc người).
function makeChute(D, color, gores, lineLen) {
  const g = new THREE.Group(), R = D / 2 * .7, depth = R * .78, thMax = Math.PI / 2 * 1.05;
  const canopy = new THREE.Mesh(canopyGeo(R, depth, gores), new THREE.MeshStandardMaterial({ color, vertexColors: true, roughness: .93, side: THREE.DoubleSide, emissive: new THREE.Color(color).multiplyScalar(.32) })   /* vải dù mỏng: nhìn từ dưới lên vẫn thấy ánh sáng xuyên qua, không đen kịt */);
  canopy.position.y = lineLen - depth * Math.cos(thMax); canopy.castShadow = true; g.add(canopy);
  canopy.geometry.computeBoundingBox(); canopy.userData.y0 = canopy.position.y; canopy.userData.minY = canopy.geometry.boundingBox.min.y;
  const pts = [], n = Math.min(gores, 16);
  for (let j = 0; j < n; j++) { const ph = j / n * Math.PI * 2; pts.push(0, 0, 0, Math.cos(ph) * R * Math.sin(thMax), lineLen, Math.sin(ph) * R * Math.sin(thMax)); }
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  const lines = new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: 0x4a4a3c, transparent: true, opacity: .75 })); g.add(lines);
  g.userData = { canopy, lines, R, lineLen };
  return g;
}
// Bao hàng A-22: vải bạt ô liu căng phồng trên đế gỗ dán, đai dù quấn ngang dọc.
function cargoBundle(kind, rnd) {
  const g = new THREE.Group(), fab = new THREE.MeshStandardMaterial({ color: 0x5e5b41, roughness: .95 }), strap = new THREE.MeshStandardMaterial({ color: 0x3d3a2b, roughness: .9 }), ply = new THREE.MeshStandardMaterial({ color: 0x9a8461, roughness: .85 });
  g.add(Object.assign(new THREE.Mesh(new THREE.BoxGeometry(1.32, .12, 1.32), ply), { castShadow: true })).position.y = .06;
  if (kind === 'crates') {
    const wood = new THREE.MeshStandardMaterial({ color: 0x6b5236, roughness: .88 });
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) for (let k = 0; k < 2; k++) { const m = new THREE.Mesh(new THREE.BoxGeometry(.6, .34, .6), wood); m.position.set(-.31 + i * .62, .3 + k * .36, -.31 + j * .62); m.rotation.y = (rnd() - .5) * .05; m.castShadow = true; g.add(m); }
  } else {
    const bg = new THREE.BoxGeometry(1.22, 1.2, 1.22, 6, 6, 6), p = bg.attributes.position;
    for (let i = 0; i < p.count; i++) { const y = p.getY(i) / .6, b = .07 * (1 - y * y); p.setX(i, p.getX(i) * (1 + b) + (rnd() - .5) * .012); p.setZ(i, p.getZ(i) * (1 + b) + (rnd() - .5) * .012); }
    bg.computeVertexNormals(); const m = new THREE.Mesh(bg, fab); m.position.y = .72; m.castShadow = true; g.add(m);
  }
  const top = kind === 'crates' ? .82 : 1.32;
  for (const s of [-.32, .32]) for (const ax of [0, 1]) { const m = new THREE.Mesh(new THREE.BoxGeometry(ax ? 1.36 : .07, top - .05, ax ? .07 : 1.36), strap); m.position.set(ax ? 0 : s, (top + .1) / 2, ax ? s : 0); g.add(m); }
  g.userData.top = top + .02;
  return g;
}
// Xoay một xương để xương con của nó chỉ về điểm đích (toạ độ thế giới).
function aim(bone, child, target) {
  const a = bone.getWorldPosition(V3(0, 0, 0)), c = child.getWorldPosition(V3(0, 0, 0)), from = c.sub(a).normalize(), to = target.clone().sub(a).normalize();
  if (from.lengthSq() < 1e-6 || to.lengthSq() < 1e-6) return;
  const q = new THREE.Quaternion().setFromUnitVectors(from, to), w = bone.getWorldQuaternion(new THREE.Quaternion()), pw = bone.parent.getWorldQuaternion(new THREE.Quaternion());
  bone.quaternion.copy(pw.invert().multiply(q.multiply(w))); bone.updateWorldMatrix(false, true);
}
function bonesOf(root) {
  const b = {}; root.traverse(o => { if (!o.isBone) return; const m = /(?:^|:|mixamorig)(LeftArm|LeftForeArm|LeftHand|RightArm|RightForeArm|RightHand|Spine2|Head)$/.exec(o.name); if (m && !b[m[1]]) b[m[1]] = o; });
  return b;
}

export class AirDrop {
  constructor(B, e, H) {
    this.B = B; this.e = e; this.H = H; this.t = 0; this.loads = []; this.R = B.R;
    const S = B.S, men = e.kind === 'paradrop', at = V3(e.at[0], 0, e.at[1]);
    const from = e.from ? V3(e.from[0], 0, e.from[1]) : at.clone().add(V3(-300, 0, 0));
    this.dir = at.clone().sub(from).setY(0).normalize(); this.men = men;
    this.alt = H(at.x, at.z) + (e.altitude ?? (men ? 180 : 130));
    this.vd = DESCENT[e.kind]; this.n = e.count ?? (men ? 6 : 4); this.gap = men ? .85 : .35;
    // cả loạt phải rơi gọn trong bãi dựng: nếu cảnh nhỏ thì nhảy dồn hơn (hai cửa hai bên, như lính dù thật nhảy cả hai cửa)
    const sz = B.stage?.terrain?.size, fit = sz ? .5 * Math.min(sz[0], sz[1]) : 1e9;
    if (this.n > 1) this.gap = Math.max(.18, Math.min(this.gap, fit / (SPEED * (this.n - 1))));
    this.doors = men && this.gap < .6;
    // điểm thả lùi về trước khu thả một quãng bằng đà bay tới của hàng sau khi rời máy bay
    // quãng hàng còn lao tới sau khi rời máy bay: tính đúng bằng cùng công thức rơi ở step(), để kiện giữa hàng rơi đúng khu thả
    let throwAhead = 0; { let v = SPEED * .93, age = 0, y = this.alt - H(at.x, at.z), vy = -1; const dt = 1 / 30;
      while (y > 0 && age < 120) { age += dt; const k = Math.min(1, Math.max(0, (age - .7) / 1.5)); v *= Math.exp(-dt * (.35 + 2.2 * k)); vy += k > .05 ? (-DESCENT[e.kind] - vy) * Math.min(1, dt * 2.6 * k) : -9.8 * dt; vy = Math.max(vy, -30); throwAhead += v * dt; y += vy * dt; } }
    const stick = SPEED * this.gap * (this.n - 1);
    const release = at.clone().addScaledVector(this.dir, -throwAhead - stick / 2);
    const lead = 3.5;   // giây bay từ lúc vào khung tới điểm thả đầu
    this.start = release.clone().addScaledVector(this.dir, -SPEED * lead); this.tRel = lead;
    const pl = makeTransport({ type: e.aircraft, nation: (men ? (e.side === 'b' ? B.sideB : B.sideA)?.nat : B.sideA?.nat) || 'us' });
    this.plane = new THREE.Group(); this.plane.add(pl); this.ac = pl; S.scene.add(this.plane);
    this.plane.rotation.y = Math.atan2(-this.dir.x, -this.dir.z);
    this.color = CANOPY_COLORS[e.canopy || 'olive'];
    this.place(0);
    const cp = S.cam.position;
    (window.__ev = window.__ev || []).push({ t: S.T, kind: 'plane', gain: .85, seconds: lead + this.n * this.gap + 6, pan: Math.max(-1, Math.min(1, (at.x - cp.x) / 40)) });
    B.setHint(this.plane.position, S.T ? B.t + lead + 2 : B.t + lead + 2, this.plane);
  }
  place(t) { const p = this.start.clone().addScaledVector(this.dir, SPEED * t); this.plane.position.set(p.x, this.alt + Math.sin(t * .7) * .4, p.z); this.plane.rotation.z = Math.sin(t * .5) * .02; }
  spawn(i) {
    const B = this.B, S = B.S, R = this.R, ud = this.ac.userData;
    this.plane.updateMatrixWorld(true);
    const p = ud.exit.clone().applyMatrix4(this.ac.matrixWorld).add(V3((R() - .5) * .3, 0, (R() - .5) * .3));
    if (this.doors) p.add(V3(this.dir.z, 0, -this.dir.x).multiplyScalar(i % 2 ? 1.7 : -1.7));
    const L = { i, age: 0, pos: p, vel: this.dir.clone().multiplyScalar(SPEED * .93).add(V3((R() - .5) * 1.5, -1, (R() - .5) * 1.5)), k: 0, landed: false, col: 0, ph: R() * 6, sway: V3(0, 0, 0) };
    L.P = new THREE.Group(); S.scene.add(L.P);
    if (this.men) {
      const sd = this.e.side === 'b' ? 1 : 0, side = sd ? B.sideB : B.sideA;
      const row = { id: 'para_' + i, role: 'soldier', side: side?.id, skin: ['tan', 'olive', 'brown', 'fair'][i % 4], keys: [{ f: 0, at: 'stand1', pose: 'stand' }] };
      const a = S.makeActor(row, 400 + i * 7, B.sc, S.tl); S.actors = S.actors.filter(o => o !== a);
      a.dead = false; a.sd = sd; a.para = true; L.a = a; L.bones = bonesOf(a.root); B.setAct(a, ['pose_stand']);
      L.chute = makeChute(10.6, this.color, 30, 6.2); L.drop = 2.35;   // T-10: dù 35 ft, dây treo ~ 6 m
      const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(12), 3));
      L.risers = new THREE.LineSegments(rg, new THREE.LineBasicMaterial({ color: 0x3e3d30 })); S.scene.add(L.risers);
    } else {
      L.load = cargoBundle(this.e.cargo || 'a22', R); L.P.add(L.load); L.chute = makeChute(18, this.color, 32, 9.5); L.drop = 2.6 + L.load.userData.top;   // G-12: dù hàng 64 ft
      L.load.position.y = -L.drop;
      const pts = []; for (const [x, z] of [[-.6, -.6], [.6, -.6], [.6, .6], [-.6, .6]]) pts.push(0, 0, 0, x, -2.6, z);
      const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); L.P.add(new THREE.LineSegments(rg, new THREE.LineBasicMaterial({ color: 0x3e3d30 })));
    }
    L.P.add(L.chute); L.chute.scale.set(.05, .05, .05);
    L.P.position.copy(p).add(V3(0, L.drop, 0));
    this.loads.push(L);
    if (i === 0) this.B.setHint(L.P.position, this.B.t + 9, L.P);
  }
  // bước nhỏ ≤ 1/30 s để đường rơi giống nhau ở mọi tốc độ khung hình, mỗi kiện rời máy bay đúng lúc của nó
  update(dt) { let left = Math.max(0, dt); while (left > 1e-6) { const h = Math.min(left, 1 / 30); left -= h; this.tick(h); } }
  tick(dt) {
    const B = this.B, S = B.S, H = this.H; this.t += dt; const t = this.t, ud = this.ac.userData;
    if (this.plane.parent) {
      this.place(t); ud.update?.(t);
      const last = this.tRel + (this.n - 1) * this.gap, open = THREE.MathUtils.clamp(Math.min((t - this.tRel + 3) / 1.5, (last + 3 - t) / 1.5), 0, 1); ud.openRamp?.(open);
      while (this.loads.length < this.n && t >= this.tRel + this.loads.length * this.gap) this.spawn(this.loads.length);
      if (t > last + 14) S.scene.remove(this.plane);
    }
    for (const L of this.loads) this.step(L, dt);
  }
  step(L, dt) {
    const H = this.H, B = this.B; L.age += dt;
    const g = H(L.pos.x, L.pos.z);
    if (!L.landed) {
      // dây mở dù kéo dù ra sau ~0,7 s, dù bung đầy trong ~1,5 s rồi thở nhẹ
      L.k = THREE.MathUtils.clamp((L.age - .7) / 1.5, 0, 1);
      const k = L.k, s = k < 1 ? THREE.MathUtils.smoothstep(k, 0, 1) : 1, breath = 1 + .025 * Math.sin(L.age * 2.6 + L.ph) * k;
      L.chute.scale.set(.06 + .94 * s * breath * (1 + .08 * Math.sin(k * Math.PI)), .55 + .45 * s, .06 + .94 * s * breath);
      const hd = Math.exp(-dt * (.35 + 2.2 * k)); L.vel.x *= hd; L.vel.z *= hd;
      L.vel.y += k > .05 ? (-this.vd - L.vel.y) * Math.min(1, dt * 2.6 * k) : -9.8 * dt;
      L.vel.y = Math.max(L.vel.y, -30);
      L.pos.addScaledVector(L.vel, dt);
      const sw = .1 * k; L.P.rotation.set(Math.sin(L.age * 1.6 + L.ph) * sw, 0, Math.cos(L.age * 1.25 + L.ph) * sw * .8);
      L.P.position.copy(L.pos).add(V3(0, L.drop, 0));
      if (L.pos.y <= g + .02 && L.age > 1) {
        L.landed = true; L.pos.y = g; L.landT = L.age; L.P.rotation.set(0, 0, 0);
        const cp = S_cam(B); (window.__ev = window.__ev || []).push({ t: B.S.T, kind: 'thud', gain: this.men ? .35 : .7, pan: Math.max(-1, Math.min(1, (L.pos.x - cp.x) / 24)) });
        L.drift = Math.atan2(this.dir.x, this.dir.z);
      }
    } else {
      // dù đổ nghiêng theo chiều gió và xẹp, dây chùng
      const c = THREE.MathUtils.smoothstep(L.age - L.landT, 0, 2.6);
      L.P.position.set(L.pos.x, g + L.drop, L.pos.z);
      // vải dù sụp xuống thành một tấm nằm bẹp trên đất, kéo dài về phía gió (không dựng đứng như cái quạt)
      const cn = L.chute.userData.canopy, sy = 1 - .95 * c, gl = -L.drop + .04, k2 = c * c;
      L.chute.rotation.set(0, L.drift, 0); L.chute.scale.set(1, 1, 1); L.chute.position.y = 0;
      cn.scale.set(1 + .18 * c, sy, 1 + .4 * c);
      cn.position.set(0, cn.userData.y0 + (gl - sy * cn.userData.minY - cn.userData.y0) * (.35 * c + .65 * k2), (L.chute.userData.R * .95 + 1.2) * c);
      cn.rotation.x = Math.sin(c * Math.PI) * .45;
      L.chute.userData.lines.material.opacity = .75 * (1 - c);
    }
    if (L.a) this.stepMan(L, dt, g);
  }
  stepMan(L, dt, g) {
    const B = this.B, a = L.a, yaw = Math.atan2(this.dir.x, this.dir.z);
    a.mixer.update(dt);
    if (!L.landed) {
      a.pos.set(L.pos.x, 0, L.pos.z); a.pz = L.pos.z; a.yaw = yaw; a.root.rotation.set(L.P.rotation.x * .6, yaw, L.P.rotation.z * .6); a.root.position.copy(L.pos);
      // hai tay nắm dây đai trên vai, khuỷu hơi co
      const b = L.bones; a.root.updateMatrixWorld(true);
      const top = L.P.position.clone(), head = b.Head ? b.Head.getWorldPosition(V3(0, 0, 0)) : L.pos.clone().add(V3(0, 1.7, 0));
      for (const [s, arm, fore, hand] of [[1, b.LeftArm, b.LeftForeArm, b.LeftHand], [-1, b.RightArm, b.RightForeArm, b.RightHand]]) {
        if (!arm || !fore || !hand) continue; const sh = arm.getWorldPosition(V3(0, 0, 0)), grip = sh.clone().lerp(top, .32).add(V3(0, .05, 0));
        const elbow = sh.clone().lerp(grip, .5).add(sh.clone().sub(head).setY(0).normalize().multiplyScalar(.12));
        aim(arm, fore, elbow); aim(fore, hand, grip);
      }
      this.setRisers(L, b);
    } else {
      const since = L.age - L.landT;
      if (!L.phase) { L.phase = 'roll'; B.setAct(a, ['move_roll', 'once_hit_dirt'], true); }
      if (L.phase === 'roll' && since > 1.1) { L.phase = 'up'; B.setAct(a, ['once_get_up', 'pose_crouch'], true); }
      if (L.phase === 'up' && since > 2.6) { L.phase = 'stand'; B.setAct(a, ['pose_hold_rifle', 'pose_stand']); }
      const roll = THREE.MathUtils.clamp(since / 1.1, 0, 1), fwd = this.dir.clone().multiplyScalar(1.4 * Math.sin(roll * Math.PI / 2));
      a.root.rotation.set(0, yaw, 0); a.root.position.set(L.pos.x + fwd.x, g, L.pos.z + fwd.z); a.pos.set(a.root.position.x, 0, a.root.position.z); a.pz = a.root.position.z;
      if (L.risers.visible) { this.setRisers(L, L.bones); if (since > 2.2) L.risers.visible = false; }
    }
  }
  setRisers(L, b) {
    const p = L.risers.geometry.attributes.position, top = L.P.position.clone().add(L.chute.position);
    let i = 0; for (const arm of [b.LeftArm, b.RightArm]) { const sh = arm ? arm.getWorldPosition(V3(0, 0, 0)) : L.pos.clone().add(V3(0, 1.45, 0)); p.setXYZ(i++, top.x, top.y, top.z); p.setXYZ(i++, sh.x, sh.y, sh.z); }
    p.needsUpdate = true; L.risers.geometry.computeBoundingSphere();
  }
}
function S_cam(B) { return B.S.cam.position; }
