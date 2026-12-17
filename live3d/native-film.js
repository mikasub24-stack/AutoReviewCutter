// Máy quay kiểu phim cho cảnh trận đánh dựng theo kịch bản (nativeStage.battle).
// Kịch bản chỉ cần một góc toàn để mở cảnh; khi render, mỗi diễn biến (đơn vị đi, bắn, ngã, pháo, thả dù, trực thăng)
// được cắt thành cú máy riêng: toàn → trung bám theo → qua vai → phản ứng, không lặp cùng cỡ cảnh liền nhau.
// Máy luôn ở một phía của trục hai phe (luật 180°), chuyển động mượt (không giật), luôn nhìn vào chủ thể đang sống,
// không đặt máy trong rừng hay sau tán cây che mất chủ thể.
import * as THREE from 'three';
import { unitAt } from './native-battle-plan.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const MIN_SHOT = 2.6, MAX_SHOT = 6.5;   // giây

export class NativeFilm {
  constructor(S, B, stage) {
    this.S = S; this.B = B; this.stage = stage; this.dur = Math.max(1, S.dur || 10);
    const H = (x, z) => (S.env?.hgt ? S.env.hgt(x, z) : 0); this.H = H;
    const plan = B.plan, cam0 = stage.cameras[0];
    // trục hai phe
    const side = sd => { const us = plan.units.filter(u => (u.side === 'b') === sd); const c = V3(0, 0, 0); for (const u of us) { const s = unitAt(u, 0); c.x += s.x; c.z += s.z; } return us.length ? c.multiplyScalar(1 / us.length) : c; };
    const A = side(false), Bc = side(true); this.mid = A.clone().add(Bc).multiplyScalar(.5);
    const line = Bc.clone().sub(A).setY(0); if (line.lengthSq() < 1) line.set(0, 0, 1); line.normalize();
    let perp = V3(line.z, 0, -line.x); const e0 = V3(...cam0.eye).sub(this.mid).setY(0); if (perp.dot(e0) < 0) perp.negate(); this.perp = perp;
    this.span = Math.max(20, A.distanceTo(Bc));
    // rừng và tán cây để tránh đặt máy
    this.groves = (stage.objects || []).filter(o => o.kind === 'grove' && o.area && o.height && o.height[1] > 1.2).map(o => { const at = o.at || [0, 0, 0], w = o.area[0] / 2 + 1, d = o.area[1] / 2 + 1; return [at[0] - w, at[2] - d, at[0] + w, at[2] + d, o.height[1]]; });
    // lều, nhà cũng che tầm nhìn: tính như vật chắn để máy không đứng sau lều mà quay
    for (const o of stage.objects || []) if (o.kind === 'shelter' && o.at && o.size) { const r = Math.max(o.size[0], o.size[2]) / 2 + .6; this.groves.push([o.at[0] - r, o.at[2] - r, o.at[0] + r, o.at[2] + r, o.size[1]]); }
    // tán cây chìa ra khỏi mép khu rừng vài mét: máy không đứng dưới tán (cành lọt ngang khung khi ngửa máy nhìn lên)
    this.crowns = this.groves.map(r => { const pad = r[4] > 3 ? Math.min(6, Math.max(2.5, r[4] * .32)) : 1.8;   /* bụi thấp cũng chừa khoảng: máy đứng sát bụi thì lá to che nửa khung */ return [r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad, r[4] + 1.5]; });
    const size = stage.terrain?.size; this.half = size ? [size[0] / 2 - 5, size[1] / 2 - 5] : null;
    this.cam0 = cam0;
    this.shots = this.plan(plan, cam0);
    this.eye = null; this.aim = null; this.cur = -1;
  }
  // danh sách cú máy theo diễn biến
  plan(plan, cam0) {
    const beats = [];
    for (const u of plan.units) for (const [i, k] of u.keys.entries()) {
      const nx = u.keys[i + 1], moving = ['move', 'advance', 'retreat'].includes(k.do) && nx;
      const kind = u.kind === 'helicopter' ? 'veh' : moving ? (k.do === 'retreat' ? 'retreat' : 'move') : k.do === 'fire' || (k.do === 'prone' && k.target) ? 'fire' : k.losses ? 'loss' : k.do === 'hold' ? 'hold' : 'fire';
      if (kind === 'hold' && i === 0) continue;
      // quân nấp trong rừng thì máy không quay được (chỉ thấy tán lá): bỏ nhịp đó, trừ khi nó đang đi ra khỏi rừng
      let p0 = k.p;
      { const a = unitAt(u, k.p), b2 = nx ? unitAt(u, nx.p) : a; if (this.inGrove(a.x, a.z) && this.inGrove(b2.x, b2.z)) continue;
        // đi từ trong rừng ra: cắt vào lúc quân vừa ló ra bìa rừng, không quay tán lá trống
        if (this.inGrove(a.x, a.z) && nx) for (let q = k.p; q <= nx.p; q += (nx.p - k.p) / 40) { const c = unitAt(u, q); if (!this.inGrove(c.x, c.z)) { p0 = q; break; } } }
      beats.push({ p: p0, kind: k.losses ? 'loss' : kind, unit: u, target: k.target, w: u.kind === 'helicopter' ? 3 : moving ? 2 : k.losses ? 3 : 1 });
    }
    for (const e of plan.events || []) beats.push({ p: e.p, kind: e.kind === 'airdrop' || e.kind === 'paradrop' ? 'drop' : 'blast', ev: e, w: e.kind === 'airdrop' || e.kind === 'paradrop' ? 5 : 2 });
    beats.sort((a, b) => a.p - b.p || b.w - a.w);
    // gộp các nhịp quá sát: giữ nhịp quan trọng hơn
    const secs = p => p / 100 * this.dur, keep = [];
    for (const b of beats) { const last = keep[keep.length - 1]; if (last && secs(b.p - last.p) < MIN_SHOT) { if (b.w > last.w) keep[keep.length - 1] = { ...b, p: last.p }; continue; } keep.push(b); }
    const shots = [{ p: 0, type: 'establish', cam0 }];
    const first = keep.length ? keep[0].p : 100;
    if (secs(first) < MIN_SHOT && keep.length) keep[0] = { ...keep[0], p: Math.min(100, MIN_SHOT / this.dur * 100) };
    const alt = { move: ['track', 'front'], retreat: ['track', 'wide'], fire: ['ots', 'reaction'], loss: ['medium', 'wide'], hold: ['medium', 'wide'], blast: ['reaction', 'wide'], veh: ['veh', 'wide'], drop: ['lookup', 'descent', 'landing'] };
    for (const [i, b] of keep.entries()) {
      const end = i + 1 < keep.length ? keep[i + 1].p : 100, len = secs(end - b.p), types = alt[b.kind];
      const n = b.kind === 'drop' ? Math.max(1, Math.min(3, Math.floor(len / MIN_SHOT))) : len > MAX_SHOT ? Math.min(types.length, Math.ceil(len / MAX_SHOT)) : 1;
      for (let j = 0; j < n; j++) {
        let type = types[j % types.length];
        const prev = shots[shots.length - 1];
        if (prev.type === type || (prev.type === 'establish' && type === 'wide')) type = types[(j + 1) % types.length] === type ? 'medium' : types[(j + 1) % types.length];
        shots.push({ p: b.p + (end - b.p) * j / n, type, beat: b });
      }
    }
    return shots;
  }
  unitCentre(def) { const u = this.B.unitById(def.id); return u ? this.B.centre(u) : (s => [s.x, s.z])(unitAt(def, this.B.pNow())); }
  inGrove(x, z) { return this.groves.some(r => r[4] > 3 && x > r[0] + 1 && x < r[2] - 1 && z > r[1] + 1 && z < r[3] - 1); }
  dirOf(d) { return d?.dir ? d.dir.clone() : V3(1, 0, 0); }
  dropOf(b) { return (this.B.drops || []).find(d => d.e === b.ev); }
  // chỗ đặt máy và điểm nhìn mong muốn ở thời điểm p
  want(shot, p) {
    const H = this.H, perp = this.perp, B = this.B;
    if (shot.type === 'establish') {
      const c = shot.cam0, k = p / Math.max(1, (this.shots[1]?.p ?? 100));
      const eye = V3(...c.eye), aim = V3(...c.target); eye.lerp(aim, .07 * k); eye.y += .6 * k;
      return { eye, aim, fov: c.fov ?? 48 };
    }
    const b = shot.beat;
    if (b.ev && b.kind === 'drop') {
      const d = this.dropOf(b), at = V3(b.ev.at[0], H(b.ev.at[0], b.ev.at[1]), b.ev.at[1]);
      // máy đứng ngang đường bay (không đứng trên hàng dù rơi, dù xẹp không trùm lên máy), cùng phía với góc toàn
      const fd = this.dirOf(d), perp = V3(fd.z, 0, -fd.x); if (perp.dot(this.perp) < 0) perp.negate();
      const loads = d ? d.loads.filter(L => L.P) : [], air = loads.filter(L => !L.landed), any = loads.length ? loads : null, up = L => L.P.position.clone().add(V3(0, (L.chute.userData.lineLen || 6) * .75, 0));
      const subj = shot.type === 'lookup' ? (air.length ? up(air[0]) : d?.plane.parent ? d.plane.position.clone() : at.clone().setY(at.y + 40)) :
        shot.type === 'descent' ? (loads.length ? loads.reduce((v, L) => v.add(L.landed ? L.pos.clone().setY(H(L.pos.x, L.pos.z) + 2) : up(L)), V3(0, 0, 0)).multiplyScalar(1 / loads.length) : at.clone().setY(at.y + 8)) :
        (any ? any.reduce((v, L) => v.add(L.pos), V3(0, 0, 0)).multiplyScalar(1 / any.length).setY(at.y + 1.2) : at.clone().setY(at.y + 1.5));
      if (shot.type === 'lookup' || shot.type === 'descent') {
        const far = shot.type === 'lookup' ? 16 : 34, up = V3(0, shot.type === 'lookup' ? 1.6 : 4, 0);
        if (!shot.dirs) { const ds = []; for (const k of [0, 1, -1, 2, -2, 3, -3, 4]) { const a = k * Math.PI / 4, v = perp.clone().applyAxisAngle(V3(0, 1, 0), a); for (const f of [1, .7, 1.3]) ds.push([v, f]); } shot.dirs = ds; }
        // giữ một chỗ đứng suốt cú máy (không nhảy chỗ), chỉ đổi khi chỗ cũ bị che
        const at2 = (d0) => { const e = at.clone().addScaledVector(d0[0], far * d0[1]).add(up); e.y = Math.max(e.y, H(e.x, e.z) + up.y); return e; };
        if (shot.pick == null || !this.open(at2(shot.dirs[shot.pick]), subj)) { shot.pick = shot.dirs.findIndex(d0 => this.open(at2(d0), subj)); if (shot.pick < 0) shot.pick = 0; }
        return { eye: at2(shot.dirs[shot.pick]), aim: subj, fov: shot.type === 'lookup' ? 52 : 46, open: true };
      }
      // tiếp đất: bám một người/kiện rơi gần tâm bãi (giữ nguyên suốt cú máy), máy đặt ở mặt đất cạnh chỗ nó chạm
      if (loads.length && (shot.hero == null || (d && d.loads.length < d.n))) { let best = null, bd = 1e9; for (const L of loads) { const dd = Math.hypot(L.pos.x - at.x, L.pos.z - at.z); if (dd < bd) { bd = dd; best = L; } } shot.hero = best.i; }
      const hero = loads.find(L => L.i === shot.hero);
      if (hero) {
        const g = V3(hero.pos.x, H(hero.pos.x, hero.pos.z), hero.pos.z), aim = hero.landed ? g.clone().add(V3(0, 1, 0)) : g.clone().add(V3(0, 1 + Math.min(7, Math.max(0, hero.pos.y - g.y)) * .55, 0));   /* nhìn chỗ sắp chạm đất, người dù đi từ trên khung xuống */
        const far = d?.men ? 14 : 22, up = V3(0, d?.men ? 1.7 : 2.4, 0);
        const cand = [[perp, -.35], [perp.clone().negate(), -.35], [fd, -1], [perp, .6], [perp.clone().negate(), .6]].map(([s, k]) => g.clone().addScaledVector(s, s === fd ? 0 : far).addScaledVector(fd, far * k).add(up));
        const eye = cand.find(e => this.see(e, aim)) || cand[0]; return { eye, aim, fov: hero.landed ? 34 : 40 };   /* đứng chỗ không bị lều/bụi che */
      }
      const eye = subj.clone().addScaledVector(perp, 13).add(V3(0, 1.8, 0)); return { eye, aim: subj, fov: 36 };
    }
    if (b.ev) {   // pháo, bom, napan, khói: nhìn từ phía quân đang bị bắn hoặc toàn cảnh vùng nổ
      const at = V3(b.ev.at[0], 0, b.ev.at[1]); at.y = H(at.x, at.z);
      if (shot.type === 'wide') return { eye: at.clone().addScaledVector(perp, 45).add(V3(0, 10, 0)), aim: at.clone().add(V3(0, 2, 0)), fov: 46 };
      const toMid = this.mid.clone().sub(at).setY(0); if (toMid.lengthSq() < 1) toMid.copy(perp); toMid.normalize();
      return { eye: at.clone().addScaledVector(toMid, 22).addScaledVector(perp, 10).add(V3(0, 2.4, 0)), aim: at.clone().add(V3(0, 2.5, 0)), fov: 40 };
    }
    const u = b.unit, [cx, cz] = this.unitCentre(u), c = V3(cx, H(cx, cz), cz);
    const yaw = B.heading(u, p), fwd = V3(Math.sin(yaw), 0, Math.cos(yaw));
    if (shot.type === 'veh') { const hy = c.y + (u.altitude ?? 14); const hc = V3(cx, hy, cz); return { eye: hc.clone().addScaledVector(perp, 30).addScaledVector(fwd, 14).setY(c.y + Math.max(3, (u.altitude ?? 14) * .55)), aim: hc, fov: 40 }; }
    const tg = b.target && B.plan.units.find(x => x.id === b.target);
    const tc = tg ? (q => V3(q[0], H(q[0], q[1]), q[1]))(this.unitCentre(tg)) : c.clone().addScaledVector(fwd, 20);
    const toT = tc.clone().sub(c).setY(0); if (toT.lengthSq() < 1) toT.copy(fwd); toT.normalize();
    switch (shot.type) {
      case 'track': return { eye: c.clone().addScaledVector(perp, 13).addScaledVector(fwd, -3).add(V3(0, 3.2, 0)), aim: c.clone().addScaledVector(fwd, 3.5).add(V3(0, 1.2, 0)), fov: 36 };
      case 'front': return { eye: c.clone().addScaledVector(fwd, 15).addScaledVector(perp, 4.5).add(V3(0, 1.1, 0)), aim: c.clone().add(V3(0, 1.3, 0)), fov: 33 };
      case 'ots': return { eye: c.clone().addScaledVector(toT, -5).addScaledVector(perp, 2.6).add(V3(0, 1.9, 0)), aim: tc.clone().add(V3(0, 1, 0)), fov: 32 };
      case 'reaction': { const r = tc.clone(); return { eye: r.clone().addScaledVector(perp, 9).addScaledVector(toT, 4).add(V3(0, 1.7, 0)), aim: r.add(V3(0, 1, 0)), fov: 32 }; }
      case 'medium': return { eye: c.clone().addScaledVector(perp, 9).addScaledVector(toT, -3).add(V3(0, 1.8, 0)), aim: c.clone().add(V3(0, .9, 0)), fov: 34 };
      default: return { eye: c.clone().lerp(tc, .5).addScaledVector(perp, this.span * .6 + 10).add(V3(0, 6, 0)), aim: c.clone().lerp(tc, .5).add(V3(0, 1.5, 0)), fov: 44 };
    }
  }
  // không đặt máy trong rừng, không để tán cây che giữa máy và chủ thể, không chui xuống đất
  see(eye, aim) {   // đường nhìn không vướng lều, bụi, rừng
    for (let i = 1; i < 12; i++) { const q = eye.clone().lerp(aim, i / 12); if (this.groves.some(r => q.x > r[0] && q.x < r[2] && q.z > r[1] && q.z < r[3] && q.y < this.H(q.x, q.z) + r[4] * .85)) return false; }
    return true;
  }
  // chỗ đứng không nằm dưới tán cây và đường nhìn tới chủ thể (kể cả khi ngửa lên trời) không vướng tán
  open(eye, aim) {
    const H = this.H, half = this.half; if (half && (Math.abs(eye.x) > half[0] || Math.abs(eye.z) > half[1])) return false;
    const inC = q => this.crowns.some(r => q.x > r[0] && q.x < r[2] && q.z > r[1] && q.z < r[3] && q.y < H(q.x, q.z) + r[4]);
    if (inC(eye)) return false;
    for (let i = 1; i < 16; i++) if (inC(eye.clone().lerp(aim, i / 16))) return false;
    return true;
  }
  // đường nhìn bị sườn núi, tường/cổng/nhà của bố cục, hay người lính (khiên mây cao) sát ống kính chắn kín
  hard(eye, aim) {
    const H = this.H, len = eye.distanceTo(aim);
    for (let i = 1; i < 11; i++) { const q = eye.clone().lerp(aim, i / 12); if (q.y < H(q.x, q.z) + .1) return true; }
    const sol = this.S.env?.solids;
    if (sol?.length && len > .6) {
      const dir = aim.clone().sub(eye).normalize(), ray = this._ray = this._ray || new THREE.Raycaster();
      ray.set(eye, dir); ray.near = .05; ray.far = len - .35;
      for (const o of sol) {
        if (o.box.clone().expandByScalar(.4).containsPoint(aim)) continue;   // chính vật đang được quay
        if (!ray.ray.intersectsBox(o.box)) continue;
        if (ray.intersectObjects(o.meshes, false).length) return true;
      }
    }
    const men = []; for (const u of this.B.units || []) for (const a of u.men || []) if (!a.dead && a.pos) men.push(a);
    if (men.length) for (let i = 1; i <= 8; i++) {
      const q = eye.clone().lerp(aim, Math.min(.35, 2.2 / Math.max(1, len)) * i / 8);
      for (const a of men) { const z = a.pz ?? a.pos.z; if (Math.hypot(q.x - a.pos.x, q.z - z) < .75 && q.y < H(a.pos.x, z) + 2.45) return true; }
    }
    return false;
  }
  clear(eye, aim) {
    const H = this.H, half = this.half;
    if (half) { eye.x = Math.max(-half[0], Math.min(half[0], eye.x)); eye.z = Math.max(-half[1], Math.min(half[1], eye.z)); }
    for (let it = 0; it < 40; it++) { const g = this.crowns.find(r => eye.x > r[0] && eye.x < r[2] && eye.z > r[1] && eye.z < r[3] && eye.y < H(eye.x, eye.z) + r[4]); if (!g) break; eye.lerp(aim, .08); }
    const grove = e => { for (let i = 1; i < 12; i++) { const q = e.clone().lerp(aim, i / 12); if (this.groves.some(r => q.x > r[0] && q.x < r[2] && q.z > r[1] && q.z < r[3] && q.y < H(q.x, q.z) + r[4] * .85)) return true; } return false; };
    // bị che: nâng máy dần (tối đa ~9 m trên mặt đất); vẫn che thì tiến máy lại gần chủ thể, qua khỏi vật chắn
    const start = this.ground(eye.clone());
    for (const pull of [0, .15, .3, .45, .6]) {
      const e = start.clone().lerp(aim, pull); if (pull && e.distanceTo(aim) < 3) break; this.ground(e);
      for (let it = 0; it < 9; it++) {
        if (!grove(e) && !this.hard(e, aim)) { eye.copy(e); return eye; }
        if (e.y > H(e.x, e.z) + 9) break;   // không nâng máy thành góc nhìn từ trời xuống
        e.y += 1.2;
      }
    }
    return null;
  }
  // tỉ lệ người (hoặc xe) của đơn vị nằm trong khung và không bị rừng che, nếu đặt máy theo cú này
  seen(shot, p, cam) {
    const u = this.B.unitById(shot.beat.unit.id); if (!u) return 1; const live = [...u.men.filter(a => !a.dead).map(a => V3(a.pos.x, this.H(a.pos.x, a.pz) + 1.3, a.pz)), ...u.cars.map(v => v.g.position.clone().add(V3(0, 1, 0)))]; if (!live.length) return 1;
    const w = this.want(shot, p); if (!this.clear(w.eye, w.aim)) return 0;
    const c = this._probe = this._probe || cam.clone(); c.position.copy(w.eye); c.fov = w.fov; c.aspect = cam.aspect; c.updateProjectionMatrix(); c.lookAt(w.aim); c.updateMatrixWorld(true);
    let n = 0; for (const q of live) { const s = q.clone().project(c); if (s.z < 1 && Math.abs(s.x) < .92 && Math.abs(s.y) < .92 && this.see(w.eye, q) && !this.groves.some(r => q.x > r[0] + .5 && q.x < r[2] - .5 && q.z > r[1] + .5 && q.z < r[3] - .5)) n++; }
    return n / live.length;
  }
  ground(eye) { eye.y = Math.max(eye.y, this.H(eye.x, eye.z) + 1.0); return eye; }
  camera(cam, u, dt) {
    const p = u * 100; let i = 0; while (i + 1 < this.shots.length && this.shots[i + 1].p <= p) i++;
    if (this.cur >= 0 && i > this.cur && this.shots[i].beat?.unit && (p - this.shots[i].p) / 100 * this.dur < 2.5 && this.seen(this.shots[i], p, cam) < .34) i = this.cur;   /* giữ cú trước tới khi quân hiện rõ, tối đa 2,5 giây */
    const shot = this.shots[i]; let w = this.want(shot, p);
    if (!this.clear(w.eye, w.aim)) { const c = this.cam0; w = { eye: V3(...c.eye), aim: V3(...c.target), fov: c.fov ?? 48 }; if (!this.clear(w.eye, w.aim)) this.ground(w.eye); }   // bị tán cây che: về góc toàn mở cảnh
    const cut = i !== this.cur || !this.eye; this.cur = i;
    if (cut) { this.eye = w.eye.clone(); this.aim = w.aim.clone(); this.fov = w.fov; }
    else { const ke = 1 - Math.exp(-Math.max(0, dt) / .9), ka = 1 - Math.exp(-Math.max(0, dt) / .45); this.eye.lerp(w.eye, ke); this.aim.lerp(w.aim, ka); this.fov += (w.fov - this.fov) * ke; }
    // máy cầm tay rất nhẹ, không rung giật
    const t = this.S.T || 0, n = (a, b) => Math.sin(t * a + b) * .6 + Math.sin(t * a * 2.3 + b) * .3;
    const hand = ['establish', 'wide', 'descent'].includes(shot.type) ? .015 : .035;
    cam.position.copy(this.eye).add(V3(n(1.1, 1) * hand, n(1.4, 2) * hand * .7, n(.9, 3) * hand));
    cam.fov = this.fov; cam.updateProjectionMatrix(); cam.lookAt(this.aim);
    return { p: cam.position.clone(), la: this.aim.clone(), shot: shot.type };
  }
}
