// Soát cảnh dựng mới trước khi gửi Live3D: lỗi dữ liệu báo đúng cảnh, đúng chỗ thiếu, không thử lại (lỗi Tâm gặp ở truyện Ariobarzanes).
const test = require('node:test');
const assert = require('node:assert/strict');
const Pre = require('../src/life-native-preflight.cjs');
const { invalidSceneLine } = require('../src/life-blender.cjs');
const { checkNativeScene } = require('../src/life-native-validate.js');

const unit = (id, side, kind = 'infantry') => ({ id, side, kind, count: 6, keys: [{ p: 0, at: [0, side === 'a' ? 0 : 40], do: 'hold' }] });
const tl = (over = {}) => ({ era: 'ancient', sides: [{ id: 'persia' }, { id: 'macedon' }], eras: [{ title: 'Cổng Ba Tư' }],
  scenes: [{ title: 'Cổng Ba Tư', nativeStage: { period: { year: -330, regions: ['Ba Tư'], items: [] }, battle: { units: [unit('ba_tu', 'a'), unit('macedon', 'b')], events: [] } } }], ...over });

test('đủ hai phe, bộ binh, có năm: qua', () => {
  assert.deepEqual(Pre.nativeStageIssues(tl()), []);
  assert.doesNotThrow(() => Pre.assertNativeStages(tl()));
});

test('thiếu phe trong tl.sides: báo đúng cảnh, đúng số phe, lỗi dừng hẳn không thử lại', () => {
  let err; try { Pre.assertNativeStages(tl({ sides: [] })); } catch (e) { err = e; }
  assert.equal(err.code, 'LIVE3D_INVALID_SCENE');
  assert.match(err.message, /^Live3D không thể nạp cảnh: Cảnh 1 \(«Cổng Ba Tư»\): trận đánh cần đủ hai phe nhưng truyện chỉ có 0 phe \(thời kỳ ancient\)/);
});

test('đơn vị chỉ một phe, xe tăng hay pháo kích ở thời cổ, thiếu năm: đều bị nêu tên', () => {
  const t = tl(); t.scenes[0].nativeStage.battle.units = [unit('ba_tu', 'a'), unit('xe', 'a', 'tank')];
  t.scenes[0].nativeStage.battle.events = [{ kind: 'shell', p: 10, at: [0, 0] }]; delete t.scenes[0].nativeStage.period;
  const msg = Pre.nativeStageIssues(t).join(' ');
  assert.match(msg, /chỉ có đơn vị phe a/); assert.match(msg, /không có «tank» \(đơn vị xe\)/); assert.match(msg, /sự kiện «shell»/); assert.match(msg, /thiếu năm/);
});

test('Live3D báo «cần hai phe … chỉ có 0 phe» và «chưa hỗ trợ … thời trước thuốc súng» thì Muse coi là lỗi dữ liệu cảnh', () => {
  assert.ok(invalidSceneLine('[page] Uncaught Error: Cảnh 1: trận đánh cần hai phe trong tl.sides nhưng chỉ có 0 phe (thời kỳ ancient). Muse phải gửi hai phe (mã nước hoặc dân tộc) cho truyện có trận đánh.'));
  assert.ok(invalidSceneLine('Live3D lỗi: Cảnh 3: chưa hỗ trợ «tank» (đơn vị xe) ở thời trước thuốc súng; chỉ dùng bộ binh.'));
});

test('lỗi cảnh có tên cảnh trong ngoặc và lỗi «chưa có mẫu» cũng là lỗi dữ liệu cảnh (báo ngay, không chờ)', () => {
  assert.ok(invalidSceneLine('[page] Uncaught Error: Cảnh 2 («Cổng Ba Tư»): Dựng cảnh 3D: battle.phalanx: tiến công từ p=40 nhưng không lại gần ba_tu'));
  assert.ok(invalidSceneLine('Live3D lỗi: cảnh dừng giữa chừng khi nạp: Uncaught Error: Cảnh 4: chưa có mẫu tank của phe vn cho thời kỳ này; không tự chọn mẫu khác.'));
  assert.equal(invalidSceneLine('[page] Uncaught TypeError: Cannot read properties of undefined'), null);
});

test('năm trước Công nguyên (số âm) hợp lệ cho cảnh dựng mới; năm 0 thì không', () => {
  const st = y => ({ version: 1, seed: 1, terrain: { size: [60, 60], height: 0, mat: 'g' }, materials: { g: { finish: 'ground', color: '#7d6f52' }, l: { finish: 'leaf', color: '#6a6e3a' } }, objects: [{ id: 'co', kind: 'groundcover', mat: 'l', at: [0, 0, 6], area: [40, 20], height: [0.15, 0.5], count: 400, growth: 'wild' }], cameras: [{ p: 0, eye: [0, 2, -8], target: [0, 1, 0], fov: 50 }], light: { sky: '#c9c2b2', key: '#ffd9a8', fill: '#a8b4bd', sun: [-28, 18, -16], strength: 1.9 }, period: { year: y, regions: ['Ba Tư'], items: [] } });
  assert.doesNotThrow(() => checkNativeScene(st(-330), []));
  assert.throws(() => checkNativeScene(st(0), []), /năm cụ thể/);
});
