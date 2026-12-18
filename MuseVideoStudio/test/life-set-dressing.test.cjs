'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { compileNativeLayout } = require('../src/life-native-layout.js');
const { checkNativeScene } = require('../src/life-native-validate.js');
const { dressScenes } = require('../src/life-set-dressing.cjs');

const mats = { ground: { finish: 'ground', color: '#6f6250' }, stone: { finish: 'stone', color: '#8a8378' }, floor_stone: { finish: 'stone', color: '#7d766b' }, joint: { finish: 'ground', color: '#5d5346' }, wood: { finish: 'wood', color: '#7a5a3a' } };
const light = { sky: '#c9c2b2', key: '#ffd9a8', fill: '#a8b4bd', sun: [-28, 18, -16], strength: 1.9, fog: 140 };
const hall = () => ({ version: 1, seed: 4, terrain: { size: [30, 34], height: 0, relief: 0, mat: 'ground' }, materials: { ...mats }, light, cameras: [{ p: 0, eye: [0, 9, 18], target: [0, 1, 0], fov: 45 }], blocking: {},
  layout: { nodes: [{ id: 'room_wall', kind: 'wall', at: [0, 0, -8], size: [16, 5, 1], mat: 'stone', openings: [] },
    { id: 'stone_floor', kind: 'part', at: [0, .03, 0], part: { kind: 'paving', size: [14, .12, 16], tile: [.6, .9], joint: .008, jointMat: 'joint', mat: 'floor_stone', pattern: 'staggered', wear: .3 } }] } });

test('kho báu chỉ có tường và sàn: Muse bày thêm cột đá, rương, chum, vàng; lệnh vẽ vẫn hợp lệ', () => {
  const t = { scenes: [{ title: 'Treasury Taken', narration: 'The royal treasury fell into his hands.', nativeStage: hall() }] };
  const said = dressScenes(t);
  assert.equal(said.length, 1);
  const ids = t.scenes[0].nativeStage.layout.nodes.map(n => n.id);
  for (const k of ['set_colonnade_shaft', 'set_chests', 'set_jar0', 'set_gold_heap0']) assert.ok(ids.includes(k), k);
  assert.doesNotThrow(() => checkNativeScene(compileNativeLayout(t.scenes[0].nativeStage, { strict: true }), []));
});
test('không bày đồ lên chỗ lính đứng; cảnh không nói tới kho báu thì giữ nguyên', () => {
  const s = hall(); s.battle = { units: [{ id: 'guard', side: 'a', kind: 'infantry', count: 12, formation: 'line', spacing: 1.2, keys: [{ at: [-1, -3], do: 'hold', p: 0 }] }, { id: 'foe', side: 'b', kind: 'infantry', count: 4, keys: [{ at: [0, 6], do: 'hold', p: 0 }] }] };
  const t = { scenes: [{ narration: 'The treasury was taken.', nativeStage: s }, { narration: 'They marched on.', nativeStage: hall() }] };
  dressScenes(t);
  const out = compileNativeLayout(t.scenes[0].nativeStage, { quiet: true }).objects.filter(o => /^set_(chests|jar|gold)/.test(o.id));
  for (const o of out) assert.ok(!(Math.abs(o.at[2] + 3) < .9 && Math.abs(o.at[0] + 1) < 7.5), o.id + ' đè lên hàng lính');
  assert.equal(t.scenes[1].nativeStage.layout.nodes.length, 2);
});
test('tường đá cao có cổng vòm: xây bằng đá khối đẽo, có răng cưa trên đỉnh, không phải tấm hộp', () => {
  const s = hall(); s.layout.nodes = [{ id: 'city_wall', kind: 'wall', at: [0, 0, -10], size: [18, 5, 1.4], mat: 'stone', openings: [{ id: 'gate', kind: 'arch', x: 0, bottom: 0, width: 3, height: 4 }] }];
  const o = compileNativeLayout(s, { strict: true });
  assert.ok(o.objects.filter(x => x.kind === 'beam' && x.style === 'ashlar').length >= 2);
  assert.ok(o.objects.some(x => /merlon/.test(x.id)));
  assert.ok(!o.objects.some(x => x.kind === 'box' && /pier/.test(x.id)));
  assert.doesNotThrow(() => checkNativeScene(o, []));
});
