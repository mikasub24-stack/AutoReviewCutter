// Trận đánh theo kịch bản cho cách dựng mới: mỗi đơn vị đi đúng đường, đúng lúc, làm đúng việc mà lời kể nói.
// Không có AI tự chọn chỗ chạy hay tự bắn lung tung: vị trí, hướng, hành động, thương vong đều do nativeStage.battle quy định.
import * as THREE from 'three';
import { Battle } from './battle.js';
import { AirDrop } from './airdrop.js';
import { buildHorse } from './horse.js';
import { makeGalley } from './boats.js';
import { makeOcean } from './ocean.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const AIR = new Set(['helicopter', 'fighter', 'bomber']);
const SHIPS = new Set(['galley', 'destroyer', 'patrol_boat', 'landing_craft', 'sampan']);   // tàu thuyền: đi trên mặt nước y=0, nhấp nhô, có bọt sóng; có thể chìm
const RUN = 2.4;   // trên tốc độ này (m/s) bộ binh chạy, dưới thì đi
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const PRE_GUN = /ancient|medieval|classic|bronze|iron|fiction/;   // thời trước thuốc súng: giáo, khiên, lao, tên; không chớp nòng, không vệt đạn

import { unitAt, slot } from './native-battle-plan.js';
import { buildQuay } from './native-quay.js';
import { pickFoe, pickCar, supportTarget } from './native-fire.js';
import { quayRects, boatBoxes, unitSpots } from './native-quay-plan.js';
import { Crowd } from './native-crowd.js';
import { newWalker, stepWalker, formationYaw, formationRadius, effectiveDef, headingOf, newVehicle, stepVehicle, separate, lineBlockedBy, newOverboard, stepOverboard, dryGround, RUN_CAP } from './native-move.js';
import { blockedByGround } from './native-sight.js';
import { enrichBattleMotion } from './native-motion.js';
import { buildCover } from './native-cover.js';
export { unitAt, slot };

// người ngồi trên ngựa: dáng ngồi ghế được sửa thành ngồi cưỡi: hai đùi dạng ra ôm sườn ngựa, cẳng chân buông xuôi (thời cổ không có bàn đạp)
const SEATS = 8, BOAT_DECK = .34;
// xuồng cao su quân sự: thân nhọn mũi, mạn phao, sàn, máy đuôi (mũi theo +z)
function makeBoat() {
  const g = new THREE.Group(), hull = new THREE.MeshStandardMaterial({ color: 0x3f4438, roughness: .85 }), deck = new THREE.MeshStandardMaterial({ color: 0x55513f, roughness: .9 }), dark = new THREE.MeshStandardMaterial({ color: 0x1d1f1e, roughness: .6, metalness: .3 });
  const add = (geo, mat, x, y, z) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; g.add(m); return m; };
  const tube = new THREE.CatmullRomCurve3([[-1.05, -2.9], [-1.2, 0], [-1.05, 2.1], [0, 3.3], [1.05, 2.1], [1.2, 0], [1.05, -2.9]].map(([x, z]) => V3(x, .34, z)));
  add(new THREE.TubeGeometry(tube, 48, .34, 10), hull, 0, 0, 0);
  add(new THREE.BoxGeometry(2.1, .3, 5), deck, 0, .17, -.4); add(new THREE.BoxGeometry(1.3, .3, 1.2), deck, 0, .17, 2.3);
  add(new THREE.BoxGeometry(2.2, .55, .18), dark, 0, .45, -2.9); add(new THREE.BoxGeometry(.4, .55, .45), dark, 0, .85, -3.15); add(new THREE.CylinderGeometry(.07, .07, .9, 8), dark, 0, .15, -3.2);
  g.name = 'native_boat'; return g;
}
const _q = new THREE.Quaternion(), _w = new THREE.Quaternion(), _p = new THREE.Quaternion();
function worldTurn(b, axis, ang) { if (!b) return; _q.setFromAxisAngle(axis, ang); b.getWorldQuaternion(_w); b.parent.getWorldQuaternion(_p); b.quaternion.copy(_p.invert().multiply(_q.multiply(_w))); b.updateWorldMatrix(false, true); }
function straddle(a) {
  const bone = n => a.m.getObjectByName('mixamorig' + n); a.root.updateMatrixWorld(true);
  const side = V3(Math.cos(a.yaw), 0, -Math.sin(a.yaw));
  for (const [nm, sg] of [['Left', 1], ['Right', -1]]) {
    worldTurn(bone(nm + 'UpLeg'), UP, sg * STRADDLE.abd); worldTurn(bone(nm + 'UpLeg'), side, STRADDLE.thigh);
    worldTurn(bone(nm + 'Leg'), side, STRADDLE.knee);
  }
}
const STRADDLE = { abd: .42, thigh: .55, knee: -.35 }, UP = new THREE.Vector3(0, 1, 0);
export class NativeBattle extends Battle {
  constructor(S, sc, side0, side1, plan) { NativeBattle._plan = plan; super(S, sc, side0, side1); }
  initOrders() { this.plan = enrichBattleMotion(NativeBattle._plan, this.S.dur, { war: this.sc && this.sc.war, pre: PRE_GUN.test(String(this.era || '')) }); NativeBattle._plan = null; this.olist = []; this.oi = 0; this.scripted = false; this._rm = new Set(); this.hint = null; this.cmd = { mode: ['engage', 'engage'], vmode: ['engage', 'engage'], until: [0, 0], vuntil: [0, 0], setT: [-1, -1], fireUntil: 0, navalUntil: 0, airUntil: 0 }; }
  // Tướng / chỉ huy đơn vị thời cổ: mũ có lông đuôi ngựa dọc đỉnh mũ và áo choàng màu phe (gắn vào xương, đi theo người).
  // Cận chiến thời cổ: kẻ địch còn sống trong tầm giáp lá cà thì quay mặt về phía nó và đâm theo chu kỳ.
  // Không có clip đâm trong kho động tác nên xoay xương trên nền tư thế cầm giáo (tay phải đưa tới, thân ngả về trước); nhịp đâm lệch nhau từng người.
  // hướng từ chỗ cầm tới mũi giáo, theo toạ độ cục bộ của giáo (cạnh dài nhất của hộp bao, phía xa gốc hơn)
  tipAxis(sp) {
    if (sp.userData.tipL) return sp.userData.tipL;
    sp.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(sp.matrixWorld).invert(), box = new THREE.Box3();
    sp.traverse(o => { if (o.isMesh && o.geometry) { o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld))); } });
    const e = [[box.min.x, box.max.x], [box.min.y, box.max.y], [box.min.z, box.max.z]].map(([l, h]) => Math.abs(h) > Math.abs(l) ? h : l), ab = e.map(Math.abs), i = ab.indexOf(Math.max(...ab)), v = V3(0, 0, 0);
    v.setComponent(i, Math.sign(e[i]) || 1); return (sp.userData.tipL = v);
  }
  // nhịp chiến đấu của từng người (lệch nhau theo slot): bắn → thụp tránh đạn → nhổm lên ngắm, để cả đội không đứng y một tư thế
  phase(a) { const s = a.slot | 0, per = 4.6 + (s % 4) * .7, f = (((this.t || 0) + s * 1.73) % per) / per; return f < .55 ? 'fire' : f < .77 ? 'duck' : 'aim'; }
  spearRest(a) { if (!a.spQ0) return; const sp = (a.gear || []).find(g => g.userData && g.userData.spear); if (sp) sp.quaternion.copy(a.spQ0); }
  // three.js chỉ ghi lại xương khi giá trị clip đổi: với tư thế tĩnh, xoay xương thêm mỗi khung sẽ cộng dồn mãi.
  // Nên mỗi khung trả xương đã chỉnh về giá trị gốc (nếu clip chưa ghi đè) rồi mới áp độ lệch mới.
  unmod(a) { const T = a.tr; if (!T) return; for (const [bn, st] of T) if (st.on) { if (bn.quaternion.equals(st.m)) bn.quaternion.copy(st.b); st.on = false; } }
  track(a, bn) { const T = a.tr || (a.tr = new Map()); let st = T.get(bn); if (!st) { st = { b: new THREE.Quaternion(), m: new THREE.Quaternion(), on: false }; T.set(bn, st); } if (!st.on) { st.b.copy(bn.quaternion); st.on = true; } return st; }
  tracked(a, bn) { const st = a.tr && a.tr.get(bn); if (st) st.m.copy(bn.quaternion); }
  // Quân đứng yên (hold) không còn là tượng: thở, đổi trọng tâm, đảo mắt nhìn quanh. Xoay nhẹ xương trên nền tư thế đứng, nhịp lệch nhau từng người
  // (kho động tác không có clip đứng nghỉ sống động). Biên độ nhỏ để không làm giáo/khiên gắn tay lệch.
  idle(a) {
    const m = a.m; if (!m) return;
    let I = a.idl; if (!I) { const R = this.R, r = () => R() * 6.283; I = a.idl = { b: null, p: [r(), r(), r(), r(), r(), r()], f: [.21 + R() * .08, .09 + R() * .06, .27 + R() * .1, .16 + R() * .08, .05 + R() * .04], A: .7 + R() * .6 };
      const bone = n => m.getObjectByName('mixamorig' + n) || m.getObjectByName('mixamorig:' + n);
      I.b = { sp1: bone('Spine1'), sp2: bone('Spine2'), hd: bone('Head'), nk: bone('Neck'), hp: bone('Hips'), ra: bone('RightArm'), la: bone('LeftArm') }; }
    const t = this.t, q = this._iq = this._iq || new THREE.Quaternion(), e = this._ie = this._ie || new THREE.Euler(), { b, p, f, A } = I;
    const rot = (bn, x, y, z) => { if (!bn) return; this.track(a, bn); e.set(x, y, z, 'XYZ'); q.setFromEuler(e); bn.quaternion.multiply(q); this.tracked(a, bn); };
    const S = Math.sin, k = 6.283;
    const breath = S(k * f[0] * t + p[0]);                      // thở
    const shift = S(k * f[1] * t + p[1]);                       // đổi chân trụ
    const look = S(k * f[2] * t + p[2]) * .6 + S(k * f[3] * t + p[3]) * .4, tilt = S(k * f[4] * t + p[4]);   // đảo mắt
    rot(b.hp, 0, .05 * A * shift, .07 * A * shift);
    rot(b.sp1, .03 * A * breath, .07 * A * shift, -.06 * A * shift);
    rot(b.sp2, .04 * A * breath, .08 * A * look, 0);
    rot(b.nk, .05 * A * tilt, .3 * A * look, 0);
    rot(b.hd, .06 * A * tilt, .4 * A * look, .04 * A * tilt);
    rot(b.ra, .06 * A * breath, 0, .05 * A * shift);
    rot(b.la, .06 * A * breath, 0, -.05 * A * shift);
  }
  foeNear(a, rad = 3.4) {
    let best = null, bd = rad * rad;
    for (const u of this.units) for (const b of u.men) { if (b.dead || b.sd === a.sd || b === a || Math.abs((b.hy || 0) - (a.hy || 0)) > 2.2) continue; const dx = b.pos.x - a.pos.x, dz = b.pz - a.pz, d2 = dx * dx + dz * dz; if (d2 < bd) { bd = d2; best = b; } }
    return best;
  }
  // nhát đâm/chém trúng: có xác suất làm đối thủ ngã (không phụ thuộc mốc kịch bản). Giữ lại đa số quân: tối đa 35% mỗi đơn vị, luôn còn ≥ nửa, người cầm cờ/chỉ huy (slot 0) chỉ ngã theo mốc kịch bản.
  alive(u) { return u.men.reduce((c, m) => c + (m.dead || m.doom < 1e8 ? 0 : 1), 0); }
  strike(a, p = .24) {
    const foe = a.foe; if (!foe || foe.dead || foe.doom < 1e8 || foe.slot === 0 || !foe.unit) return false;
    if (Math.hypot(foe.pos.x - a.pos.x, foe.pz - a.pz) > 3.2 || Math.abs((foe.hy || 0) - (a.hy || 0)) > 2.2) return false;
    const fu = foe.unit, n = fu.def.count; fu.autoLost = fu.autoLost || 0;
    if (fu.autoLost >= Math.floor(n * .35) || this.alive(fu) <= Math.ceil(n * .5) || this.R() > p) return false;
    fu.autoLost++; foe.doom = this.t + .12 + this.R() * .3; foe.dd = 'back'; return true;
  }
  thrust(a, dt, H) {
    const m = a.m; if (!m) return;
    const bone = n => m.getObjectByName('mixamorig' + n) || m.getObjectByName('mixamorig:' + n);
    a.thrT = (a.thrT ?? this.R() * 1.6) - dt; if (a.thrT <= 0) { a.thrT = 1.3 + this.R() * .9; a.thrP = 0; }
    const sp0 = (a.gear || []).find(g => g.userData && g.userData.spear); if (sp0 && !a.spQ0) a.spQ0 = sp0.quaternion.clone();
    if (a.thrP == null) { this.spearRest(a); return; } a.thrP += dt / .55; if (a.thrP > 1) { a.thrP = null; this.spearRest(a); return; }
    const sp0b = (a.gear || []).find(g => g.userData && g.userData.spear), bl = !sp0b && (a.gear || []).find(g => g.parent && /RightHand$/.test(g.parent.name || '') && !(g.userData && g.userData.spear));
    if (!sp0b && !bl) { a.thrP = null; return; }   // cung thủ, người không vũ khí: không đâm/chém
    const ph = a.thrP, e = ph < .3 ? ph / .3 : ph < .5 ? 1 : 1 - (ph - .5) / .5, k = e * e * (3 - 2 * e);
    const hp3 = V3(a.pos.x, H(a.pos.x, a.pz) + (a.hy || 0) + 1.3, a.pz);
    if (bl) {   // kiếm: vút gió lúc bổ xuống, kim loại va nhau lúc trúng
      if (ph < .1) { a.sw1 = a.sw2 = false; } if (ph >= .2 && !a.sw1) { a.sw1 = true; this.fx.emit('swish', hp3, .4, 0, null); } if (ph >= .45 && !a.sw2) { a.sw2 = true; this.fx.emit('clash', hp3, .35, 0, null); this.strike(a); }
    } else { if (!a.thrHit && ph >= .3) { a.thrHit = true; this.fx.emit('spearhit', hp3, .3, 0, null); this.strike(a); } if (ph < .3) a.thrHit = false; }   // giáo đâm vào khiên gỗ/mây
    a.root.updateMatrixWorld(true);
    const f = V3(Math.sin(a.yaw), 0, Math.cos(a.yaw)), up = V3(0, 1, 0), lat = new THREE.Vector3().crossVectors(f, up), q = new THREE.Quaternion(), pq = new THREE.Quaternion(), wq = new THREE.Quaternion();
    const swing = (b, axis, ang) => { if (!b || !b.parent) return; this.track(a, b); b.parent.getWorldQuaternion(pq); b.getWorldQuaternion(wq); q.setFromAxisAngle(axis, ang); wq.premultiply(q); b.quaternion.copy(pq.invert().multiply(wq)); this.tracked(a, b); b.updateMatrixWorld(true); };
    if (bl) {   // chém kiếm/rìu: giơ cao qua vai (ph 0–.3), bổ chéo xuống trước mặt (.3–.5), thu về
      const w = ph < .3 ? Math.sin(ph / .3 * Math.PI / 2) : ph < .5 ? 1 - ((ph - .3) / .2) ** 2 : 0, r = ph < .3 ? ph / .3 : ph < .5 ? 1 : 1 - (ph - .5) / .5;
      const arm = ph < .3 ? 2.6 * w : ph < .5 ? 2.6 - 2.2 * (1 - w) : .4 * Math.max(0, 1 - (ph - .5) / .5);
      const lean = ph < .3 ? -.22 * r : ph < .5 ? -.22 + .62 * ((ph - .3) / .2) : .4 * Math.max(0, 1 - (ph - .5) / .5);
      swing(bone('Spine1') || bone('Spine'), lat.clone().negate(), lean);
      swing(bone('RightArm'), lat, arm); swing(bone('RightForeArm'), lat, .5 * Math.min(1, arm)); swing(bone('LeftArm'), lat, .3 * Math.min(1, arm));
      return;
    }
    swing(bone('Spine1') || bone('Spine'), lat.clone().negate(), .30 * k);
    swing(bone('RightArm'), lat, 1.0 * k);
    swing(bone('RightForeArm'), lat, .45 * k);
    swing(bone('LeftArm'), lat, .5 * k);
    // mũi giáo chĩa vào ngực kẻ địch khi đâm (trục dọc giáo là +Y cục bộ; cán nằm trong tay phải)
    const sp = (a.gear || []).find(g => g.userData && g.userData.spear), foe = a.foe, tipL = sp ? this.tipAxis(sp) : null;
    if (sp && sp.parent && foe && k > .02) {
      const hp = sp.parent.getWorldPosition(V3(0, 0, 0)), aim = V3(foe.pos.x, H(foe.pos.x, foe.pz) + (foe.hy || 0) + 1.25, foe.pz).sub(hp).normalize(), cq = sp.getWorldQuaternion(new THREE.Quaternion()), cur = tipL.clone().applyQuaternion(cq).normalize();
      const dir = cur.clone().lerp(aim, Math.min(1, k * 1.15)).normalize(); const nq = new THREE.Quaternion().setFromUnitVectors(cur, dir).multiply(cq);
      sp.parent.getWorldQuaternion(pq); sp.quaternion.copy(pq.invert().multiply(nq));
    }
  }
  dressLeader(a, side) {
    const m = a.m; if (!m || a.leaderDressed) return; a.leaderDressed = true;
    const bone = n => m.getObjectByName('mixamorig' + n) || m.getObjectByName('mixamorig:' + n), head = bone('Head'), spine = bone('Spine2') || bone('Spine1') || bone('Spine'); if (!head || !spine) return;
    const col = new THREE.Color('#' + String(side?.banner || 'b03a2e').replace('#', '')), dark = col.clone().multiplyScalar(.6);
    a.root.updateMatrixWorld(true);
    const yaw = a.root.rotation.y, R = new THREE.Matrix4().makeRotationY(yaw), fwd = V3(Math.sin(yaw), 0, Math.cos(yaw));
    const attach = (b, obj, wp) => { b.updateWorldMatrix(true, false); const loc = new THREE.Matrix4().copy(b.matrixWorld).invert().multiply(new THREE.Matrix4().makeTranslation(wp.x, wp.y, wp.z).multiply(R)); loc.decompose(obj.position, obj.quaternion, obj.scale); obj.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); b.add(obj); };
    // lông mũ: dải cong dọc từ trán ra gáy, dựng trên đỉnh mũ
    const top = m.getObjectByName('mixamorigHeadTop_End'), hp = (top || head).getWorldPosition(V3(0, 0, 0)); if (!top) hp.y += .22;
    const cr = new THREE.Shape(); cr.moveTo(.2, -.02); cr.bezierCurveTo(.26, .2, .04, .3, -.12, .2); cr.bezierCurveTo(-.22, .15, -.24, .02, -.26, -.14); cr.lineTo(-.2, -.1); cr.bezierCurveTo(-.12, .08, .0, .12, .14, .02); cr.closePath();
    const crest = new THREE.Mesh(new THREE.ShapeGeometry(cr, 10), new THREE.MeshStandardMaterial({ color: col, side: THREE.DoubleSide, roughness: .85 })); crest.geometry.rotateY(Math.PI / 2);
    attach(head, crest, hp.clone().add(V3(0, -.03, 0)));
    // áo choàng: tấm vải xoè dần xuống từ vai, buông sau lưng
    const sp = spine.getWorldPosition(V3(0, 0, 0)), cl = new THREE.Shape(); cl.moveTo(-.22, 0); cl.lineTo(.22, 0); cl.lineTo(.36, -.88); cl.lineTo(-.36, -.88); cl.closePath();
    const cloak = new THREE.Mesh(new THREE.ShapeGeometry(cl), new THREE.MeshStandardMaterial({ color: dark, side: THREE.DoubleSide, roughness: .9 }));
    attach(spine, cloak, sp.clone().addScaledVector(fwd, -.16).add(V3(0, .14, 0)));
  }
  // chiến thuyền chèo thời cổ dựng riêng; tàu hiện đại dùng bộ dựng sẵn của lớp cơ sở
  makeVeh(kind, nat) { if (kind === 'galley') return makeGalley({ nation: nat, side: this._vsd || 0 }); return super.makeVeh(kind, nat); }
  veh(kind, nat, x, z, yaw, opt = {}) { this._vsd = opt.sd; return super.veh(kind, nat, x, z, yaw, opt); }
  // thủy thủ thời cổ mặc bộ trang phục của đơn vị (period.items kind:"kit" unit:<id tàu>), cầm giáo; thời nay dùng lớp cơ sở
  crewVehicle(v) {
    if (!this.pre) return super.crewVehicle(v);
    const ud = v.ac && v.ac.userData; if (!ud || !ud.slots || !ud.slots.length) return;
    const S = this.S, R = this.R, items = ((this.sc.nativeStage && this.sc.nativeStage.period && this.sc.nativeStage.period.items) || []).filter(it => it && it.kind === 'kit');
    const uid = v.scriptedUnit && v.scriptedUnit.def && (v.scriptedUnit.def.parent || v.scriptedUnit.def.id), kitSpec = items.find(it => it.unit === uid) || items.find(it => (this.plan.units.find(u => u.id === it.unit) || {}).side === (v.sd ? 'b' : 'a'));
    const side = v.sd ? this.sideB : this.sideA; v.crew = [];
    ud.slots.forEach((sl, i) => { try {
      const row = { id: 'v' + (this.vs.length * 20 + i), role: 'soldier', side: side?.id, skin: ['tan', 'fair', 'olive', 'brown'][(i + this.vs.length) % 4], keys: [{ f: 0, at: 'stand1', pose: 'stand' }], ...(kitSpec ? { ancientKit: kitSpec } : {}) };
      const a = S.makeActor(row, 300 + this.vs.length * 20 + i, this.sc, S.tl); S.actors = S.actors.filter(o => o !== a);
      v.ac.add(a.root); a.root.position.set(sl.p[0], sl.p[1], sl.p[2]); a.root.rotation.y = sl.r || 0; a.cur = null; a.baseY = sl.p[1]; a.hy = 0;
      this.setAct(a, ['pose_hold_spear', 'pose_stand']); if (a.act) a.act.time = R() * 1.2; v.crew.push(a);
    } catch (e) { console.warn('crew', e.message); } });
  }
  tickOrders() { }
  stage() { }
  build() {
    const S = this.S, plan = this.plan, H = this.H();
    this.units = []; this.walk = new Crowd(); this.cover = null; this.boats = [];
    this.afloat = this.findAfloat();
    // công sự + gò cát đúng chỗ hai bên đứng bắn; lỗi dựng không được làm hỏng cả cảnh
    const planDry = this.afloat.size ? { ...plan, units: plan.units.filter(u => !this.afloat.has(u.id)) } : plan;   // quân đi xuồng: không dựng công sự giữa biển
    try { if (!this.afloat.size || planDry.units.some(u => u.kind === 'infantry')) this.cover = buildCover(this.scene, S, planDry, { sc: this.sc, pre: PRE_GUN.test(String(this.era || '')), coast: plan.units.some(u => SHIPS.has(u.kind)), sea: plan.units.some(u => SHIPS.has(u.kind)) && !plan.units.some(u => u.kind === 'infantry') }); if (this.cover) this.walk.setWalls(this.cover.walls); } catch (e) { console.warn('cover', e && e.message); this.cover = null; }
    // cảnh trên mặt biển mà kịch bản đặt bộ binh giữa nước: dựng bến đá dưới chân lính (người không đứng được trên nước)
    this.quay = null; try { this.quay = this.makeQuay(); } catch (e) { console.warn('quay', e && e.message); this.quay = null; }
    this.evDone = new Set(); this.pre = PRE_GUN.test(String(this.era || '')); this.miss = []; this.volT = new Map();
    for (const u of plan.units) {
      const sd = u.side === 'b' ? 1 : 0, side = sd ? this.sideB : this.sideA, nat = (side && (side.nat || side.id)) || (sd ? this.n1 : this.n0);
      const st = unitAt(u, 0), yaw0 = this.heading(u, 0), unit = { def: u, sd, men: [], cars: [], lost: 0, fy: yaw0 };
      if (u.kind === 'infantry' || u.kind === 'cavalry') {
        for (let j = 0; j < u.count; j++) {
          const kitSpec = ((this.sc.nativeStage && this.sc.nativeStage.period && this.sc.nativeStage.period.items) || []).find(it => it && it.kind === 'kit' && it.unit === (u.parent || u.id));
          const row = { id: u.id + '_' + j, role: 'soldier', side: side?.id, skin: ['tan', 'olive', 'brown', 'fair'][j % 4], keys: [{ f: 0, at: 'stand1', pose: 'stand' }], ...(kitSpec ? { ancientKit: kitSpec } : {}) };
          const a = S.makeActor(row, 200 + this.units.length * 30 + j, this.sc, S.tl); S.actors = S.actors.filter(o => o !== a);
          const [ox, oz] = slot(u, j, u.count, yaw0); a.pos.set(st.x + ox, 0, st.z + oz); a.pz = a.pos.z; a.sd = sd; a.yaw = yaw0; a.root.rotation.y = yaw0; a.dead = false; a.doom = 1e9; a.fireT = this.R() * 1.2; a.slot = j; a.unit = unit; a.cur = null;
          a.root.position.set(a.pos.x, H(a.pos.x, a.pz), a.pz);
          this.setAct(a, this.pre ? ['pose_hold_spear', 'pose_stand'] : ['pose_hold_rifle', 'pose_stand']); this.crowd.push(a); unit.men.push(a);
          if (j === 0 && this.pre) this.dressLeader(a, side);   // người đứng đầu đội hình thời cổ là tướng / chỉ huy: lông mũ và áo choàng màu phe
          if (u.kind === 'cavalry') {   // kỵ binh: mỗi người một con ngựa dựng thủ tục, khăn yên theo màu phe
            const hz = buildHorse({ seed: 17 + this.units.length * 31 + j * 7, cloth: [[0x7a2a22, 0x8a6a2a, 0x5a2a3a], [0x2a3a6a, 0x3a4a2a, 0x4a2a5a]][sd][j % 3] });
            hz.group.position.set(a.pos.x, H(a.pos.x, a.pz), a.pz); hz.group.rotation.y = yaw0; this.scene.add(hz.group); a.horse = hz; a.hv = 0; this.setAct(a, ['pose_sit', 'pose_stand']);
          }
        }
      } else {
        for (let j = 0; j < u.count; j++) {
          const [ox, oz] = slot(u, j, u.count, yaw0), air = AIR.has(u.kind);
          const v = this.veh(u.kind, nat, st.x + ox, st.z + oz, yaw0 + Math.PI, { y: air ? (u.altitude ?? 14) + j * 2 : 0, plane: air, sd, scriptedUnit: unit, slot: j, fire: u.kind === 'tank' ? 1 + j : undefined });
          if (v) { v.vx = v.vz = 0; unit.cars.push(v); }
        }
      }
      if (this.afloat.has(u.id)) this.board(unit);
      this.units.push(unit);
    }
    if (this.boats.length) this.stepBoats(0);
  }
  // xếp đội lên xuồng: tối đa 8 người một xuồng, ngồi hai hàng
  board(unit) {
    const n = Math.ceil(unit.men.length / SEATS);
    for (let i = 0; i < n; i++) { const g = makeBoat(); this.scene.add(g); this.boats.push({ g, unit, i, n }); }
    unit.men.forEach((a, j) => { const s = j % SEATS; a.boat = this.boats[this.boats.length - n + Math.floor(j / SEATS)]; a.seat = [s % 2 ? .55 : -.55, 1.7 - Math.floor(s / 2) * 1.15]; });
  }
  stepBoats(p = this.pNow()) {
    const items = this.boats.map(b => {
      const u = b.unit.def, s = unitAt(u, p), yaw = Number.isFinite(b.unit.fy) ? b.unit.fy : this.heading(u, 0), side = (b.i - (b.n - 1) / 2) * 4.6, back = (b.i % 2) * 1.8;
      return { b, yaw, x: s.x + Math.cos(yaw) * side - Math.sin(yaw) * back, z: s.z - Math.sin(yaw) * side - Math.cos(yaw) * back, r: 3, w: 1 };
    });
    separate(items, 3);
    for (const { b, x, z, yaw } of items) { b.g.position.set(x, .06 * Math.sin((this.t || 0) * 1.3 + b.i * 2 + x * .1), z); b.g.rotation.y = yaw; }
  }
  // người ngồi xuồng: đi theo xuồng, không tự bước; chỉ giương súng khi có địch thật
  stepAboard(a, unit, k, shooting, tc, dt) {
    a.mixer.update(dt); this.unmod(a);
    const g = a.boat.g, y = g.rotation.y, [lx, lz] = a.seat;
    a.pos.x = g.position.x + lx * Math.cos(y) + lz * Math.sin(y); a.pz = a.pos.z = g.position.z - lx * Math.sin(y) + lz * Math.cos(y); a.hy = g.position.y + BOAT_DECK;
    a.yaw = y; a.root.rotation.y = y; a.root.position.set(a.pos.x, a.hy, a.pz); a._still = false;
    if (a.dead) { a.deadT += dt; a.baseY = a.hy; this.S.dieFX(a, { pose: 'die', f: 1, dir: a.dd }, 1 + a.deadT / this.S.dur); return; }
    if (this.t > a.doom) { a.dead = true; a.st = 'dying'; a.deadT = 0; a.dd = 'back'; this.setAct(a, ['pose_stand']); return; }
    this.setAct(a, shooting ? ['pose_kneel_fire', 'pose_aim_rifle'] : ['pose_crouch', 'pose_hold_rifle']);
    if (shooting && tc) { const wa = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz); a.yaw = wa; a.root.rotation.y = wa; }
  }
  // Trận thời súng đạn trên nền biển: đội bộ binh có mọi mốc nằm trên mặt nước thì đi xuồng (không dựng «khối đá» nổi dưới chân)
  findAfloat() {
    const set = new Set(), land = this.scene.getObjectByName('native_terrain'), env = this.S.env;
    if (PRE_GUN.test(String(this.era || '')) || !land || !land.userData.water || !env || !env.hgt) return set;
    if (this.plan.units.some(u => SHIPS.has(u.kind))) return set;
    for (const u of this.plan.units) if (u.kind === 'infantry' && u.keys.every(k => env.hgt(k.at[0], k.at[1]) < .15)) set.add(u.id);
    return set;
  }
  makeQuay() {
    if (!PRE_GUN.test(String(this.era || ''))) return null;   // thời súng đạn dùng xuồng, không dùng bến đá
    const land = this.scene.getObjectByName('native_terrain'); if (!land || !land.userData.water || !this.S.env || !this.S.env.hgt) return null;
    if (this.plan.units.some(u => SHIPS.has(u.kind))) return null;   // tàu thật có boong riêng
    const spots = unitSpots(this.plan.units, (u, p) => this.heading(u, p), slot); if (!spots.length) return null;
    const boats = boatBoxes((this.sc.nativeStage && this.sc.nativeStage.objects) || []);
    return buildQuay(this.scene, this.S, quayRects(spots), boats);
  }
  H() { return this.S.env && this.S.env.hgt ? (x, z) => this.S.env.hgt(x, z) : () => 0; }
  pNow() { return clamp(this.t / Math.max(.1, this.S.dur) * 100, 0, 100); }
  unitById(id) { return this.units.find(u => u.def.id === id); }
  centre(unit) { const live = [...unit.men.filter(a => !a.dead).map(a => [a.pos.x, a.pz]), ...unit.cars.map(v => [v.g.position.x, v.g.position.z])]; if (!live.length) { const s = unitAt(unit.def, this.pNow()); return [s.x, s.z]; } return live.reduce((m, q) => [m[0] + q[0] / live.length, m[1] + q[1] / live.length], [0, 0]); }
  // đội hình đang dùng: đang đi mà đội hình là «rải» thì thành hàng ngang (tiến đánh) hoặc hàng dọc (hành quân), giữ nguyên suốt một chặng
  effDef(unit, s, k) { return effectiveDef(unit, unit.def, s, k); }
  friendlyInWay(a, tx, tz) {
    const list = []; for (const un of this.units) if (un.sd === a.sd) for (const m of un.men) if (m !== a && !m.dead && !m.horse && Math.abs(m.pos.x - a.pos.x) < 16 && Math.abs(m.pz - a.pz) < 16) list.push({ x: m.pos.x, z: m.pz });
    return list.length > 0 && lineBlockedBy(a.pos.x, a.pz, tx, tz, list, .6);
  }
  // xe không xuyên qua xe khác, tường công sự hay người: xe đẩy nhau ra, người bị xe đẩy ra mép thân xe
  keepApart() {
    const items = []; for (const un of this.units) for (const v of un.cars) if (!v.plane && !SHIPS.has(v.kind)) items.push({ v, x: v.g.position.x, z: v.g.position.z, r: v.kind === 'tank' ? 3.2 : 2.4, w: v.burning ? 0 : .5 });
    this.spaceMen();
    if (!items.length) return;
    const sync = q => { q.v.g.position.x = q.x; q.v.g.position.z = q.z; if (q.v.mv) { q.v.mv.x = q.x; q.v.mv.z = q.z; } };
    if (this.cover) for (const q of items) if (!q.v.burning) { const [x, z] = this.cover.pushOut(q.x, q.z, q.r * .8); if (x !== q.x || z !== q.z) { q.x = x; q.z = z; sync(q); } }
    if (items.length > 1 && separate(items, 2)) for (const q of items) if (!q.v.burning) sync(q);
    for (const q of items) for (const un of this.units) for (const a of un.men) {
      if (a.dead || a.horse) continue;
      const dx = a.pos.x - q.x, dz = a.pz - q.z, m = q.r + .35; if (Math.abs(dx) > m || Math.abs(dz) > m) continue;
      const d = Math.hypot(dx, dz); if (d >= m) continue;
      const nx = d > 1e-3 ? dx / d : 1, nz = d > 1e-3 ? dz / d : 0;
      a.pos.x = q.x + nx * m; a.pz = a.pos.z = q.z + nz * m; a.root.position.x = a.pos.x; a.root.position.z = a.pz;
    }
  }
  // người không đứng đè lên nhau: đẩy ra từ từ tới khi cách nhau ~0,8 m
  spaceMen() {
    const men = []; for (const un of this.units) for (const a of un.men) if (!a.dead && !a.horse && !a.boat) men.push({ a, x: a.pos.x, z: a.pz, r: .4, w: a._still ? .4 : 1 });
    if (men.length < 2 || !separate(men, 1)) return;
    for (const { a, x, z } of men) { const dx = x - a.pos.x, dz = z - a.pz, d = Math.hypot(dx, dz); if (d < 1e-4) continue; const k = Math.min(1, .02 / d); a.pos.x += dx * k; a.pz = a.pos.z = a.pz + dz * k; a.root.position.x = a.pos.x; a.root.position.z = a.pz; }
  }
  // hướng nhìn của đơn vị: đi thì nhìn theo đường (lùi thì vẫn chạy về sau, ngoái lại khi bắn), đứng thì nhìn mục tiêu hoặc theo face
  heading(u, p) { return headingOf(this.plan.units, u, p, unitAt); }
  update(dt) {
    this.t += dt; const fx = this.fx, R = this.R, H = this.H(), p = this.pNow();
    // biển thật có sóng (ocean.js): có đơn vị tàu thì thay mặt đất phẳng bằng mặt biển nhấp nhô, tàu nhấp nhô theo sóng
    if (this._sea === undefined) {
      this._sea = this.units.some(u => SHIPS.has(u.def.kind)) || !!this.quay || this.boats.length > 0;   // có bến đá thì cũng là cảnh biển: mặt nước thật có sóng
      if (this._sea) { const land = this.scene.getObjectByName('native_terrain'); const wt = !!(land && land.userData.water); this._wl = wt ? 0 : -.04; this.ocean = makeOcean(this.scene, { size: 1500, y: wt ? 0 : -.04, wave: this.quay ? .2 : .32, seg: 300, color: wt && land.material && land.material.color ? '#' + land.material.color.getHexString() : '#1f5f78' }); if (wt) { land.visible = false; const ap = this.scene.getObjectByName('native_apron'); if (ap) ap.visible = false; } }   /* mặt đất là mặt nước: thay bằng biển; còn lại (bãi biển, đảo) biển phủ phần đất thấp hơn 0 */
    }
    if (this.ocean) this.ocean.update(dt, this.t);
    // sự kiện có giờ: pháo, không kích, khói, pháo sáng
    for (const [i, e] of (this.plan.events || []).entries()) if (!this.evDone.has(i) && e.p <= p) { this.evDone.add(i); this.event(e, H); }
    // người đã ngã nằm lại chỗ cũ, người đang đi phải lách qua chứ không giẫm xuyên (native-crowd.js)
    this.walk.begin(); for (const un of this.units) for (const m of un.men) { if (m.horse || m.boat) continue; if (m.dead) this.walk.addDead(m.pos.x, m.pz, m); else if (m._still) this.walk.addStill(m.pos.x, m.pz, m); }
    this._firingPrev = this._firingNow; this._firingNow = false;   // đang có đội bộ binh nổ súng thì xe tăng đứng yên cũng yểm trợ
    if (this.boats.length) this.stepBoats();
    for (const unit of this.units) {
      const u = unit.def, s = unitAt(u, p), k = s.key;
      // hướng đội hình đổi từ từ (không nhảy theo từng mốc nên cả đội không xoay vòng); đi thì đội hình có hàng lối, đứng thì dàn theo mệnh lệnh
      unit.fdef = this.effDef(unit, s, k);
      const yaw = unit.fy = formationYaw(unit.fy, this.heading(u, p), dt, !!s.moving, formationRadius(unit.fdef, u.count, slot), (unit.fdef.formation || 'line') === 'line');
      // thương vong đúng mốc lời kể nói
      if (k.losses && !unit.lossKeys?.has(s.i)) { (unit.lossKeys = unit.lossKeys || new Set()).add(s.i); let n = k.losses; for (const a of unit.men.slice().reverse()) if (n > 0 && !a.dead) { a.doom = this.t + (k.losses - n) * .45 + .2; n--; } for (const v of unit.cars) if (n-- > 0 && !v.burning) { v.burning = true; fx.explosion(v.g.position.clone().setY(v.g.position.y + 1), 1.2); fx.addSource?.('smoke', v.g.position.clone().setY(v.g.position.y + 1.5), 1.4, 8); } }
      unit.hi = s.to && s.moving ? (k.high || 0) + ((s.to.high || 0) - (k.high || 0)) * s.u : (k.high || 0);   // đứng trên tường, đài, tháp: độ cao mét so với mặt đất (đi lên dốc/cầu thang thì tăng dần)
      const speed = s.moving && s.to ? Math.hypot(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]) / Math.max(.1, (s.to.p - k.p) / 100 * this.S.dur) : 0;
      const tgU = k.target && this.unitById(k.target), tc = tgU ? this.centre(tgU) : null;
      const shooting = tgU && tgU.def.side !== u.side && (k.do === 'fire' || k.do === 'advance' || (k.do === 'retreat' && k.cover) || k.do === 'prone');
      if (shooting && u.kind === 'infantry') this._firingNow = true;
      for (const a of unit.men) if (a.boat) this.stepAboard(a, unit, k, shooting, tc, dt); else this.stepMan(a, unit, s, k, yaw, speed, tc, shooting, dt, H);
      let tcC = tc, shootC = shooting;   // xe tăng đứng yên giữa trận: tự tìm địch gần nhất trong tầm mà bắn
      if (!shooting && this._firingPrev && (k.do === 'advance' || (!s.moving && k.do !== 'fall' && k.do !== 'retreat')) && unit.cars.some(v => v.kind === 'tank' && !v.burning)) { const sup = supportTarget(unit, this.units, un => this.centre(un)); if (sup) { tcC = this.centre(sup); shootC = true; } }
      for (const v of unit.cars) this.stepCar(v, unit, s, k, yaw, speed, tcC, shootC, dt, H);
      // tiếng bước hành quân cả đơn vị (bản thu bước chân thật, mỗi đợt ~1,4 s); kỵ binh gửi sự kiện «hoof» (có bản thu trong assets/sfx/hoof thì tự phát, chưa có thì im)
      if (s.moving && speed > .6 && !this.afloat?.has(u.id) && (u.kind === 'infantry' || u.kind === 'cavalry')) {
        const alive = unit.men.reduce((n, a) => n + (a.dead ? 0 : 1), 0);
        if (alive) { unit.stepT = (unit.stepT ?? 0) - dt; if (unit.stepT <= 0) { unit.stepT = 1.2 + R() * .35; fx.emit(u.kind === 'cavalry' ? 'hoof' : 'steps', V3(s.x, H(s.x, s.z), s.z), Math.min(.7, .15 + .03 * alive), 0, null); } }
      }
    }
    this.keepApart();
    // hò xông trận: bộ binh, kỵ binh đang tiến (advance) tới địch gần ≤ 45 m thì hò từng đợt (bản thu giọng nam thật trong assets/sfx/shout)
    for (const unit of this.units) {
      const u = unit.def; if (u.kind !== 'infantry' && u.kind !== 'cavalry') continue;
      const s = unitAt(u, p), k = s.key, tgU = k.target && this.unitById(k.target); if (k.do !== 'advance' || !tgU) { unit.shoutT = 0; continue; }
      const alive = unit.men.reduce((n, a) => n + (a.dead ? 0 : 1), 0), tc = this.centre(tgU); if (!alive) continue;
      if (Math.hypot(tc[0] - s.x, tc[1] - s.z) > 45) continue;
      unit.shoutT = (unit.shoutT ?? 0) - dt;
      if (unit.shoutT <= 0) { unit.shoutT = 1.6 + R() * 1.6; const n = Math.min(3, 1 + (alive / 6 | 0)); for (let i = 0; i < n; i++) fx.emit('shout', V3(s.x + (R() - .5) * 6, H(s.x, s.z) + (unit.hi || 0) + 1.5, s.z + (R() - .5) * 6), Math.min(.7, .3 + .02 * alive), i * (.12 + R() * .3), null); }
    }
    if (this.pre) { this.volley(dt, p, H); this.stepMissiles(dt, H); }
    for (const d of this.drops || []) d.update(dt);
    this.stepRocks(dt, H);
    for (const v of this._rm) { this.scene.remove(v.g); const i = this.vs.indexOf(v); if (i >= 0) this.vs.splice(i, 1); } this._rm.clear();
    for (const v of this.vs) { if (v.crew) for (const a of v.crew) { a.mixer.update(dt); if (this.pre && SHIPS.has(v.kind)) { if (v.burning) this.abandonShip(v, a, dt); else { this.unmod(a); this.idle(a); } } } const ud = v.ac && v.ac.userData; if (ud && ud.update) ud.update(this.t); }   /* chỉ quay cánh quạt và cử động tổ lái, không thêm pháo phòng không hay bom ngoài kịch bản */
    fx.update(dt);
  }
  stepMan(a, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    if (a.horse) return this.stepRider(a, unit, s, k, yaw, speed, tc, shooting, dt, H);
    const S = this.S, R = this.R, fx = this.fx; a.mixer.update(dt); this.unmod(a);
    if (!a.dead) a.hy = unit.hi || 0;
    if (a.dead) { a.deadT += dt; a.baseY = H(a.pos.x, a.pz) + (a.hy || 0); a.root.position.set(a.pos.x, a.baseY, a.pz); S.dieFX(a, { pose: 'die', f: 1, dir: a.dd }, 1 + a.deadT / S.dur); return; }
    if (this.t > a.doom) { a.dead = true; a.st = 'dying'; a.deadT = 0; a.dd = k.do === 'retreat' ? 'front' : 'back'; fx.emit('grunt', V3(a.pos.x, H(a.pos.x, a.pz) + 1.4, a.pz), .55, 0, null); this.setAct(a, ['pose_stand']); fx.puff('smoke', V3(a.pos.x, H(a.pos.x, a.pz) + .3, a.pz), V3(0, .3, 0), 1.2, .5, 1.5, 0x9a8e78, 0xbdb39c, false, .3, .6, .1); return; }
    // mỗi người một nhịp: người này chậm hơn người kia vài phần giây khi cả đội đổi trạng thái (chạy lên, dừng lại), có tốc độ riêng và hơi lệch khỏi chỗ đứng chuẩn;
    // nhờ vậy cả đội không chuyển động đồng loạt như máy: người đầu hàng chạy trước, người cuối hàng chạy theo sau, dừng cũng không cùng một lúc
    if (a.lagS === undefined) { const h = ((a.slot + 1) * 2654435761 + (unit.def.count | 0) * 40503) >>> 0, q = (h % 1000) / 1000; a.lagS = a.slot === 0 ? 0 : q * q * .95; a.spd = .86 + ((h >>> 10) % 1000) / 1000 * .3; a.wob = (h >>> 20) % 628 / 100; }
    const sp0 = a.lagS > .03 && s.moving !== undefined ? unitAt(unit.def, Math.max(0, this.pNow() - a.lagS / Math.max(.1, this.S.dur) * 100)) : s;
    // hàng lối: đội hình theo hướng đã làm mượt (không nhảy theo từng mốc nên cả đội không quay vòng); đứng yên thì đứng yên hẳn, không lắc
    const fdef = unit.fdef || unit.def, n = unit.def.count, [ox0, oz0] = slot(fdef, a.slot, n, yaw), still = !s.moving, jit = still ? 0 : .12;
    let tx = sp0.x + ox0 + Math.sin(this.t * .33 + a.wob) * jit, tz = sp0.z + oz0 + Math.cos(this.t * .27 + a.wob * 1.3) * jit;
    // đứng bắn thì nấp sau công sự gần nhất phía địch (bao cát, hầm, lô cốt), không đứng giữa bãi trống
    a._cov = false;
    if (still && this.cover && (k.do === 'fire' || k.do === 'hold' || k.do === 'prone') && tc) { const q = this.cover.shelter(unit.def.id, a.slot | 0, unit.def.count | 0, s.x, s.z, tc[0], tc[1]); if (q) { tx = q[0]; tz = q[1]; a._cov = true; } }
    let [wx, wz] = this.walk.clearTarget(tx, tz, a.slot | 0);   // chỗ đứng trùng người nằm thì dời ra mép
    // bờ biển: chỗ đứng thấp hơn mặt nước thì dời lên chỗ khô (không để lính lội nước tới gối)
    if (this.ocean && !a.horse) { const wl = (this._wl ?? 0) + .3; if (H(wx, wz) < wl) { const c = a._dry; if (!c || Math.abs(c.tx - wx) + Math.abs(c.tz - wz) > 1.2) { const q = dryGround(H, wx, wz, wl); a._dry = { tx: wx, tz: wz, x: q[0], z: q[1] }; } wx = a._dry.x; wz = a._dry.z; } }
    const w = a.w || (a.w = newWalker(a.pos.x, a.pz, a.yaw, a.slot | 0, unit.def.count | 0));
    w.x = a.pos.x; w.z = a.pz;
    stepWalker(w, { tx: wx, tz: wz, moving: !!s.moving, uspeed: speed, uyaw: yaw, enemyYaw: shooting && tc ? Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz) : null,
      bound: !this.pre && k.do === 'advance' && !!shooting, t: this.t, move: (px, pz, ddx, ddz, dd, st) => this.walk.move(px, pz, ddx, ddz, dd, st, a.slot | 0, a, this.t, RUN_CAP) }, dt);
    a.pos.x = w.x; a.pz = w.z; a.pos.z = w.z; a.yaw = w.yaw; a.root.rotation.y = a.yaw;
    a.root.position.set(a.pos.x, H(a.pos.x, a.pz) + a.hy, a.pz);
    const moving = w.gait !== 'idle', d = Math.hypot(wx - a.pos.x, wz - a.pz);
    a._still = !moving && d < .6;
    const thi = (k.target && this.unitById(k.target) && this.unitById(k.target).hi) || 0;
    // tư thế theo việc đang làm
    const sp = w.vm;
    if (this.pre) {
      a.throwT = Math.max(0, (a.throwT || 0) - dt);
      if (!moving && this.t > (a.foeT || 0)) { a.foeT = this.t + .3 + this.R() * .25; a.foe = this.foeNear(a); }
      const foe = !moving && a.foe && !a.foe.dead ? a.foe : null;
      if (foe) { const fy = Math.atan2(foe.pos.x - a.pos.x, foe.pz - a.pz), dd = Math.atan2(Math.sin(fy - a.yaw), Math.cos(fy - a.yaw)); a.yaw += clamp(dd, -6 * dt, 6 * dt); a.root.rotation.y = a.yaw; }
      if (!foe && a.spQ0) { this.spearRest(a); a.thrP = null; }
      if (moving) this.setAct(a, w.gait === 'run' ? ['move_run_spear', 'move_run_plain', 'clip_run'] : ['move_walk_spear', 'pose_walk_spear']);
      else if (foe) { this.setAct(a, ['pose_hold_spear', 'pose_stand']); this.thrust(a, dt, H); }
      else if (a.throwT > 0) { /* đang ném lao: để hết động tác */ }
      else if (k.do === 'prone' || k.do === 'fall') this.setAct(a, ['pose_crouch', 'pose_hold_spear']);
      else this.setAct(a, a.slot === 0 && k.do === 'hold' ? ['pose_point', 'pose_hold_spear'] : ['pose_hold_spear', 'pose_stand']);
      if (a.act && /^move_/.test(a.cn || '')) a.act.timeScale = clamp(sp / ({ run_spear: 3.8, run_plain: 2.7, walk_spear: 1.35 }[a.cn.slice(5)] || 2.7), .45, 1.9);
      // phóng lao về đúng mục tiêu mốc ghi khi đủ gần; xa hơn thì cung thủ phía sau bắn tên (xem volley)
      if (shooting && tc && !moving && (a.fireT -= dt) <= 0) { const d = Math.hypot(tc[0] - a.pos.x, tc[1] - a.pz);
        a.fireT = 2.2 + R() * 2.4;
        if (d < 42 && a.slot % 2 === 0) { a.cn = null; this.setAct(a, ['clip_throw', 'once_throw_grenade'], true); a.throwT = 1.1;
          const wa = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz), f3 = V3(Math.sin(wa), 0, Math.cos(wa)), y = H(a.pos.x, a.pz) + a.hy + 1.75, aim = V3(tc[0] + (R() - .5) * 7, 0, tc[1] + (R() - .5) * 7); aim.y = H(aim.x, aim.z) + thi;
          fx.at(fx.t + .42, () => { if (!a.dead) this.missile('javelin', V3(a.pos.x, y, a.pz).addScaledVector(f3, .5), aim); }); } }
      if (!moving && !foe && !(a.throwT > 0) && k.do !== 'prone' && k.do !== 'fall') this.idle(a);
      return;
    }
    if (moving && shooting && (k.do === 'advance' || k.do === 'retreat') && a.slot % 3 !== 0) this.setAct(a, ['move_crouch_run', 'move_run_rifle']);   // dưới làn đạn: khom người chạy
    else if (moving) this.setAct(a, k.do === 'advance' && shooting && sp < 3.6 ? ['move_run_fire', 'move_run_rifle'] : w.gait === 'run' ? (a.slot % 3 === 1 ? ['move_crouch_run', 'move_run_rifle'] : ['move_run_rifle']) : k.do === 'move' && !shooting ? ['move_walk_carry', 'move_walk_rifle', 'pose_walk_rifle'] : ['move_walk_rifle', 'pose_walk_rifle']);
    else if (w.halt && shooting) this.setAct(a, a.slot % 3 === 0 ? ['pose_prone_fire', 'pose_prone_aim'] : ['pose_kneel_fire', 'pose_aim_rifle', 'pose_fire_rifle']);   // tiến vừa bắn: nửa đội dừng quỳ bắn khi nửa kia chạy lên
    // Sau công sự thì không bao giờ nằm sấp (mặt úp vào tường, cả hàng y hệt nhau): người quỳ bắn, người đứng bắn, người thụp, người ngắm
    else if (shooting && (k.do === 'fire' || (k.do === 'prone' && a._cov)) && this.phase(a) === 'duck') this.setAct(a, ['pose_crouch', 'pose_hold_rifle']);   // thụp xuống tránh đạn
    else if (shooting && (k.do === 'fire' || (k.do === 'prone' && a._cov)) && this.phase(a) === 'aim') this.setAct(a, ['pose_aim_rifle', 'pose_fire_rifle']);   // nhổm lên ngắm
    else if (a._cov && (k.do === 'fire' || k.do === 'hold' || k.do === 'prone')) this.setAct(a, !shooting ? ['pose_kneel_fire', 'pose_aim_rifle', 'pose_hold_rifle'] : a.slot % 4 === 3 ? ['pose_fire_rifle', 'pose_aim_rifle'] : ['pose_kneel_fire', 'pose_aim_rifle', 'pose_fire_rifle']);   // nấp sau tường bao cát: thò súng qua mép tường
    else if (k.do === 'prone') this.setAct(a, shooting ? ['pose_prone_fire', 'pose_prone_aim'] : ['pose_prone_aim', 'pose_stand']);
    else if (k.do === 'fire') this.setAct(a, a.slot % 3 === 2 ? ['pose_prone_fire', 'pose_prone_aim'] : ['pose_kneel_fire', 'pose_aim_rifle', 'pose_fire_rifle']);
    else if (k.do === 'fall') this.setAct(a, ['pose_crouch', 'pose_stand']);
    else this.setAct(a, a.slot === 0 && k.do === 'hold' ? ['pose_point', 'pose_hold_rifle'] : ['pose_hold_rifle', 'pose_stand']);
    if (a.act && /^move_/.test(a.cn || '')) a.act.timeScale = clamp(sp / ({ run_rifle: 3.8, run_fire: 3.3, crouch_run: 2.3, walk_rifle: 1.35, walk_carry: 1.3 }[a.cn.slice(5)] || 1.4), .45, 1.9);
    // bắn đúng mục tiêu mà mốc ghi, không bắn khi không có mục tiêu
    const aimed = shooting && tc && w.gait !== 'run' && Math.abs(Math.atan2(Math.sin(Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz) - a.yaw), Math.cos(Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz) - a.yaw))) < .6;   // đang chạy hoặc chưa quay mặt về địch thì không bắn
    const prey = aimed && k.target && this.unitById(k.target), alive = prey && (prey.men.some(m => !m.dead) || prey.cars.some(v => !v.burning));   // địch đã gục hết thì ngừng bắn
    if (alive && !(!moving && (k.do === 'fire' || k.do === 'prone') && this.phase(a) === 'duck') && (a.fireT -= dt) <= 0) {
      a.fireT = (k.do === 'fire' || k.do === 'prone' ? 1.6 : 2.6) * (.6 + R() * .8);
      const wa = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz), f3 = V3(Math.sin(wa), 0, Math.cos(wa)), y = H(a.pos.x, a.pz) + a.hy + (/prone/.test(a.cn || '') ? .35 : /kneel/.test(a.cn || '') ? .9 : 1.35);
      const mp = V3(a.pos.x, y, a.pz).addScaledVector(f3, 1.0), info = { gun: a.kit && a.kit.gun, nat: (a.side && a.side.id) || (a.sd ? this.n1 : this.n0) };
      const tu = k.target && this.unitById(k.target), foes = tu ? tu.men.filter(m => !m.dead) : [], foe = foes.length ? pickFoe(foes, [a.pos.x, a.pz], a.slot, a.fireN = (a.fireN || 0) + (R() < .35 ? 1 : 0)) : null;   /* nhắm một người địch cụ thể (đổi mục tiêu thỉnh thoảng) thay vì rải ngẫu nhiên quanh tâm đơn vị: loạt đạn có hướng, không loạn xạ */
      const car = !foe && tu ? pickCar(tu.cars, [a.pos.x, a.pz]) : null;   /* địch là xe: đạn ghim vào thân xe, không rải khắp quanh xe */
      const aimP = foe ? V3(foe.pos.x + (R() - .5) * 1.6, H(foe.pos.x, foe.pz) + 1 + (R() - .5) * .5, foe.pz + (R() - .5) * 1.6) : car ? V3(car.g.position.x + (R() - .5) * 1.6, H(car.g.position.x, car.g.position.z) + 1.4 + (R() - .5) * .7, car.g.position.z + (R() - .5) * 2.4) : V3(tc[0] + (R() - .5) * 6, H(tc[0], tc[1]) + thi + 1, tc[1] + (R() - .5) * 6);
      if (this.friendlyInWay(a, aimP.x, aimP.z)) a.fireT = .3;   /* người mình đứng trước nòng súng: chờ, không bắn xuyên qua */
      else if (blockedByGround(H, mp, aimP)) fx.emit('rifle', mp, .38, 0, info);   /* mục tiêu khuất sau đồi, gò: nghe tiếng bắn, không có tia lửa, đạn ghim vào sườn đồi */
      else { fx.muzzle(mp, f3, 1, info); fx.tracer(mp, aimP, 110); }
    }
    if (!moving && k.do === 'hold') this.idle(a);
    const rf = (a.gear || []).find(g => g.userData.rifle); if (rf) S.updateRifle?.(a, { pose: (a.cn || '').replace(/^(pose|move|clip|once)_/, '') });
  }
  // tên bắn theo loạt từ hàng cung thủ phía sau đơn vị (ngoài khung hình), rơi vào mục tiêu mốc ghi khi còn xa
  volley(dt, p, H) {
    const R = this.R;
    for (const unit of this.units) { const u = unit.def, k = unitAt(u, p).key; if (!k.target || k.do !== 'fire') continue;
      const tgU = this.unitById(k.target); if (!tgU || !unit.men.some(a => !a.dead)) continue; const c = this.centre(unit), tc = this.centre(tgU), d = Math.hypot(tc[0] - c[0], tc[1] - c[1]); if (d < 30) continue;
      let t = this.volT.get(unit) ?? R() * 1.5; t -= dt;
      if (t <= 0) { t = 3 + R() * 2.5; const ux = (tc[0] - c[0]) / d, uz = (tc[1] - c[1]) / d;
        for (let i = 0; i < 9; i++) { const sd = (i - 4) * 1.6 + (R() - .5), back = 9 + R() * 4, o = V3(c[0] - ux * back - uz * sd, 0, c[1] - uz * back + ux * sd); o.y = H(o.x, o.z) + (unit.hi || 0) + 1.6;
          const g = V3(tc[0] + (R() - .5) * 12, 0, tc[1] + (R() - .5) * 12); g.y = H(g.x, g.z) + (tgU.hi || 0); this.fx.at(this.fx.t + i * .06 + R() * .1, () => this.missile('arrow', o, g)); } }
      this.volT.set(unit, t); }
  }
  missile(kind, from, to) {
    this.fx.emit(kind === 'arrow' ? 'arrow' : 'javelin', from, .45, 0, null); if (kind === 'arrow') this.fx.emit('swish', from, .2, .05, null);   // chưa có bản thu thật thì im; thả WAV vào assets/sfx/arrow, assets/sfx/javelin là tự phát
    const arrow = kind === 'arrow', g = new THREE.Group(), L = arrow ? .85 : 1.9;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(arrow ? .006 : .014, arrow ? .006 : .016, L, 5), new THREE.MeshStandardMaterial({ color: arrow ? 0x8a6a42 : 0x6b4a2a, roughness: .8 })); shaft.rotation.x = Math.PI / 2; g.add(shaft);
    const tip = new THREE.Mesh(new THREE.ConeGeometry(arrow ? .012 : .026, arrow ? .06 : .16, 4), new THREE.MeshStandardMaterial({ color: 0x9a968c, roughness: .4, metalness: .8 })); tip.rotation.x = Math.PI / 2; tip.position.z = L / 2; g.add(tip);
    if (arrow) { const fl = new THREE.Mesh(new THREE.PlaneGeometry(.04, .12), new THREE.MeshStandardMaterial({ color: 0xd8d0bc, roughness: .9, side: THREE.DoubleSide })); fl.rotation.x = Math.PI / 2; fl.position.z = -L / 2 + .07; g.add(fl); }
    g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } });
    const d = from.distanceTo(to), T = arrow ? 1.1 + d / 55 : .55 + d / 22, h = arrow ? 3 + d * .16 : 1 + d * .14;
    g.position.copy(from); this.scene.add(g); this.miss.push({ g, a: from.clone(), b: to.clone(), T, h, t: 0, L, stuck: 0 });
  }
  // mũi tên rơi trúng người đứng gần chỗ cắm thì có thể hạ người đó (cùng giới hạn như đâm/chém)
  arrowHit(p) {
    let best = null, bd = 1.1 * 1.1;
    for (const u of this.units) for (const b of u.men) { if (b.dead || b.doom < 1e8 || b.slot === 0) continue; const dx = b.pos.x - p.x, dz = b.pz - p.z, d2 = dx * dx + dz * dz; if (d2 < bd) { bd = d2; best = b; } }
    if (!best || !best.unit || this.R() > .22) return;
    const fu = best.unit, n = fu.def.count; fu.autoLost = fu.autoLost || 0;
    if (fu.autoLost >= Math.floor(n * .35) || this.alive(fu) <= Math.ceil(n * .5)) return;
    fu.autoLost++; best.doom = this.t + .1 + this.R() * .3; best.dd = 'back';
  }
  stepMissiles(dt, H) {
    const at = (m, u) => m.a.clone().lerp(m.b, u).setY(m.a.y + (m.b.y - m.a.y) * u + 4 * m.h * u * (1 - u));
    for (let i = this.miss.length - 1; i >= 0; i--) { const m = this.miss[i];
      if (m.stuck) { m.stuck += dt; if (m.stuck > 8) { this.scene.remove(m.g); this.miss.splice(i, 1); } continue; }
      m.t += dt; const u = Math.min(1, m.t / m.T), p = at(m, u), dir = at(m, Math.min(1, u + .02)).sub(at(m, Math.max(0, Math.min(1, u + .02) - .04))).normalize();
      m.g.position.copy(p); m.g.lookAt(p.clone().add(dir));
      if (u >= 1) { const gy = H(p.x, p.z); m.g.position.copy(p).addScaledVector(dir, -m.L * .3); m.g.position.y = Math.max(m.g.position.y, gy + m.L * .15); m.stuck = 1e-3;   /* cắm xuống đất, bụi nhẹ */
        this.fx.puff('smoke', V3(p.x, gy + .1, p.z), V3(0, .4, 0), .35, .25, .6, 0x8a7a5e, 0xa89878, false, .35, .5, .1);
        this.arrowHit(p);
        if ((this.arrN = (this.arrN || 0) + 1) % 3 === 0) this.fx.emit('arrowhit', V3(p.x, gy + .3, p.z), .3, 0, null); }   /* tên cắm xuống: cứ ba mũi phát một tiếng, khỏi thành tràng */
    }
  }
  // tàu bốc cháy và đang chìm: lính trên boong lần lượt nhảy xuống nước (không ai đứng yên hay «đi bộ» trên boong nghiêng), nổi một lúc rồi chìm
  abandonShip(v, a, dt) {
    if (a.gone) return;
    const R = this.R, fx = this.fx, ud = (v.ac && v.ac.userData) || {}, big = (ud.half || 8) > 12, st = v.sinkT || 0;
    if (a.leave === undefined) a.leave = st + .3 + R() * (big ? 5 : 2.2);
    if (!a.out) {
      this.unmod(a); this.idle(a);
      if (st < a.leave) { this.setAct(a, ['pose_crouch', 'pose_stand']); return; }
      const w = a.root.getWorldPosition(V3(0, 0, 0)), p = v.g.position;
      a.out = newOverboard(w.x, w.y, w.z, w.x - p.x, w.z - p.z, R);
      if (a.root.parent) a.root.parent.remove(a.root); this.scene.add(a.root);
      a.root.rotation.set(0, a.out.yaw, 0); this.setAct(a, ['pose_crouch', 'pose_stand']);
    }
    const o = a.out, wy = this.ocean ? this.ocean.height(o.x, o.z, this.t) * .8 : 0;
    stepOverboard(o, dt, wy);
    a.root.position.set(o.x, o.y, o.z);
    if (o.splash) { o.splash = false; fx.puff('smoke', V3(o.x, wy + .2, o.z), V3(0, 1.2, 0), .6, .5, 1.8, 0xeef6f8, 0xffffff, false, .55, .5, 0); }
    if (o.done) { a.gone = true; a.root.visible = false; }
  }
  // tàu thuyền: đi trên mặt nước (y=0), quay chậm, nhấp nhô theo sóng, có bọt sóng; galley chèo và bắn tên, tàu hiện đại bắn pháo/súng máy; trúng đòn thì cháy, nghiêng rồi chìm
  stepShip(v, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    const R = this.R, fx = this.fx, g = v.g, p = g.position, ud = (v.ac && v.ac.userData) || {}, half = ud.half || ({ destroyer: 54, patrol_boat: 5, landing_craft: 6, sampan: 3.2 }[v.kind] || 8), t = this.t, big = half > 12;
    g.rotation.order = 'YXZ';
    if (v.burning) {
      v.sinkT = (v.sinkT || 0) + dt; const f = Math.min(1, v.sinkT / (big ? 18 : 9));
      p.y = -f * f * (half * .3 + 3); g.rotation.z = (v.sd ? -1 : 1) * f * .55; g.rotation.x = -f * .2;
      if (ud.tick) ud.tick(dt, 0);
      if (f < .92 && R() < dt * 6) fx.puff('smoke', p.clone().add(V3((R() - .5) * half * .5, 2.5 + (1 - f) * 2, (R() - .5) * half * .7)), V3(0, 1.8, 0), 3.5, 1, 4.5, 0x2a2622, 0x5a544c, false, .5, .3, .3);
      if (f < .75 && R() < dt * 3) fx.puff('fire', p.clone().add(V3((R() - .5) * half * .4, 2.4, (R() - .5) * half * .6)), V3(0, 1.2, 0), .5, .6, .8, 0xfff4c0, 0xff7a20, true, .9, 1, 0);
      if (f >= 1) g.visible = false;
      return;
    }
    const [ox, oz] = slot(unit.def, v.slot, unit.def.count, yaw);
    const wx = s.x + ox, wz = s.z + oz, dx = wx - p.x, dz = wz - p.z, d = Math.hypot(dx, dz), vmax = Math.max(speed * 1.2, .9), step = Math.min(d, vmax * dt);
    if (d > .05) { p.x += dx / d * step; p.z += dz / d * step; }
    const face = d > 1.5 ? Math.atan2(-dx, -dz) : this.face(Math.sin(yaw), Math.cos(yaw)), tr = big ? .3 : .6, dy = Math.atan2(Math.sin(face - g.rotation.y), Math.cos(face - g.rotation.y));
    g.rotation.y += clamp(dy, -tr * dt, tr * dt);
    const sz = Math.min(1, half / 24), spd = step / Math.max(dt, 1e-4), mv = spd > .35;
    p.y = (this.ocean ? this.ocean.height(p.x, p.z, t) * .8 : 0) + Math.sin(t * .8 + v.ph) * .1 * (.4 + sz); g.rotation.x = Math.sin(t * .62 + v.ph * 1.7) * .014 * (1.3 - sz * .6); g.rotation.z = Math.sin(t * .5 + v.ph) * .022 * (1.3 - sz * .6) - clamp(dy, -.3, .3) * .05;
    if (ud.tick) ud.tick(dt, mv ? clamp(spd / 3.5, .3, 1) : (shooting ? .12 : .25));
    // bọt sóng ở mũi và vệt nước sau lái
    const fw = V3(-Math.sin(g.rotation.y), 0, -Math.cos(g.rotation.y));
    if (mv) {
      if (R() < dt * 16) fx.puff('smoke', p.clone().addScaledVector(fw, half * .9).setY(.3).add(V3((R() - .5) * half * .08, 0, (R() - .5) * half * .08)), V3(-fw.z * (R() - .5) * 2, .5, fw.x * (R() - .5) * 2), .5 + sz * 1.2, .5, 1.2 + sz * 2, 0xeef6f8, 0xffffff, false, .55, .5, 0);
      if (R() < dt * 10) fx.puff('smoke', p.clone().addScaledVector(fw, -half * .95).setY(.25), V3(-fw.x * 1.5, .1, -fw.z * 1.5), 1 + sz * 2, .7, 2.4 + sz * 3, 0xdde8ec, 0xf4fafc, false, .5, .5, 0);
      if ((v.snd = (v.snd ?? R() * 1.5) - dt) <= 0) { v.snd = 2.2 + R() * 1.2; fx.emit(v.kind === 'sampan' || v.kind === 'galley' ? 'oars' : 'boat', p.clone().setY(.3), big ? .55 : .35, 0, null); }
    }
    if (!shooting || !tc) return;
    v.fire = (v.fire ?? R() * 2) - dt; if (v.fire > 0) return;
    const tp0 = V3(tc[0] + (R() - .5) * 12, 0, tc[1] + (R() - .5) * 12);
    if (v.kind === 'galley') {   // thủy thủ trên boong bắn loạt tên về phía tàu địch
      v.fire = 2.4 + R() * 2.2; const crew = (v.crew || []).filter(a => !a.dead);
      for (let i = 0; i < Math.min(5, crew.length); i++) { const o = crew[(R() * crew.length) | 0].root.getWorldPosition(V3(0, 0, 0)); o.y += 1.6; const to = V3(tc[0] + (R() - .5) * 16, 0, tc[1] + (R() - .5) * 16); fx.at(fx.t + i * .1 + R() * .1, () => this.missile('arrow', o, to)); }
    } else if (v.kind === 'destroyer') {   // pháo hạm: vài tháp pháo xoay về mục tiêu, nổ đúng mục tiêu hoặc rơi xuống nước
      v.fire = 3 + R() * 3; const ang = Math.atan2(-(tc[0] - p.x), -(tc[1] - p.z)), f3 = V3(-Math.sin(ang), 0, -Math.cos(ang));
      g.updateMatrixWorld(true);
      (ud.turrets || []).slice(0, 2 + ((R() * 2) | 0)).forEach((T, i) => {
        T.yaw.rotation.y = ang - g.rotation.y; g.updateMatrixWorld(true); const mp = V3(0, 0, 0); T.tip.getWorldPosition(mp); const tp = V3(tc[0] + (R() - .5) * 16, 0, tc[1] + (R() - .5) * 16), hit = R() < .35, dist = mp.distanceTo(tp);
        fx.at(fx.t + i * .35, () => { fx.muzzle(mp, f3, 1.8, { kind: 'cannon', nat: v.nat }); fx.tracer(mp, tp, 220, 0xffe0a0); });
        fx.at(fx.t + i * .35 + dist / 220, f => { if (hit) { tp.y = 3; f.explosion(tp, 1.3); f.puff('smoke', tp.clone().setY(4), V3(0, 2, 0), 3, 1, 5, 0x2a2622, 0x5a544c, false, .6, .4, .2); } else f.puff('smoke', tp.clone().setY(.5), V3(0, 6, 0), 1.6, .8, 3.4, 0xe8f2f6, 0xffffff, false, .8, .6, .2); });
      });
    } else {   // tàu nhỏ: súng máy bắn từng loạt vệt đạn
      v.fire = .9 + R() * .9; const guns = ud.guns || [];
      for (let i = 0; i < 3 && guns.length; i++) { const mp = V3(0, 0, 0); guns[(R() * guns.length) | 0].getWorldPosition(mp); const tp = V3(tp0.x, 1 + R() * 2, tp0.z); fx.at(fx.t + i * .07, f => { f.muzzle(mp, tp.clone().sub(mp).normalize(), .8, { kind: 'mg', nat: v.nat }); f.tracer(mp, tp, 240, 0xffe29a); }); }
    }
  }
  stepCar(v, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    if (SHIPS.has(v.kind)) return this.stepShip(v, unit, s, k, yaw, speed, tc, shooting, dt, H);
    const R = this.R, fx = this.fx, air = v.plane, [ox, oz] = slot(unit.def, v.slot, unit.def.count, yaw);
    const wx = s.x + ox, wz = s.z + oz, p = v.g.position, dx = wx - p.x, dz = wz - p.z, d = Math.hypot(dx, dz);
    if (v.burning) { if (R() < dt * 6) fx.puff('smoke', p.clone().add(V3((R() - .5), 1.4, (R() - .5))), V3(0, 1.2, 0), 3.5, 1, 4, 0x2a2622, 0x5a544c, false, .5, .3, .3); return; }
    let step;
    if (air) {
      const vmax = Math.max(speed * 1.2, 8); step = Math.min(d, vmax * dt);
      if (d > .02) { p.x += dx / d * step; p.z += dz / d * step; }
      const face = d > .4 ? Math.atan2(-dx, -dz) : this.face(Math.sin(yaw), Math.cos(yaw));
      let dy = Math.atan2(Math.sin(face - v.g.rotation.y), Math.cos(face - v.g.rotation.y)); v.g.rotation.y += clamp(dy, -1.2 * dt, 1.2 * dt);
    } else {
      // xe mặt đất lái như xe thật: chạy theo hướng mũi, quay có tốc độ giới hạn, chưa quay xong thì chậm hoặc quay tại chỗ, tới chỗ thì đứng yên (không xoay vòng, không trượt ngang)
      const m = v.mv || (v.mv = newVehicle(p.x, p.z, v.g.rotation.y - Math.PI, v.kind === 'tank' ? 3.2 : 2.4));
      m.x = p.x; m.z = p.z;
      stepVehicle(m, { tx: wx, tz: wz, vmax: Math.max(speed * 1.2, 2.2), uyaw: Number.isFinite(yaw) ? yaw : m.h }, dt);
      p.x = m.x; p.z = m.z; v.g.rotation.y = m.h + Math.PI; step = m.step;
    }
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
  // kỵ binh: ngựa đi đúng đường, đúng lúc như bộ binh nhưng nhanh hơn; người ngồi giữa lưng, hai chân kẹp hai bên sườn ngựa.
  // Đến mốc ngã: người rơi xuống đất cạnh ngựa, ngựa đứng lại. Gần mục tiêu thì phóng lao, xa thì cung thủ phía sau bắn tên (volley).
  stepRider(a, unit, s, k, yaw, speed, tc, shooting, dt, H) {
    const S = this.S, R = this.R, fx = this.fx, hz = a.horse, hg = hz.group; a.mixer.update(dt); this.unmod(a);
    if (a.dead) { hz.update(dt, 0); a.deadT += dt; a.baseY = H(a.pos.x, a.pz); a.root.position.set(a.pos.x, a.baseY, a.pz); S.dieFX(a, { pose: 'die', f: 1, dir: a.dd }, 1 + a.deadT / S.dur); return; }
    if (this.t > a.doom) { a.dead = true; a.st = 'dying'; a.deadT = 0; a.dd = 'back'; this.setAct(a, ['pose_stand']);
      const sx = Math.cos(a.yaw), sz = -Math.sin(a.yaw); a.pos.x = hg.position.x + sx * 1.1; a.pz = hg.position.z + sz * 1.1; a.pos.z = a.pz;   // ngã xuống đất bên sườn ngựa
      fx.puff('smoke', V3(a.pos.x, H(a.pos.x, a.pz) + .3, a.pz), V3(0, .3, 0), 1.4, .6, 1.8, 0x9a8e78, 0xbdb39c, false, .3, .6, .1); return; }
    const n = unit.def.count, [ox, oz] = slot(unit.def, a.slot, n, k.do === 'retreat' && s.moving ? yaw + Math.PI : yaw);
    const wx = s.x + ox, wz = s.z + oz, dx = wx - a.pos.x, dz = wz - a.pz, d = Math.hypot(dx, dz);
    const vmax = Math.max(speed * 1.2, 2.5), want = Math.min(vmax, d / Math.max(dt, 1e-3), d > .3 ? vmax : 0);
    a.hv += clamp(want - a.hv, -4 * dt, 3 * dt); a.hv = Math.max(0, a.hv);   // ngựa tăng tốc, hãm dần chứ không dừng phắt
    const step = Math.min(d, a.hv * dt); if (d > .02) { a.pos.x += dx / d * step; a.pz += dz / d * step; a.pos.z = a.pz; }
    let face = d > .4 ? Math.atan2(dx, dz) : yaw; if (shooting && tc && d < .4) face = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz);
    const dy = Math.atan2(Math.sin(face - a.yaw), Math.cos(face - a.yaw)); a.yaw += clamp(dy, -1.6 * dt, 1.6 * dt);
    const gy = H(a.pos.x, a.pz), ahead = H(a.pos.x + Math.sin(a.yaw) * 1.1, a.pz + Math.cos(a.yaw) * 1.1), back = H(a.pos.x - Math.sin(a.yaw) * 1.1, a.pz - Math.cos(a.yaw) * 1.1);
    hg.position.set(a.pos.x, gy, a.pz); hg.rotation.set(0, 0, 0); hg.rotateY(a.yaw); hg.rotateX(-Math.atan2(ahead - back, 2.2) * .8);   // ngựa ngả theo dốc
    hz.update(dt, step / Math.max(dt, 1e-4));
    hg.updateMatrixWorld(true); const seat = hz.saddle.getWorldPosition(new THREE.Vector3());
    if (a.cn !== 'pose_sit') { a.cn = null; this.setAct(a, ['pose_sit', 'pose_stand']); }
    a.root.rotation.y = a.yaw; a.root.position.copy(seat); a.root.updateMatrixWorld(true);   // đặt hông người đúng giữa lưng ngựa
    const hip = a.m.getObjectByName('mixamorigHips'); if (hip) a.root.position.add(seat.clone().sub(hip.getWorldPosition(new THREE.Vector3())));
    straddle(a);
    if (this.pre) {   // kỵ binh có giáo/kiếm: đâm, chém kẻ địch lao tới sát
      if (this.t > (a.foeT || 0)) { a.foeT = this.t + .3 + R() * .25; a.foe = this.foeNear(a, 3.6); }
      const foe = a.foe && !a.foe.dead ? a.foe : null;
      if (foe) this.thrust(a, dt, H); else if (a.spQ0) { this.spearRest(a); a.thrP = null; }
    }
    if (this.pre && shooting && tc && (a.fireT -= dt) <= 0) { const dd = Math.hypot(tc[0] - a.pos.x, tc[1] - a.pz); a.fireT = 2.4 + R() * 2.6;
      if (dd < 40 && a.slot % 2 === 0) { const wa = Math.atan2(tc[0] - a.pos.x, tc[1] - a.pz), f3 = V3(Math.sin(wa), 0, Math.cos(wa)), aim = V3(tc[0] + (R() - .5) * 6, 0, tc[1] + (R() - .5) * 6); aim.y = H(aim.x, aim.z);
        this.missile('javelin', seat.clone().setY(seat.y + .7).addScaledVector(f3, .5), aim); } }
  }
  // đá tảng lăn: thả từ sườn núi / đỉnh vách (from, không ghi thì tự leo dốc từ chỗ rơi tới), lăn theo độ dốc thật của địa hình,
  // nảy khi gặp gờ, rơi khi qua mép vách, tung bụi khi chạm đất, dừng ở lòng đèo. Người đến mốc ngã theo lời kể thì ngã khi đá tới;
  // người khác không bị đá xuyên qua: đá bị đẩy tránh sang bên.
  rockfall(e, H) {
    const R = this.R, n = e.count ?? 5, at = e.at, r0 = e.radius ?? 4;
    let from = e.from;
    if (!from) { const h0 = H(at[0], at[1]); let best = -1e9; from = [at[0], at[1] + 12];   // chỗ cao gần nhất quanh chỗ đá rơi tới (sườn đèo, đỉnh vách)
      for (let i = 0; i < 24; i++) { const a = i / 24 * Math.PI * 2; for (let d = 6; d <= 50; d += 2) { const x = at[0] + Math.sin(a) * d, z = at[1] + Math.cos(a) * d, g = H(x, z) - h0, sc = Math.min(g, 22) - .25 * d; if (g > 5 && sc > best) { best = sc; from = [x, z]; } } } }
    const src = this.scene.getObjectByName('native_boulders');
    const geo = src ? src.geometry : new THREE.IcosahedronGeometry(1, 2), mat = src ? src.material.clone() : new THREE.MeshStandardMaterial({ color: 0x8d8679, roughness: .95 });
    if (src && src.instanceColor) { const c = new THREE.Color(); src.getColorAt(0, c); mat.color.copy(c); }   // cùng màu đá tảng sẵn trên sườn (bản thường không có màu theo từng tảng)
    this.rocks = this.rocks || [];
    for (let i = 0; i < n; i++) this.fx.at(this.fx.t + i * .5 + R() * .4, () => {
      const r = .45 + R() * R() * 1.0, m = new THREE.Mesh(geo, mat), x = from[0] + (R() - .5) * 7, z = from[1] + (R() - .5) * 7;
      m.scale.set(r * (.9 + R() * .3), r * (.78 + R() * .25), r * (.9 + R() * .3)); m.rotation.set(R() * 6.3, R() * 6.3, R() * 6.3);
      m.position.set(x, H(x, z) + r * .82, z); m.castShadow = true; m.receiveShadow = true; this.scene.add(m);
      this.rocks.push({ m, r, vx: (at[0] - x) * .02, vz: (at[1] - z) * .02, vy: 0, air: false, rest: 0, tx: at[0] + (R() - .5) * 2 * r0, tz: at[1] + (R() - .5) * 2 * r0 });
      this.fx.puff('smoke', V3(x, H(x, z) + .2, z), V3(0, .5, 0), .9 + r, .4, 1.2, 0x8a7a5e, 0xa89878, false, .35, .5, .1);
    });
    this.setHint?.(V3(at[0], 0, at[1]), this.t + 3);
  }
  stepRocks(dt, H) {
    if (!this.rocks || !this.rocks.length) return;
    const R = this.R, G = 9.8, ax = new THREE.Vector3(), h = Math.min(dt, .05), steps = Math.max(1, Math.ceil(dt / h));
    for (const k of this.rocks) {
      if (k.rest > 1.2) continue;
      for (let st = 0; st < steps; st++) {
        const d = dt / steps, p = k.m.position, e = .5;
        const gx = (H(p.x + e, p.z) - H(p.x - e, p.z)) / (2 * e), gz = (H(p.x, p.z + e) - H(p.x, p.z - e)) / (2 * e), gl = Math.hypot(gx, gz);
        let sp = Math.hypot(k.vx, k.vz);
        if (!k.air) {
          const s = G * .71 / Math.sqrt(1 + gl * gl), dx = k.tx - p.x, dz = k.tz - p.z, dd = Math.hypot(dx, dz) || 1, pull = dd > 2 ? 1.2 : 0;   // lăn theo dốc (5/7 g), kéo nhẹ về chỗ lời kể nói đá rơi tới
          k.vx += (-gx * s + dx / dd * pull) * d; k.vz += (-gz * s + dz / dd * pull) * d;
          sp = Math.hypot(k.vx, k.vz); const dec = Math.min(sp, (gl < .1 ? 2.2 : .4) * d); if (sp > 1e-4) { k.vx -= k.vx / sp * dec; k.vz -= k.vz / sp * dec; }
          sp = Math.hypot(k.vx, k.vz); if (sp > 14) { k.vx *= 14 / sp; k.vz *= 14 / sp; sp = 14; }
          if (sp > 3.5 && R() < d * (gl > .6 ? 2.6 : .9)) { k.air = true; k.vy = 1 + R() * sp * .32; }   // gặp gờ đá: nảy lên
        } else k.vy -= G * d;
        // người sắp ngã theo mốc lời kể thì ngã khi đá tới; người khác: đá bị đẩy tránh, không xuyên qua người
        for (const u of this.units) for (const a of u.men) { if (a.dead) continue; const mx = a.pos.x - p.x, mz = a.pz - p.z, md = Math.hypot(mx, mz), lim = k.r + .45; if (md > lim) continue;
          if (a.doom != null && a.doom > this.t && a.doom < this.t + 8) { a.doom = this.t; continue; }
          if (md > .01) { p.x -= mx / md * (lim - md); p.z -= mz / md * (lim - md); const vn = (k.vx * mx + k.vz * mz) / md; if (vn > 0) { k.vx -= mx / md * vn * 1.6; k.vz -= mz / md * vn * 1.6; } } }
        p.x += k.vx * d; p.z += k.vz * d;
        const gy = H(p.x, p.z) + k.r * .82;
        if (k.air) { p.y += k.vy * d; if (p.y <= gy) { p.y = gy; if (this.t > (k.snd || 0)) { k.snd = this.t + .6; this.fx.emit('boom', V3(p.x, p.y, p.z), Math.min(.55, .16 + k.r * .28), 0, null); }   // chạm sườn: giữ phần vận tốc dọc theo mặt dốc, bật lại một phần theo pháp tuyến
            const nl = Math.sqrt(1 + gl * gl), nx = -gx / nl, ny = 1 / nl, nz = -gz / nl, vn = k.vx * nx + k.vy * ny + k.vz * nz, hit = Math.max(0, -vn);
            k.vx = (k.vx - vn * nx) * .82; k.vy = (k.vy - vn * ny) * .82; k.vz = (k.vz - vn * nz) * .82;
            if (hit > 2.4) { k.vx += nx * hit * .3; k.vy += ny * hit * .3; k.vz += nz * hit * .3; } else { k.air = false; k.vy = 0; }
            this.fx.puff('smoke', V3(p.x, gy - k.r * .5, p.z), V3(0, .8, 0), 1.4 + k.r * 1.2 + hit * .1, .9 + k.r * .6, 2.6 + k.r * 1.4, 0x8a7a5e, 0xa89878, false, .35, .5, .12); } }
        else if (sp > 2 && gy < p.y - .3 - sp * d * gl) { k.air = true; k.vy = -(gx * k.vx + gz * k.vz) < 0 ? gx * k.vx + gz * k.vz : 0; }   // qua mép vách: rơi tự do
        else p.y = gy;
        if (sp > .01) { ax.set(k.vz / sp, 0, -k.vx / sp); k.m.rotateOnWorldAxis(ax, sp * d / k.r); }
        if (!k.air && sp > 2.2 && R() < d * 7) this.fx.puff('smoke', V3(p.x, gy - k.r * .6, p.z), V3(0, .4, 0), .5 + k.r, .4, 1, 0x8a7a5e, 0xa89878, false, .3, .5, .08);
        if (!k.air && sp < .15 && gl < .3) { k.vx = k.vz = 0; k.rest += d; } else k.rest = 0;
      }
    }
  }
  event(e, H) {
    if (e.kind === 'airdrop' || e.kind === 'paradrop') { (this.drops = this.drops || []).push(new AirDrop(this, e, H)); return; }
    if (e.kind === 'rockfall') { this.rockfall(e, H); return; }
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
