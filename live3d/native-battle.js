// Trận đánh theo kịch bản cho cách dựng mới: mỗi đơn vị đi đúng đường, đúng lúc, làm đúng việc mà lời kể nói.
// Không có AI tự chọn chỗ chạy hay tự bắn lung tung: vị trí, hướng, hành động, thương vong đều do nativeStage.battle quy định.
import * as THREE from 'three';
import { Battle } from './battle.js';
import { AirDrop } from './airdrop.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const AIR = new Set(['helicopter', 'fighter', 'bomber']);
const RUN = 2.4;   // trên tốc độ này (m/s) bộ binh chạy, dưới thì đi
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

import { unitAt, slot } from './native-battle-plan.js';
export { unitAt, slot };

export class NativeBattle extends Battle {
  constructor(S, sc, side0, side1, plan) { NativeBattle._plan = plan; super(S, sc, side0, side1); }
  initOrders() { this.plan = NativeBattle._plan; NativeBattle._plan = null; this.olist = []; this.oi = 0; this.scripted = false; this._rm = new Set(); this.hint = null; this.cmd = { mode: ['engage', 'engage'], vmode: ['engage', 'engage'], until: [0, 0], vuntil: [0, 0], setT: [-1, -1], fireUntil: 0, navalUntil: 0, airUntil: 0 }; }
  tickOrders() { }
  stage() { }
  build() {
    const S = this.S, plan = this.plan, H = this.H();
    this.units = []; this.evDone = new Set();
    for (const u of plan.units) {
      const sd = u.side === 'b' ? 1 : 0, side = sd ? this.sideB : this.sideA, nat = (side && (side.nat || side.id)) || (sd ? this.n1 : this.n0);
      const st = unitAt(u, 0), yaw0 = this.heading(u, 0), unit = { def: u, sd, men: [], cars: [], lost: 0 };
      if (u.kind === 'infantry') {
        for (let j = 0; j < u.count; j++) {
          const row = { id: u.id + '_' + j, role: 'soldier', side: side?.id, skin: ['tan', 'olive', 'brown', 'fair'][j % 4], keys: [{ f: 0, at: 'stand1', pose: 'stand' }] };
          const a = S.makeActor(row, 200 + this.units.length * 30 + j, this.sc, S.tl); S.actors = S.actors.filter(o => o !== a);
          const [ox, oz] = slot(u, j, u.count, yaw0); a.pos.set(st.x + ox, 0, st.z + oz); a.pz = a.pos.z; a.sd = sd; a.yaw = yaw0; a.root.rotation.y = yaw0; a.dead = false; a.doom = 1e9; a.fireT = this.R() * 1.2; a.slot = j; a.unit = unit; a.cur = null;
          a.root.position.set(a.pos.x, H(a.pos.x, a.pz), a.pz);
          this.setAct(a, ['pose_hold_rifle', 'pose_stand']); this.crowd.push(a); unit.men.push(a);
        }
      } else {
        for (let j = 0; j < u.count; j++) {
          const [ox, oz] = slot(u, j, u.count, yaw0), air = AIR.has(u.kind);
          const v = this.veh(u.kind, nat, st.x + ox, st.z + oz, yaw0 + Math.PI, { y: air ? (u.altitude ?? 14) + j * 2 : 0, plane: air, sd, scriptedUnit: unit, slot: j, fire: u.kind === 'tank' ? 1 + j : undefined });
          if (v) { v.vx = v.vz = 0; unit.cars.push(v); }
        }
      }
      this.units.push(unit);
    }
  }
  H() { return this.S.env && this.S.env.hgt ? (x, z) => this.S.env.hgt(x, z) : () => 0; }
  pNow() { return clamp(this.t / Math.max(.1, this.S.dur) * 100, 0, 100); }
  unitById(id) { return this.units.find(u => u.def.id === id); }
  centre(unit) { const live = [...unit.men.filter(a => !a.dead).map(a => [a.pos.x, a.pz]), ...unit.cars.map(v => [v.g.position.x, v.g.position.z])]; if (!live.length) { const s = unitAt(unit.def, this.pNow()); return [s.x, s.z]; } return live.reduce((m, q) => [m[0] + q[0] / live.length, m[1] + q[1] / live.length], [0, 0]); }
  // hướng nhìn của đơn vị: đi thì nhìn theo đường (lùi thì vẫn chạy về sau, ngoái lại khi bắn), đứng thì nhìn mục tiêu hoặc theo face
  heading(u, p) {
    const s = unitAt(u, p), k = s.key;
    const tg = k.target && this.plan.units.find(x => x.id === k.target);
    if (k.face) return Math.atan2(k.face[0] - s.x, k.face[1] - s.z);
    if (s.moving && s.to) return Math.atan2(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]);
    if (tg) { const t = unitAt(tg, p); return Math.atan2(t.x - s.x, t.z - s.z); }
    const nx = u.keys[s.i + 1], pv = u.keys[s.i - 1];
    if (nx) return Math.atan2(nx.at[0] - k.at[0], nx.at[1] - k.at[1]) || 0;
    if (pv) return Math.atan2(k.at[0] - pv.at[0], k.at[1] - pv.at[1]) || 0;
    return 0;
  }
  update(dt) {
    this.t += dt; const fx = this.fx, R = this.R, H = this.H(), p = this.pNow();
    // sự kiện có giờ: pháo, không kích, khói, pháo sáng
    for (const [i, e] of (this.plan.events || []).entries()) if (!this.evDone.has(i) && e.p <= p) { this.evDone.add(i); this.event(e, H); }
    for (const unit of this.units) {
      const u = unit.def, s = unitAt(u, p), k = s.key, yaw = this.heading(u, p);
      // thương vong đúng mốc lời kể nói
      if (k.losses && !unit.lossKeys?.has(s.i)) { (unit.lossKeys = unit.lossKeys || new Set()).add(s.i); let n = k.losses; for (const a of unit.men.slice().reverse()) if (n > 0 && !a.dead) { a.doom = this.t + (k.losses - n) * .45 + .2; n--; } for (const v of unit.cars) if (n-- > 0 && !v.burning) { v.burning = true; fx.explosion(v.g.position.clone().setY(v.g.position.y + 1), 1.2); fx.addSource?.('smoke', v.g.position.clone().setY(v.g.position.y + 1.5), 1.4, 8); } }
      const speed = s.moving && s.to ? Math.hypot(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]) / Math.max(.1, (s.to.p - k.p) / 100 * this.S.dur) : 0;
      const tgU = k.target && this.unitById(k.target), tc = tgU ? this.centre(tgU) : null;
      const shooting = tgU && (k.do === 'fire' || k.do === 'advance' || (k.do === 'retreat' && k.cover) || k.do === 'prone');
      for (const a of unit.men) this.stepMan(a, unit, s, k, yaw, speed, tc, shooting, dt, H);
      for (const v of unit.cars) this.stepCar(v, unit, s, k, yaw, speed, tc, shooting, dt, H);
    }
    for (const d of this.drops || []) d.update(dt);
    for (const v of this._rm) { this.scene.remove(v.g); const i = this.vs.indexOf(v); if (i >= 0) this.vs.splice(i, 1); } this._rm.clear();
    for (const v of this.vs) { if (v.crew) for (const a of v.crew) a.mixer.update(dt); const ud = v.ac && v.ac.userData; if (ud && ud.update) ud.update(this.t); }   /* chỉ quay cánh quạt và cử động tổ lái, không thêm pháo phòng không hay bom ngoài kịch bản */
    fx.update(dt);
  }
  stepMan(a, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    const S = this.S, R = this.R, fx = this.fx; a.mixer.update(dt);
    if (a.dead) { a.deadT += dt; a.baseY = H(a.pos.x, a.pz); a.root.position.set(a.pos.x, a.baseY, a.pz); S.dieFX(a, { pose: 'die', f: 1, dir: a.dd }, 1 + a.deadT / S.dur); return; }
    if (this.t > a.doom) { a.dead = true; a.st = 'dying'; a.deadT = 0; a.dd = k.do === 'retreat' ? 'front' : 'back'; this.setAct(a, ['pose_stand']); fx.puff('smoke', V3(a.pos.x, H(a.pos.x, a.pz) + .3, a.pz), V3(0, .3, 0), 1.2, .5, 1.5, 0x9a8e78, 0xbdb39c, false, .3, .6, .1); return; }
    const n = unit.def.count, [ox, oz] = slot(unit.def, a.slot, n, k.do === 'retreat' && s.moving ? yaw + Math.PI : yaw);
    const wx = s.x + ox, wz = s.z + oz, dx = wx - a.pos.x, dz = wz - a.pz, d = Math.hypot(dx, dz);
    // đi tới chỗ của mình trong đội hình (không nhảy cóc): tốc độ tối đa có giới hạn
    const vmax = Math.max(speed * 1.25, 1.2), step = Math.min(d, vmax * dt);
    if (d > .02) { a.pos.x += dx / d * step; a.pz += dz / d * step; }
    const moving = d > .25 || (s.moving && speed > .15);
    let face = moving && d > .25 ? Math.atan2(dx, dz) : yaw;
    if (shooting && tc && !moving) face = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz);
    let dy = Math.atan2(Math.sin(face - a.yaw), Math.cos(face - a.yaw)); a.yaw += clamp(dy, -5 * dt, 5 * dt); a.root.rotation.y = a.yaw;
    a.root.position.set(a.pos.x, H(a.pos.x, a.pz), a.pz);
    // tư thế theo việc đang làm
    const sp = moving ? Math.max(speed, step / Math.max(dt, 1e-4)) : 0;
    if (moving) this.setAct(a, k.do === 'advance' && shooting && sp < 3.6 ? ['move_run_fire', 'move_run_rifle'] : sp > RUN ? (a.slot % 3 === 1 ? ['move_crouch_run', 'move_run_rifle'] : ['move_run_rifle']) : ['move_walk_rifle', 'pose_walk_rifle']);
    else if (k.do === 'prone') this.setAct(a, shooting ? ['pose_prone_fire', 'pose_prone_aim'] : ['pose_prone_aim', 'pose_stand']);
    else if (k.do === 'fire') this.setAct(a, a.slot % 3 === 2 ? ['pose_prone_fire', 'pose_prone_aim'] : ['pose_kneel_fire', 'pose_aim_rifle', 'pose_fire_rifle']);
    else if (k.do === 'fall') this.setAct(a, ['pose_crouch', 'pose_stand']);
    else this.setAct(a, a.slot === 0 && k.do === 'hold' ? ['pose_point', 'pose_hold_rifle'] : ['pose_hold_rifle', 'pose_stand']);
    if (a.act && /^move_/.test(a.cn || '')) a.act.timeScale = clamp(sp / ({ run_rifle: 3.8, run_fire: 3.3, crouch_run: 2.3, walk_rifle: 1.35 }[a.cn.slice(5)] || 1.4), .55, 1.45);
    // bắn đúng mục tiêu mà mốc ghi, không bắn khi không có mục tiêu
    if (shooting && tc && (a.fireT -= dt) <= 0) {
      a.fireT = (k.do === 'fire' || k.do === 'prone' ? .7 : 1.3) * (.6 + R() * .8);
      const wa = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz), f3 = V3(Math.sin(wa), 0, Math.cos(wa)), y = H(a.pos.x, a.pz) + (/prone/.test(a.cn || '') ? .35 : /kneel/.test(a.cn || '') ? .9 : 1.35);
      const mp = V3(a.pos.x, y, a.pz).addScaledVector(f3, 1.0); fx.muzzle(mp, f3, 1, { gun: a.kit && a.kit.gun, nat: (a.side && a.side.id) || (a.sd ? this.n1 : this.n0) });
      fx.tracer(mp, V3(tc[0] + (R() - .5) * 6, H(tc[0], tc[1]) + 1, tc[1] + (R() - .5) * 6), 110);
    }
    const rf = (a.gear || []).find(g => g.userData.rifle); if (rf) S.updateRifle?.(a, { pose: (a.cn || '').replace(/^(pose|move|clip|once)_/, '') });
  }
  stepCar(v, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    const R = this.R, fx = this.fx, air = v.plane, [ox, oz] = slot(unit.def, v.slot, unit.def.count, yaw);
    const wx = s.x + ox, wz = s.z + oz, p = v.g.position, dx = wx - p.x, dz = wz - p.z, d = Math.hypot(dx, dz);
    if (v.burning) { if (R() < dt * 6) fx.puff('smoke', p.clone().add(V3((R() - .5), 1.4, (R() - .5))), V3(0, 1.2, 0), 3.5, 1, 4, 0x2a2622, 0x5a544c, false, .5, .3, .3); return; }
    const vmax = Math.max(speed * 1.2, air ? 8 : 2), step = Math.min(d, vmax * dt);
    if (d > .02) { p.x += dx / d * step; p.z += dz / d * step; }
    const face = d > .4 ? Math.atan2(-dx, -dz) : this.face(Math.sin(yaw), Math.cos(yaw));
    let dy = Math.atan2(Math.sin(face - v.g.rotation.y), Math.cos(face - v.g.rotation.y)); v.g.rotation.y += clamp(dy, -1.2 * dt, 1.2 * dt);
    if (air) { p.y = H(p.x, p.z) + (unit.def.altitude ?? 14) + v.slot * 2 + Math.sin(this.t * 1.3 + v.slot) * .3; if (v.ac?.userData?.rotor) v.ac.userData.rotor.rotation.y += dt * 30; }
    else p.y = H(p.x, p.z) + .02;
    if (v.tk) { v.dist += step; v.tk.userData.update(v.dist); if (v.rec > 0) { v.rec = Math.max(0, v.rec - dt * 1.6); v.tk.userData.gun.position.z = -1.2 + v.rec * .35; } }
    if (!air && step > .01 && R() < dt * 4) fx.puff('smoke', p.clone().add(V3((R() - .5) * 2, .3, (R() - .5) * 2)), V3((R() - .5) * .4, .6, 0), 2.2, .6, 2.2, 0x9a8e78, 0xbdb39c, false, .3, .6, .1);
    if (shooting && tc && v.kind === 'tank' && (v.fire -= dt) <= 0) {
      v.fire = 2.6 + R() * 2; const ud = v.tk && v.tk.userData, ang = Math.atan2(-(tc[0] - p.x), -(tc[1] - p.z)), f3 = V3(-Math.sin(ang), 0, -Math.cos(ang));
      if (ud) { ud.turret.rotation.y = ang - v.g.rotation.y; v.g.updateMatrixWorld(true); }
      let mp = p.clone().addScaledVector(f3, 4.2).setY(p.y + 2.2); if (ud) { mp = new THREE.Vector3(); ud.tip.getWorldPosition(mp); } v.rec = 1;
      fx.muzzle(mp, f3, 1.4, { kind: 'cannon', nat: v.nat }); const tp = V3(tc[0] + (R() - .5) * 4, H(tc[0], tc[1]), tc[1] + (R() - .5) * 4); fx.tracer(mp, tp, 160, 0xffe0a0); fx.at(fx.t + .25, f => f.explosion(tp, .6));
    } else if (shooting && tc && air && (v.ft = (v.ft ?? 1) - dt) <= 0) {
      v.ft = .9 + R() * .6; const tp = V3(tc[0] + (R() - .5) * 8, H(tc[0], tc[1]), tc[1] + (R() - .5) * 8), mp = p.clone().setY(p.y - .8); fx.muzzle(mp, tp.clone().sub(mp).normalize(), 1.2, { kind: 'mg', nat: v.nat }); fx.tracer(mp, tp, 150);
      if (R() < .35) fx.at(fx.t + .3, f => f.explosion(tp, .4));
    }
  }
  event(e, H) {
    if (e.kind === 'airdrop' || e.kind === 'paradrop') { (this.drops = this.drops || []).push(new AirDrop(this, e, H)); return; }
    const fx = this.fx, R = this.R, n = e.count ?? (e.kind === 'airstrike' ? 4 : e.kind === 'shell' ? 5 : 1), r = e.radius ?? 6;
    for (let i = 0; i < n; i++) {
      const x = e.at[0] + (R() - .5) * 2 * r, z = e.at[1] + (R() - .5) * 2 * r, at = V3(x, H(x, z), z), t = fx.t + i * (e.kind === 'airstrike' ? .22 : .55) + R() * .2;
      if (e.kind === 'smoke') fx.at(t, f => { for (let j = 0; j < 6; j++) f.smoke(at.clone().add(V3((R() - .5) * 3, .5, (R() - .5) * 3)), 2.2, 1.0, false); });
      else if (e.kind === 'flare') fx.at(t, f => f.fire(at.clone().setY(at.y + 40), .6));
      else if (e.kind === 'napalm') fx.at(t, f => { f.explosion(at, 1.6); for (let j = 0; j < 5; j++) f.fire(at.clone().add(V3((R() - .5) * 6, .2, (R() - .5) * 3)), 2.4); f.smoke(at.clone().setY(at.y + 2), 3, 2, true); });
      else fx.at(t, f => { f.explosion(at, e.kind === 'airstrike' ? 1.4 : 1); f.sparks(at.clone().setY(at.y + .6), 10); });
    }
    this.setHint?.(V3(e.at[0], 0, e.at[1]), this.t + 2.5);
  }
}
