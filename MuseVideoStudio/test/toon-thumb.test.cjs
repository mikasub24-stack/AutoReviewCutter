'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const T = require('../src/toon-thumb.cjs'), W = require('../src/life-war-thumb.cjs');
const tl = { fps: 30, scenes: [
  { t0: 0, t1: 10, actors: [{ id: 'me' }] }, { t0: 10, t1: 20, actors: [{ id: 'gi' }] }, { t0: 20, t1: 30, actors: [{ id: 'me' }, { id: 'gi' }] },
  { t0: 30, t1: 40, view: 'inside', actors: [{ id: 'me' }] }, { t0: 40, t1: 50, actors: [] }, { t0: 50, t1: 60, actors: [{ id: 'me' }], explain: [{ kind: 'map' }] }] };

test('ảnh bìa 2D: chọn 3 cảnh khác nhau có người chính, bỏ cảnh trong khoang xe / không người', () => {
  const p = T.pick(tl, 3);
  assert.equal(p.length, 3);
  assert.equal(new Set(p.map(x => x.scene)).size, 3);
  for (const x of p) { assert.equal(x.who, 'me'); assert.ok(![1, 3, 4].includes(x.scene)); }
  assert.deepEqual(p.map(x => x.face), T.FACES);
});

test('ảnh bìa 2D: dòng thời gian một khung, cảnh được chọn bỏ thẻ chữ và đánh dấu cận mặt', () => {
  const p = T.pick(tl, 3)[0], s = T.stillTimeline(tl, p);
  assert.equal(s.look, 'toon'); assert.equal(s.frames.length, 1); assert.equal(s.W, 1920); assert.equal(s.H, 1080);
  const sc = tl.scenes[p.scene]; assert.equal(s.frames[0], Math.round((sc.t0 + sc.t1) / 2 * 30));
  assert.deepEqual(s.scenes[p.scene].explain, []); assert.deepEqual(s.scenes[p.scene].thumb, { who: 'me', face: p.face });
  assert.equal(tl.scenes[p.scene].thumb, undefined, 'không sửa dòng thời gian gốc');
});

test('lời nhờ Muse: đúng kiểu vẽ 2D của ảnh tham chiếu, cận mặt to, không chữ, không 3D', () => {
  const s = T.coverPrompt({ title: 'The Medic', hook: 'One unarmed medic.', era: 'ww2', face: 'scared', side: 'left' });
  assert.match(s, /same flat 2D cartoon style as the reference image/);
  assert.match(s, /not a 3D render/); assert.match(s, /extreme close-up/); assert.match(s, /fear/); assert.match(s, /left half/); assert.match(s, /right third/);
  assert.match(s, /No text, no letters/);
});

test('nối dây: tab Chiến tranh 2D không bao giờ dùng ảnh bìa 3D', () => {
  const ui = fs.readFileSync(path.join(__dirname, '../src/life-ui.js'), 'utf8'), main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const pre = fs.readFileSync(path.join(__dirname, '../src/preload.cjs'), 'utf8'), life = fs.readFileSync(path.join(__dirname, '../src/life-main.cjs'), 'utf8');
  assert.match(pre, /'lifeToonThumb'/); assert.match(life, /lifeToonThumb: async data =>/); assert.match(main, /toonStill:async timeline=>/);
  const mk = ui.slice(ui.indexOf('async function makeThumbs'), ui.indexOf('async function redrawThumb'));
  const toon = mk.indexOf("m.look === 'toon'"), blender = mk.indexOf('drawBlenderThumb');
  assert.ok(toon > 0 && toon < blender && mk.slice(toon, blender).includes('return;'), 'nhánh 2D trả về trước đường ảnh bìa 3D');
});
