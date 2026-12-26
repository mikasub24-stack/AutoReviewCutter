'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const R = require('../src/toon-rhythm.cjs');

test('nhịp cắt: bỏ cú ngắn hơn 0,35 giây và chỗ cắt sát cuối, tính độ dài từng cú', () => {
  const { cuts, shots } = R.shotsFromCuts([0.1, 2, 2.2, 5, 9.9], 10);
  assert.deepEqual(cuts, [2, 5]);
  assert.deepEqual(shots.map(x => +x.toFixed(2)), [2, 3]);
});

test('nhịp cắt: tóm tắt 21 mốc, trung vị, số lần cắt mỗi phút; ít hơn 8 cú thì không coi là nhịp', () => {
  assert.equal(R.summarize([2, 3, 4]), null);
  const s = R.summarize([1, 2, 2, 3, 3, 3, 4, 4, 5, 20], 60);
  assert.equal(s.q.length, 21); assert.equal(s.q[0], 1); assert.equal(s.q[20], 12, 'cú quá dài bị kẹp 12 giây');
  assert.equal(s.median, 3); assert.equal(s.perMinute, 11);
  for (let i = 1; i < 21; i++) assert.ok(s.q[i] >= s.q[i - 1]);
});

test('nhịp cắt: lấy độ dài theo phân bố mẫu; không có mẫu thì 2,3 giây như cũ', () => {
  const r = { q: Array.from({ length: 21 }, (_, i) => 1 + i * .5) };
  assert.equal(R.sampleLength(null, .5), 2.3);
  assert.equal(R.sampleLength(r, 0), 1); assert.equal(R.sampleLength(r, .5), 6); assert.ok(R.sampleLength(r, .999) <= 11);
});

test('nối dây: ô video mẫu ở tab 2D, lưu trong cài đặt, bộ vẽ 2D cắt theo nhịp; để trống thì như cũ', () => {
  const src = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
  assert.match(src('preload.cjs'), /'lifeChooseRhythm','lifeClearRhythm'/);
  assert.match(src('life-main.cjs'), /lifeChooseRhythm: async \(\) =>/);
  assert.match(src('life-service.cjs'), /look && settings\.lifeRhythm/);
  assert.match(src('life-ui.js'), /Nhịp cắt theo video mẫu/);
  const auto = src('toon3d/toon-auto.js');
  assert.match(auto, /rhythm: timeline\?\.rhythm/);
  assert.match(auto, /rq \? Math\.max\(1, lens\.length\) : Math\.max\(2, Math\.min\(8, Math\.round\(dur \/ 2\.3\)\)\)/);
  assert.match(auto, /GPT-code-video-skills|toon-rhythm/);
  assert.match(src('toon-rhythm.cjs'), /zhenbai123\/GPT-code-video-skills \(MIT\)/);
});
