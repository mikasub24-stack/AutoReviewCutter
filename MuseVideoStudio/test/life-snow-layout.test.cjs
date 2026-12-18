'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { compileNativeLayout } = require('../src/life-native-layout.js');
const { checkNativeScene } = require('../src/life-native-validate.js');

const stage = () => ({ version: 1, seed: 3, terrain: { size: [120, 120], mat: 'ground', features: [{ kind: 'ridge', center: [-19, 0], radius: [14, 70], height: 30 }] },
  materials: { ground: { finish: 'ground', color: '#7d6f52' }, rock: { finish: 'stone', color: '#8d8679' } },
  objects: [{ id: 'stone', kind: 'box', at: [0, 0, 0], size: [1, 1, 1], mat: 'rock' }],
  layout: { nodes: [{ id: 'snow_heights', kind: 'part', at: [0, 0, -45], part: { kind: 'mountain', size: [70, 28, 30], mat: 'rock' } }] },
  cameras: [{ p: 0, eye: [0, 4, 30], target: [0, 8, -30], fov: 45 }], blocking: {},
  light: { sky: '#c9c2b2', key: '#ffd9a8', fill: '#a8b4bd', sun: [-28, 18, -16], strength: 1.9, fog: 140 } });

test('Muse viết lệnh vẽ: hình con «mountain» bị từ chối, kèm cách dựng đúng (terrain.features, terrain.snow)', () => {
  assert.throws(() => compileNativeLayout(stage(), { strict: true }), /terrain\.features.*terrain\.snow/);
});
test('Live3D gặp núi tuyết chưa có cách dựng: dựng bằng địa hình, có tuyết, không chặn video', () => {
  const out = compileNativeLayout(stage());
  assert.equal(out.terrain.features.length, 2);
  assert.equal(out.terrain.features[1].kind, 'ridge');
  assert.ok(out.terrain.snow >= .6);
  assert.ok(!out.objects.some(o => o.id === 'snow_heights'));
});
test('terrain.snow ngoài 0–1 bị từ chối', () => {
  const s = compileNativeLayout(stage()); s.terrain.snow = 2;
  assert.throws(() => checkNativeScene(s, []), /terrain\.snow/);
});
test('trước khi vẽ: Muse viết lại núi tuyết thành địa hình thật (dãy núi, tuyết), lệnh gửi Live3D hợp lệ; lỗi bố cục khác thì báo ngay đúng cảnh', () => {
  const Pre = require('../src/life-native-preflight.cjs');
  const t = { scenes: [{ title: 'Road To Persepolis', nativeStage: stage() }], eras: [{ title: 'Road To Persepolis' }] };
  assert.deepEqual(Pre.nativeStageIssues(t), []);
  assert.deepEqual(Pre.nativeStageNotes(t), []);
  const ns = t.scenes[0].nativeStage;
  assert.ok(!(ns.layout?.nodes || []).some(n => n.id === 'snow_heights'));
  assert.equal(ns.terrain.features.length, 2);
  assert.ok(ns.terrain.snow >= .6);
  assert.doesNotThrow(() => compileNativeLayout(ns, { strict: true }));
  ns.layout = ns.layout || { nodes: [] };
  ns.layout.nodes.push({ id: 'gate', kind: 'part', near: { on: 'chua_co' }, part: { kind: 'box', size: [1, 1, 1], mat: 'rock' } });
  assert.match(Pre.nativeStageIssues(t)[0], /^Cảnh 1 \(«Road To Persepolis»\): .*chua_co/);
});
test('hình lạ không phải núi thì vẫn ghi vào nhật ký; núi được nút khác dựa vào thì giữ nguyên để Live3D dựng tạm', () => {
  const Pre = require('../src/life-native-preflight.cjs');
  const s = stage(); s.layout.nodes.push({ id: 'shrine', kind: 'part', at: [4, 0, 0], part: { kind: 'zigzag_thing', size: [1, 1, 1], mat: 'rock' } });
  const t = { scenes: [{ title: 'X', nativeStage: s }] };
  assert.match(Pre.nativeStageNotes(t)[0], /^Cảnh 1: .*shrine/);
  const s2 = stage(); s2.layout.nodes.push({ id: 'banner', kind: 'part', near: { on: 'snow_heights' }, part: { kind: 'box', size: [1, 1, 1], mat: 'rock' } });
  const t2 = { scenes: [{ title: 'X', nativeStage: s2 }] };
  Pre.enrichNativeStages(t2);
  assert.ok(t2.scenes[0].nativeStage.layout.nodes.some(n => n.id === 'snow_heights'));
});
