// Hiệu ứng: lửa, khói, nổ (cầu lửa, sóng xung kích, bụi, mảnh văng), ánh lửa nòng súng, đạn vạch sáng, tia lửa. Mọi hạt do mã sinh, theo thời gian cố định để dựng phim lặp lại được.
import * as THREE from 'three';
import { rng, fbm3 } from './nature.js';
const fb = (x, y, z, o) => fbm3(x, y, z, o);
function puffTex(kind, variant = 0) {
  const S = 256, c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'), id = x.createImageData(S, S), z0 = variant * 7.31 + kind.length * 1.7;
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const u = (i / S - .5) * 2, v = (j / S - .5) * 2, r = Math.hypot(u, v);
    // domain warp: tạo cuộn xoáy như khói thật
    const wx = fb(i * .02 + z0, j * .02, 3.1, 3) - .5, wy = fb(i * .02, j * .02 + z0, 7.7, 3) - .5;
    const n = fb(i * .035 + wx * 2.4, j * .035 + wy * 2.4, z0, 5), n2 = fb(i * .08 + wx * 3, j * .08 + wy * 3, z0 + 5, 4);
    const k = (j * S + i) * 4; let rr = 255, gg = 255, bb = 255, a = 0;
    if (kind === 'smoke') {
      const edge = Math.max(0, 1 - r * (1.02 + wx * .5)), core = Math.pow(edge, .9) * (.35 + n * 1.25); a = Math.max(0, Math.min(1, (core - .08) * 1.6));
      const shade = .55 + .6 * n2 - .25 * (v + .3); rr = gg = bb = Math.max(0, Math.min(255, 255 * shade)); rr *= 1.02; bb *= .96;
    } else if (kind === 'fire') {
      const hot = Math.max(0, 1 - r * (1.05 + wy * .6)) * (.45 + n * 1.2); a = Math.max(0, Math.min(1, hot * 1.15));
      const h = Math.min(1, hot * 1.3); // thang màu lửa: trắng vàng -> cam -> đỏ sẫm
      rr = 255 * Math.min(1, .55 + h * 1.2); gg = 255 * Math.max(0, Math.min(1, (h - .15) * 1.25)); bb = 255 * Math.max(0, Math.min(1, (h - .62) * 2.2));
    } else if (kind === 'flash') {
      const ang = Math.atan2(v, u), star = Math.pow(Math.abs(Math.cos(ang * 2.5 + variant)), 10) * .9 + .35, edge = Math.max(0, 1 - r * (1. + .55 * (1 - star)));
      a = Math.min(1, Math.pow(edge, 1.6) * 1.8); const h = Math.min(1, edge * 1.4); rr = 255; gg = 255 * (.75 + .25 * h); bb = 255 * (.35 + .65 * h * h);
    } else { const e = Math.max(0, 1 - r); a = Math.min(1, Math.pow(e, 1.4) * 2.2); }
    id.data[k] = rr; id.data[k + 1] = gg; id.data[k + 2] = bb; id.data[k + 3] = a * 255;
  }
  // DataTexture thay CanvasTexture: không phụ thuộc đường tải canvas -> GPU (Electron/ANGLE làm mất kênh alpha thành ô vuông nâu)
  const W = id.width, Hh = id.height, src = id.data, dat = new Uint8Array(src.length); for (let y = 0; y < Hh; y++) dat.set(src.subarray(y * W * 4, (y + 1) * W * 4), (Hh - 1 - y) * W * 4);
  const t = new THREE.DataTexture(dat, W, Hh, THREE.RGBAFormat); t.colorSpace = THREE.SRGBColorSpace; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 4; t.needsUpdate = true; return t;
}
const TEX = {};
const NV = 4;
const sm = (kind, add, vi) => { const key = kind + add + vi; return TEX[key] || (TEX[key] = new THREE.SpriteMaterial({ map: puffTex(kind, vi), transparent: true, depthWrite: false, blending: add ? THREE.AdditiveBlending : THREE.NormalBlending, fog: true })); };
export class FX {
  constructor(scene, seed = 1) { this.scene = scene; this.R = rng(seed * 977 + 3); this.parts = []; this.lights = []; this.chunks = []; this.tracers = []; this.ev = []; this.t = 0; this.srcs = []; this.pool = []; }
  _sprite(kind, add) { const m = sm(kind, add, (this.R() * NV) | 0).clone(); const s = new THREE.Sprite(m); this.scene.add(s); return s; }
  puff(kind, p, v, life, s0, s1, col0, col1, add = false, a0 = .8, drag = .4, buoy = 0) { const s = this._sprite(kind, add); s.position.copy(p); s.material.color.set(col0); s.material.rotation = this.R() * 6.28; this.parts.push({ s, v: v.clone(), life, age: 0, s0, s1, c0: new THREE.Color(col0), c1: new THREE.Color(col1), a0, drag, buoy, add, rot: (this.R() - .5) * .8 }); }
  smoke(p, size = 1, up = 1.4, dark = true) { const R = this.R; this.puff('smoke', p.clone().add(new THREE.Vector3((R() - .5) * size * .4, 0, (R() - .5) * size * .4)), new THREE.Vector3((R() - .5) * .5 + .25, up * (.8 + R() * .5), (R() - .5) * .4), 5 + R() * 3, size * .7, size * 3.6, dark ? 0x57524b : 0x9a958e, dark ? 0x8f8a82 : 0xaaa59c, false, dark ? .4 : .42, .25, .05); }   /* khói không được chiếu sáng: màu quá tối thành cục đen tròn giữa trời; khói xám nâu, mờ dần sang xám nhạt */
  fire(p, size = 1) { const R = this.R; this.puff('fire', p.clone().add(new THREE.Vector3((R() - .5) * size * .5, 0, (R() - .5) * size * .5)), new THREE.Vector3((R() - .5) * .6, 1.6 + R() * 1.2, (R() - .5) * .6), .55 + R() * .35, size * .9, size * .25, 0xffd070, 0xd83a0a, true, .95, .5, 1.6); }
  muzzle(p, dir, loud = 1, info = null) { if (info !== false) this.emit((info && info.kind) || 'rifle', p, .55 * loud, 0, info); /* info: { kind, gun, nat } để Muse chọn đúng tiếng súng của nước đó; false = không phát tiếng (nguồn đã tự phát) */ const L = new THREE.PointLight(0xffc070, 18, 9, 2); L.position.copy(p); this.scene.add(L); this.lights.push({ L, life: .07, age: 0, i0: 18 }); this.puff('flash', p.clone().addScaledVector(dir, .18), new THREE.Vector3(), .06, .6, .9, 0xffffff, 0xffb060, true, 1, 0, 0); const R = this.R; for (let i = 0; i < 2; i++) this.puff('smoke', p.clone().addScaledVector(dir, .5), dir.clone().multiplyScalar(1.2).add(new THREE.Vector3(0, .3, 0)), 1.2, .15, .6, 0xaaa59c, 0xcfcac2, false, .35, 1.2, .2); }
  explosion(p, power = 1) { this.emit('shell', p, .7 * Math.min(1.3, power), -.85); const R = this.R, up = new THREE.Vector3(0, 1, 0);
    const L = new THREE.PointLight(0xffa850, 90 * power, 30 * power, 1.8); L.position.copy(p).y += 1.2; this.scene.add(L); this.lights.push({ L, life: .55, age: 0, i0: 90 * power });
    for (let i = 0; i < 14; i++) { const d = new THREE.Vector3((R() - .5) * 2, R() * 1.4, (R() - .5) * 2).normalize().multiplyScalar((2 + R() * 5) * power); this.puff('fire', p.clone().add(new THREE.Vector3(0, .5, 0)), d, .5 + R() * .5, 1.3 * power, 3.6 * power, 0xfff0c0, 0xd23c08, true, 1, 1.8, 1); }
    for (let i = 0; i < 9; i++) { const a = R() * 6.28, d = new THREE.Vector3(Math.cos(a) * (2 + R() * 4) * power, 1.2 + R() * 4, Math.sin(a) * (2 + R() * 4) * power); this.puff('smoke', p.clone().add(new THREE.Vector3(0, .6, 0)), d, 3 + R() * 2.5, 1.0 * power, 3.4 * power, 0x3a3631, 0x77726a, false, .5, 1.4, .8); }
    for (let i = 0; i < 7; i++) { const a = R() * 6.28, d = new THREE.Vector3(Math.cos(a) * (5 + R() * 8) * power, .4 + R() * 1.2, Math.sin(a) * (5 + R() * 8) * power); this.puff('smoke', p.clone().add(new THREE.Vector3(0, .25, 0)), d, 1.6 + R() * 1.4, 1.0 * power, 3.2 * power, 0x5a4a38, 0x7a6a52, false, .4, 2.4, .2); }
    for (let i = 0; i < 12; i++) { const a = R() * 6.28, d = new THREE.Vector3(Math.cos(a) * (.6 + R() * 1.2) * power, 5 + R() * 6 * power, Math.sin(a) * (.6 + R() * 1.2) * power); this.puff('smoke', p.clone().add(new THREE.Vector3(0, .4 + i * .35, 0)), d, 4.5 + R() * 3, 1.4 * power, 4.6 * power, 0x26221e, 0x6a655d, false, .6, .9, .9); }
    for (let i = 0; i < 10; i++) { const d = new THREE.Vector3((R() - .5) * 1.2, 4 + R() * 7, (R() - .5) * 1.2).multiplyScalar(power); this.puff('fire', p.clone().add(new THREE.Vector3(0, .5, 0)), d, .7 + R() * .5, 1.6 * power, 2.6 * power, 0xfff2c8, 0xb8300a, true, .95, 1.1, .6); }
    for (let i = 0; i < 16; i++) { const a = i / 16 * 6.28 + R() * .3, d = new THREE.Vector3(Math.cos(a) * (9 + R() * 6) * power, .25, Math.sin(a) * (9 + R() * 6) * power); this.puff('smoke', p.clone().add(new THREE.Vector3(0, .35, 0)), d, 2.4 + R() * 1.4, 1.2 * power, 4.2 * power, 0x7a6a54, 0x9a8a72, false, .5, 2.2, .1); }
    for (let i = 0; i < 24; i++) { const a = R() * 6.28, sp = (3 + R() * 10) * power; this.puff('spark', p.clone().add(new THREE.Vector3(0, .5, 0)), new THREE.Vector3(Math.cos(a) * sp, 4 + R() * 11 * power, Math.sin(a) * sp), .8 + R() * 1.0, .1, .03, 0xffe6a8, 0xff6a18, true, 1, .4, -7); }
    for (let i = 0; i < 26; i++) { const g = new THREE.Mesh(new THREE.IcosahedronGeometry(.05 + R() * .09, 0), new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL(.07, .3, .1 + R() * .15), roughness: 1 })); g.position.copy(p).y += .3; const a = R() * 6.28, sp = (4 + R() * 9) * power; this.scene.add(g); this.chunks.push({ g, v: new THREE.Vector3(Math.cos(a) * sp * (.4 + R() * .6), 5 + R() * 10 * power, Math.sin(a) * sp * (.4 + R() * .6)), w: new THREE.Vector3(R() * 9, R() * 9, R() * 9), life: 2.6 }); }
    const ring = new THREE.Mesh(new THREE.RingGeometry(.9, 1, 48), new THREE.MeshBasicMaterial({ color: 0xe8dcc8, transparent: true, opacity: .5, side: THREE.DoubleSide, depthWrite: false })); ring.rotation.x = -Math.PI / 2; ring.position.copy(p).y += .08; this.scene.add(ring); this.chunks.push({ ring, life: .6, age: 0, power });
    const scorch = new THREE.Mesh(new THREE.CircleGeometry(1.8 * power, 24), new THREE.MeshBasicMaterial({ color: 0x0d0b09, transparent: true, opacity: .6, depthWrite: false })); scorch.rotation.x = -Math.PI / 2; scorch.position.copy(p).y += .03; this.scene.add(scorch); }
  tracer(a, b, speed = 120, col = 0xffd060) { const len = a.distanceTo(b), dir = b.clone().sub(a).normalize(), g = new THREE.CylinderGeometry(.012, .012, 1.2, 5); g.rotateX(Math.PI / 2); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: .95, blending: THREE.AdditiveBlending, depthWrite: false, fog: false })); m.position.copy(a); m.lookAt(b); this.scene.add(m); this.tracers.push({ m, a: a.clone(), dir, len, sp: speed, d: 0 }); }
  sparks(p, n = 8) { for (let i = 0; i < n; i++) { const R = this.R; this.puff('spark', p, new THREE.Vector3((R() - .5) * 5, R() * 4, (R() - .5) * 5), .3 + R() * .3, .12, .03, 0xffe0a0, 0xff7020, true, 1, .5, -2); } }
  emit(kind, p, gain = 1, off = 0, info = null) { this.onEvent && this.onEvent(kind, p, gain, off, info); }
  at(t, fn) { this.ev.push({ t, fn, done: false }); }
  addSource(kind, p, size = 1, rate = 14) { this.srcs.push({ kind, p, size, rate, acc: 0 }); }
  update(dt) { this.t += dt;
    for (const e of this.ev) if (!e.done && this.t >= e.t) { e.done = true; e.fn(this); }
    for (const s of this.srcs) { s.acc += dt * s.rate; while (s.acc >= 1) { s.acc -= 1; if (s.kind === 'fire') { this.fire(s.p, s.size); if (this.R() < .5) this.smoke(s.p.clone().add(new THREE.Vector3(0, 1.4 * s.size, 0)), s.size * 1.2); } else this.smoke(s.p, s.size, 2.0, s.kind !== 'whitesmoke'); } }
    for (let i = this.parts.length - 1; i >= 0; i--) { const q = this.parts[i]; q.age += dt; const u = q.age / q.life; if (u >= 1) { this.scene.remove(q.s); q.s.material.dispose(); this.parts.splice(i, 1); continue; }
      q.v.multiplyScalar(Math.exp(-q.drag * dt)); q.v.y += q.buoy * dt; q.s.position.addScaledVector(q.v, dt); const sz = q.s0 + (q.s1 - q.s0) * (1 - Math.pow(1 - u, 2)); q.s.scale.set(sz, sz, 1); q.s.material.color.copy(q.c0).lerp(q.c1, Math.min(1, u * 1.4)); q.s.material.opacity = q.a0 * (u < .1 ? u / .1 : 1) * Math.pow(1 - u, q.add ? 1.2 : .8); q.s.material.rotation += q.rot * dt; }
    for (let i = this.lights.length - 1; i >= 0; i--) { const l = this.lights[i]; l.age += dt; if (l.age >= l.life) { this.scene.remove(l.L); l.L.dispose?.(); this.lights.splice(i, 1); } else l.L.intensity = l.i0 * Math.pow(1 - l.age / l.life, 2); }
    for (let i = this.chunks.length - 1; i >= 0; i--) { const c = this.chunks[i]; if (c.ring) { c.age += dt; const u = c.age / c.life; if (u >= 1) { this.scene.remove(c.ring); this.chunks.splice(i, 1); continue; } const r = 1 + u * 14 * c.power; c.ring.scale.set(r, r, 1); c.ring.material.opacity = .5 * (1 - u); continue; }
      c.life -= dt; c.v.y -= 14 * dt; c.g.position.addScaledVector(c.v, dt); c.g.rotation.x += c.w.x * dt; c.g.rotation.y += c.w.y * dt; if (c.g.position.y < .05) { c.g.position.y = .05; c.v.set(0, 0, 0); c.w.set(0, 0, 0); } if (c.life <= 0) { this.scene.remove(c.g); this.chunks.splice(i, 1); } }
    for (let i = this.tracers.length - 1; i >= 0; i--) { const t = this.tracers[i]; t.d += t.sp * dt; if (t.d >= t.len) { this.scene.remove(t.m); this.tracers.splice(i, 1); continue; } t.m.position.copy(t.a).addScaledVector(t.dir, t.d); } }
}
