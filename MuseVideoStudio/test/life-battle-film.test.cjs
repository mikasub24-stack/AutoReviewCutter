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
  let last = null, path = 0, near = 1e9, hard = 0; const types = new Set(); let prev = null, changes = 0, runStart = 0; const runs = [];
  for (let f = 0; f < T * 30; f++) {
    S.T = f * dt; const u = f / (T * 30 - 1); pn = u * 100;
    const r = film.camera(cam, u, dt);
    if (last) { const d = r.p.distanceTo(last); path += d; if (d > 3) hard++; }
    last = r.p.clone(); types.add(r.shot); if (r.shot !== prev) { changes++; if (prev !== null) runs.push((f - runStart) * dt); runStart = f; prev = r.shot; }
    for (const q of plan.units) { const st = Plan.unitAt(q, pn); for (let j = 0; j < q.count; j++) { const [ox, oz] = Plan.slot(q, j, q.count, 0); near = Math.min(near, Math.hypot(r.p.x - (st.x + ox), r.p.z - (st.z + oz), Math.max(0, r.p.y - 1.8))); } }
  }
  runs.push((T * 30 - runStart) * dt);
  const gaps = film.shots.slice(0, -1).map((q, i) => (film.shots[i + 1].p - q.p) / 100 * T);   // độ dài từng cú máy theo kế hoạch (cú trước có thể kéo dài thêm ≤ 2,5 giây để chờ quân hiện rõ)
  return { path, near, hard, types: types.size, changes, plan, runs, gaps };
}

test('máy quay chạy thật trong cảnh đánh: có đổi góc nhưng chậm rãi (mỗi cú ≥ 5 giây), máy vẫn trôi, không lọt vào đội hình', t => {
  if (!THREE) return t.skip('không có gói three: ' + why);
  for (const tactic of ['assault', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon']) {
    const r = filmRun(tactic, 30, 30, 'attack');
    assert.ok(r.changes >= 2 && r.changes <= 6, `${tactic}: ${r.changes} lần đổi cú máy trong 30 giây (cần 2–6, người xem không theo kịp nếu cắt dồn)`);
    assert.ok(r.types >= 2, `${tactic}: chỉ ${r.types} kiểu cú máy`);
    assert.ok(Math.min(...r.gaps) >= 5, `${tactic}: có cú máy kế hoạch chỉ ${Math.min(...r.gaps).toFixed(1)} giây (${r.gaps.map(x => x.toFixed(1)).join(' ')})`);
    assert.ok(r.path >= 30, `${tactic}: máy chỉ đi ${r.path.toFixed(0)} m, đứng ì`);
    assert.ok(r.path <= 260, `${tactic}: máy đi ${r.path.toFixed(0)} m trong 30 giây, quá hối hả`);
    assert.ok(r.near >= 1.4, `${tactic}: máy đâm sát lính (${r.near.toFixed(2)} m)`);
  }
});

test('cảnh tĩnh (chỉ chờ, không đánh): máy vẫn trôi và đổi khung vài lần, mỗi cú ≥ 5 giây, không ì một góc suốt cảnh', t => {
  if (!THREE) return t.skip('không có gói three: ' + why);
  const r = filmRun('recon', 32, 30, 'wait');
  assert.ok(r.changes >= 2 && r.changes <= 6 && r.path >= 20, JSON.stringify({ c: r.changes, t: r.types, p: Math.round(r.path), runs: r.runs.map(x => +x.toFixed(1)) }));
  assert.ok(Math.min(...r.gaps) >= 5, 'cú máy quá ngắn: ' + r.gaps.map(x => x.toFixed(1)).join(' '));
});
