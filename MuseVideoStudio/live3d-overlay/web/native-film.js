// Máy quay kiểu phim cho cảnh trận đánh dựng theo kịch bản (nativeStage.battle).
// Kịch bản chỉ cần một góc toàn để mở cảnh; khi render, mỗi diễn biến (đơn vị đi, bắn, ngã, pháo, thả dù, trực thăng)
// được cắt thành cú máy riêng: toàn → trung bám theo → qua vai → phản ứng, không lặp cùng cỡ cảnh liền nhau.
// Máy luôn ở một phía của trục hai phe (luật 180°), chuyển động mượt (không giật), luôn nhìn vào chủ thể đang sống,
// không đặt máy trong rừng hay sau tán cây che mất chủ thể.
import { BattleMarks, attacksOf } from './native-marks.js';
import * as THREE from 'three';
import { unitAt, slot } from './native-battle-plan.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const MIN_SHOT = 6, MAX_SHOT = 11, STAY = 9;   // giây: vẫn bám một nhóm, nhưng đổi góc đủ nhanh để không nhàm (8/16/12 giây bị chê chán)

/* hệ số cỡ tàu cho vị trí máy quay (khu trục hạm ~108 m, chiến thuyền chèo ~38 m, xuồng ~10 m) */
/* nửa dài, nửa rộng, cao của từng loại tàu (m) để máy không chui vào thân tàu */
const SHIPD = { destroyer: [54, 6.5, 30], galley: [19, 4.5, 14], patrol_boat: [8, 2.4, 6], landing_craft: [8, 3.2, 5], sampan: [3.5, 1.2, 3] };
const SHIPF = { destroyer: 3.6, galley: 2.0, patrol_boat: 1.5, landing_craft: 1.5, sampan: 1 };
export class NativeFilm {
  constructor(S, B, stage) {
    this.S = S; this.B = B; this.stage = stage; this.dur = Math.max(1, S.dur || 10);
    const H0 = (x, z) => (S.env?.hgt ? S.env.hgt(x, z) : 0), SEA = new Set(['galley', 'destroyer', 'patrol_boat', 'landing_craft', 'sampan']), sea = !!(B.afloat && B.afloat.size) || ((B.plan && B.plan.units) || []).some(u => SEA.has(u.kind)), H = sea ? (x, z) => Math.max(H0(x, z), 0) : H0; this.sea = sea; this.H = H;   // trận biển: mặt nước (y=0) là mặt đất của camera, không chui xuống đáy biển
    const plan = B.plan, cam0 = stage.cameras[0];
    // trục hai phe
    const side = sd => { const us = plan.units.filter(u => (u.side === 'b') === sd); const c = V3(0, 0, 0); for (const u of us) { const s = unitAt(u, 0); c.x += s.x; c.z += s.z; } return us.length ? c.multiplyScalar(1 / us.length) : c; };
    const A = side(false), Bc = side(true); this.mid = A.clone().add(Bc).multiplyScalar(.5);
    const line = Bc.clone().sub(A).setY(0); if (line.lengthSq() < 1) line.set(0, 0, 1); line.normalize();
    let perp = V3(line.z, 0, -line.x); const e0 = V3(...cam0.eye).sub(this.mid).setY(0); if (perp.dot(e0) < 0) perp.negate(); this.perp = perp;
    this.span = Math.max(20, A.distanceTo(Bc));
    // rừng và tán cây để tránh đặt máy
    this.groves = (stage.objects || []).filter(o => o.kind === 'grove' && o.area && o.height && o.height[1] > 1.2).map(o => { const at = o.at || [0, 0, 0], w = o.area[0] / 2 + 1, d = o.area[1] / 2 + 1; return [at[0] - w, at[2] - d, at[0] + w, at[2] + d, o.height[1], o.height[1] <= 3.5, Array.isArray(o.avoid) ? o.avoid : []]; });   /* phần tử thứ 6: bụi thấp (<= 3,5 m) — thưa, chỉ ẩn bụi nào chắn ống kính (cutFoliage), không coi cả khu là tường */
    // lều, nhà cũng che tầm nhìn: tính như vật chắn để máy không đứng sau lều mà quay
    for (const o of stage.objects || []) if (o.kind === 'shelter' && o.at && o.size) { const r = Math.max(o.size[0], o.size[2]) / 2 + .6; this.groves.push([o.at[0] - r, o.at[2] - r, o.at[0] + r, o.at[2] + r, o.size[1], false, []]); }
    // tán cây chìa ra khỏi mép khu rừng vài mét: máy không đứng dưới tán (cành lọt ngang khung khi ngửa máy nhìn lên)
    this.crowns = this.groves.filter(r => !r[5] || r[4] > 3).map(r => { const pad = r[4] > 3 ? Math.min(2.5, Math.max(1.2, r[4] * .12)) : 1.8;   /* tán nhô ra khỏi mép khu rừng: chừa 1–2,5 m; lá chắn ống kính được ẩn riêng (cutFoliage) nên không cần chừa cả chục mét làm kín lối đi */ return [r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad, r[4] + 1.5, r[6]]; });
    const size = stage.terrain?.size; this.half = size ? [size[0] / 2 - 5, size[1] / 2 - 5] : null;
    this.cam0 = cam0;
    this.overview = !sea && ['a', 'b'].every(sd => plan.units.some(u => u.kind !== 'helicopter' && (u.side === 'b') === (sd === 'b')));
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
    for (const b of beats) { const last = keep[keep.length - 1]; if (last && secs(b.p - last.p) < MIN_SHOT) { if (b.w > last.w) keep[keep.length - 1] = { ...b, p: last.p }; continue; }
      if (last && last.unit && b.unit && b.unit !== last.unit && b.w <= last.w && secs(b.p - last.p) < STAY) continue;
      keep.push(b); }
    const shots = [{ p: 0, type: 'establish', cam0 }];
    const first = keep.length ? keep[0].p : 100;
    if (secs(first) < MIN_SHOT && keep.length) {
      keep[0] = { ...keep[0], p: Math.min(100, MIN_SHOT / this.dur * 100) };
      // đẩy nhịp đầu ra sau góc mở cảnh có thể làm nhịp kế tiếp sát quá: gộp lại để không còn cú máy ngắn
      while (keep.length > 1 && secs(keep[1].p - keep[0].p) < MIN_SHOT) { if (keep[1].w > keep[0].w) keep[0] = { ...keep[1], p: keep[0].p }; keep.splice(1, 1); }
    }
    const alt = { move: ['track', 'chase'], retreat: ['track', 'wide'], fire: ['push', 'medium'], loss: ['medium', 'low'], hold: ['medium', 'push', 'crane'], blast: ['reaction', 'crane', 'wide'], veh: ['veh', 'wide'], drop: ['lookup', 'descent', 'landing'] };
    // «chase» (máy đi sau lưng quân) và «front» (máy ở phía địch) là hai bên trục: không cắt thẳng từ cái này sang cái kia (luật 180°)
    const BAD = new Set(['chase>front', 'front>chase', 'chase>reaction', 'reaction>chase', 'low>front', 'front>low']);
    for (const [i, b] of keep.entries()) {
      const end = i + 1 < keep.length ? keep[i + 1].p : 100, len = secs(end - b.p), types = alt[b.kind];
      const n = b.kind === 'drop' ? Math.max(1, Math.min(3, Math.floor(len / MIN_SHOT))) : len > MAX_SHOT ? Math.min(types.length, Math.ceil(len / MAX_SHOT)) : 1;
      for (let j = 0; j < n; j++) {
        const prev = shots[shots.length - 1], bad = t => prev.type === t || BAD.has(prev.type + '>' + t) || (prev.type === 'establish' && (t === 'wide' || t === 'crane'));
        let type = types[(j + i) % types.length];   // mỗi nhịp bắt đầu ở một kiểu khác nhau: không lặp một mẫu cho cả cảnh
        for (let q = 0; q < types.length && bad(type); q++) type = types[(types.indexOf(type) + 1) % types.length];
        if (bad(type)) type = prev.type === 'medium' ? 'low' : 'medium';
        shots.push({ p: b.p + (end - b.p) * j / n, type, beat: b });
      }
    }
    return this.glides(this.orient(this.cover(shots, keep)));
  }
  // Hai cú máy liền nhau bám hai chủ thể cách xa nhau (≥14 m, hai cánh quân, hai phe): không cắt cứng mà LIA từ bên này sang bên kia
  // (máy trôi chậm tới khung mới trong ~2,5 giây) để người xem thấy đường đi của trận.
  glides(shots) {
    const inf = this.B.plan.units.filter(u => u.kind === 'infantry');
    for (const sh of shots) if (sh.type === 'sweep' && sh.beat && sh.beat.unit) {   // lia sang đơn vị cùng phe ở xa nhất (cánh bên kia), không có thì sang đơn vị địch được nhắm
      const me = sh.beat.unit, c0 = unitAt(me, sh.p), mates = inf.filter(u => u !== me && u.side === me.side).map(u => [u, (q => Math.hypot(q.x - c0.x, q.z - c0.z))(unitAt(u, sh.p))]).sort((a, b) => b[1] - a[1]);
      sh.alt = mates.length && mates[0][1] > 4 ? mates[0][0] : (sh.beat.target && this.B.plan.units.find(u => u.id === sh.beat.target)) || inf.find(u => u.side !== me.side) || null;
    }
    for (let i = 1; i < shots.length; i++) {
      const a = shots[i - 1], b = shots[i];
      if (b.type === 'establish' || !a.beat || !b.beat || !a.beat.unit || !b.beat.unit || a.beat.ev || b.beat.ev) continue;
      if (['veh', 'lookup', 'descent', 'landing'].includes(b.type) || ['veh', 'lookup', 'descent', 'landing'].includes(a.type)) continue;
      if ((b.p - a.p) / 100 * this.dur < MIN_SHOT) continue;
      const pa = unitAt(a.beat.unit, b.p), pb = unitAt(b.beat.unit, b.p);
      if (Math.hypot(pa.x - pb.x, pa.z - pb.z) >= 14) b.glide = true;
    }
    return shots;
  }
  // Cảnh ít diễn biến (đơn vị chỉ đứng «hold», không bắn, không đi): không để một góc toàn đứng im cả cảnh.
  // Sau góc mở cảnh, cắt tiếp các cú trung / từ phía trước / qua vai quanh từng đơn vị, mỗi cú vài giây, đổi phe để hai bên cùng được thấy.
  cover(shots, keep) {
    const plan = this.B.plan, secs = p => p / 100 * this.dur;
    const units = plan.units.filter(u => u.kind !== 'helicopter' && u.keys && u.keys.length);
    if (!units.length) return shots;
    const ally = units.filter(u => u.side !== 'b'), foe = units.filter(u => u.side === 'b');
    const out = []; let last = ally[0] || units[0], n = 0;
    for (let i = 0; i < shots.length; i++) {
      const s = shots[i], nx = shots[i + 1], end = nx ? nx.p : 100, len = secs(end - s.p);
      out.push(s);
      if (s.beat && s.beat.unit && units.includes(s.beat.unit)) last = s.beat.unit;
      if (s.type !== 'establish' && !(s.beat && s.beat.kind === 'hold')) continue;
      const open = s.type === 'establish' ? 9 : MAX_SHOT;   // góc mở cảnh (đang trôi chậm vào cảnh) giữ ~9 giây rồi mới cắt
      if (len <= open + MIN_SHOT) continue;
      const kinds = ['medium', 'push', 'low'];   // cú êm, cùng một phía, cùng một nhóm: không nhảy qua lại hai phe
      const from = s.p + open / this.dur * 100, pieces = Math.max(1, Math.round((end - from) / 100 * this.dur / 9));
      for (let j = 0; j < pieces; j++) {
        const u = last, tgt = (u.side === 'b' ? ally : foe)[0];
        out.push({ p: from + (end - from) * j / pieces, type: kinds[n++ % kinds.length], dir: 1, beat: { p: from, kind: 'hold', unit: u, target: tgt && tgt.id, w: 0 } });
      }
    }
    return out;
  }
  // Không để một góc kéo dài tới hết đoạn (bị chê «một màu»): cú ≥ 10 giây thì tách đôi, nửa sau chỉ rõ ai đánh ai:
  // qua vai bên tấn công nhìn sang địch; riêng đoạn cuối cảnh thì vút lên cao cho thấy cả hai bên (mũi tên và tên phe hiện lại).
  orient(shots) {
    const go = attacksOf(this.B.plan)[0]; if (!go) return shots;
    const out = [];
    for (let i = 0; i < shots.length; i++) {
      const s = shots[i], end = shots[i + 1] ? shots[i + 1].p : 100, len = (end - s.p) / 100 * this.dur;
      out.push(s);
      if (s.type === 'establish' || !s.beat || s.beat.ev || ['veh', 'lookup', 'descent', 'landing'].includes(s.type) || len < 10) continue;
      let type = i === shots.length - 1 ? 'over' : 'ots'; if (type === s.type) type = 'medium';
      out.push({ p: s.p + (end - s.p) / 2, type, beat: { p: s.p, kind: 'hold', unit: go.from, target: go.to, w: 0 } });
    }
    return out;
  }
  unitCentre(def) { const u = this.B.unitById(def.id); return u ? this.B.centre(u) : (s => [s.x, s.z])(unitAt(def, this.B.pNow())); }
  // lối đi kịch bản chừa trống trong khu rừng (avoid) không phải là rừng
  lane(r, x, z) { return (r[6] || []).some(b => x >= b[0] && x <= b[2] && z >= b[1] && z <= b[3]); }
  inCrownAt(e) { const H = this.H; return this.crowns.some(r => e.x > r[0] && e.x < r[2] && e.z > r[1] && e.z < r[3] && e.y < H(e.x, e.z) + r[4] && !this.lane(r, e.x, e.z)); }
  inGrove(x, z) { return this.groves.some(r => r[4] > 3 && x > r[0] + 1 && x < r[2] - 1 && z > r[1] + 1 && z < r[3] - 1 && !this.lane(r, x, z)); }
  dirOf(d) { return d?.dir ? d.dir.clone() : V3(1, 0, 0); }
  dropOf(b) { return (this.B.drops || []).find(d => d.e === b.ev); }
  // chỗ đặt máy và điểm nhìn mong muốn ở thời điểm p
  // máy không được nằm trong thân tàu (nhìn từ trong ra thấy tối đen): đẩy ra ngoài mạn tàu gần nhất
  want(shot, p) {
    const w = this.wantRaw(shot, p);
    if (!this.sea || !w || !w.eye) return w;
    for (let pass = 0; pass < 2; pass++) for (const u of this.B.units || []) for (const v of u.cars || []) {
      const dm = SHIPD[v.kind]; if (!dm || !v.g || !v.g.visible) continue;
      const g = v.g.position, yw = v.g.rotation.y, dx = w.eye.x - g.x, dz = w.eye.z - g.z, cs = Math.cos(yw), sn = Math.sin(yw);
      const lx = dx * cs - dz * sn, lz = dx * sn + dz * cs, hb = dm[1] + 3, hl = dm[0] + 3;
      if (Math.abs(lx) >= hb || Math.abs(lz) >= hl || w.eye.y > g.y + dm[2]) continue;
      const ex = hb - Math.abs(lx), ez = hl - Math.abs(lz);
      let nx = lx, nz = lz; if (ex <= ez) nx = (lx < 0 ? -1 : 1) * (hb + 6); else nz = (lz < 0 ? -1 : 1) * (hl + 6);
      w.eye.x = g.x + nx * cs + nz * sn; w.eye.z = g.z - nx * sn + nz * cs; w.eye.y = Math.max(w.eye.y, g.y + dm[2] * .22);
    }
    return w;
  }
  wantRaw(shot, p) {
    const H = this.H, perp = this.perp, B = this.B;
    if (shot.type === 'establish' && this.overview) {   // góc toàn từ trên cao, vuông góc trục hai phe: thấy ai ở đâu, đánh về đâu
      const k = Math.max(0, Math.min(1, p / Math.max(1, (this.shots[1]?.p ?? 100)))), e = k * k * (3 - 2 * k), m = this.mid.clone(); m.y = H(m.x, m.z);
      const eye = m.clone().addScaledVector(perp, (this.span * .58 + 14) * (1 - .18 * e)).add(V3(0, (this.span * .45 + 13) * (1 - .2 * e), 0));
      return { eye, aim: m.clone().add(V3(0, 1, 0)), fov: 46, open: true };
    }
    if (shot.type === 'establish') {
      const c = shot.cam0, k = Math.max(0, Math.min(1, p / Math.max(1, (this.shots[1]?.p ?? 100)))), e = k * k * (3 - 2 * k);
      const eye = V3(...c.eye), aim = V3(...c.target), f1 = this.shots[1]?.beat?.unit, at = f1 ? (q => V3(q[0], this.H(q[0], q[1]) + 1.2, q[1]))(this.unitCentre(f1)) : this.mid.clone();
      // cú crane hạ xuống: máy trượt ngang ~4 m, tiến vào ~28% và hạ thấp ~30% về phía nơi sắp có việc; điểm nhìn dần dịch theo
      const sd = V3(-(aim.z - eye.z), 0, aim.x - eye.x).setY(0); if (sd.lengthSq() > 1e-4) sd.normalize();
      eye.addScaledVector(sd, -3 + 6 * e).lerp(at.clone().setY(eye.y), .28 * e); eye.y = Math.max(this.H(eye.x, eye.z) + 1.6, eye.y * (1 - .3 * e));
      aim.lerp(at, .45 * e);
      return { eye, aim, fov: (c.fov ?? 48) - 6 * e };
    }
    const b = shot.beat;
    if (shot.type === 'over') {   // kết cảnh từ trên cao: thế trận LÚC NÀY, hai bên đang ở đâu
      const [ax, az] = this.unitCentre(b.unit), t = B.plan.units.find(x => x.id === b.target), [bx, bz] = t ? this.unitCentre(t) : [ax, az];
      const m = V3((ax + bx) / 2, H((ax + bx) / 2, (az + bz) / 2), (az + bz) / 2), span = Math.max(20, Math.hypot(bx - ax, bz - az));
      return { eye: m.clone().addScaledVector(perp, span * .62 + 17).add(V3(0, span * .45 + 14, 0)), aim: m.clone().add(V3(0, 1, 0)), fov: 46, open: true };
    }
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
    const u = b.unit, [cx, cz] = this.unitCentre(u), c = V3(cx, H(cx, cz) + (this.B.unitById(u.id)?.hi || 0), cz);
    const yaw = B.heading(u, p), fwd = V3(Math.sin(yaw), 0, Math.cos(yaw));
    if (shot.type === 'veh') { const hy = c.y + (u.altitude ?? 14); const hc = V3(cx, hy, cz); return { eye: hc.clone().addScaledVector(perp, 30).addScaledVector(fwd, 14).setY(c.y + Math.max(3, (u.altitude ?? 14) * .55)), aim: hc, fov: 40 }; }
    const tg = b.target && B.plan.units.find(x => x.id === b.target);
    const tc = tg ? (q => V3(q[0], H(q[0], q[1]) + (this.B.unitById(tg.id)?.hi || 0), q[1]))(this.unitCentre(tg)) : c.clone().addScaledVector(fwd, 20);
    const toT = tc.clone().sub(c).setY(0); if (toT.lengthSq() < 1) toT.copy(fwd); toT.normalize();
    // tàu lớn (khu trục hạm dài ~100 m): mọi khoảng đặt máy nhân theo cỡ tàu, nếu không máy nằm sát thân tàu, không thấy thủy thủ
    const f = SHIPF[u.kind] || 1, fy = Math.pow(f, .8), ft = SHIPF[tg?.kind] || 1, fyt = Math.pow(ft, .8);
    const kk = Math.max(0, Math.min(1, shot.k || 0)), ez = kk * kk * (3 - 2 * kk);
    switch (shot.type) {
      // máy chạy sau lưng quân, ngang vai, nhìn qua đầu họ về phía địch: người xem thấy mình tiến cùng đoàn quân
      case 'chase': return { eye: c.clone().addScaledVector(toT, -7.5 * f).addScaledVector(perp, 1.6 * f).add(V3(0, 1.75 * fy, 0)), aim: c.clone().addScaledVector(toT, 11 * f).add(V3(0, 1.3 * fy, 0)), fov: 40 };
      // máy sát mặt đất bên cạnh đội hình, ngước lên: lính cao lớn, sát khói bụi
      case 'low': return { eye: c.clone().addScaledVector(perp, 5.5 * f).addScaledVector(toT, -2.5 * f).add(V3(0, .45 * fy, 0)), aim: c.clone().addScaledVector(toT, 3 * f).add(V3(0, 1.45 * fy, 0)), fov: 38 };
      // cần cẩu: bắt đầu thấp sau đội hình rồi vút lên cao, thấy cả chiến trường
      case 'crane': return { eye: c.clone().addScaledVector(perp, (7 + 15 * ez) * f).addScaledVector(toT, -(6 + 8 * ez) * f).add(V3(0, (1.7 + 10 * ez) * fy, 0)), aim: c.clone().lerp(tc, .25 * ez).add(V3(0, 1.1 * fy, 0)), fov: 40 };
      // đẩy máy chậm vào đội hình đang bắn từ phía trước chếch
      case 'push': return { eye: c.clone().addScaledVector(toT, (16 - 8 * ez) * f).addScaledVector(perp, (6 - 2 * ez) * f).add(V3(0, 1.2 * fy, 0)), aim: c.clone().add(V3(0, 1.2 * fy, 0)), fov: 34 };
      // lia ngang: điểm nhìn trượt từ đơn vị này sang đơn vị kia (cánh trái sang cánh phải, hoặc sang phía địch) trong khi máy trôi chậm
      case 'sweep': { const o = shot.alt ? this.unitCentre(shot.alt) : null, b2 = o ? V3(o[0], H(o[0], o[1]) + 1.2, o[1]) : (tg ? tc.clone() : c.clone().addScaledVector(perp, -14 * f)), m = c.clone().lerp(b2, .5);
        const a0 = c.clone().add(V3(0, 1.2 * fy, 0)); return { eye: m.clone().addScaledVector(perp, (this.span * .45 + 9) * f).add(V3(0, 3.2 * fy, 0)).addScaledVector(toT, 2 * f), aim: a0.lerp(b2, ez), fov: 38 }; }
      case 'track': return { eye: c.clone().addScaledVector(perp, 13 * f).addScaledVector(fwd, -3 * f).add(V3(0, 3.2 * fy, 0)), aim: c.clone().addScaledVector(fwd, 3.5 * f).add(V3(0, 1.2 * fy, 0)), fov: 36 };
      case 'front': return { eye: c.clone().addScaledVector(fwd, 15 * f).addScaledVector(perp, 4.5 * f).add(V3(0, 1.1 * fy, 0)), aim: c.clone().add(V3(0, 1.3 * fy, 0)), fov: 33 };
      case 'ots': return { eye: c.clone().addScaledVector(toT, -5 * f).addScaledVector(perp, 2.6 * f).add(V3(0, 1.9 * fy, 0)), aim: tc.clone().add(V3(0, 1 * fyt, 0)), fov: 32 };
      case 'reaction': { const r = tc.clone(); return { eye: r.clone().addScaledVector(perp, 9 * ft).addScaledVector(toT, 4 * ft).add(V3(0, 1.7 * fyt, 0)), aim: r.add(V3(0, 1 * fyt, 0)), fov: 32 }; }
      case 'medium': return { eye: c.clone().addScaledVector(perp, 9 * f).addScaledVector(toT, -3 * f).add(V3(0, 1.8 * fy, 0)), aim: c.clone().add(V3(0, .9 * fy, 0)), fov: 34 };
      default: { const m = tg ? c.clone().lerp(tc, .5) : c.clone().addScaledVector(fwd, 3);   /* không có địch đích: ngắm vào đơn vị, không ngắm khoảng trống 10 m phía trước */
        return { eye: m.clone().addScaledVector(perp, this.span * .6 + 10).add(V3(0, 6 * Math.max(f, ft), 0)), aim: m.clone().add(V3(0, 1.5 * Math.max(fy, fyt), 0)), fov: 44 }; }
    }
  }
  // không đặt máy trong rừng, không để tán cây che giữa máy và chủ thể, không chui xuống đất
  see(eye, aim) {   // đường nhìn không vướng lều, bụi, rừng
    for (let i = 1; i < 12; i++) { const q = eye.clone().lerp(aim, i / 12); if (this.groves.some(r => !r[5] && q.x > r[0] && q.x < r[2] && q.z > r[1] && q.z < r[3] && q.y < this.H(q.x, q.z) + r[4] * .85 && !this.lane(r, q.x, q.z))) return false; }
    return true;
  }
  // chỗ đứng không nằm dưới tán cây và đường nhìn tới chủ thể (kể cả khi ngửa lên trời) không vướng tán
  open(eye, aim) {
    const H = this.H, half = this.half; if (half && (Math.abs(eye.x) > half[0] || Math.abs(eye.z) > half[1])) return false;
    const inC = q => this.inCrownAt(q);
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
    for (const f of this.S.flags || []) { const q = f.userData?.pole; if (q && Math.hypot(eye.x - q[0], eye.z - q[2]) < 2.2 && eye.y < q[1] + q[3] + 1) return true; }   // cột cờ sát ống kính
    // ống kính không sát người lính hay thân xe: người đứng sát máy thì vải áo che gần hết khung
    for (const u of this.B.units || []) {
      for (const a of u.men || []) { if (a.dead || !a.pos) continue; const z = a.pz ?? a.pos.z; if (Math.hypot(eye.x - a.pos.x, eye.z - z) < 1.8 && eye.y < H(a.pos.x, z) + 2.8) return true; }
      for (const v of u.cars || []) { const g = v.g && v.g.position; if (g && Math.hypot(eye.x - g.x, eye.z - g.z) < 5 && eye.y < g.y + 3.8) return true; }
    }
    const men = []; for (const u of this.B.units || []) for (const a of u.men || []) if (!a.dead && a.pos) men.push(a);
    if (men.length) for (let i = 1; i <= 8; i++) {
      const q = eye.clone().lerp(aim, Math.min(.35, 2.2 / Math.max(1, len)) * i / 8);
      for (const a of men) { const z = a.pz ?? a.pos.z; if (Math.hypot(q.x - a.pos.x, q.z - z) < .75 && q.y < H(a.pos.x, z) + 2.45) return true; }
    }
    return false;
  }
  // phần khung hình bị vật đặc ở gần (lều, tường, nhà) che: bắn lưới tia qua khung, đếm tia trúng vật nằm trước chủ thể.
  // Quá ~30% là máy đang đứng sát vách lều, người xem chỉ thấy vải: chọn chỗ khác.
  occluded(eye, aim, fov) {
    const sol = this.S.env?.solids || [], len = eye.distanceTo(aim); if (len < 1.5) return 0;
    const cam = this._fc = this._fc || new THREE.PerspectiveCamera(); cam.position.copy(eye); cam.fov = fov || 40; cam.aspect = this.aspect || 16 / 9; cam.updateProjectionMatrix(); cam.lookAt(aim); cam.updateMatrixWorld(true);
    const near = sol.filter(o => !o.box.clone().expandByScalar(.4).containsPoint(aim) && o.box.distanceToPoint(eye) < len * .85);
    const H = this.H, h0 = H(eye.x, eye.z);
    const ray = this._cray = this._cray || new THREE.Raycaster(), xs = [-.85, -.45, 0, .45, .85], ys = [-.7, 0, .7]; let hit = 0;
    ray.near = .05; ray.far = len * .85;
    for (const y of ys) for (const x of xs) {
      ray.setFromCamera({ x, y }, cam);
      // sườn đồi, gò cao hơn chỗ máy đứng ≥1,2 m chắn ngang trong 60% đường tới chủ thể trước chủ thể (không tính mặt đất thấp thoải)
      { const o0 = ray.ray.origin, d0 = ray.ray.direction; let hill = false; for (let i = 1; i <= 14 && !hill; i++) { const t = len * .6 * i / 14, qx = o0.x + d0.x * t, qy = o0.y + d0.y * t, qz = o0.z + d0.z * t, g = H(qx, qz); if (qy < g + .2 && g > h0 + 1.2) hill = true; }
        // máy đứng sát vách dốc: trong 5 m đầu tia đã đâm vào sườn cao hơn chỗ máy đứng ≥0,6 m (nửa khung chỉ thấy đất dốc)
        if (!hill) for (let t = 1; t <= 5 && !hill; t++) { const qx = o0.x + d0.x * t, qy = o0.y + d0.y * t, qz = o0.z + d0.z * t, g = H(qx, qz); if (g > h0 + .6 && qy < g + .1) hill = true; }
        // tia chạm sườn DỐC (độ dốc > ~24°) trong nửa đường tới chủ thể: máy đứng trên/cạnh sườn đồi, nửa khung toàn đất dốc dù sườn không cao hơn chỗ máy
        if (!hill) for (let i = 1; i <= 12 && !hill; i++) { const t = len * .55 * i / 12, qx = o0.x + d0.x * t, qy = o0.y + d0.y * t, qz = o0.z + d0.z * t, g = H(qx, qz);
          if (qy < g + .05) { const gl = Math.hypot(H(qx + .7, qz) - H(qx - .7, qz), H(qx, qz + .7) - H(qx, qz - .7)) / 1.4; if (gl > .45) hill = true; break; } }
        if (hill) { hit++; continue; } }
      for (const o of near) { if (!ray.ray.intersectsBox(o.box)) continue; if (ray.intersectObjects(o.meshes, false).length) { hit++; break; } }
    }
    return hit / (xs.length * ys.length);
  }
  // Chủ thể của cú máy (quân của đơn vị đang quay): điểm ngực từng người còn sống, tối đa 36 điểm
  subjOf(shot) {
    const id = shot.beat?.unit?.id; if (!id || shot.type === 'establish') return null; const u = this.B.unitById(id); if (!u) return null;
    const pts = []; for (const a of u.men) if (!a.dead && a.pos) pts.push(V3(a.pos.x, this.H(a.pos.x, a.pz ?? a.pos.z) + (a.hy || 0) + 1.3, a.pz ?? a.pos.z)); for (const v of u.cars || []) if (v.g) pts.push(v.g.position.clone().add(V3(0, 1, 0)));
    if (!pts.length) return null; const st = Math.max(1, Math.ceil(pts.length / 36)); return pts.filter((_, i) => i % st === 0);
  }
  // tỉ lệ chủ thể lọt khung không bị sườn đồi che, và bề ngang (NDC) của nhóm lọt khung: quá nhỏ là chỉ thấy đất với vài chấm người
  vis(eye, aim, fov, subj) {
    const H = this.H, cam = this._vc = this._vc || new THREE.PerspectiveCamera(); cam.position.copy(eye); cam.fov = fov || 40; cam.aspect = this.aspect || 16 / 9; cam.updateProjectionMatrix(); cam.lookAt(aim); cam.updateMatrixWorld(true);
    let n = 0, lo = 9, hi = -9; const q = V3(0, 0, 0);
    for (const P of subj) {
      q.copy(P).project(cam); if (q.z >= 1 || Math.abs(q.x) > .92 || Math.abs(q.y) > .92) continue;
      let blocked = false; for (let i = 1; i <= 8 && !blocked; i++) { const t = i / 9, x = eye.x + (P.x - eye.x) * t, y = eye.y + (P.y - eye.y) * t, z = eye.z + (P.z - eye.z) * t; if (y < H(x, z) + .05) blocked = true; }
      if (blocked) continue; n++; if (q.x < lo) lo = q.x; if (q.x > hi) hi = q.x;
    }
    return { frac: n / subj.length, w: n ? hi - lo : 0 };
  }
  clear(eye, aim, memo, fov, subj) {
    const H = this.H, half = this.half;
    const clampE = e => { if (half) { e.x = Math.max(-half[0], Math.min(half[0], e.x)); e.z = Math.max(-half[1], Math.min(half[1], e.z)); } return e; };
    const inCrown = e => this.inCrownAt(e);
    const grove = e => { for (let i = 1; i < 12; i++) { const q = e.clone().lerp(aim, i / 12); if (this.groves.some(r => !r[5] && q.x > r[0] && q.x < r[2] && q.z > r[1] && q.z < r[3] && q.y < H(q.x, q.z) + r[4] * .85 && !this.lane(r, q.x, q.z))) return true; } return false; };
    const fit = e => !inCrown(e) && !grove(e) && !this.hard(e, aim);
    clampE(eye);
    // Chỗ máy bị tán cây / lều / đồi che: KHÔNG kéo máy sát chủ thể (trước đây thụt dần vào giữa lều, chỉ thấy mặt đất).
    // Giữ nguyên cỡ cảnh, quay quanh chủ thể sang bên khác, rồi mới thử lại gần / xa, nâng máy; nhớ chỗ đã chọn để cú máy không nhảy chỗ.
    const off = eye.clone().sub(aim), hd = Math.max(3, Math.hypot(off.x, off.z)), a0 = Math.atan2(off.x, off.z), h0 = Math.max(.8, off.y);
    const make = ([k, s, r]) => { const a = a0 + k * .3, d = hd * s, e = V3(aim.x + Math.sin(a) * d, 0, aim.z + Math.cos(a) * d); clampE(e); e.y = Math.max(aim.y + h0 * Math.min(1.1, s + .15), H(e.x, e.z) + 1.0) + r; return e; };
    // Hai mức: chặt (không trong tán cây, không sau rừng) rồi nới (chỉ cần không bị đồi, tường, người sát ống kính chắn; lá chắn thì cutFoliage dọn).
    // Hẻm núi hẹp, rừng dày: mức chặt hết chỗ, trước đây cả cảnh dính vào góc toàn mở cảnh; nới thì vẫn cắt được trung cảnh, cận cảnh.
    const levels = [fit, e => !this.hard(e, aim)];
    const tryPick = (pick, lv) => { const e = make(pick); return levels[lv](e) ? e : null; };
    // chỗ đã chọn giữ nguyên chừng nào còn ≤45% khung bị vách che (tránh nhảy chỗ liên tục)
    if (memo && memo.pick) { const e = tryPick(memo.pick, memo.lv || 0); if (e && this.occluded(e, aim, fov) <= .45 && (!subj || this.vis(e, aim, fov, subj).frac >= .3)) { eye.copy(e); return eye; } }
    const order = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 9];
    for (let lv = 0; lv < levels.length; lv++) {
      let best = null, bc = 9;
      // mức nới thêm cú máy cao (cần cẩu) và xa: hẻm núi hai bên dốc, nhìn từ trên cao xuống lòng hẻm mới thấy quân
      for (const r of lv ? [0, 1.6, 3.2, 6, 10, 16] : [0, 1.6, 3.2, 6]) for (const s of subj ? (lv ? [1, .82, 1.22, .66, 1.6, .5, .4] : [1, .82, 1.22, .66, .5]) : (lv ? [1, .82, 1.22, .66, 1.6] : [1, .82, 1.22, .66])) for (const k of order) {
        if (s * hd < 3.2) continue;
        const pick = [k, s, r], e = tryPick(pick, lv); if (!e) continue;
        const c0 = this.occluded(e, aim, fov);
        const v = subj ? this.vis(e, aim, fov, subj) : null, c = c0 + (v ? (1 - v.frac) * .8 + (v.w < .3 ? (.3 - v.w) * 1.5 : 0) : 0);
        if (c0 <= .1 && (!v || (v.frac >= .55 && v.w >= .3))) { if (memo) { memo.pick = pick; memo.lv = lv; } eye.copy(e); return eye; }
        if (c < bc) { bc = c; best = [pick, e]; }   // không có chỗ nào thoáng hẳn và thấy rõ chủ thể: lấy chỗ tốt nhất
      }
      if (best) { if (memo) { memo.pick = best[0]; memo.lv = lv; } eye.copy(best[1]); return eye; }
    }
    return null;
  }
  // tỉ lệ người (hoặc xe) của đơn vị nằm trong khung và không bị rừng che, nếu đặt máy theo cú này
  seen(shot, p, cam) {
    const u = this.B.unitById(shot.beat.unit.id); if (!u) return 1; const live = [...u.men.filter(a => !a.dead).map(a => V3(a.pos.x, this.H(a.pos.x, a.pz) + 1.3, a.pz)), ...u.cars.map(v => v.g.position.clone().add(V3(0, 1, 0)))]; if (!live.length) return 1;
    const w = this.want(shot, p); this.aspect = cam.aspect; if (!this.clear(w.eye, w.aim, shot, w.fov, this.subjOf(shot))) return 0;
    const c = this._probe = this._probe || cam.clone(); c.position.copy(w.eye); c.fov = w.fov; c.aspect = cam.aspect; c.updateProjectionMatrix(); c.lookAt(w.aim); c.updateMatrixWorld(true);
    let n = 0; for (const q of live) { const s = q.clone().project(c); if (s.z < 1 && Math.abs(s.x) < .92 && Math.abs(s.y) < .92 && this.see(w.eye, q) && !this.groves.some(r => !r[5] && q.x > r[0] + .5 && q.x < r[2] - .5 && q.z > r[1] + .5 && q.z < r[3] - .5 && !this.lane(r, q.x, q.z))) n++; }
    return n / live.length;
  }
  ground(eye) { eye.y = Math.max(eye.y, this.H(eye.x, eye.z) + 1.0); return eye; }
  // vị trí từng người đang đứng (xy phẳng): lấy người thật trong trận, chưa dựng thì tính theo kế hoạch
  men() {
    const out = []; let live = 0;
    for (const un of this.B.units || []) for (const a of un.men || []) if (a && !a.dead && a.pos) { out.push(a.pos.x, a.pz); live++; }
    if (live) return out;
    const p = this.B.pNow ? this.B.pNow() : 0;
    for (const q of (this.B.plan && this.B.plan.units) || []) { if (q.kind !== 'infantry') continue; const s = unitAt(q, p); for (let j = 0; j < q.count; j++) { const [ox, oz] = slot(q, j, q.count, 0); out.push(s.x + ox, s.z + oz); } }
    return out;
  }
  // vùng đệm quanh lính: máy ở tầm đầu người không chui vào giữa đội hình hay đâm vào một người (đẩy ra ngoài bán kính R)
  away(eye, R = 2.3) {
    if (eye.y > 3.2) return eye;
    const m = this.men();
    for (let it = 0; it < 4; it++) {
      let bi = -1, bd = R;
      for (let i = 0; i < m.length; i += 2) { const d = Math.hypot(eye.x - m[i], eye.z - m[i + 1]); if (d < bd) { bd = d; bi = i; } }
      if (bi < 0) break;
      let dx = eye.x - m[bi], dz = eye.z - m[bi + 1]; const d = Math.hypot(dx, dz);
      if (d < 1e-3) { dx = 1; dz = 0; } else { dx /= d; dz /= d; }
      eye.x = m[bi] + dx * R; eye.z = m[bi + 1] + dz * R;
    }
    // đứng giữa đội hình dày thì đẩy ra từ một người sẽ chạm người khác: tìm chỗ trống gần nhất quanh máy, không có thì nâng máy lên khỏi đầu người
    const near = (x, z) => { let b = 1e9; for (let i = 0; i < m.length; i += 2) { const d = Math.hypot(x - m[i], z - m[i + 1]); if (d < b) b = d; } return b; };
    if (m.length && near(eye.x, eye.z) < R * .8) {
      let done = false;
      for (let r = 1.5; r <= 14 && !done; r += 1.5) for (let a = 0; a < 12; a++) { const x = eye.x + Math.cos(a * Math.PI / 6) * r, z = eye.z + Math.sin(a * Math.PI / 6) * r; if (near(x, z) >= R * .9) { eye.x = x; eye.z = z; done = true; break; } }
      if (!done) eye.y = Math.max(eye.y, 3.6);
    }
    return eye;
  }
  camera(cam, u, dt) {
    const p = u * 100; let i = 0; while (i + 1 < this.shots.length && this.shots[i + 1].p <= p) i++;
    if (this.cur >= 0 && i > this.cur && this.shots[i].beat?.unit && (p - this.shots[i].p) / 100 * this.dur < 2.5 && this.seen(this.shots[i], p, cam) < .34) i = this.cur;   /* giữ cú trước tới khi quân hiện rõ, tối đa 2,5 giây */
    const shot = this.shots[i]; { const e1 = this.shots[i + 1] ? this.shots[i + 1].p : 100; shot.k = Math.max(0, Math.min(1, (p - shot.p) / Math.max(1e-3, e1 - shot.p))); }
    let w = this.want(shot, p);
    // máy trôi chậm suốt cú (đẩy vào + trượt ngang), không đứng im nhiều giây: cảnh chỉ có người đứng cũng có chuyển động máy
    if (!w.open && !['establish', 'crane', 'sweep'].includes(shot.type)) { const e = this.shots[i + 1] ? this.shots[i + 1].p : 100, k = Math.max(0, Math.min(1, (p - shot.p) / Math.max(1, e - shot.p))); const d = w.aim.clone().sub(w.eye).setY(0); if (d.lengthSq() > .01) { d.normalize(); const side = V3(-d.z, 0, d.x); w.eye.lerp(w.aim, .2 * k); w.eye.addScaledVector(side, (k - .5) * 3.6 * (shot.dir || 1)); } }
    this.aspect = cam.aspect;
    if (!this.clear(w.eye, w.aim, shot, w.fov, this.subjOf(shot))) { const c = this.cam0; w = { eye: V3(...c.eye), aim: V3(...c.target), fov: c.fov ?? 48 }; if (!this.clear(w.eye, w.aim)) this.ground(w.eye); }   // bị tán cây che: về góc toàn mở cảnh
    const first = i !== this.cur || !this.eye, glide = first && !!this.eye && !!shot.glide, cut = first && !glide; this.cur = i;
    if (glide) this.glideLeft = 3.6;
    if (cut) { this.eye = w.eye.clone(); this.aim = w.aim.clone(); this.fov = w.fov; this.glideLeft = 0; }
    else { const g = (this.glideLeft || 0) > 0, ke = 1 - Math.exp(-Math.max(0, dt) / (g ? 1.8 : 1.4)), ka = 1 - Math.exp(-Math.max(0, dt) / (g ? 1.1 : .8)); this.glideLeft = Math.max(0, (this.glideLeft || 0) - Math.max(0, dt)); this.eye.lerp(w.eye, ke); this.aim.lerp(w.aim, ka); this.fov += (w.fov - this.fov) * ke; }
    // không đâm vào lính: đẩy ra TỪ TỪ (trước đây dịch thẳng vị trí máy mỗi khung nên khung hình giật)
    const want = this.away(this.eye.clone()).sub(this.eye);
    if (cut || !this.push) this.push = want; else this.push.lerp(want, 1 - Math.exp(-Math.max(0, dt) / .35));
    { const e = this.eye.clone().add(this.push); if (this.away(e.clone(), 1.6).distanceTo(e) > 1e-3) this.push.copy(want); }   // sắp đâm vào người thì tránh ngay
    // máy cầm tay rất nhẹ, không rung giật
    const t = this.S.T || 0, n = (a, b) => Math.sin(t * a + b) * .6 + Math.sin(t * a * 2.3 + b) * .3;
    let hand = ['establish', 'wide', 'descent', 'crane', 'sweep'].includes(shot.type) ? .004 : shot.type === 'chase' || shot.type === 'low' ? .012 : .007;   // chạy theo quân thì rung nhiều hơn (máy cầm tay), cú rộng thì êm
    if (shot.beat && shot.beat.kind === 'blast') hand *= 1 + 5 * Math.exp(-Math.max(0, ((p - shot.p) / 100 * this.dur)) / .45);   // đạn pháo nổ: máy giật rồi ổn dần
    cam.position.copy(this.eye).add(this.push).add(V3(n(1.1, 1) * hand, n(1.4, 2) * hand * .7, n(.9, 3) * hand));
    cam.fov = this.fov; cam.updateProjectionMatrix(); cam.lookAt(this.aim);
    this._cutT = (this._cutT || 0) + Math.max(0, dt);
    if (cut || this._cutT > .25) { this._cutT = 0; this.S.env?.cutFoliage?.(cam.position, this.aim, cam, cut); }   // dọn lá chắn ống kính: làm lại mỗi cú máy, bổ sung 4 lần/giây
    if (this.B.scene) { this.marks = this.marks || new BattleMarks(this.B); this.marks.show(shot.type === 'establish' || shot.type === 'wide' || shot.type === 'crane' || shot.type === 'over', p, this.H); }
    return { p: cam.position.clone(), la: this.aim.clone(), shot: shot.type };
  }
}
