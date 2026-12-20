'use strict';
// Tàu bị cháy rồi chìm (native-battle.js stepShip): lính trên boong phải nhảy xuống nước rồi chìm, không đứng yên trên boong nghiêng.
// Góp ý của người dùng: «đi bộ trên thuyền chìm à??».
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
let M;
test.before(async () => { M = await import(path.join(WEB, 'native-move.js')); });
const seeded = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
const DT = 1 / 30;

test('nhảy khỏi mạn: bay ra xa tàu, rơi theo trọng lực, chạm nước đúng một lần rồi nổi, chìm và biến mất', () => {
  const o = M.newOverboard(3, 4.4, 0, 1, 0, seeded(7)); let splash = 0, wetAt = -1, minY = 9, maxX = 3, t = 0;
  for (; t < 12 && !o.done; t += DT) { M.stepOverboard(o, DT, 0); if (o.splash) { splash++; o.splash = false; if (wetAt < 0) wetAt = t; } minY = Math.min(minY, o.y); maxX = Math.max(maxX, o.x); }
  assert.ok(o.done, 'không chìm hẳn');
  assert.equal(splash, 1, 'bọt nước ' + splash);
  assert.ok(wetAt > .4 && wetAt < 1.6, 'chạm nước lúc ' + wetAt.toFixed(2) + ' s');
  assert.ok(maxX > 4.5, 'không nhảy ra xa mạn: ' + maxX.toFixed(2));
  assert.ok(minY < -1.4, 'không chìm sâu: ' + minY.toFixed(2));
  assert.ok(t < 10, 'quá lâu ' + t.toFixed(1));
});

test('trong lúc nổi đầu và vai còn trên mặt nước, không nằm trên không', () => {
  const o = M.newOverboard(0, 3, 0, 0, 1, seeded(3));
  for (let t = 0; t < 8 && !o.done; t += DT) {
    M.stepOverboard(o, DT, 0);
    if (o.wet && o.t - o.t0 < 2.6) assert.ok(o.y <= 0 && o.y > -1.3, 'y=' + o.y.toFixed(2));
  }
});

test('stepShip: tàu chìm thì lính rời tàu trước khi tàu mất hẳn (abandonShip có mặt và gắn vào vòng cập nhật)', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8');
  assert.match(src, /abandonShip\(v, a, dt\)/);
  assert.match(src, /if \(v\.burning\) this\.abandonShip\(v, a, dt\)/);
  assert.match(src, /newOverboard\(/);
  // tàu lớn chìm trong 18 s, tàu nhỏ 9 s: lính phải nhảy trong nửa đầu
  const m = src.match(/a\.leave = st \+ \.3 \+ R\(\) \* \(big \? ([\d.]+) : ([\d.]+)\)/);
  assert.ok(m, 'không thấy hạn nhảy');
  assert.ok(+m[1] + .3 <= 18 * .45 && +m[2] + .3 <= 9 * .45, 'nhảy quá muộn');
});

test('lính không lội nước tới gối: chỗ đứng thấp hơn mặt nước thì dời lên chỗ khô, cả đội dời về cùng một phía', () => {
  const h = (x, z) => .12 * x - 1;   // bờ dốc lên theo +x, mặt nước +0,3 → khô từ x ≥ 10,84
  const q = M.dryGround(h, 0, 5, .3);
  assert.ok(h(q[0], q[1]) >= .3, 'vẫn dưới nước');
  assert.ok(Math.hypot(q[0], q[1] - 5) < 14, 'dời quá xa');
  const side = [-6, -2, 2, 6].map(z => M.dryGround(h, 0, z, .3)[0]);
  assert.ok(side.every(x => x > 10), 'đội tản ra hai bên');
  assert.deepEqual(M.dryGround(h, 20, 3, .3), [20, 3], 'đang đứng chỗ khô mà vẫn dời');
  assert.deepEqual(M.dryGround(() => -2, 4, 4, .3), [4, 4], 'cả bãi là nước thì giữ nguyên');
});

test('cảnh ven biển / có tàu không bị coi là sa mạc chỉ vì đất màu cát; sa mạc thật vẫn là sa mạc', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-cover.js'), 'utf8');
  const grab = re => src.match(re)[0];
  const body = [grab(/const SEA_RE = .*;/), grab(/const STRICT_DESERT_RE = .*;/), grab(/const DESERT_RE = [^;]*;/), grab(/export function looksDesert[\s\S]*?\n}\n/).replace('export ', ''), 'return looksDesert;'].join('\n');
  const looksDesert = new Function(body)();
  const sand = { r: .62, g: .5, b: .3 };
  assert.equal(looksDesert({ title: 'Syracuse harbour siege', terrain: { texture: 'coast_sand_01' } }, sand), false, 'cảng Syracuse thành sa mạc');
  assert.equal(looksDesert({ title: 'The Fleet at Syracuse' }, sand, true), false, 'có tàu mà vẫn đồi cát');
  assert.equal(looksDesert({ title: 'A walled town', terrain: { mat: 'ground', texture: 'coast_sand_01' } }, sand), false, 'đất màu cát bị coi là sa mạc');
  assert.equal(looksDesert({ title: 'Bir Hakeim, Libya 1942' }, { r: .3, g: .3, b: .3 }), true, 'Bir Hakeim mất sa mạc');
  assert.equal(looksDesert({ title: 'Campaign', terrain: { landform: 'dunes' } }, { r: .3, g: .3, b: .3 }), true, 'đồi cát mất');
});

// Cảnh biển thật của truyện Syracuse (cảnh 1, 5, 24): cả nền là nước, hai đội bộ binh đứng giữa biển, tàu là vật tĩnh.
// Trước đây lính đứng thẳng trên mặt nước phẳng màu xanh nhạt. Dữ liệu rút từ kich-ban.json của người dùng.
const SEA_SCENES = {
  1: { units: [{ id: 'crane_crew', kind: 'infantry', count: 12, formation: 'line', spacing: 2.2, keys: [{ p: 0, at: [0, 18], do: 'hold' }] }, { id: 'roman_sailors', kind: 'infantry', count: 16, formation: 'line', spacing: 2.2, keys: [{ p: 0, at: [0, -34], do: 'hold' }] }], objects: [{ id: 'roman_quinquereme', kind: 'watercraft', at: [0, 0, -22], size: [6, 3, 28] }] },
  5: { units: [{ id: 'syracusan_defenders', kind: 'infantry', count: 16, formation: 'line', spacing: 3, keys: [{ p: 0, at: [0, 18], do: 'hold' }] }, { id: 'roman_rowers', kind: 'infantry', count: 16, formation: 'line', spacing: 2, keys: [{ p: 0, at: [0, -34], do: 'hold' }] }], objects: [{ id: 'q1', kind: 'watercraft', at: [-5, 0, -24], size: [6, 3, 28] }, { id: 'q2', kind: 'watercraft', at: [5, 0, -24], size: [6, 3, 28] }] },
  24: { units: [{ id: 'syracusan_defenders', kind: 'infantry', count: 16, formation: 'line', spacing: 3, keys: [{ p: 0, at: [0, 18], do: 'hold' }] }, { id: 'roman_patrol', kind: 'infantry', count: 16, formation: 'line', spacing: 2.2, keys: [{ p: 0, at: [-14, -30], do: 'move' }, { p: 50, at: [0, -30], do: 'hold' }] }], objects: [{ id: 'a', kind: 'watercraft', at: [-10, 0, -28], size: [6, 3, 28] }, { id: 'b', kind: 'watercraft', at: [10, 0, -32], size: [6, 3, 28] }, { id: 's1', kind: 'watercraft', at: [-18, 0, -10], size: [3, 1.5, 10] }, { id: 's2', kind: 'watercraft', at: [18, 0, -12], size: [3, 1.5, 10] }] },
};
test('cảnh biển có bộ binh giữa nước: dưới chân lính có bến đá nhô khỏi sóng, thân tàu được chừa ra, xa bến vẫn là nước', async () => {
  const Q = await import(path.join(WEB, 'native-quay-plan.js')), P = await import(path.join(WEB, 'native-battle-plan.js'));
  for (const [n, sc] of Object.entries(SEA_SCENES)) {
    const spots = Q.unitSpots(sc.units, (u, p) => M.headingOf(sc.units, u, p, P.unitAt), P.slot);
    assert.ok(spots.length >= 28, 'cảnh ' + n + ': thiếu điểm đứng');
    const rects = Q.quayRects(spots), boats = Q.boatBoxes(sc.objects), quay = Q.makeQuay(rects, boats);
    assert.ok(rects.length >= 1 && rects.length <= 4, 'cảnh ' + n + ': ' + rects.length + ' bến');
    // lính đứng trong thân tàu thì phải đẩy sang chỗ khô (dryGround làm việc đó khi chạy); còn lại phải đứng trên bến
    const inHull = (x, z) => boats.some(b => Math.abs(x - b.x) < b.hw + 1.4 && Math.abs(z - b.z) < b.hl + 1.4);
    const outside = spots.filter(([x, z]) => !inHull(x, z));
    assert.ok(outside.length >= spots.length * .6, 'cảnh ' + n + ': quá nhiều lính nằm trong thân tàu');
    for (const [x, z] of outside) assert.ok(quay.raise(x, z) >= Q.QUAY_TOP - 1e-6, 'cảnh ' + n + ': lính ở (' + x.toFixed(1) + ',' + z.toFixed(1) + ') đứng trên nước, độ cao ' + quay.raise(x, z).toFixed(2));
    for (const b of boats) assert.equal(quay.raise(b.x, b.z), 0, 'cảnh ' + n + ': bến đè lên tàu ' + b.id);
    assert.equal(quay.raise(300, 300), 0); assert.equal(quay.raise(0, 0), 0, 'giữa biển không có bến');
    const area = rects.reduce((a, r) => a + (r.x1 - r.x0) * (r.z1 - r.z0), 0);
    assert.ok(area < 4200, 'cảnh ' + n + ': bến quá rộng ' + area.toFixed(0) + ' m²');
  }
});

test('mặt bến liền mạch: độ cao đứng và độ cao hiển thị khớp nhau, mép dốc không có bậc nhảy quá 0,7 m trên 0,25 m', async () => {
  const Q = await import(path.join(WEB, 'native-quay-plan.js'));
  const quay = Q.makeQuay([{ x0: -10, x1: 10, z0: 0, z1: 6 }], []);
  assert.equal(quay.raise(0, 3), Q.QUAY_TOP); assert.equal(quay.raise(0, 20), 0);
  let worst = 0, last = quay.surface(0, 12); for (let z = 12; z >= -3; z -= .25) { const y = quay.surface(0, z); worst = Math.max(worst, Math.abs(y - last)); last = y; }
  assert.ok(worst < .7, 'bậc ' + worst.toFixed(2));
  for (let z = -3; z <= 9; z += .25) assert.ok(quay.raise(0, z) >= 0 && Math.abs(quay.raise(0, z) - Math.max(0, quay.surface(0, z))) < 1e-9);
});

test('nền đất «ground» tự vẽ có gợn như cát: cảnh không nói sa mạc thì dùng đất khô Địa Trung Hải (dry_ground_01); sa mạc thật vẫn giữ', () => {
  const src = fs.readFileSync(path.join(WEB, 'native-stage.js'), 'utf8');
  const line = src.slice(src.indexOf('const desertWords='), src.indexOf('const groundPbr='));
  const decide = new Function('s', 'mats', line + '\nreturn groundTexture;');
  const mk = (extra = {}, text = {}) => ({ terrain: { mat: 'g', ...extra }, period: text.period || { year: -214 }, battle: text.battle || { units: [] } });
  const mats = { g: { finish: 'ground' }, w: { finish: 'water' } };
  assert.equal(decide(mk(), mats), 'dry_ground_01', 'nền ground không texture');
  assert.equal(decide(mk({ texture: 'leafy_grass' }), mats), 'leafy_grass', 'texture do kịch bản chọn bị đè');
  assert.equal(decide(mk({ texture: 'coast_sand_01' }), mats), 'dry_ground_01', 'cát phủ cả nền thành phố');
  assert.equal(decide(mk({ texture: 'coast_sand_01', shoreline: { water: 'x' } }), mats), 'coast_sand_01', 'bãi biển thật mất cát');
  assert.equal(decide(mk({}, { period: { note: 'Sahara desert campaign' } }), mats), undefined, 'sa mạc thật vẫn phải dùng nền tự vẽ');
  assert.equal(decide({ terrain: { mat: 'w' }, period: {}, battle: { units: [] } }, mats), undefined, 'nền nước không được phủ đất');
  assert.equal(decide({ terrain: { mat: 'g' }, period: {} }, mats), undefined, 'cảnh không có trận đánh bị đổi nền');
});
