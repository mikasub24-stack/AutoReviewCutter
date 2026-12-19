'use strict';
// Đạo diễn máy quay trận 3D (native-film.js): máy phải chạy thật (đổi góc, di chuyển), không đứng ì một khung, không đâm vào lính.
// Chạy máy giả lập (không dựng hình): bỏ qua nếu môi trường không có gói «three».
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
let THREE = null, Film = null, Motion = null, Plan = null, why = '';
test.before(async () => {
  try {
    THREE = await import('three'); Film = await import(path.join(WEB, 'native-film.js'));
    Motion = await import(path.join(WEB, 'native-motion.js')); Plan = await import(path.join(WEB, 'native-battle-plan.js'));
  } catch (e) { why = String(e && e.message || e).split('\n')[0]; THREE = null; }
});
const base = (D, T) => ({ seconds: T, events: [], units: [
  { id: 'defenders', side: 'a', kind: 'infantry', count: 14, formation: 'line', keys: [{ p: 0, at: [0, -D / 2], do: 'hold' }, { p: 100, at: [0, -D / 2], do: 'fire', target: 'attackers' }] },
  { id: 'attackers', side: 'b', kind: 'infantry', count: 16, formation: 'scatter', keys: [{ p: 0, at: [0, D / 2], do: 'hold' }, { p: 100, at: [0, D / 2], do: 'hold' }] }] });

function filmRun(tactic, D, T, act) {
  const plan = Motion.enrichBattleMotion(base(D, T), T, { war: { tactic, action: act, enemy: 'close' } });
  let pn = 0; const S = { dur: T, T: 0, env: null };
  const B = { plan, units: plan.units.map(d => ({ def: d, men: [], cars: [] })), drops: [], pNow: () => pn, unitById(id) { return this.units.find(u => u.def.id === id); },
    centre(u) { const s = Plan.unitAt(u.def, pn); return [s.x, s.z]; }, heading() { return 0; } };
  const stage = { cameras: [{ p: 0, eye: [0, 12, 30], target: [0, 0, 0], fov: 50 }], objects: [], terrain: { size: [160, 160] } };
  const film = new Film.NativeFilm(S, B, stage), cam = new THREE.PerspectiveCamera(50, 16 / 9, .1, 1000), dt = 1 / 30;
  let last = null, path = 0, near = 1e9, hard = 0; const types = new Set(); let prev = null, changes = 0;
  for (let f = 0; f < T * 30; f++) {
    S.T = f * dt; const u = f / (T * 30 - 1); pn = u * 100;
    const r = film.camera(cam, u, dt);
    if (last) { const d = r.p.distanceTo(last); path += d; if (d > 3) hard++; }
    last = r.p.clone(); types.add(r.shot); if (r.shot !== prev) { changes++; prev = r.shot; }
    for (const q of plan.units) { const st = Plan.unitAt(q, pn); for (let j = 0; j < q.count; j++) { const [ox, oz] = Plan.slot(q, j, q.count, 0); near = Math.min(near, Math.hypot(r.p.x - (st.x + ox), r.p.z - (st.z + oz), Math.max(0, r.p.y - 1.8))); } }
  }
  return { path, near, hard, types: types.size, changes, plan };
}

test('máy quay chạy thật trong cảnh đánh: đổi góc nhiều lần, đi đường dài, nhiều kiểu cú máy, không lọt vào đội hình', t => {
  if (!THREE) return t.skip('không có gói three: ' + why);
  for (const tactic of ['assault', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon']) {
    const r = filmRun(tactic, 30, 30, 'attack');
    assert.ok(r.changes >= 6, `${tactic}: chỉ ${r.changes} lần đổi cú máy trong 30 giây`);
    assert.ok(r.types >= 4, `${tactic}: chỉ ${r.types} kiểu cú máy`);
    assert.ok(r.path >= 90, `${tactic}: máy chỉ đi ${r.path.toFixed(0)} m`);
    assert.ok(r.near >= 1.4, `${tactic}: máy đâm sát lính (${r.near.toFixed(2)} m)`);
  }
});

test('cảnh tĩnh (chỉ chờ, không đánh): máy vẫn đi và đổi khung, không ì một góc suốt cảnh', t => {
  if (!THREE) return t.skip('không có gói three: ' + why);
  const r = filmRun('recon', 32, 30, 'wait');
  assert.ok(r.changes >= 5 && r.types >= 3 && r.path >= 60, JSON.stringify({ c: r.changes, t: r.types, p: Math.round(r.path) }));
});
