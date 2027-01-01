// Dáng đi cho người thật của «Truyện đời thường».
// Đi: các bước chia đều theo quãng đường (bước dài bằng nhau, nhịp đều theo tốc độ), mỗi bước có đủ nhấc gót - đưa chân -
// chạm gót - đặt cả bàn; chân trụ đứng yên trên đất, hông nhún và lắc đều theo nhịp. Đứng: chân đứng yên, xoay người hay
// bị dời chỗ thì nhấc chân bước theo. Gối gập bằng động học ngược.
import * as THREE from 'three';

const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0);
const clamp = THREE.MathUtils.clamp, mix = THREE.MathUtils.lerp;
const ease = t => { const x = clamp(t, 0, 1); return x * x * (3 - 2 * x); };
const glide = t => { const x = clamp(t, 0, 1); return x * x * x * (x * (x * 6 - 15) + 10); };   // khởi động và dừng êm
const even = x => (Math.sqrt(x + .08) - Math.sqrt(.08)) / (Math.sqrt(1.08) - Math.sqrt(.08));
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const toward = (now, want, dt, rate) => now + (want - now) * (1 - Math.exp(-dt * rate));
const DOUBLE = .08;   // phần đầu mỗi bước cả hai chân còn chạm đất

export function setupGait(person, body, rest, elder) {
  const bone = n => body.getObjectByName('Bip01_' + n), r = n => rest.get('Bip01_' + n);
  const pelvis = r('Pelvis'), pelvisBone = bone('Pelvis'), k = person.k;
  const legs = ['L', 'R'].map(s => {
    const thigh = bone(s + '_Thigh'), calf = bone(s + '_Calf'), foot = bone(s + '_Foot'), toe = bone(s + '_Toe0');
    const rt = r(s + '_Thigh'), rc = r(s + '_Calf'), rf = r(s + '_Foot'), ro = r(s + '_Toe0');
    if (!thigh || !calf || !foot || !rt || !rc || !rf) return null;
    return { s, thigh, calf, foot, toe, rt, rc, rf, ro, toeLocal: toe ? toe.quaternion.clone() : null,
      l1: rt.p.distanceTo(rc.p) * k, l2: rc.p.distanceTo(rf.p) * k,
      side: Math.sign(rf.p.x - pelvis.p.x) || (s === 'L' ? 1 : -1),
      toeAhead: ro ? Math.max(.08, (ro.p.z - rf.p.z) * k) : .12, toeDown: ro ? Math.max(.03, (rf.p.y - ro.p.y) * k) : .06, high: rf.p.y * k,
      at: V(), ankle: V(), yaw: 0, pitch: 0, ground: 1, swing: null };
  });
  if (!pelvisBone || legs.some(l => !l)) return;
  person.gait = { legs, pelvis, pelvisBone, elder, w: 0, move: 0, last: null, lastT: null, scene: -1, planId: 0, plan: null, gap: 1, u: 0, still: 0, drop: 0, fwd: { L: 0, R: 0 } };
}

function turnWorld(bone, rotation) {
  const want = rotation.clone().multiply(bone.getWorldQuaternion(Q()));
  bone.quaternion.copy(bone.parent.getWorldQuaternion(Q()).invert().multiply(want));
  bone.updateWorldMatrix(false, true);
}
function setWorld(bone, q) { bone.quaternion.copy(bone.parent.getWorldQuaternion(Q()).invert().multiply(q)); bone.updateWorldMatrix(false, true); }

// đưa cổ chân tới điểm A, đầu gối chúc về phía «pole»
function solve(l, A, pole) {
  const H = l.thigh.getWorldPosition(V()), dir = A.clone().sub(H);
  const d = clamp(dir.length(), Math.abs(l.l1 - l.l2) + .02, (l.l1 + l.l2) * .998);
  dir.normalize();
  const bend = pole.clone().addScaledVector(dir, -pole.dot(dir)).normalize();
  const cos = clamp((l.l1 * l.l1 + d * d - l.l2 * l.l2) / (2 * l.l1 * d), -1, 1);
  const knee = H.clone().addScaledVector(dir, l.l1 * cos).addScaledVector(bend, l.l1 * Math.sqrt(1 - cos * cos));
  turnWorld(l.thigh, Q().setFromUnitVectors(l.calf.getWorldPosition(V()).sub(H).normalize(), knee.sub(H).normalize()));
  const k = l.calf.getWorldPosition(V());
  turnWorld(l.calf, Q().setFromUnitVectors(l.foot.getWorldPosition(V()).sub(k).normalize(), H.addScaledVector(dir, d).sub(k).normalize()));
}

// cổ chân dời đi bao nhiêu khi bàn chân nghiêng: pitch > 0 nhấc gót (quay quanh mũi), pitch < 0 chạm gót (quay quanh gót)
function roll(l, pitch, yaw) {
  if (!pitch) return V();
  const c = Math.cos(pitch), s = Math.sin(pitch), heel = .05;
  const f = pitch > 0 ? l.toeAhead * (1 - c) + l.toeDown * s : heel * (c - 1) + l.high * s;
  const up = pitch > 0 ? l.toeAhead * s - l.toeDown * (1 - c) : -heel * s - l.high * (1 - c);
  return new THREE.Vector3(Math.sin(yaw) * f, up, Math.cos(yaw) * f);
}

export function gait(story, a, upright, shifting) {
  const P = a.person, G = P.gait;
  if (!G) return;
  const T = story.T || 0, dt = G.lastT == null ? 0 : T - G.lastT; G.lastT = T;
  const root = a.root.getWorldPosition(V()), yaw = a.yaw || 0, floor = a.baseY || 0, yq = Q().setFromAxisAngle(Y, yaw);
  const home = l => { const p = new THREE.Vector3(l.rf.p.x * P.k * (1 - .25 * G.move), 0, l.rf.p.z * P.k).applyQuaternion(yq).add(root); p.y = floor + l.high; return p; };
  const plant = (l, at, turn) => { l.at.copy(at); l.ankle.copy(at); l.yaw = turn; l.pitch = 0; l.ground = 1; l.swing = null; };
  const fresh = G.scene !== story.sceneIx || dt <= 0 || dt > .4 || !G.last || Math.hypot(root.x - G.last.x, root.z - G.last.z) > .5;
  const speed = fresh ? 0 : Math.hypot(root.x - G.last.x, root.z - G.last.z) / dt;
  if (fresh) { G.scene = story.sceneIx; G.move = 0; G.w = upright ? 1 : 0; G.gap = 1; G.plan = null; G.planId = 0; G.u = 0; G.still = 0; G.drop = 0; }
  else G.w = clamp(G.w + (upright ? dt * (a.trans ? 1.4 : 2.2) : -dt * 2.2), 0, 1);
  const gw = G.w * G.w * (3 - 2 * G.w);   // giao dáng êm ở hai đầu
  (G.last ||= V()).copy(root);
  if (fresh || !upright) G.plan = null;
  if (fresh || (!upright && G.w <= 0)) for (const l of G.legs) plant(l, home(l), yaw);   // đang ngồi xuống thì chân đứng yên cho tới khi giao hẳn sang dáng ngồi, không nhảy cóc

  // ---- kế hoạch một quãng đi: chia đều thành các bước, bước cuối chụm hai chân lại
  const point = (W, along, l, off) => {
    const side = l.rf.p.x * P.k * .72 + off;
    return new THREE.Vector3(W.x0 + W.dx * along + W.dz * side, floor + l.high, W.z0 + W.dz * along - W.dx * side);
  };
  const begin = () => {
    const W = G.plan, l = G.legs[W.sw];
    W.from = l.at.clone(); W.fromYaw = l.yaw; W.fromPitch = l.pitch;
    const off = (root.x - W.x0) * W.dz - (root.z - W.z0) * W.dx;   // người bị đẩy lệch khỏi đường thì đặt bước theo
    W.to = point(W, W.k >= W.N ? W.D : (W.k + 1) * W.len, l, off);
    W.toYaw = W.yaw + l.side * .07;
  };
  const plan = a.walkPlan;
  if (upright && !shifting && plan && plan.id !== G.planId && (!G.plan || G.u < DOUBLE) && !G.legs.some(l => l.swing)) {   // đổi đích hay đang xoay người: đợi chân chạm đất
    G.planId = plan.id;
    const dx = plan.x1 - root.x, dz = plan.z1 - root.z, D = Math.hypot(dx, dz);
    if (D > .12) {
      const N = Math.max(1, Math.round(D / (G.elder ? .46 : .56)));
      const ahead = G.legs.map(l => (l.at.x - root.x) * dx + (l.at.z - root.z) * dz);
      G.plan = { x0: root.x, z0: root.z, dx: dx / D, dz: dz / D, D, N, len: D / N, k: 0, s: 0, sw: ahead[0] <= ahead[1] ? 0 : 1, yaw: Math.atan2(dx, dz) };
      G.u = 0; G.still = 0;
      begin();
    }
  }

  let u = 0;
  if (shifting) {   // nhích người lúc đứng lên / ngồi xuống ghế: hai chân đi theo
    G.plan = null;
    for (const l of G.legs) { const f = 1 - Math.exp(-dt * 12); l.at.lerp(home(l), f); l.ankle.copy(l.at); l.yaw += wrap(yaw - l.yaw) * f; l.pitch = 0; l.ground = 1; l.swing = null; }
  } else if (G.plan && upright) {
    const W = G.plan;
    const along = (root.x - W.x0) * W.dx + (root.z - W.z0) * W.dz;
    const b0 = W.k === 0 ? 0 : (W.k - .5) * W.len, b1 = W.k >= W.N ? W.D - .02 : (W.k + .5) * W.len;
    W.s = Math.max(W.s, clamp(along, 0, W.D));
    G.still = speed < .06 ? G.still + dt : 0;
    if (speed < .06 && (W.D - along < .15 || G.still > .25)) W.s = Math.min(W.D, W.s + dt * .3);   // tới nơi rồi: đi nốt bước dở
    u = clamp((W.s - b0) / Math.max(.02, b1 - b0), 0, 1);
    if (W.k === 0) u = even(u); else if (W.k >= W.N) u = 1 - even(1 - u);   // bước đầu đang tăng tốc, bước cuối đang hãm: chân vẫn đưa đều theo thời gian
    u = W.u = Math.min(u, (W.u || 0) + dt / .42);   // không bước nhanh hơn người thật: tới nơi rồi vẫn đặt chân xuống từ tốn
    const sw = G.legs[W.sw], st = G.legs[1 - W.sw], last = W.k >= W.N;
    // chân đang bước
    const off = W.k === 0 ? .26 : .4, strike = last ? 0 : -.2;
    const pitch = (l, want, rate) => { l.pitch += clamp(want - l.pitch, -dt * rate, dt * rate); };   // cổ chân không bẻ phắt
    const v = clamp((u - DOUBLE) / (1 - DOUBLE), 0, 1), e = mix(v, ease(v), .75);
    pitch(sw, u < DOUBLE ? mix(W.fromPitch, off, ease(u / DOUBLE)) : mix(off, strike, ease(v / .8)), u < DOUBLE ? 2 : 4);
    sw.at.lerpVectors(W.from, W.to, e); sw.yaw = W.fromYaw + wrap(W.toYaw - W.fromYaw) * e;
    sw.ankle.copy(sw.at).add(roll(sw, sw.pitch, sw.yaw));
    sw.ankle.y += Math.sin(Math.PI * (v + .3 * v * (1 - v))) ** 2 * (G.elder ? .09 : .115) * Math.min(1, .55 + W.len);   // co gối, nhấc chân rõ (cao nhất ở nửa đầu bước); bước ngắn thì nhấc ít hơn
    sw.ground = u < DOUBLE ? 1 : 1 - ease(v / .25);
    // chân trụ: hạ cả bàn sau khi chạm gót, rồi nhấc gót khi người đã đi qua
    pitch(st, !last && u > .55 ? .28 * ease((u - .55) / .45) : 0, 1.7);
    st.ankle.copy(st.at).add(roll(st, st.pitch, st.yaw)); st.ground = 1;
    if (u >= 1) {
      sw.at.copy(W.to); sw.yaw = W.toYaw; sw.ground = 1; sw.ankle.copy(sw.at).add(roll(sw, sw.pitch, sw.yaw));
      W.k++; W.sw = 1 - W.sw; W.u = 0;
      if (W.k > W.N) G.plan = null;
      else { begin(); u = 0; }
    }
    if (G.plan && G.still > .3 && W.D - along > .3) { G.plan = null; for (const l of G.legs) plant(l, l.at.clone(), l.yaw); }   // bỏ dở giữa đường
  } else if (upright && !fresh) {   // đứng: xoay hay bị dời thì nhấc chân bước theo, mỗi lúc một chân
    for (const l of G.legs) if (l.pitch && !l.swing) { l.pitch -= clamp(l.pitch, -dt * 1.7, dt * 1.7); l.ankle.copy(l.at).add(roll(l, l.pitch, l.yaw)); }
    let moving = G.legs.findIndex(l => l.swing);
    if (moving < 0) {
      G.gap += dt;
      const err = G.legs.map(l => { const h = home(l); return Math.hypot(h.x - l.at.x, h.z - l.at.z) + Math.abs(wrap(yaw - l.yaw)) * .14; });
      const m = err[0] > err[1] ? 0 : 1;
      if (G.gap > .08 && err[m] > .075) { G.legs[m].swing = { t: 0, from: G.legs[m].at.clone(), yaw: G.legs[m].yaw }; moving = m; }
    }
    if (moving >= 0) {
      const l = G.legs[moving], s = l.swing; s.t = Math.min(1, s.t + dt / .44);
      const e = glide(s.t), to = home(l);
      l.at.lerpVectors(s.from, to, e); l.yaw = s.yaw + wrap(yaw - s.yaw) * e;
      l.ankle.copy(l.at); l.ankle.y = to.y + Math.sin(Math.PI * s.t) ** 2 * .06; l.pitch = 0;
      if (s.t >= 1) { plant(l, to, l.yaw); G.gap = 0; }
    }
    for (const l of G.legs) if (Math.hypot(l.at.x - root.x, l.at.z - root.z) > .75) plant(l, home(l), yaw);
  }
  G.u = u;
  const W = G.plan;
  if (!fresh) G.move = toward(G.move, W ? clamp(speed / .35, 0, 1) : 0, dt, W ? 6 : 8);
  // tay đánh theo nhịp bước
  for (const l of G.legs) G.fwd[l.s] = W ? (l === G.legs[W.sw] ? -1 : 1) * .22 * Math.cos(Math.PI * u) * G.move : 0;
  if (G.w <= .001) return;

  // ---- hông: thấp lúc hai chân cùng chạm đất, cao lúc đi qua chân trụ; dồn sang chân trụ, xoay theo chân bước
  const sway = W ? G.legs[1 - W.sw].side * .018 * Math.sin(Math.PI * u) * G.move : 0;
  const turnHip = W ? -G.legs[W.sw].side * .065 * Math.cos(Math.PI * u) * G.move : 0;
  const twist = G.twist = fresh ? turnHip : toward(G.twist || 0, turnHip, dt, 14);
  const pb = G.pelvisBone, pq = yq.clone().multiply(Q().setFromAxisAngle(Y, twist)).multiply(G.pelvis.q);
  const q = pb.getWorldQuaternion(Q()).slerp(pq, gw), delta = q.clone().multiply(G.pelvis.q.clone().invert());
  const at = new THREE.Vector3(G.pelvis.p.x * P.k, 0, G.pelvis.p.z * P.k).applyQuaternion(yq).add(root);
  at.x += Math.cos(yaw) * sway; at.z -= Math.sin(yaw) * sway;
  at.y = floor + G.pelvis.p.y * P.k - .006 - (.022 + .005 * Math.cos(2 * Math.PI * u)) * G.move;   // hông giữ gần ngang, nhún đều hai chân như nhau
  let top = Infinity;
  for (const l of G.legs) {   // chân không với tới thì hạ hông thêm cho vừa (chừa gối hơi chùng)
    const off = l.rt.p.clone().sub(G.pelvis.p).multiplyScalar(P.k).applyQuaternion(delta);
    const flat = Math.hypot(l.ankle.x - at.x - off.x, l.ankle.z - at.z - off.z), reach = (l.l1 + l.l2) * .9975;
    top = Math.min(top, l.ankle.y + Math.sqrt(Math.max(0, reach * reach - flat * flat)) - off.y);
  }
  const short = Math.max(0, at.y - top);
  G.drop = fresh ? short : toward(G.drop, short, dt, short > G.drop ? 20 : 11);
  at.y -= G.drop;
  const want = pb.getWorldPosition(V()).lerp(at, gw);
  pb.position.copy(pb.parent.worldToLocal(want.clone()));
  setWorld(pb, q);

  // ---- hai chân
  for (const l of G.legs) {
    const clip = [l.thigh, l.calf, l.foot].map(b => b.quaternion.clone()), where = l.thigh.position.clone();
    const hip = want.clone().add(l.rt.p.clone().sub(G.pelvis.p).multiplyScalar(P.k).applyQuaternion(delta));
    l.thigh.position.copy(l.thigh.parent.worldToLocal(hip)); l.thigh.updateWorldMatrix(false, false);
    const fq = Q().setFromAxisAngle(Y, l.yaw);
    setWorld(l.thigh, fq.clone().multiply(l.rt.q)); setWorld(l.calf, fq.clone().multiply(l.rc.q));
    solve(l, l.ankle, new THREE.Vector3(Math.sin(l.yaw + l.side * .06), .02, Math.cos(l.yaw + l.side * .06)));
    setWorld(l.foot, fq.clone().multiply(Q().setFromAxisAngle(X, l.pitch)).multiply(l.rf.q));
    if (l.toe && l.toeLocal) {
      l.toe.quaternion.copy(l.toeLocal);
      if (l.pitch > 0 && l.ro && l.ground > 0) {   // gót nhấc, mũi vẫn nằm trên đất
        l.foot.updateWorldMatrix(false, true);
        setWorld(l.toe, l.toe.getWorldQuaternion(Q()).slerp(fq.clone().multiply(l.ro.q), l.ground));
      }
    }
    if (gw < .999) {
      [l.thigh, l.calf, l.foot].forEach((b, i) => b.quaternion.copy(clip[i].slerp(b.quaternion, gw)));
      l.thigh.position.lerpVectors(where, l.thigh.position.clone(), gw);
    }
    l.thigh.updateWorldMatrix(false, true);
  }
  P.body.updateMatrixWorld(true);
}
