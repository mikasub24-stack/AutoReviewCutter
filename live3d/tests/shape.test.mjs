// node --test live3d/tests/shape.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../vendor/three.module.js';
import { reviewShape, normalizeShape, checkShape, checkJoins, worldBoxes } from '../shape-spec.js';
import { makeShapeKit } from '../shape.js';

// Đèn lồng: bát gốm rỗng, bốn thanh đồng cong, vòng treo kín (bài Tâm nêu)
export const LANTERN = {
  name: 'Đèn treo bát gốm', about: 'đèn dầu treo, bát gốm men, khung đồng',
  parts: [
    { id: 'bat', name: 'bát gốm', kind: 'sphere', r: .16, cut: .5, wall: .012, mat: 'glaze', pos: [0, .16, 0] },
    { id: 'thanh', name: 'thanh đồng cong', kind: 'tube', r: .007, path: [[.15, .17, 0], [.17, .3, 0], [.08, .45, 0], [0, .5, 0]], mat: 'bronze', repeat: { n: 4, mode: 'ring', radius: 0 } },
    { id: 'vong', name: 'vòng treo', kind: 'torus', R: .035, r: .006, mat: 'bronze', pos: [0, .535, 0] },
  ],
  expect: [
    { part: 'bát', hollow: true, mat: 'glaze' },
    { part: 'thanh', count: 4, curved: true, mat: 'bronze' },
    { part: 'vòng', closed: true },
  ],
};

test('bản vẽ đúng thì qua soát, dựng ra đủ bộ phận có hình', () => {
  const r = reviewShape(LANTERN);
  assert.deepEqual(r.problems, []);
  const kit = makeShapeKit(THREE), g = kit.buildShape(LANTERN);
  assert.deepEqual(kit.auditBuilt(g), []);
  assert.equal(g.getObjectByName('thanh').children.length, 4);   // bốn thanh, không phải một
  const b = new THREE.Box3().setFromObject(g), s = b.getSize(new THREE.Vector3());
  assert.ok(s.y > .5 && s.y < .6, 'cao khoảng 0,55 m: ' + s.y);
});

test('bát đặc thay cho bát rỗng thì bị bắt lỗi đúng chỗ', () => {
  const bad = structuredClone(LANTERN); bad.parts[0].wall = 0;
  const r = reviewShape(bad);
  assert.equal(r.ok, false);
  assert.match(r.problems.join('\n'), /«bát gốm» phải rỗng/);
});

test('thiếu thanh, thanh thẳng, vòng hở đều bị báo', () => {
  const bad = structuredClone(LANTERN); bad.parts[1].repeat.n = 3; bad.parts[2].arc = 300;
  const p = reviewShape(bad).problems.join('\n');
  assert.match(p, /«thanh» cần 4, bản vẽ có 3/);
  assert.match(p, /«vòng treo» phải là vòng kín/);
  const straight = structuredClone(LANTERN); Object.assign(straight.parts[1], { kind: 'cylinder', h: .3 }); delete straight.parts[1].path;
  assert.match(reviewShape(straight).problems.join('\n'), /phải cong/);
});

test('bộ phận lơ lửng không nối vào đâu thì báo khe hở', () => {
  const bad = structuredClone(LANTERN); bad.parts[2].pos = [0, 1.2, 0];
  assert.match(checkJoins(normalizeShape(bad).spec).join('\n'), /«vòng treo» không nối vào bộ phận nào \(hở 0\.6/);
});

test('số đo sai đơn vị, kiểu lạ, vật liệu lạ đều báo, không tự thay mẫu', () => {
  const p = reviewShape({ name: 'x', parts: [{ id: 'a', kind: 'blob', r: 1 }, { id: 'b', kind: 'box', w: 2000, h: 1, d: 1 }, { id: 'c', kind: 'sphere', r: .2, mat: 'vibranium' }] }).problems.join('\n');
  assert.match(p, /kiểu «blob» không có/);
  assert.match(p, /«b» \(khối bo cạnh\): thiếu hoặc sai số đo «w»/);
  assert.match(p, /vật liệu «vibranium» không có/);
});

test('xuồng gỗ mũi cong, lòng rỗng, hai ghế ngang (mô tả mới, dựng từ bộ phận)', () => {
  const half = [[0, -1.6], [.42, -1.2], [.5, 0], [.42, 1.2], [0, 1.6]];
  const boat = { name: 'xuồng gỗ', parts: [
    { id: 'than', name: 'thân xuồng', kind: 'lathe', profile: [[.02, -.16], [.3, -.12], [.42, .05], [.44, .16]], wall: .03, scl: [1, 1, 4.2], mat: 'wood', pos: [0, .16, 0] },
    { id: 'mui', name: 'mũi cong', kind: 'tube', r: .03, path: [[0, .3, 1.75], [0, .42, 1.95], [0, .55, 2.0]], taper: .6, mat: 'wood' },
    { id: 'ghe', name: 'ghế ngang', kind: 'box', w: .8, h: .04, d: .22, mat: 'wood', pos: [0, .24, -.6], repeat: { n: 2, mode: 'line', step: [0, 0, 1.2] } },
  ], expect: [{ part: 'thân', hollow: true }, { part: 'mũi', curved: true }, { part: 'ghế', count: 2 }] };
  void half;
  const r = reviewShape(boat); assert.deepEqual(r.problems, []);
  const kit = makeShapeKit(THREE), g = kit.buildShape(boat); assert.deepEqual(kit.auditBuilt(g), []);
  const s = new THREE.Box3().setFromObject(g).getSize(new THREE.Vector3());
  assert.ok(s.z > 3 && s.z < 4.6, 'dài ' + s.z);
  // dọn ghế đi thì soát báo thiếu
  const no = structuredClone(boat); no.parts.pop(); assert.match(reviewShape(no).problems.join('\n'), /Thiếu «ghế»/);
});

test('hộp bao tính bằng số đo khớp hộp bao dựng thật (để Muse soát chỗ nối không cần three.js)', () => {
  const spec = normalizeShape(LANTERN).spec, kit = makeShapeKit(THREE), g = kit.buildShape(spec);
  const ana = worldBoxes(spec).filter(b => b.id === 'vong')[0], real = new THREE.Box3().setFromObject(g.getObjectByName('vong'));
  assert.ok(Math.abs(ana.max[1] - real.max.y) < .01 && Math.abs(ana.min[0] - real.min.x) < .01);
  assert.deepEqual(checkShape(spec), []);
});
