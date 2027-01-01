// Máy quay cho «Truyện đời thường»: dựng như phim — toàn cảnh mở đầu, cảnh hai người, cận mặt người đang làm gì đó, lia chậm.
// Mọi thứ tính theo thời gian trong cảnh nên vẽ lại đoạn nào cũng ra đúng hình đó.
import * as THREE from 'three';

const ease = x => x * x * (3 - 2 * x);

// chia cảnh thành các đoạn 6–12 giây, cắt đúng chỗ bắt đầu câu kể
export function planShots(sc, dur, seed = 0) {
  const t0 = Number(sc.t0) || 0;
  let marks = (sc.captions || []).map(c => Number(c.t0) || 0);
  if (marks.length && t0 > 0 && marks[0] >= t0 - .05) marks = marks.map(m => m - t0);
  const cuts = [0];
  for (const m of marks) if (m - cuts[cuts.length - 1] >= 6 && dur - m >= 5) cuts.push(m);
  const all = [];
  cuts.forEach((a, i) => { const b = i + 1 < cuts.length ? cuts[i + 1] : dur, n = Math.max(1, Math.round((b - a) / 8)); for (let k = 0; k < n; k++) all.push({ a: a + (b - a) * k / n, b: a + (b - a) * (k + 1) / n }); });
  const cycle = seed % 2 ? ['two', 'close', 'shoulder', 'close', 'wide'] : ['close', 'two', 'close', 'shoulder', 'wide'];
  let c = 0, close = 0;
  all.forEach((s, i) => { s.type = i === 0 ? 'wide' : cycle[c++ % cycle.length]; s.i = i; s.who = s.type === 'close' || s.type === 'shoulder' ? close++ : 0; });
  return all;
}

const head = (a, out) => {
  const h = a.person ? a.person.body.getObjectByName('Bip01_Head') : a.m.getObjectByName('mixamorigHead');
  h.getWorldPosition(out); out.y += .07; return out;
};

// cận cảnh luân phiên từng người (cảnh sau bắt đầu bằng người kia) để ai cũng được thấy rõ mặt
const focusOf = (story, shot) => story.actors[(shot.who + (((story.sceneIx | 0) + 1) >> 1)) % story.actors.length];

// mặt đang quay về đâu (tính cả cổ xoay): từ xương đầu tới giữa hai mắt
const facing = (a, out) => {
  const b = a.person?.body, h = b?.getObjectByName('Bip01_Head'), l = b?.getObjectByName('Bip01_LEye'), r = b?.getObjectByName('Bip01_REye');
  if (h && l && r) { out.copy(l.getWorldPosition(new THREE.Vector3())).add(r.getWorldPosition(new THREE.Vector3())).multiplyScalar(.5).sub(h.getWorldPosition(new THREE.Vector3())); out.y = 0; if (out.lengthSq() > 1e-6) return out.normalize(); }
  return out.set(Math.sin(a.yaw), 0, Math.cos(a.yaw));
};

export function lifeCamera(story) {
  const plan = story.lifePlan, A = story.actors, cam = story.cam;
  if (!plan || !A.length) return;
  const t = story.local, shot = plan.find(s => t < s.b) || plan[plan.length - 1];
  const u = ease(THREE.MathUtils.clamp((t - shot.a) / Math.max(.1, shot.b - shot.a), 0, 1));
  story.scene.updateMatrixWorld(true);
  const H = A.map(a => head(a, new THREE.Vector3()));
  const mid = H.reduce((s, h) => s.add(h), new THREE.Vector3()).divideScalar(H.length);
  const xs = H.map(h => h.x), spread = Math.max(...xs) - Math.min(...xs);
  const indoor = story.lifeIndoor, p = new THREE.Vector3(), la = new THREE.Vector3();
  let type = shot.type;
  if (type === 'shoulder' && A.length < 2) type = 'close';
  if (type === 'two' && A.length < 2) type = 'medium';
  let fov = 34, dof = true;
  // khung chốt theo đầu đoạn để người cử động không kéo máy quay giật theo
  const key = shot.i + ':' + type, hold = story._shot?.key === key ? story._shot : null;
  if (hold) { mid.copy(hold.mid); }
  if (type === 'wide') {
    fov = 40; dof = false;
    const side = (story.sceneIx | 0) % 2 ? -1 : 1, d = THREE.MathUtils.clamp(3.3 + spread * .6, 3.4, 5.2);
    p.set(mid.x + side * (1.25 - .35 * u), 1.72 - .1 * u, mid.z + d - .45 * u); la.set(mid.x * .9 - side * .05, .98, mid.z - .35);
  } else if (type === 'two' || type === 'medium') {
    fov = 32;
    const side = shot.i % 2 ? 1 : -1, d = THREE.MathUtils.clamp(2.25 + spread * .95, 2.3, 4.4);
    p.set(mid.x + side * (.55 - .3 * u), mid.y + .14, mid.z + d - .25 * u); la.set(mid.x, mid.y - .2, mid.z);
  } else {
    const a = hold ? hold.a : focusOf(story, shot), ai = A.indexOf(a), h = H[ai];
    const other = A.length > 1 ? H[(ai + 1) % A.length] : null;
    const f = facing(a, new THREE.Vector3()), fx = f.x, fz = f.z;
    if (type === 'shoulder' && other) {
      // qua vai người đối diện: đứng sau lưng họ, lệch ra một bên
      fov = 30;
      const back = other.clone().sub(h); back.y = 0; back.normalize();
      const right = new THREE.Vector3(back.z, 0, -back.x); if (right.z < 0) right.negate();
      p.copy(other).addScaledVector(back, .85 - .12 * u).addScaledVector(right, .52); p.y = other.y + .12; la.copy(h); la.y -= .08;
    } else {
      fov = 28;
      // máy ở phía trước mặt người đó, hơi lệch về phía khán giả
      let dx = fx * .8, dz = fz * .8 + .55;
      if (dz < .45) dz = .45;
      const L = Math.hypot(dx, dz), d = 1.75 - .22 * u; p.set(h.x + dx / L * d, h.y + .02, h.z + dz / L * d); la.set(h.x, h.y - .11, h.z);
    }
    if (!hold) story._shot = { key, mid: mid.clone(), a, off: p.clone().sub(h), la0: la.clone(), h0: h.clone(), drift: new THREE.Vector3(), last: t };
    else {   // giữ nguyên góc máy đã chọn (đầu quay không kéo máy theo), chỉ trôi êm theo khi người đổi chỗ
      const dt = THREE.MathUtils.clamp(t - hold.last, 0, .25); hold.last = t;
      hold.drift.lerp(h.clone().sub(hold.h0).multiplyScalar(.8), 1 - Math.exp(-dt * 1.6));
      p.copy(hold.h0).add(hold.drift).addScaledVector(hold.off, 1 - .11 * u); la.copy(hold.la0).add(hold.drift);
    }
  }
  if (!story._shot || story._shot.key !== key) story._shot = { key, mid: mid.clone(), a: null, la0: la.clone(), h0: mid.clone() };
  if (indoor) { p.x = THREE.MathUtils.clamp(p.x, -4.15, 4.15); p.z = THREE.MathUtils.clamp(p.z, -1.9, 6); p.y = THREE.MathUtils.clamp(p.y, .7, 2.6); }
  if (Math.abs(cam.fov - fov) > .01) { cam.fov = fov; cam.updateProjectionMatrix(); }
  cam.position.copy(p); cam.lookAt(la); cam.updateMatrixWorld();
  story.camState = { p, la }; story.dof = dof;
}
