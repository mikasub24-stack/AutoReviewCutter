'use strict';
// Lỗi thật (Binh Ba, cảnh 4 «Tank Hit on Route Two», phút 1:35): xe tăng Centurion chỉ có mốc move rồi hold, không có mục tiêu, nên đứng im giữa trận
// trong khi 12 lính địch bắn vào nó; đạn thì rải ngẫu nhiên quanh tâm xe nên trông loạn xạ. Trong truyện này 18/23 xe tăng / xe tải không bao giờ nổ súng.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
const load = () => import(path.join(WEB, 'native-fire.js'));
const man = (x, z, dead = false) => ({ pos: { x }, pz: z, dead });
const unit = (side, men, cars = []) => ({ def: { side }, men, cars });
const car = (x, z, burning = false) => ({ g: { position: { x, z } }, burning });
const centre = u => { const l = [...u.men.filter(m => !m.dead).map(m => [m.pos.x, m.pz]), ...u.cars.map(v => [v.g.position.x, v.g.position.z])]; return l.length ? [l.reduce((a, q) => a + q[0], 0) / l.length, l.reduce((a, q) => a + q[1], 0) / l.length] : [0, 0]; };

test('xe tăng đứng yên giữa trận tự chọn đơn vị địch gần nhất trong tầm; không có địch trong tầm, hoặc địch đã chết hết thì không bắn', async () => {
  const { supportTarget } = await load();
  const tank = unit('a', [], [car(-4, -8)]);
  const near = unit('b', [man(0, 18), man(2, 20)]), far = unit('b', [man(0, 600)]), friend = unit('a', [man(0, 0)]);
  assert.equal(supportTarget(tank, [tank, friend, far, near], centre), near, 'phải chọn địch gần nhất, không chọn quân mình');
  assert.equal(supportTarget(tank, [tank, friend, far], centre), null, 'địch xa quá 380 m');
  assert.equal(supportTarget(tank, [tank, unit('b', [man(0, 18, true)])], centre), null, 'địch đã chết hết');
  assert.equal(supportTarget(tank, [tank, friend], centre), null);
  assert.equal(supportTarget(tank, [tank, unit('b', [], [car(0, 30, true)])], centre), null, 'xe địch đã cháy');
  assert.equal(supportTarget(tank, [tank, unit('b', [], [car(0, 30)])], centre).cars.length, 1, 'xe địch còn nguyên là mục tiêu');
});

test('lính bắn vào cụm địch gần nhất: các điểm nhắm của cả đội chụm lại, không tỏa khắp đơn vị địch', async () => {
  const { pickFoe } = await load();
  const foes = [man(-40, 30), man(-20, 31), man(0, 32), man(1, 30), man(2, 31), man(3, 32), man(30, 30), man(50, 33)];
  const hit = new Set(); for (let slot = 0; slot < 12; slot++) for (let n = 0; n < 6; n++) hit.add(pickFoe(foes, [0, 0], slot, n));
  assert.ok(hit.size <= 4, 'nhắm ' + hit.size + ' người, đạn rải khắp nơi');
  for (const f of hit) assert.ok(Math.abs(f.pos.x) <= 3, 'nhắm người ở xa (' + f.pos.x + ')');
  assert.equal(pickFoe([], [0, 0], 1, 1), null);
  assert.equal(pickFoe([man(5, 5)], [0, 0], 7, 9).pos.x, 5);
  const seen = new Set(); for (let n = 0; n < 20; n++) seen.add(pickFoe(foes, [0, 0], 0, n)); assert.ok(seen.size >= 3, 'cả loạt chỉ nhắm một người');
});

test('địch là xe: nhắm thân chiếc xe gần nhất còn nguyên', async () => {
  const { pickCar } = await load();
  const a = car(0, 10), b = car(0, 30), c = car(0, 5, true);
  assert.equal(pickCar([b, a, c], [0, 0]), a);
  assert.equal(pickCar([c], [0, 0]), null); assert.equal(pickCar([], [0, 0]), null); assert.equal(pickCar(undefined, [0, 0]), null);
});

test('mã bắn đã nối vào trận: xe tăng yểm trợ khi bộ binh đang bắn, lính nhắm cụm gần / thân xe, xe tăng cháy hay đang rút lui không bắn', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8');
  assert.match(src, /import \{ pickFoe, pickCar, supportTarget \} from '\.\/native-fire\.js'/);
  assert.match(src, /this\._firingPrev = this\._firingNow; this\._firingNow = false/);
  assert.match(src, /if \(shooting && u\.kind === 'infantry'\) this\._firingNow = true/);
  assert.match(src, /supportTarget\(unit, this\.units, un => this\.centre\(un\)\)/);
  assert.match(src, /k\.do !== 'fall' && k\.do !== 'retreat'/);
  assert.match(src, /v\.kind === 'tank' && !v\.burning/);
  assert.match(src, /pickFoe\(foes, \[a\.pos\.x, a\.pz\]/);
  assert.match(src, /pickCar\(tu\.cars, \[a\.pos\.x, a\.pz\]\)/);
  assert.match(src, /this\.stepCar\(v, unit, s, k, yaw, speed, tcC, shootC, dt, H\)/);
});
