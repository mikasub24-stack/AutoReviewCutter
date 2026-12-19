'use strict';
// Lỗi thật (Constantinople, cảnh 53 và 54): AI ghi kind:"shelter" ngay ở node bố cục nên báo «chưa có cách dựng shelter», và vật tự vẽ (cống nước đổ, icon) không phải loại model.
const test = require('node:test');
const assert = require('node:assert/strict');
const { repairLayoutKinds } = require('../src/life-layout-repair.cjs');
const { compileNativeLayout } = require('../src/life-native-layout.js');
const { checkNativeScene } = require('../src/life-native-validate.js');
const Drawing = require('../src/life-drawing-brief.cjs');

const stage = nodes => ({
  version: 1, seed: 5, terrain: { size: [80, 80], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#6b5b45' }, stone: { finish: 'stone', color: '#8a8478' } },
  objects: [], light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  layout: { nodes }, cameras: [{ p: 0, eye: [0, 8, 22], target: [0, 1, 0], fov: 45 }], blocking: {},
});
const ground = { id: 'ground1', kind: 'part', at: [0, 0, 0], part: { kind: 'box', size: [20, .2, 20], mat: 'dat' } };

test('node bố cục ghi kind:"shelter" bị trả lại đúng như nhật ký; sau khi bọc vào node part thì dựng được', () => {
  const bad = stage([ground, { id: 'broken_aqueduct', kind: 'shelter', at: [4, 0, 2], yaw: .3, size: [6, 5, 2], mat: 'stone' }]);
  assert.throws(() => compileNativeLayout(structuredClone(bad), { strict: true }), /chưa có cách dựng «shelter»/);
  const notes = repairLayoutKinds(bad);
  assert.equal(notes.length, 1);
  const n = bad.layout.nodes[1];
  assert.equal(n.kind, 'part'); assert.deepEqual(n.at, [4, 0, 2]); assert.equal(n.yaw, .3);
  assert.equal(n.part.kind, 'shelter'); assert.deepEqual(n.part.size, [6, 5, 2]); assert.equal(n.part.mat, 'stone');
  assert.ok(!('at' in n.part) && !('id' in n.part));
  assert.doesNotThrow(() => compileNativeLayout(bad, { strict: true }));
});

test('node đúng chuẩn, node wall/roof/row và node đã có part không bị đụng; loại lạ vẫn để bộ soát báo', () => {
  const good = stage([ground, { id: 'w', kind: 'wall', at: [0, 0, 3], to: [5, 0, 3], height: 3, thick: .4, mat: 'stone' }, { id: 'x', kind: 'zigzag', at: [1, 0, 1] }]);
  const before = JSON.stringify(good);
  assert.deepEqual(repairLayoutKinds(good), []);
  assert.equal(JSON.stringify(good), before);
  assert.deepEqual(repairLayoutKinds({}), []); assert.deepEqual(repairLayoutKinds(null), []);
});

test('vật tự vẽ (form model) mà cảnh dựng bằng hình khác: lời báo nói rõ phải là part kind model, kèm bộ phận và thao tác cần có', () => {
  const brief = { features: [{ id: 'broken_aqueduct', source: 'cống nước đổ', detail: 'ba vòm đá, một vòm sập', form: 'model', build: { parts: ['trụ đá', 'vòm', 'mảnh sập'], ops: ['extrude', 'boolean', 'array'] } }] };
  const scene = { nativeStage: { layout: { nodes: [{ id: 'broken_aqueduct', kind: 'part', at: [0, 0, 0], part: { kind: 'shelter', size: [6, 5, 2], mat: 'stone' } }] } }, drawingLinks: { broken_aqueduct: ['broken_aqueduct'] } };
  const msgs = Drawing.verify(scene, brief);
  const m = msgs.find(x => x.startsWith('broken_aqueduct'));
  assert.ok(m, msgs.join(' | '));
  assert.match(m, /part:\{kind:"model"/); assert.match(m, /«shelter»/); assert.match(m, /trụ đá, vòm, mảnh sập/); assert.match(m, /extrude, boolean, array/);
});

test('công thức giữ thành không còn mặc định «mười ngày»: N theo số ngày thật, tên công thức trung tính', () => {
  const plan = require('../src/life-plan.js'), r = plan.recipeOf('wb_siege');
  assert.ok(!/mười ngày/i.test(r.label), r.label);
  assert.match(r.direction, /số ngày THẬT/); assert.match(r.direction, /không mặc định mười/);
});
