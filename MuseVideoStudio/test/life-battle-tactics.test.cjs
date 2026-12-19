'use strict';
// Cách đánh nhiều giai đoạn của trận 3D (native-motion.js): mỗi cảnh một kiểu theo war.tactic, chia cánh trái / phải, trinh sát, dự bị, pháo dọn đường;
// mọi kết quả qua bộ soát luật, quân số không đổi, bản gốc không bị sửa.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const { checkNativeScene } = require('../src/life-native-validate.js');
let M;
test.before(async () => { M = await import(path.join(__dirname, '..', 'live3d-overlay', 'web', 'native-motion.js')); });

const scene = battle => ({
  version: 1, seed: 3, terrain: { size: [160, 160], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#6b5b45' } },
  objects: [{ id: 'ground', kind: 'box', mat: 'dat', at: [0, -0.05, 0], size: [10, 0.1, 10] }],
  light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  cameras: [{ p: 0, eye: [0, 12, 30], target: [0, 0, 0], fov: 50 }], blocking: {}, battle,
});
const said = s => { try { checkNativeScene(s, []); return ''; } catch (e) { return e.message; } };
const mk = (D = 30, na = 14, nb = 16, T = 30, act = 'attack') => ({ seconds: T, events: [], units: [
  { id: 'defenders', side: 'a', kind: 'infantry', count: na, formation: 'line', keys: [{ p: 0, at: [0, -D / 2], do: 'hold' }, { p: 100, at: [0, -D / 2], do: 'fire', target: 'attackers' }] },
  { id: 'attackers', side: 'b', kind: 'infantry', count: nb, formation: 'scatter', keys: [{ p: 0, at: [0, D / 2], do: 'hold' }, { p: 100, at: [0, D / 2], do: act === 'defend' ? 'advance' : 'hold', ...(act === 'defend' ? { target: 'defenders' } : {}) }] },
] });
const men = out => out.units.filter(u => u.kind === 'infantry').reduce((n, u) => n + u.count, 0);
const sideMen = (out, sd) => out.units.filter(u => u.side === sd).reduce((n, u) => n + u.count, 0);
const firstAdv = u => { const k = u.keys.find(q => q.do === 'advance'); return k ? k.p : 999; };
const T10 = ['assault', 'defense', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon'];

test('mười cách đánh: mỗi cách qua được bộ soát luật, quân số mỗi phe không đổi, bản gốc không bị sửa', () => {
  for (const tactic of T10) {
    const b = mk(), copy = JSON.stringify(b), out = M.enrichBattleMotion(b, 30, { war: { tactic, action: 'attack', enemy: 'close' } });
    assert.equal(JSON.stringify(b), copy, tactic + ': sửa kế hoạch gốc');
    assert.equal(said(scene(out)), '', tactic);
    assert.equal(sideMen(out, 'a'), 14, tactic); assert.equal(sideMen(out, 'b'), 16, tactic);
    assert.ok(out.units.length > 2, tactic + ': không chia nhóm');
    assert.ok(out.__motion && out.__motion[0].startsWith(tactic + ':'), tactic + ' ← ' + (out.__motion || [])[0]);
    assert.ok(!Object.keys(out).includes('__motion'));
    for (const u of out.units) assert.ok(!Object.keys(u).includes('parent'), 'parent phải ẩn (bộ soát cấm thuộc tính lạ)');
  }
});

test('xung phong: cánh trái bật lên trước, cánh phải bắn yểm hộ rồi mới tiến; có trinh sát nằm quan sát và quân dự bị chạy lên', () => {
  const out = M.enrichBattleMotion(mk(), 30, { war: { tactic: 'assault', action: 'attack', result: 'breach' } });
  const att = out.units.filter(u => u.side === 'a'), l = att.find(u => /_?l$/.test(u.id) || u.id === 'defenders'), r = att.find(u => /_r$/.test(u.id)), sc = att.find(u => /_sc$/.test(u.id));
  assert.ok(l && r && sc, att.map(u => u.id).join());
  assert.ok(firstAdv(l) < firstAdv(r), 'cánh trái phải tiến trước');
  const at = p => r.keys.filter(k => k.p <= p).pop();
  assert.equal(at(firstAdv(l) + 3).do, 'fire', 'cánh phải phải bắn yểm hộ lúc cánh trái tiến');
  assert.ok(sc.keys.some(k => k.do === 'prone'), 'trinh sát nằm quan sát');
  const def = out.units.filter(u => u.side === 'b');
  assert.ok(def.length === 2, 'bên giữ có thân chính và quân dự bị');
  const rv = def.find(u => /_rv$/.test(u.id)); assert.ok(rv.keys.some(k => k.do === 'move'), 'dự bị chạy lên');
});

test('kết cục theo war.result: repulse thì bên tiến đánh lùi; breach thì bên giữ phải lùi hoặc nằm xuống', () => {
  const rep = M.enrichBattleMotion(mk(), 30, { war: { tactic: 'assault', action: 'attack', result: 'repulse' } });
  assert.ok(rep.units.filter(u => u.side === 'a').some(u => u.keys.some(k => k.do === 'retreat')), 'repulse mà bên tiến đánh không lùi');
  const br = M.enrichBattleMotion(mk(), 30, { war: { tactic: 'assault', action: 'attack', result: 'breach' } });
  assert.ok(br.units.filter(u => u.side === 'b').some(u => u.keys.some(k => k.do === 'retreat' || k.do === 'prone')), 'breach mà bên giữ không lùi');
});

test('pháo dọn đường: có loạt đạn nổ trước và khói che, theo thứ tự thời gian; thời cổ không có pháo', () => {
  const out = M.enrichBattleMotion(mk(), 30, { war: { tactic: 'barrage', action: 'attack' } });
  const ev = out.events; assert.ok(ev.filter(e => e.kind === 'shell').length >= 4 && ev.some(e => e.kind === 'smoke'));
  assert.deepEqual(ev.map(e => e.p), ev.map(e => e.p).slice().sort((a, b) => a - b));
  assert.equal(said(scene(out)), '');
  const old = M.enrichBattleMotion(mk(), 30, { pre: true, war: { tactic: 'barrage', action: 'attack' } });
  assert.ok(!(old.events || []).some(e => e.kind === 'shell'), 'thời cổ có pháo');
});

test('phục kích: bên phục kích nằm im rồi nổ súng đồng loạt khi đoàn quân vào bẫy; đoàn quân đi vào trước', () => {
  const out = M.enrichBattleMotion(mk(32, 14, 16, 32), 32, { war: { tactic: 'ambush', action: 'attack' } });
  const amb = out.units.filter(u => u.side === 'b'), walk = out.units.filter(u => u.side === 'a');
  assert.ok(amb.every(u => u.keys[0].do === 'prone' || u.keys[0].do === 'hold'));
  const openAt = amb.map(u => u.keys.find(k => k.do === 'fire').p);
  assert.ok(Math.max(...openAt) - Math.min(...openAt) < 3, 'phải nổ súng gần như cùng lúc: ' + openAt);
  assert.ok(walk.every(u => u.keys[0].do === 'move'), 'đoàn quân phải đang đi vào');
});

test('bọc sườn: một cánh ghìm chính diện, cánh kia đi vòng ra ngoài mút hàng địch rồi bắn dọc hàng (không đi xuyên qua đội hình)', () => {
  const out = M.enrichBattleMotion(mk(32, 14, 16, 32), 32, { war: { tactic: 'flank', action: 'attack' } });
  const hook = out.units.find(u => /_h$/.test(u.id) && u.side === 'a'); assert.ok(hook);
  const far = Math.max(...hook.keys.map(k => Math.abs(k.at[0])));
  assert.ok(far >= 20, 'cánh vòng đi chưa tới ngoài mút hàng (x=' + far + ')');
  assert.equal(said(scene(out)), '');
});

test('vừa đánh vừa lui: hai nửa thay nhau lui, bên đuổi tiến lại gần', () => {
  const out = M.enrichBattleMotion(mk(32, 14, 16, 32), 32, { war: { tactic: 'delay', action: 'retreat' } });
  const ret = out.units.filter(u => u.keys.some(k => k.do === 'retreat')), chase = out.units.filter(u => u.keys.some(k => k.do === 'advance' || k.do === 'move'));
  assert.ok(ret.length >= 2 && chase.length >= 2);
  const lead = ret.map(u => u.keys.find(k => k.do === 'retreat').p);
  assert.ok(new Set(lead).size === lead.length, 'hai nửa lui cùng lúc: ' + lead);
});

test('trinh sát: tổ nhỏ bò lên rồi quay về (cảnh yên); địch ở gần thì bị phát hiện và bắn', () => {
  const calm = M.enrichBattleMotion(mk(32, 14, 16, 32, 'wait'), 32, { war: { tactic: 'recon', enemy: 'distant' } });
  const sc = calm.units.find(u => /_sc$/.test(u.id)); assert.ok(sc);
  const out = sc.keys.reduce((m, k) => Math.max(m, Math.abs(k.at[1] - sc.keys[0].at[1])), 0), back = Math.hypot(sc.keys[sc.keys.length - 1].at[0] - sc.keys[0].at[0], sc.keys[sc.keys.length - 1].at[1] - sc.keys[0].at[1]);
  assert.ok(out >= 4 && back < out, `đi ${out} m, cuối cách chỗ cũ ${back} m`);
  assert.ok(!calm.units.some(u => u.keys.some(k => k.losses)), 'cảnh yên mà có thương vong');
  const spotted = M.enrichBattleMotion(mk(32, 14, 16, 32), 32, { war: { tactic: 'recon', enemy: 'close' } });
  assert.ok(spotted.units.some(u => u.side === 'a' && u.keys.some(k => k.target && /_sc$/.test(k.target))) || spotted.units.some(u => u.side === 'b' && u.keys.some(k => k.target && /_sc$/.test(k.target))), 'địch không nhắm vào tổ trinh sát');
});

test('không ghi cách đánh: mỗi cảnh một kiểu theo hành động, không dùng một kiểu cho mọi cảnh', () => {
  const kinds = new Set();
  for (let i = 0; i < 24; i++) {
    const b = mk(30, 12 + (i % 5), 14 + (i % 7), 30); b.units[0].id = 'ally' + i; b.units[1].id = 'foe' + i; b.units[0].keys[1].target = 'foe' + i; b.units[1].keys[1].target = b.units[1].keys[1].target && 'ally' + i;
    const out = M.enrichBattleMotion(b, 30, { war: { action: 'attack', enemy: 'close', battle: 'infantry' } });
    assert.equal(said(scene(out)), '', 'cảnh ' + i);
    kinds.add((out.__motion || ['none'])[0].split(':')[0]);
  }
  assert.ok(kinds.size >= 3, [...kinds].join());
});

test('trận quá ngắn hoặc đơn vị quá nhỏ: vẫn hợp lệ (dàn đơn giản, không chia nhóm)', () => {
  for (const [D, na, nb, T] of [[30, 3, 3, 30], [10, 14, 14, 30], [30, 14, 14, 10], [14, 6, 6, 14]]) for (const tactic of T10) {
    const out = M.enrichBattleMotion(mk(D, na, nb, T), T, { war: { tactic, action: 'attack', enemy: 'close' } });
    assert.equal(said(scene(out)), '', `${tactic} D${D} ${na}v${nb} T${T}`);
    assert.equal(sideMen(out, 'a'), na); assert.equal(sideMen(out, 'b'), nb);
  }
});

test('lưới lớn: 10 cách × cự ly × quân số × thời lượng × hành động đều qua bộ soát (không ném lỗi)', () => {
  let n = 0;
  for (const tactic of T10) for (const D of [14, 24, 40]) for (const na of [5, 12, 22]) for (const T of [16, 30, 45]) for (const act of ['attack', 'defend', 'firefight', 'wait']) {
    const out = M.enrichBattleMotion(mk(D, na, 18, T, act), T, { war: { tactic, action: act, enemy: 'close' } });
    assert.equal(said(scene(out)), '', `${tactic} D${D} na${na} T${T} ${act}`); n++;
  }
  assert.ok(n > 900);
});

test('lời kể ghi rõ cách đánh thì đọc ra: phục kích, bọc sườn, tiếp viện, phản công, pháo kích, trinh sát; kết cục chọc thủng / đẩy lui', () => {
  const f = (narr, war = { battle: 'infantry' }) => Plan.warSpecFrom(war, narr);
  assert.equal(f('The platoon lay in wait among the reeds and sprang the trap when the column reached the ford.').tactic, 'ambush');
  assert.equal(f('A second company worked around the ridge to flank the position and cut off the road.').tactic, 'flank');
  assert.equal(f('Reinforcements arrived just in time and rushed to the broken line.').tactic, 'relief');
  assert.equal(f('At dusk the garrison launched a counterattack and retook the ditch.').tactic, 'counter');
  assert.equal(f('The artillery barrage lasted an hour before the infantry moved.').tactic, 'barrage');
  assert.equal(f('Two scouts crawled forward at dawn to look at the wire.').tactic, 'recon');
  assert.equal(f('They broke through the wire at noon and overran the first trench.').result, 'breach');
  assert.equal(f('The assault was thrown back with heavy losses.').result, 'repulse');
  assert.equal(Plan.warSpecOf({ battle: 'infantry', tactic: 'Pincer', result: 'held' }).tactic, 'flank');
  assert.equal(Plan.warSpecOf({ battle: 'infantry', tactic: 'Pincer', result: 'held' }).result, 'repulse');
  assert.ok(Plan.WAR_SPEC.tactic.length === 10);
});
