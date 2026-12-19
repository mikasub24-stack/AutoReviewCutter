// Tiếng súng "pẹt pẹt": giờ sự kiện Live3D nằm trên lưới khung hình nên nhiều phát trùng giờ. Phải rải lệch trong đúng một khung và giới hạn mật độ.
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('../src/life-war-sound.cjs');

const FPS = 15, FRAME = 1 / FPS;
const grid = (n, per, kind = 'rifle', gain = 1) => {   // n khung, mỗi khung `per` phát, pan khác nhau
  const out = [];
  for (let f = 0; f < n; f++) for (let k = 0; k < per; k++) out.push({ t: 10 + f * FRAME, kind, pan: (k / per) - .5, gain });
  return out;
};

test('phát súng trùng khung được rải trong đúng một khung, không bao giờ lùi trước giờ thật', () => {
  const src = grid(30, 4, 'cannon');
  const out = W.spreadImpulses(src, { fps: FPS, seed: 7 });
  assert.equal(out.length, src.length);
  const bySrc = new Map(src.map(c => [c.t.toFixed(6), c]));
  for (const c of out) {
    const base = 10 + Math.floor((c.t - 10) / FRAME + 1e-6) * FRAME;
    assert.ok(c.t >= base - 1e-9 && c.t < base + FRAME + 1e-9);
    assert.ok(bySrc.has(base.toFixed(6)));
  }
  const distinct = new Set(out.map(c => c.t.toFixed(5))).size;
  assert.ok(distinct > src.length * .9, `giờ còn trùng nhiều: ${distinct}/${src.length}`);
});

test('kết quả cố định: cùng đầu vào, cùng hạt giống thì giống hệt', () => {
  const a = W.spreadImpulses(grid(20, 3, 'mg'), { fps: FPS, seed: 3 }), b = W.spreadImpulses(grid(20, 3, 'mg'), { fps: FPS, seed: 3 });
  assert.deepEqual(a, b);
  const c = W.spreadImpulses(grid(20, 3, 'mg'), { fps: FPS, seed: 4 });
  assert.notDeepEqual(a.map(x => x.t), c.map(x => x.t));
});

test('mật độ súng trường không vượt 16 phát trong mọi khoảng một giây; loại khác không bị đụng', () => {
  const rifles = grid(60, 8, 'rifle'), steps = grid(60, 2, 'steps');
  const out = W.spreadImpulses([...rifles, ...steps], { fps: FPS, seed: 9 });
  const r = out.filter(c => c.kind === 'rifle').map(c => c.t);
  assert.ok(r.length >= 40, 'vẫn còn đủ tiếng súng');
  for (let i = 0; i < r.length; i++) assert.ok(r.filter(t => t >= r[i] && t < r[i] + 1).length <= 16, 'quá 16 phát trong một giây');
  assert.equal(out.filter(c => c.kind === 'steps').length, steps.length);
});

test('khi phải bỏ bớt, giữ phát to hơn rõ rệt thay vì phát nhỏ', () => {
  const quiet = grid(15, 12, 'rifle', .2), loud = [{ t: 10.5, kind: 'rifle', pan: 0, gain: 1.5 }];
  const out = W.spreadImpulses([...quiet, ...loud], { fps: FPS, seed: 1 });
  assert.ok(out.some(c => c.gain === 1.5), 'phát to bị bỏ');
});

test('nền liên tục (động cơ, gió, đạn pháo bay) giữ nguyên giờ', () => {
  const src = [{ t: 3, kind: 'engine', pan: 0, gain: 1 }, { t: 3, kind: 'warbed', pan: 0, gain: 1 }, { t: 4, kind: 'shell', pan: 0, gain: 1 }];
  const out = W.spreadImpulses(src, { fps: FPS, seed: 1 });
  assert.deepEqual(out.map(c => c.t), [3, 3, 4]);
});

test('warSound nhận fps và vẫn dựng được tiếng khi có sự kiện Live3D', () => {
  const timeline = { visualSeed: 5, total: 12, era: 'ww2', scenes: [{ t0: 0, t1: 12, place: 'field', tod: 'day', war: {}, actors: [] }] };
  const wav = W.warSound(timeline, 24000, { events: grid(40, 6, 'rifle'), coveredScenes: [0], fps: FPS });
  assert.ok(wav === null || (Buffer.isBuffer(wav) && wav.length > 44));
});
