'use strict';
// Trận đánh kịch bản viết quá nghèo (2 đơn vị, hai bên đứng yên cả cảnh — 29/55 cảnh truyện Hengyang): Muse tự dàn thêm động tác, luôn hợp lệ với bộ soát.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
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
const still = (fire = true) => ({ seconds: 14, events: [], units: [
  { id: 'defenders', side: 'a', kind: 'infantry', count: 12, keys: [{ p: 0, at: [-25, 0], do: 'hold' }, { p: 100, at: [-25, 0], do: fire ? 'fire' : 'hold', ...(fire ? { target: 'attackers' } : {}) }] },
  { id: 'attackers', side: 'b', kind: 'infantry', count: 14, keys: [{ p: 0, at: [25, 0], do: 'hold' }, { p: 100, at: [25, 0], do: fire ? 'advance' : 'hold', ...(fire ? { target: 'defenders' } : {}) }] },
] });
const path1 = u => M.pathOf(u);

test('trận đứng yên có giao tranh: hai bên đều có chuyển động, bản gốc không bị sửa, kết quả qua được bộ soát', () => {
  const b = still(), copy = JSON.stringify(b);
  const out = M.enrichBattleMotion(b, 14);
  assert.equal(JSON.stringify(b), copy, 'sửa kế hoạch gốc');
  assert.ok(out.units.every(u => path1(u) >= 8), out.units.map(path1).join());
  assert.ok(out.units.every(u => u.keys.length >= 4));
  assert.equal(said(scene(out)), '');
  const att = out.units.find(u => u.id === 'attackers');
  assert.ok(att.keys.some(k => k.do === 'advance'), 'bên tiến công không có đợt tiến');
  const first = att.keys[0].at, last = att.keys[att.keys.length - 1].at, foe = [-25, 0];
  assert.ok(Math.hypot(last[0] - foe[0], last[1] - foe[1]) < Math.hypot(first[0] - foe[0], first[1] - foe[1]) - 6, 'không tiến lại gần địch');
});

test('có thương vong dần và không vượt số quân', () => {
  const out = M.enrichBattleMotion(still(), 14);
  for (const u of out.units) {
    const lost = u.keys.reduce((n, k) => n + (k.losses || 0), 0);
    assert.ok(lost <= u.count && lost <= Math.ceil(u.count * .3), `${u.id} mất ${lost}`);
  }
  assert.ok(out.units.some(u => u.keys.some(k => k.losses)));
});

test('cảnh yên (không ai bắn): đi tuần chậm, không đứng trơ, không có thương vong', () => {
  const out = M.enrichBattleMotion(still(false), 14);
  for (const u of out.units) {
    assert.ok(path1(u) >= 4, u.id);
    assert.ok(u.keys.every(k => !k.losses && k.do !== 'fire'));
  }
  assert.equal(said(scene(out)), '');
});

test('đơn vị đã tự có chuyển động đủ, hoặc có chỗ nấp/đứng trên cao: giữ nguyên', () => {
  const b = still();
  b.units[0].keys = [{ p: 0, at: [-25, 0], do: 'move' }, { p: 50, at: [-12, 0], do: 'hold' }, { p: 100, at: [-12, 0], do: 'fire', target: 'attackers' }];
  b.units[1].keys[0].cover = 'wall';
  const out = M.enrichBattleMotion(b, 14);
  assert.deepEqual(out.units[0].keys, b.units[0].keys);
  assert.deepEqual(out.units[1].keys, b.units[1].keys);
});

test('pháo (howitzer) và dữ liệu lạ không bị đụng; cảnh quá ngắn thì thôi', () => {
  const b = still(); b.units.push({ id: 'gun', side: 'a', kind: 'howitzer', count: 2, keys: [{ p: 0, at: [-30, 5], do: 'hold' }, { p: 100, at: [-30, 5], do: 'fire', target: 'attackers' }] });
  const out = M.enrichBattleMotion(b, 14);
  assert.deepEqual(out.units.find(u => u.id === 'gun').keys, b.units.find(u => u.id === 'gun').keys);
  assert.equal(M.enrichBattleMotion(b, 3), b);
  const weird = { units: [{ id: 'x', side: 'a', kind: 'infantry', count: 3, keys: [{ line: 1, at: [0, 0] }] }] };
  assert.equal(M.enrichBattleMotion(weird, 14), weird);
  assert.equal(M.enrichBattleMotion(null, 14), null);
});

test('kết quả cố định theo id đơn vị; hai đơn vị khác id không đi y hệt nhau', () => {
  const a = M.enrichBattleMotion(still(), 14), b = M.enrichBattleMotion(still(), 14);
  assert.deepEqual(a, b);
  const t = still(); t.units[0].id = 'garrison';
  assert.notDeepEqual(M.enrichBattleMotion(t, 14).units[0].keys.map(k => k.at), a.units[0].keys.map(k => k.at));
});

test('mọi cỡ cảnh và cự ly: kết quả luôn qua bộ soát luật', () => {
  for (const secs of [6, 10, 14, 20, 30, 45]) for (const gap of [12, 25, 60]) for (const fire of [true, false]) {
    const b = still(fire); b.seconds = secs; b.units[0].keys.forEach(k => { k.at = [-gap, 0]; }); b.units[1].keys.forEach(k => { k.at = [gap, 0]; });
    const out = M.enrichBattleMotion(b, secs);
    assert.equal(said(scene(out)), '', `secs=${secs} gap=${gap} fire=${fire}`);
  }
});
