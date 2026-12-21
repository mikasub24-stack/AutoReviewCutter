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

// Lỗi thật (Binh Ba, cảnh 1): «Dựng cảnh 3D: đối tượng 1.architecture» ba lần liền, cả truyện dừng.
const { repairArchitecture, fixArchitecture } = require('../src/life-layout-repair.cjs');
const house = arch => ({ id: 'house1', kind: 'part', at: [0, 0, 0], part: { kind: 'shelter', style: 'house', size: [6, 4, 5], mat: 'stone', ...(arch === undefined ? {} : { architecture: arch }) } });
const GOOD = { country: 'Vietnam', region: 'Phuoc Tuy province', period: '1969', wall: 'plaster', entry: 'postDoor', porch: true, pitch: .4 };
const compileOk = st => checkNativeScene(compileNativeLayout(structuredClone(st), { strict: true }), []);

test('architecture có khóa lạ, kiểu cửa / vách ngoài danh sách, pitch sai: trả lại đúng như nhật ký; sau khi Muse chỉnh thì dựng được', () => {
  const cases = {
    'khóa lạ': { ...GOOD, roof: 'tile', floors: 2 },
    'vách / cửa tự đặt tên': { ...GOOD, wall: 'bamboo wattle', entry: 'wooden shutters' },
    'pitch ghi phần trăm': { ...GOOD, pitch: 45 },
    'porch dạng chữ': { ...GOOD, porch: 'yes' },
    'thừa chữ dài': { ...GOOD, region: 'Phuoc Tuy province, Ba Ria, near the Binh Ba rubber plantation road junction' },
  };
  for (const [name, arch] of Object.entries(cases)) {
    const bad = stage([ground, house(arch)]);
    assert.throws(() => compileOk(bad), /architecture/, name + ': bộ soát không báo');
    const notes = repairArchitecture(bad);
    assert.equal(notes.length, 1, name);
    assert.doesNotThrow(() => compileOk(bad), name + ': vẫn không dựng được sau khi chỉnh');
    const q = bad.layout.nodes[1].part.architecture;
    assert.deepEqual(Object.keys(q).sort(), ['country', 'entry', 'period', 'pitch', 'porch', 'region', 'wall']);
  }
  const w = stage([ground, house({ ...GOOD, wall: 'bamboo wattle' })]); repairArchitecture(w);
  assert.equal(w.layout.nodes[1].part.architecture.wall, 'woven');
  const p = stage([ground, house({ ...GOOD, pitch: 45 })]); repairArchitecture(p);
  assert.equal(p.layout.nodes[1].part.architecture.pitch, .45);
});

test('architecture gắn cho lều / võng, không phải object, hoặc thiếu nước / vùng / thời kỳ: bỏ hẳn (trường tùy chọn), không bịa địa danh', () => {
  const tent = stage([ground, { ...house(GOOD), part: { ...house(GOOD).part, style: 'tent' } }]);
  assert.throws(() => compileOk(tent), /architecture/);
  repairArchitecture(tent); assert.ok(!('architecture' in tent.layout.nodes[1].part)); assert.doesNotThrow(() => compileOk(tent));
  for (const arch of ['Vietnam 1969', ['x'], null, { ...GOOD, country: '' }, { wall: 'plaster' }]) {
    const st = stage([ground, house(arch)]); repairArchitecture(st);
    assert.ok(!('architecture' in st.layout.nodes[1].part), JSON.stringify(arch)); assert.doesNotThrow(() => compileOk(st));
  }
});

test('architecture đúng chuẩn không bị đụng; nhà sàn pitch ≥ 0,54 được hạ xuống; objects trực tiếp cũng được sửa; node kind:"shelter" bọc rồi mới sửa', () => {
  const ok = stage([ground, house(GOOD)]); const before = JSON.stringify(ok);
  assert.deepEqual(repairArchitecture(ok), []); assert.equal(JSON.stringify(ok), before);
  const stilt = stage([ground, { ...house(GOOD), part: { ...house(GOOD).part, style: 'stiltHouse', architecture: { ...GOOD, pitch: .6 } } }]);
  assert.throws(() => compileOk(stilt), /pitch/); repairArchitecture(stilt); assert.ok(stilt.layout.nodes[1].part.architecture.pitch <= .53); assert.doesNotThrow(() => compileOk(stilt));
  const direct = { objects: [{ id: 'h', kind: 'shelter', style: 'house', size: [6, 4, 5], architecture: { ...GOOD, roof: 'x' } }] };
  assert.equal(repairArchitecture(direct).length, 1); assert.ok(!('roof' in direct.objects[0].architecture));
  const wrapped = stage([ground, { id: 'h2', kind: 'shelter', at: [0, 0, 0], style: 'house', size: [6, 4, 5], mat: 'stone', architecture: { ...GOOD, floors: 2 } }]);
  repairLayoutKinds(wrapped); repairArchitecture(wrapped); assert.doesNotThrow(() => compileOk(wrapped));
  assert.equal(fixArchitecture({ kind: 'box' }), '');
});
