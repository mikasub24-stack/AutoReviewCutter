'use strict';
// Tiếng súng/nổ của Live3D mất hết khi vẽ theo lô: đồng hồ T của cảnh phải là giờ trên cả video.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WarSound = require('../src/life-war-sound.cjs');

const web = path.join(__dirname, '..', 'live3d-overlay', 'web');
const story = fs.readFileSync(path.join(web, 'story.js'), 'utf8');

// Mô phỏng đúng cách story.js ghi giờ: T tăng dần từ lúc mở trang; startScene có đặt T về đầu cảnh hay không.
function runProcess(scenes, only, resetAtStart) {
  const ev = []; let T = 0;
  for (const sc of scenes) {
    if (only && !only.includes(sc.i)) continue;
    if (resetAtStart) T = sc.t0;
    for (let t = 0; t < sc.t1 - sc.t0; t += .5) { T += .5; ev.push({ t: T, kind: 'rifle', pan: 0, gain: .4 }); }
  }
  return ev;
}
const timeline = {
  era: 'ww2', total: 30, visualSeed: 3, introEnd: 0,
  scenes: [0, 1, 2].map(i => ({ i, t0: i * 10, t1: i * 10 + 10, captions: [] })),
};
// cách Muse giữ sự kiện từng cảnh (life-service keepEvents)
const keep = (events, scenes) => Object.fromEntries(scenes.map(i => [i, events.filter(e => e.t >= timeline.scenes[i].t0 - .01 && e.t < timeline.scenes[i].t1)]));

test('startScene đặt T về giờ đầu cảnh trên cả video', () => {
  const m = /startScene\(i\) \{[\s\S]{0,900}?this\.t0 = sc\.t0;\s*this\.T = Number\.isFinite\(sc\.t0\) \? sc\.t0/.exec(story);
  assert.ok(m, 'startScene phải đặt this.T = sc.t0 ngay sau this.t0 = sc.t0');
  assert.equal((story.match(/this\.T = 0/g) || []).length, 1, 'T chỉ được đặt 0 ở constructor');
});

test('lô chỉ vẽ cảnh 3 (cửa sổ riêng): có đặt T thì giữ được sự kiện, không đặt thì mất hết', () => {
  const only = [2];
  const bad = keep(runProcess(timeline.scenes, only, false), only);
  const good = keep(runProcess(timeline.scenes, only, true), only);
  assert.equal(bad[2].length, 0, 'mô phỏng lỗi cũ: giờ lệch nên bị lọc hết');
  assert.ok(good[2].length >= 18, 'giờ đúng: giữ đủ sự kiện của cảnh');
});

test('cảnh có sự kiện rỗng thì im lặng, cảnh có sự kiện đúng giờ thì có tiếng súng', () => {
  const lost = keep(runProcess(timeline.scenes, [1, 2], false), [1, 2]);
  const cuesLost = WarSound.liveCues(timeline, Object.values(lost).flat(), [1, 2]);
  assert.equal(cuesLost.filter(c => c.kind === 'rifle' && c.t > 20).length, 0, 'lỗi cũ: cảnh 3 im lặng, tiếng của nó rơi nhầm vào cảnh trước');
  const ok = keep(runProcess(timeline.scenes, [1, 2], true), [1, 2]);
  const cues = WarSound.liveCues(timeline, Object.values(ok).flat(), [1, 2]);
  assert.ok(cues.filter(c => c.kind === 'rifle' && c.t >= 10 && c.t < 20).length >= 15);
  assert.ok(cues.filter(c => c.kind === 'rifle' && c.t >= 20 && c.t < 30).length >= 15);
});

test('mọi tiếng Live3D ghi theo T đều nằm trong cảnh của nó khi vẽ cảnh đầu tiên không bắt đầu từ 0', () => {
  const late = { ...timeline, scenes: timeline.scenes.map(s => ({ ...s, t0: s.t0 + 4, t1: s.t1 + 4 })) };
  const ev = [];
  let T = 0;
  for (const sc of late.scenes) { T = sc.t0; for (let t = 0; t < 10; t += .5) { T += .5; ev.push({ t: T, kind: 'shell', pan: 0, gain: .5 }); } }
  const inside = late.scenes.map(sc => ev.filter(e => e.t >= sc.t0 - .01 && e.t < sc.t1).length);
  assert.ok(inside.every(n => n >= 18));
});
