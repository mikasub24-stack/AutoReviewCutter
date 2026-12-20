'use strict';
// Lính và xe trong trận 3D (native-move.js): không quay vòng tại chỗ, không trượt chân, không quay lưng rồi quay lại, hàng lối khi đi, xe không xuyên nhau.
// Góp ý của người dùng: «người đi vòng quanh nhau loạn xạ», «người đi người trượt», «xe tăng xoay vòng đi xuyên qua nhau», «lính di chuyển phải có hàng lối».
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
let M, P, N;
test.before(async () => {
  M = await import(path.join(WEB, 'native-move.js')); P = await import(path.join(WEB, 'native-battle-plan.js')); N = await import(path.join(WEB, 'native-motion.js'));
});
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const DT = 1 / 30;
const run = (w, c, secs) => { const trail = [[w.x, w.z]]; for (let t = 0; t < secs; t += DT) { M.stepWalker(w, typeof c === 'function' ? c(t) : c, DT); trail.push([w.x, w.z, w.yaw, w.vm]); } return trail; };

test('đã đứng đúng chỗ thì đứng yên hẳn: không lắc, không bước nhỏ, không quay', () => {
  const w = M.newWalker(0, 0, 1, 3, 10), y0 = w.yaw;
  const trail = run(w, { tx: .1, tz: .05, moving: false, uspeed: 0, uyaw: 1, enemyYaw: null, t: 0 }, 6);
  assert.ok(trail.every(q => Math.hypot(q[0], q[1]) < .15), 'dịch chỗ');
  assert.ok(Math.abs(wrap(w.yaw - y0)) < .05, 'quay tại chỗ');
  assert.equal(w.gait, 'idle');
});

test('đi 20 m: mặt luôn theo hướng bước (không trượt), chạy/đi đúng tốc độ đo được, tới nơi thì dừng hẳn', () => {
  const w = M.newWalker(0, 0, 0, 0, 5); let slide = 0, moving = 0;
  const trail = run(w, { tx: 14, tz: 14, moving: true, uspeed: 1.6, uyaw: 0, enemyYaw: null, t: 0 }, 22);
  for (let i = 1; i < trail.length; i++) { const dx = trail[i][0] - trail[i - 1][0], dz = trail[i][1] - trail[i - 1][1]; if (Math.hypot(dx, dz) / DT > 1.2) { moving++; if (Math.abs(wrap(Math.atan2(dx, dz) - trail[i][2])) > 1.05) slide++; } }
  assert.ok(moving > 60, 'không đi');
  assert.ok(slide / moving < .12, 'trượt chân ' + (slide / moving).toFixed(2));
  assert.ok(Math.hypot(w.x - 14, w.z - 14) < .5, 'chưa tới');
  assert.equal(w.gait, 'idle');
});

test('mục tiêu nằm sau lưng: quay người trước rồi mới bước (không đi lùi trượt)', () => {
  const w = M.newWalker(0, 0, 0, 0, 5);   // đang quay mặt về +z, đích ở -z
  const trail = run(w, { tx: 0, tz: -12, moving: true, uspeed: 1.5, uyaw: Math.PI, enemyYaw: null, t: 0 }, .5);
  assert.ok(Math.hypot(trail[trail.length - 1][0], trail[trail.length - 1][1]) < .9, 'bước đi khi chưa quay xong');
  run(w, { tx: 0, tz: -12, moving: true, uspeed: 1.5, uyaw: Math.PI, enemyYaw: null, t: 0 }, 6);
  assert.ok(w.z < -5, 'không đi tới đích');
});

test('hướng đội hình: hàng rộng quay chậm theo bề rộng, hàng ngang lật 180° thì đổi đầu đuôi chứ không xoay cả hàng', () => {
  let y = 0; for (let i = 0; i < 30; i++) y = M.formationYaw(y, 2, DT, true, 20, false);
  assert.ok(y < .5, 'hàng 20 m quay quá nhanh: ' + y);
  assert.ok(Math.abs(wrap(M.formationYaw(0, Math.PI, DT, true, 20, true) - Math.PI)) < 1e-6, 'không lật hàng ngang');
  assert.equal(M.formationYaw(1, 1.3, DT, false, 20, false), 1, 'đứng yên mà lệch nhỏ vẫn quay');
});

test('rút lui: đội hình vẫn quay mặt về phía địch (không lật 180° rồi lật lại)', () => {
  const plan = { units: [
    { id: 'a', side: 'a', kind: 'infantry', count: 6, keys: [{ p: 0, at: [0, 0], do: 'fire', target: 'b' }, { p: 50, at: [0, 0], do: 'retreat', target: 'b' }, { p: 100, at: [0, -20], do: 'fire', target: 'b' }] },
    { id: 'b', side: 'b', kind: 'infantry', count: 6, keys: [{ p: 0, at: [0, 30], do: 'hold' }, { p: 100, at: [0, 30], do: 'hold' }] }] };
  const h = M.headingOf(plan.units, plan.units[0], 70, P.unitAt);
  assert.ok(Math.abs(wrap(h)) < .3, 'đội hình quay lưng về địch: ' + h);
});

test('đang đi mà đội hình «rải» thì thành hàng ngang (tiến đánh) hoặc hàng dọc (hành quân), giữ nguyên suốt chặng', () => {
  const u = { id: 'x', kind: 'infantry', count: 10, formation: 'scatter', keys: [{ p: 0, at: [0, 0], do: 'advance', target: 'y' }, { p: 100, at: [0, 30], do: 'hold' }] };
  const st = {}, s = P.unitAt(u, 20);
  const d1 = M.effectiveDef(st, u, s, s.key), d2 = M.effectiveDef(st, u, P.unitAt(u, 40), s.key);
  assert.equal(d1.formation, 'line'); assert.equal(d1, d2);
  const m = { ...u, keys: [{ p: 0, at: [0, 0], do: 'move' }, { p: 100, at: [0, 30], do: 'hold' }] }, s2 = P.unitAt(m, 20);
  assert.equal(M.effectiveDef({}, m, s2, s2.key).formation, 'column');
  const still = P.unitAt(u, 100); assert.equal(M.effectiveDef({}, u, still, still.key), u);
});

// ---- cả cảnh: mô phỏng đúng như native-battle.js (hướng đội hình mượt + đội hình hiệu dụng + bước đi) trên kế hoạch thật của bộ dàn
const mk = (D = 30, T = 30) => ({ seconds: T, events: [], units: [
  { id: 'defenders', side: 'a', kind: 'infantry', count: 14, formation: 'line', keys: [{ p: 0, at: [0, -D / 2], do: 'hold' }, { p: 100, at: [0, -D / 2], do: 'fire', target: 'attackers' }] },
  { id: 'attackers', side: 'b', kind: 'infantry', count: 16, formation: 'scatter', keys: [{ p: 0, at: [0, D / 2], do: 'hold' }, { p: 100, at: [0, D / 2], do: 'advance', target: 'defenders' }] }] });
function simulate(plan, T) {
  const units = plan.units.filter(u => u.kind === 'infantry').map(u => {
    const s0 = P.unitAt(u, 0), fy = M.headingOf(plan.units, u, 0, P.unitAt), men = [];
    for (let j = 0; j < u.count; j++) { const [ox, oz] = P.slot(u, j, u.count, fy); men.push({ w: M.newWalker(s0.x + ox, s0.z + oz, fy, j, u.count), trail: [], slide: 0, mvT: 0, ys: [] }); }
    return { u, fy, men, st: {}, rot: 0 };
  });
  for (let t = 0; t < T; t += DT) {
    const p = t / T * 100;
    for (const U of units) {
      const s = P.unitAt(U.u, p), k = s.key, prev = U.fy, def = M.effectiveDef(U.st, U.u, s, k);
      U.fy = M.formationYaw(U.fy, M.headingOf(plan.units, U.u, p, P.unitAt), DT, !!s.moving, M.formationRadius(def, U.u.count, P.slot), (def.formation || 'line') === 'line'); U.rot += Math.abs(wrap(U.fy - prev));
      const speed = s.moving && s.to ? Math.hypot(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]) / Math.max(.1, (s.to.p - k.p) / 100 * T) : 0;
      for (const m of U.men) {
        const [ox, oz] = P.slot(def, m.w.slot, U.u.count, U.fy), x0 = m.w.x, z0 = m.w.z;
        M.stepWalker(m.w, { tx: s.x + ox, tz: s.z + oz, moving: !!s.moving, uspeed: speed, uyaw: U.fy, enemyYaw: null, bound: k.do === 'advance' && !!k.target, t }, DT);
        m.trail.push([m.w.x, m.w.z]); m.ys.push(m.w.yaw);
        if (m.w.vm > 1.2) { m.mvT += DT; if (Math.abs(wrap(Math.atan2(m.w.x - x0, m.w.z - z0) - m.w.yaw)) > 1.05) m.slide += DT; }
      }
    }
  }
  return units;
}
const TACTICS = ['assault', 'defense', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon'];
test('cả cảnh, mọi cách đánh: không đi tại chỗ (đường dài mà dịch ít), không trượt chân, không quay lưng liên tục, đội hình không xoay vòng', () => {
  let tread = 0, windows = 0, slide = 0, mv = 0, worstRot = 0, turns = 0;
  for (const tactic of TACTICS) {
    const plan = N.enrichBattleMotion(mk(), 30, { war: { tactic, action: 'attack', enemy: 'close', result: 'breach' } });
    for (const U of simulate(plan, 30)) {
      worstRot = Math.max(worstRot, U.rot);
      for (const m of U.men) {
        slide += m.slide; mv += m.mvT;
        const W = 180;   // cửa sổ 6 s
        for (let i = 0; i + W < m.trail.length; i += W) {
          let len = 0; for (let j = i + 1; j <= i + W; j++) len += Math.hypot(m.trail[j][0] - m.trail[j - 1][0], m.trail[j][1] - m.trail[j - 1][1]);
          if (len > 6) { windows++; if (Math.hypot(m.trail[i + W][0] - m.trail[i][0], m.trail[i + W][1] - m.trail[i][1]) < len * .45) tread++; }
        }
        for (let i = 0; i + 30 < m.ys.length; i += 15) if (Math.abs(wrap(m.ys[i + 30] - m.ys[i])) > 2.1 && Math.hypot(m.trail[i + 30][0] - m.trail[i][0], m.trail[i + 30][1] - m.trail[i][1]) > 1.5) turns++;
      }
    }
  }
  assert.ok(windows > 200, 'ít mẫu: ' + windows);
  assert.ok(tread / windows < .12, `đi tại chỗ ${tread}/${windows}`);
  assert.ok(slide / mv < .12, `trượt chân ${(slide / mv * 100).toFixed(1)}%`);
  assert.ok(worstRot < 3.2 * Math.PI, `đội hình xoay ${(worstRot / Math.PI).toFixed(1)}π`);
  assert.ok(turns < 120, `quay ngược ${turns} lần`);
});

// ---- xe
test('xe chạy theo hướng mũi, không trượt ngang, tới chỗ thì đứng yên (không xoay vòng quanh điểm đích)', () => {
  const v = M.newVehicle(0, 0, 0, 3.2); let lateral = 0, n = 0, turned = 0, prev = v.h;
  for (let t = 0; t < 40; t += DT) {
    const x0 = v.x, z0 = v.z; M.stepVehicle(v, { tx: 18, tz: 25, vmax: 5, uyaw: .4 }, DT);
    const dx = v.x - x0, dz = v.z - z0; if (Math.hypot(dx, dz) / DT > .5) { n++; if (Math.abs(wrap(Math.atan2(dx, dz) - v.h)) > .2) lateral++; }
    if (t > 30) turned += Math.abs(wrap(v.h - prev)); prev = v.h;
  }
  assert.ok(n > 100 && lateral / n < .02, `trượt ngang ${lateral}/${n}`);
  assert.ok(Math.hypot(v.x - 18, v.z - 25) < 3, 'chưa tới');
  assert.ok(turned < .3, 'vẫn xoay khi đã tới chỗ: ' + turned.toFixed(2));
});

test('xe và xe, xe và người chồng nhau thì bị đẩy ra', () => {
  const items = [{ x: 0, z: 0, r: 3.2, w: .5 }, { x: 1.5, z: 0, r: 3.2, w: .5 }, { x: 0, z: 4, r: .35, w: 1 }];
  M.separate(items, 4);
  assert.ok(Math.hypot(items[0].x - items[1].x, items[0].z - items[1].z) >= 6.4 - .05, 'hai xe vẫn chồng');
  assert.ok(Math.hypot(items[0].x - items[2].x, items[0].z - items[2].z) >= 3.5 - .05, 'xe đè người');
});

test('không bắn xuyên người mình', () => {
  assert.ok(M.lineBlockedBy(0, 0, 0, 20, [{ x: .2, z: 10 }], .6));
  assert.ok(!M.lineBlockedBy(0, 0, 0, 20, [{ x: 3, z: 10 }], .6));
});

test('native-battle.js dùng bước đi và lái xe mới, không còn tự trượt vị trí', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8');
  assert.match(src, /import \{[^}]*stepWalker[^}]*\} from '\.\/native-move\.js'/);
  assert.match(src, /stepWalker\(w, \{/);
  assert.match(src, /stepVehicle\(m, \{/);
  assert.match(src, /formationYaw\(unit\.fy/);
  assert.match(src, /this\.keepApart\(\)/);
  assert.doesNotMatch(src, /a\.yaw \+= clamp\(dy, -5 \* dt, 5 \* dt\)/, 'còn đoạn quay mặt cũ');
  assert.doesNotMatch(fs.readFileSync(path.join(WEB, 'native-move.js'), 'utf8'), /from 'three'/, 'module bước đi phải thuần');
});
