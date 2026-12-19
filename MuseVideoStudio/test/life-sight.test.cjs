'use strict';
// Khối đá, đồi nằm đúng chỗ lính đứng: lính chui vào vách, đạn ghim vào sườn (cảnh 45 truyện Hengyang).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
let S;
test.before(async () => { S = await import(path.join(WEB, 'native-sight.js')); });

const ns45 = () => ({
  terrain: { features: [{ kind: 'hill', center: [0, -18], radius: [14, 10], height: 9, yaw: 0 }, { kind: 'hill', center: [30, 30], radius: [6, 6], height: 8 }] },
  battle: { units: [
    { id: 'defenders', side: 'a', keys: [{ at: [0, -8], do: 'hold' }, { at: [0, -8], do: 'fire', target: 'attackers' }] },
    { id: 'attackers', side: 'b', keys: [{ at: [0, -24], do: 'advance' }, { at: [0, -16], do: 'fire' }] },
  ] },
});

test('đồi cao nằm đúng chỗ đánh nhau bị hạ thành gò, đồi xa chỗ đánh giữ nguyên, không sửa bản gốc', () => {
  const ns = ns45(), out = S.flattenFightHills(ns);
  assert.equal(out.terrain.features[0].height, S.FIGHT_HILL_MAX);
  assert.equal(out.terrain.features[1].height, 8);
  assert.equal(ns.terrain.features[0].height, 9, 'bản gốc không đổi');
  const far = ns45(); far.battle.units.forEach(u => u.keys.forEach(k => { k.at = [k.at[0] + 40, k.at[1]]; }));
  assert.equal(S.flattenFightHills(far), far, 'không có lính trong vòng đồi thì trả về y nguyên');
  const empty = {}; assert.equal(S.flattenFightHills(empty), empty);
});

function fakeSolid(id, x0, x1, z0, z1, h) {
  const o = { name: id, position: { x: 0, z: 0 }, parent: null };
  return { id, box: { min: { x: x0, y: 0, z: z0 }, max: { x: x1, y: h, z: z1 } }, meshes: [{ name: 'm', parent: o }], o };
}

test('khối đá 24x16x10 đặt giữa chỗ đánh nhau bị dời ra sau bên tiến công, hết đè lên lính', () => {
  const sd = fakeSolid('southern_hills', -12, 12, -26, -10, 10);
  const moved = S.moveBlockersOffFight({ solids: [sd] }, ns45());
  assert.equal(moved.length, 1);
  assert.equal(moved[0].dx, 0);
  assert.ok(moved[0].dz < -10, 'dời về phía sau bên b (z âm)');
  assert.ok(sd.box.max.z < -24.5, 'mép gần của khối nằm sau lính ở z=-24');
  assert.equal(sd.o.position.z, moved[0].dz);
});

test('tường thấp, vật nhỏ, khối không đè lên lính, mốc cố ý đứng trên cao đều không bị dời', () => {
  const wall = fakeSolid('wall', -10, 10, -9.5, -8.5, 2.5), small = fakeSolid('crate', -1, 1, -9, -7, 1), tall = fakeSolid('tower', -3, 3, -3, 3, 12);
  const clear = fakeSolid('far', 15, 30, 20, 40, 10);
  assert.deepEqual(S.moveBlockersOffFight({ solids: [wall, small, clear] }, ns45()), []);
  const on = ns45(); on.battle.units[1].keys.forEach(k => { k.high = 8; });
  const blk = fakeSolid('keep', -12, 12, -26, -10, 10);
  assert.deepEqual(S.moveBlockersOffFight({ solids: [blk] }, on), [], 'lính đứng trên khối theo kịch bản thì giữ nguyên');
  assert.deepEqual(S.moveBlockersOffFight({ solids: [tall] }, ns45()), [], 'khối cao nhưng không có lính trong vòng');
});

test('đạn không xuyên đồi: tia từ nòng súng tới mục tiêu sau gò bị chặn, bắn trên đất bằng thì không', () => {
  const hill = (x, z) => 9 * Math.max(0, 1 - Math.hypot(x / 14, (z + 18) / 10));
  const gun = { x: 0, y: 1.35, z: -6 }, behind = { x: 0, y: 1, z: -30 };
  assert.ok(S.blockedByGround(hill, gun, behind), 'đồi 9 m chắn giữa');
  assert.ok(!S.blockedByGround(() => 0, gun, behind), 'đất bằng không chắn');
  assert.ok(!S.blockedByGround((x, z) => z * -.1, { x: 0, y: 1.35, z: 0 }, { x: 0, y: 2.1, z: -10 }), 'bắn lên dốc thoải vào người đứng trên dốc vẫn thấy nhau');
});

test('story.js và native-battle.js thật sự dùng native-sight', () => {
  const story = fs.readFileSync(path.join(WEB, 'story.js'), 'utf8'), battle = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8');
  assert.match(story, /import \{ flattenFightHills, moveBlockersOffFight \} from '\.\/native-sight\.js'/);
  assert.match(story, /flattenFightHills\(sc\.nativeStage\)/);
  assert.match(story, /moveBlockersOffFight\(this\.env, native\)/);
  assert.match(battle, /import \{ blockedByGround \} from '\.\/native-sight\.js'/);
  assert.match(battle, /if \(blockedByGround\(H, mp, aimP\)\) fx\.emit\('rifle'/);
  const src = fs.readFileSync(path.join(WEB, 'native-sight.js'), 'utf8');
  assert.doesNotMatch(src, /from 'three'/, 'module thuần, chạy được không cần THREE');
});
