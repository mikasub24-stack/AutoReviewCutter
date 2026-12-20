// Chiến trường: lính còn sống không giẫm xuyên người đã ngã (live3d-overlay/web/native-crowd.js) và native-battle.js thật sự dùng nó.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
const load = () => import(pathToFileURL(path.join(WEB, 'native-crowd.js')).href);

// Đi từ (x,z) tới đích bằng bước 1,4 m/s ở 15 khung/giây giống Live3D; trả về vết đi.
function walk(C, crowd, from, to, { salt = 0, secs = 40, speed = 1.4, dt = 1 / 15, ghostOk = false } = {}) {
  let [x, z] = from; const trail = [[x, z]], st = {};
  const [tx, tz] = crowd.clearTarget(to[0], to[1], salt);
  for (let i = 0; i < secs / dt; i++) {
    const dx = tx - x, dz = tz - z, d = Math.hypot(dx, dz);
    if (d < .05) break;
    [x, z] = crowd.move(x, z, dx, dz, d, Math.min(d, speed * dt), salt, st, i * dt, speed);
    trail.push([x, z]);
  }
  return { trail, end: [x, z], target: [tx, tz], ghosted: !!st._ghost };
}
const minDist = (trail, bodies) => Math.min(...trail.flatMap(([x, z]) => bodies.map(b => Math.hypot(x - b[0], z - b[1]))));

test('lính đi thẳng qua một xác: đi vòng, không bao giờ vào vùng cấm, vẫn tới đích', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin();
  crowd.addDead(10, 0, {});
  const r = walk(C, crowd, [0, .3], [20, .3], { salt: 3 });
  assert.ok(minDist(r.trail, [[10, 0]]) >= C.BODY_R - 1e-3, 'bước chân vào vùng cấm: ' + minDist(r.trail, [[10, 0]]));
  assert.ok(Math.hypot(r.end[0] - 20, r.end[1] - .3) < .1, 'không tới đích: ' + r.end);
});

test('xác nằm đúng giữa đường (không lệch bên nào): hai bên chọn lách khác nhau nhưng đều qua được', async () => {
  const C = await load();
  for (const salt of [0, 1, 2, 3]) {
    const crowd = new C.Crowd(); crowd.begin(); crowd.addDead(10, 0, {});
    const r = walk(C, crowd, [0, 0], [20, 0], { salt });
    assert.ok(minDist(r.trail, [[10, 0]]) >= C.BODY_R - 1e-3, 'salt ' + salt);
    assert.ok(Math.hypot(r.end[0] - 20, r.end[1]) < .1, 'kẹt ở ' + r.end + ' salt ' + salt);
  }
});

test('hàng xác dày: đi qua cả bãi, gần như không ai bước lên xác, không ai kẹt lại', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin();
  const bodies = [];
  for (let i = 0; i < 14; i++) { const b = [4 + (i % 7) * 2.6, ((i * 37) % 9) - 4]; bodies.push(b); crowd.addDead(b[0], b[1], {}); }
  let bad = 0, stuck = 0, ghosted = 0;
  for (let k = 0; k < 24; k++) {
    const r = walk(C, crowd, [0, k - 12], [26, 11 - k], { salt: k, secs: 60 });
    if (r.ghosted) ghosted++; else if (minDist(r.trail, bodies) < C.BODY_R - 1e-3) bad++;
    if (Math.hypot(r.end[0] - r.target[0], r.end[1] - r.target[1]) > .3) stuck++;
  }
  assert.equal(bad, 0, bad + ' người đã bước lên xác mà không phải do bị kẹt');
  assert.equal(stuck, 0, stuck + '/24 người bị kẹt giữa bãi xác');
  assert.ok(ghosted <= 8, ghosted + '/24 người phải đi xuyên vì kẹt: bãi này không đến mức thế');
});

test('một hàng người nằm cách nhau 2,2 m (cả hàng đầu của đội hình bị hạ): đi xuyên qua khe, không giẫm lên ai', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin();
  const line = []; for (let i = 0; i < 12; i++) { line.push([(i - 5.5) * 2.2, 8]); crowd.addDead(line[i][0], 8, {}); }
  let on = 0;
  for (let k = 0; k < 20; k++) {
    const r = walk(C, crowd, [-12 + k * 1.2, 0], [-12 + k * 1.2 + 3, 18], { salt: k, secs: 60 });
    if (minDist(r.trail, line) < C.BODY_R - 1e-3) on++;
    assert.ok(Math.hypot(r.end[0] - r.target[0], r.end[1] - r.target[1]) < .3, 'kẹt ở hàng xác tại k=' + k);
  }
  assert.ok(on <= 2, on + '/20 người giẫm lên xác dù khe đủ rộng');
});

test('tường xác kín không có khe (xếp sát nhau): không đứng im giậm chân, đi qua sau chừng 1 giây rồi tiếp tục', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin();
  for (let i = 0; i < 25; i++) crowd.addDead(-12 + i, 5, {});
  const r = walk(C, crowd, [0, 0], [0, 12], { salt: 1, secs: 60 });
  assert.ok(Math.hypot(r.end[0], r.end[1] - 12) < .1, 'kẹt ở ' + r.end);
  assert.ok(r.ghosted, 'phải kích hoạt đi xuyên khi bị chặn kín');
  assert.ok(r.trail.length * (1 / 15) < 14, 'mất quá lâu: ' + r.trail.length / 15 + ' s');
});

test('chỗ đứng trong đội hình trùng người nằm thì dời ra mép vùng cấm; chỗ trống thì giữ nguyên', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin(); crowd.addDead(5, 5, {});
  const [x, z] = crowd.clearTarget(5.2, 5.1, 0);
  assert.ok(Math.hypot(x - 5, z - 5) >= C.BODY_R, 'vẫn trong vùng cấm');
  assert.ok(Math.hypot(x - 5.2, z - 5.1) < C.BODY_R + .5, 'dời quá xa');
  assert.deepEqual(crowd.clearTarget(30, 30, 0), [30, 30]);
  const [cx, cz] = crowd.clearTarget(5, 5, 2);                         // trùng hẳn tâm: vẫn ra được
  assert.ok(Math.hypot(cx - 5, cz - 5) >= C.BODY_R);
  const empty = new C.Crowd(); empty.begin();
  assert.deepEqual(empty.clearTarget(1, 2, 0), [1, 2]);
});

test('không có người nằm thì đi thẳng đúng như trước (không đổi cảnh không có thương vong)', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin();
  const [x, z] = crowd.move(1, 2, 3, 4, 5, 1, 0);
  assert.ok(Math.abs(x - 1.6) < 1e-9 && Math.abs(z - 2.8) < 1e-9, [x, z]);
  assert.deepEqual(crowd.move(1, 2, 0, 0, 0, 1, 0), [1, 2]);
});

test('lính đang đứng trong vùng cấm (xác ngã ngay cạnh) tự bước ra, không bật tức thì', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin(); crowd.addDead(0, 0, {});
  let [x, z] = [.5, 0];
  for (let i = 0; i < 40; i++) {
    const before = [x, z];
    [x, z] = crowd.move(x, z, 10 - x, 0 - z + 3, Math.hypot(10 - x, 3 - z), .1, 1);
    assert.ok(Math.hypot(x - before[0], z - before[1]) <= .1 + 1e-6, 'bật ' + Math.hypot(x - before[0], z - before[1]));
  }
  assert.ok(Math.hypot(x, z) >= C.BODY_R - .05, 'chưa ra khỏi vùng cấm');
});

test('lính đang đi lách người đứng yên chắn đường; người đứng yên không bị đẩy', async () => {
  const C = await load(), crowd = new C.Crowd(); crowd.begin(); crowd.addStill(8, 0, {});
  const r = walk(C, crowd, [0, 0], [16, 0], { salt: 1 });
  assert.ok(minDist(r.trail, [[8, 0]]) > .3, 'đâm xuyên người đứng: ' + minDist(r.trail, [[8, 0]]));
  assert.ok(Math.hypot(r.end[0] - 16, r.end[1]) < .1);
  const solo = new C.Crowd(); solo.begin(); solo.addStill(0, 0, {});                  // người đứng không tự né chính mình
  const m = solo.move(0, 0, 5, 0, 5, 1, 0);
  assert.ok(Math.abs(m[0] - 1) < 1e-9);
});

test('tọa độ âm và ranh giới ô lưới không làm sót xác', async () => {
  const C = await load();
  for (const [bx, bz] of [[-10, -10], [-3.001, 2.999], [-2.999, -3.001], [0, 0], [2.999, 3.001]]) {
    const crowd = new C.Crowd(); crowd.begin(); crowd.addDead(bx, bz, {});
    const r = walk(C, crowd, [bx - 8, bz + .2], [bx + 8, bz + .2], { salt: 1 });
    assert.ok(minDist(r.trail, [[bx, bz]]) >= C.BODY_R - 1e-3, `(${bx},${bz})`);
  }
});

test('native-battle.js dùng native-crowd: dựng bản đồ xác mỗi khung, dời chỗ đứng, lách khi đi, quay mặt theo bước thật', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8');
  assert.match(src, /import \{ Crowd \} from '\.\/native-crowd\.js'/);
  assert.match(src, /this\.walk = new Crowd\(\)/);
  // Battle (engine) giữ this.crowd là MẢNG mọi người lính (push, filter, for...of): không được ghi đè bằng bản đồ né xác, nếu không cảnh chiến trận báo lỗi và ra khung đen.
  assert.doesNotMatch(src, /this\.crowd = (?!\[)/, 'không gán lại this.crowd (mảng của Battle)');
  assert.match(src, /this\.walk\.begin\(\)[^\n]*addDead\(m\.pos\.x, m\.pz, m\)/);
  assert.match(src, /this\.walk\.clearTarget\(/);
  assert.match(src, /this\.walk\.move\([^;]*a, this\.t, RUN_CAP\)/);   // bước đi nay do native-move.js (stepWalker) gọi Crowd.move để né xác và tường
  assert.match(src, /a\._still = /);
  const crowdSrc = fs.readFileSync(path.join(WEB, 'native-crowd.js'), 'utf8');
  assert.doesNotMatch(crowdSrc, /from 'three'/, 'module né xác phải thuần, chạy được không cần THREE');
});
