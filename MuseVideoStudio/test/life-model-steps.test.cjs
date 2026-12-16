const test = require('node:test');
const assert = require('node:assert/strict');
const Drawing = require('../src/life-drawing-brief.cjs');
const plan = require('../src/life-plan.js');
const { compileNativeLayout } = require('../src/life-native-layout.js');
const { checkNativeScene } = require('../src/life-native-validate.js');

// Vật không có công cụ sẵn: Muse phải bóc tách bộ phận + thao tác dựng, rồi gửi chuỗi bước; Live3D chạy và chỉ đúng bước sai.
const config = plan.options({ topic: 'Hòm đạn gỗ có quai sắt hai bên đặt dưới hầm', nativeStage: true, mode: 'story' });
const outline = { scenes: [{ title: 'Hòm đạn dưới hầm', summary: 'Một hòm đạn gỗ có nắp lõm, quai sắt hai bên và khe tay ở mặt trước.', place: 'bunker', tod: 'day' }] };
const feature = { id: 'hom', source: 'hòm đạn gỗ có nắp lõm', detail: 'hòm gỗ chữ nhật, nắp lõm, quai sắt tròn hai hông, khe tay khoét ở mặt trước', form: 'model', visualRole: 'hero',
  build: { parts: ['thân hòm', 'quai sắt'], ops: ['inset', 'extrude', 'bevel', 'mirror', 'boolean'] } };
const brief = { briefs: [{ n: 1, notes: 'Hòm đặt giữa khung, nhìn chéo thấy nắp, một hông và mặt trước.', features: [feature] }] };

const steps = [
  { op: 'base', id: 'than', shape: 'box', size: [0.78, 0.32, 0.45], mat: 'go' },
  { op: 'bevel', part: 'than', width: 0.008 },
  { op: 'select', id: 'nap', part: 'than', faces: 'top' },
  { op: 'inset', sel: 'nap', amount: 0.035 },
  { op: 'extrude', sel: 'nap', distance: -0.012 },
  { op: 'base', id: 'quai', shape: 'torus', R: 0.075, r: 0.012, mat: 'sat' },
  { op: 'rotate', part: 'quai', axis: 'z', deg: 90 },
  { op: 'join', part: 'quai', to: 'than', from: 'bottom', at: 'top', offset: [-0.39, -0.26, 0] },
  { op: 'mirror', part: 'quai', axis: 'x' },
  { op: 'base', id: 'khe', shape: 'box', size: [0.18, 0.05, 0.1], mat: 'go' },
  { op: 'move', part: 'khe', by: [0, 0.19, 0.225] },
  { op: 'boolean', a: 'than', b: 'khe', mode: 'subtract' },
];
const stage = (st) => ({
  version: 1, seed: 7, terrain: { size: [20, 20], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#5b4a36' }, go: { finish: 'wood', color: '#7a4a2c' }, sat: { finish: 'metal', color: '#3b3a36' } },
  objects: [{ id: 'hom', kind: 'model', mat: 'go', at: [0, 0, 0], steps: st }],
  light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  cameras: [{ p: 0, eye: [1.2, 0.9, 1.4], target: [0, 0.15, 0], fov: 40 }], blocking: {},
});

test('bản bóc tách nhận form model kèm bộ phận và thao tác dựng', () => {
  const out = Drawing.check(brief, config, outline, [1]);
  const f = [...out.values()][0].features[0];
  assert.deepEqual(f.build.ops, ['inset', 'extrude', 'bevel', 'mirror', 'boolean']);
});

test('model thiếu build bị trả lại, thao tác lạ bị trả lại', () => {
  const bad = (b) => ({ briefs: [{ ...brief.briefs[0], features: [{ ...feature, build: b }] }] });
  assert.throws(() => Drawing.check(bad(undefined), config, outline, [1]), /build/);
  assert.throws(() => Drawing.check(bad({ parts: ['thân'], ops: ['explode'] }), config, outline, [1]), /build/);
});

test('Live3D chạy đủ chuỗi bước: cảnh hợp lệ', () => {
  assert.doesNotThrow(() => checkNativeScene(stage(steps), []));
});

test('Live3D chỉ đúng bước sai: chọn mặt không khai báo, vật liệu thiếu, bộ phận rời', () => {
  const noSel = steps.filter(s => s.id !== 'nap');
  assert.throws(() => checkNativeScene(stage(noSel), []), /Bước 3 \(inset\).*nap/);
  const noMat = steps.map(s => s.id === 'quai' ? { ...s, mat: 'dong' } : s);
  assert.throws(() => checkNativeScene(stage(noMat), []), /Bước 6 \(base\).*dong/);
  const loose = steps.filter(s => s.op !== 'join');
  assert.throws(() => checkNativeScene(stage(loose), []), /quai.*join/);
});

test('đối chiếu: chuỗi bước thiếu thao tác bản bóc tách cần thì báo rõ bước nào', () => {
  const briefs = Drawing.check(brief, config, outline, [1]), b = [...briefs.values()][0];
  const ok = Drawing.verify({ nativeStage: stage(steps), drawingLinks: { hom: ['hom'] } }, b);
  assert.deepEqual(ok, []);
  const noHole = steps.filter(s => s.op !== 'boolean' && s.id !== 'khe' && s.part !== 'khe');
  const errs = Drawing.verify({ nativeStage: stage(noHole), drawingLinks: { hom: ['hom'] } }, b);
  assert.ok(errs.some(e => /thiếu bước «boolean»/.test(e)), errs.join(' | '));
});
