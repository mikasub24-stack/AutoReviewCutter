'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const AE = require('../src/life-autoedit.cjs');

const tl = scenes => ({ scenes: scenes.map((s, i, a) => ({ t0: s[0], t1: s[1], place: s[2] || 'mountain', tod: s[3] || 'day', captions: s[4] || [] })) });
const look = (luma, motion = 4, fx = .5, fy = .5) => ({ luma, motion, fx, fy });

test('Tự dựng: phóng vào / ra xen kẽ, giật zoom đầu cảnh, cảnh đầu không giật', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10], [10, 15], [15, 20]]), []);
  assert.deepEqual(shots.map(s => s.push), [.085, -.07, .085, -.07]);
  assert.equal(shots[0].punch, 0);
  assert.equal(shots[1].punch, .11);
  assert.ok(shots.every(s => !s.tr), 'cùng nơi, cùng giờ: không chớp');
});

test('Tự dựng: chớp trắng khi đổi nơi, chớp đen khi đổi giờ, cách nhau ít nhất ba cảnh', () => {
  const shots = AE.plan(tl([[0, 4, 'mountain'], [4, 8, 'fortress'], [8, 12, 'mountain'], [12, 16, 'mountain'], [16, 20, 'mountain', 'night']]), []);
  assert.equal(shots[1].tr, 'flash');
  assert.equal(shots[2].tr, '', 'chỗ đổi nơi sát ngay sau không chớp thêm');
  assert.equal(shots[4].tr, 'black');
  assert.equal(shots[4].punch, 0, 'chớp đen thì không giật zoom');
});

test('Tự dựng: giật zoom đúng lúc đọc câu có số / chấm than, không sát đầu / cuối cảnh', () => {
  const caps = [{ t0: 10.1, t1: 11, text: '500 men!' }, { t0: 11.5, t1: 13, text: 'They waited.' }, { t0: 13.2, t1: 15, text: 'At 3 a.m. they moved' }, { t0: 19.9, t1: 20, text: 'Fire!' }];
  const [s] = AE.plan(tl([[10, 20, 'mountain', 'day', caps]]), []);
  assert.deepEqual(s.beats, [[3.2, .1]]);
});

test('Tự dựng: phóng về phía chủ thể (có giới hạn), lia ngang chỉ khi máy quay đứng yên', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10]]), [look(.46, 6, .95, .1), look(.46, .4, .5, .5)]);
  assert.equal(shots[0].fx, .7); assert.equal(shots[0].fy, .38); assert.equal(shots[0].pan, 0);
  assert.equal(shots[1].pan, .7); assert.equal(shots[1].zb, .12); assert.equal(shots[1].push, 0);
});

test('Tự dựng: cân sáng theo giờ trong ngày, cảnh đêm không bị làm sáng như ban ngày', () => {
  const [day, night, bright] = AE.plan(tl([[0, 5, 'm', 'day'], [5, 10, 'm', 'night'], [10, 15, 'm', 'day']]), [look(.30), look(.22), look(.75)]);
  assert.equal(day.br, .07);
  assert.equal(night.br, 0, 'đêm tối sẵn: giữ nguyên');
  assert.ok(bright.br < 0);
});

test('Tự dựng tắt từng phần thì bộ lọc trống, khâu xuất như cũ', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10, 'fortress']]), [look(.2), look(.2)], { motion: false, trans: false, light: false });
  assert.equal(AE.motionFilter(shots), '');
  assert.equal(AE.lightFilter(shots), '');
  assert.equal(AE.videoFilter({ shots, finish: 'scale=1920:1080:flags=lanczos,framerate=fps=30', look: 'eq=contrast=1.1' }), 'scale=1920:1080:flags=lanczos,framerate=fps=30,eq=contrast=1.1');
});

test('Tự dựng: bước phóng 720p của «Chất lượng vẽ» được thay bằng phóng theo cảnh, nội suy và màu giữ nguyên thứ tự', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10, 'fortress']]), []);
  const vf = AE.videoFilter({ shots, finish: 'scale=1920:1080:flags=lanczos,framerate=fps=30', look: 'LOOK', subs: 'ass=subs.ass' });
  assert.ok(vf.startsWith("scale=w='2*trunc(1920*"));
  assert.ok(!vf.includes('scale=1920:1080:flags=lanczos'));
  const i = k => vf.indexOf(k);
  assert.ok(i('crop=1920:1080') < i('framerate') && i('framerate') < i('LOOK') && i('LOOK') < i('eq=eval=frame') && i('eq=eval=frame') < i('ass=subs.ass'));
});

test('Tự dựng: hệ số phóng theo đúng công thức AutoStudio (giật zoom thu về sau 0,32 giây)', () => {
  const s = { t0: 0, t1: 4, push: .08, punch: .12, beats: [[2, .1]], zb: 0, pan: 0, fx: .5, fy: .5 };
  assert.ok(Math.abs(AE.factorAt(s, 0) - 1.12) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, .32) - 1.0064) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, 2) - 1.04 * 1.1) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, 4) - 1.08) < 1e-9);
});

let ffmpeg = 'ffmpeg';
try { execFileSync(ffmpeg, ['-version'], { stdio: 'ignore' }); } catch { ffmpeg = ''; }
test('Tự dựng: ffmpeg chạy được bộ lọc thật; chớp trắng đầu cảnh, phóng làm đổi hình', { skip: !ffmpeg && 'không có ffmpeg' }, () => {
  const shots = AE.plan(tl([[0, 1.5, 'mountain'], [1.5, 3, 'fortress', 'day', [{ t0: 2, t1: 3, text: '300 men!' }]]]), [look(.3, 5, .7, .4), look(.5, .5)]);
  const vf = AE.videoFilter({ shots, finish: 'scale=320:180', W: 320, H: 180 });
  const grab = t => execFileSync(ffmpeg, ['-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=3', '-vf', vf + ',format=gray', '-ss', String(t), '-frames:v', '1', '-f', 'rawvideo', '-'], { maxBuffer: 1 << 20 });
  const mean = b => b.reduce((a, v) => a + v, 0) / b.length;
  const flash = grab(1.5), after = grab(1.9), plain = execFileSync(ffmpeg, ['-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=3', '-vf', 'scale=320:180,format=gray', '-ss', '0', '-frames:v', '1', '-f', 'rawvideo', '-']);
  assert.equal(flash.length, 320 * 180);
  assert.ok(mean(flash) > 240, 'khung đầu cảnh sau chớp trắng gần như trắng: ' + mean(flash));
  assert.ok(mean(after) < 200, 'chớp tan sau 0,2 giây');
  const zoomed = grab(0);
  let diff = 0; for (let k = 0; k < zoomed.length; k++) diff += Math.abs(zoomed[k] - plain[k]);
  assert.ok(diff / zoomed.length > 3, 'khung đã phóng khác khung gốc');
});

test('Tự dựng: xem cảnh tính độ sáng, chuyển động, tâm chủ thể', () => {
  const W = 64, H = 36, N = W * H, raw = Buffer.alloc(N * 3, 100);
  for (let k = 1; k < 3; k++) for (let y = 4; y < 10; y++) for (let x = 50; x < 58; x++) raw[k * N + y * W + x] = 100 + 80 * k;
  const m = AE.measure(raw);
  assert.ok(m.luma > .38 && m.luma < .42);
  assert.ok(m.motion > 1);
  assert.ok(m.fx > .7 && m.fy < .35, JSON.stringify(m));
});
